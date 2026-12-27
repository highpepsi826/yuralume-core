"""Inbound messaging dispatcher.

Inbound flow (platform-agnostic once the adapter has normalised payload):

1. Debounce by ``platform_message_id`` — webhook retries don't double-fire.
   Two layers: the process-local ``InboundDebouncer`` as a cheap front gate,
   then the durable ``InboundReceiptPort`` claim so a retry the load balancer
   lands on a *different* api replica can't re-run the whole turn
2. Load the ``MessagingAccount`` referenced by ``message.account_id``;
   drop silently if gone / disabled
3. Apply the account's ``allowed_sender_refs`` allowlist — anything
   outside gets dropped so stray DMs can't pollute the character's
   memory. Empty allowlist means accept everyone (convenient during
   first-bind; operators should lock it down after).
4. Find (or lazily create) the ``ChannelBinding`` for this (account,
   chat_ref). First contact from a chat spawns a fresh ``Conversation``
   tagged with the account's platform as ``source``; the id is written
   back so the same chat keeps the same thread.
5. Run ``ChatService.send_message`` — exactly the same pipeline the
   web UI uses, so character state / memory / goals / schedule stay
   coherent across every surface.
6. Hand the reply to the platform's adapter, passing the account's
   credentials per-call.

No platform-specific logic lives here — adapters handle that upstream
(webhook parsing) and downstream (REST calls to the platform).

**Conversation-busy rollback.** Step 5 runs under the per-conversation turn
lease, which rejects a delivery that overlaps a sibling turn. That rejection
happens before anything is written, so it must not consume the delivery: after
a bounded retry the dispatcher gives back *both* dedup stamps (durable receipt
and in-process debounce) and re-raises, leaving the transport free to
re-deliver. Every other failure keeps the historical semantics — swallowed,
stamps retained — because a turn that crashed mid-flight may already have
appended the user message and charged for it.

**Drain rollback (GD1-A).** A replica told to drain refuses new turns on the
first line of ``ChatService._begin_turn``, which puts a drained delivery in
exactly the conversation-busy shape: the claim was taken in step 1, nothing was
written, and the refusal is about *this replica*, not about the message. So it
is handed back the same way. Letting the generic ``except`` below swallow it
would be the worst possible outcome — the receipt stays stamped, the webhook
answers 200, the platform never retries, and the player's message is gone for
good with no error anywhere.
"""

from kokoro_link.infrastructure.observability.runtime_diagnostics import event, observed, observed_stream, response_shape, bind

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
from enum import Enum
from uuid import uuid4

from kokoro_link.application.dto.chat import PresenceFramePayload, SendChatMessageRequest
from kokoro_link.application.services.chat_service import ChatService
from kokoro_link.application.services.chat_turn_lease import ConversationBusyError
from kokoro_link.application.services.drain_state import ServerDrainingError
from kokoro_link.application.services.nsfw_mode import (
    NsfwModeService,
    NsfwModeTargetError,
)
from kokoro_link.application.services.persona_disclosure_gate import (
    persona_safe_for_account,
)
from kokoro_link.application.services.outbound_message_segments import (
    normalize_whatsapp_stage_italics,
    prepare_stage_outbound_messages,
    segment_outbound_message,
    send_segmented_outbound,
)
from kokoro_link.contracts.messaging import (
    ChannelAdapterPort,
    ChannelBindingRepositoryPort,
    InboundMessage,
    MessagingAccountRepositoryPort,
    OutboundAttachment,
    OutboundMessage,
)
from kokoro_link.contracts.inbound_receipts import InboundReceiptPort
from kokoro_link.contracts.outbound_deliveries import (
    OutboundDeliveryDraft,
    OutboundDeliveryRepositoryPort,
    serialize_outbound_message,
)
from kokoro_link.contracts.repositories import (
    CharacterRepositoryPort,
    ConversationRepositoryPort,
)
from kokoro_link.contracts.resource_gate import (
    ResourcePriority,
    resource_priority_scope,
)
from kokoro_link.domain.entities.channel_binding import ChannelBinding
from kokoro_link.domain.entities.conversation import Conversation
from kokoro_link.domain.entities.messaging_account import (
    INTERACTION_MODE_MESSAGING,
    INTERACTION_MODE_STAGE,
    MessagingAccount,
)
from kokoro_link.domain.value_objects.platform import Platform
from kokoro_link.domain.value_objects.presence_frame import PresenceFrame
from kokoro_link.infrastructure.localization import (
    localized_fallback_text,
    resolve_fallback_language,
)
from kokoro_link.infrastructure.messaging.debounce import InboundDebouncer
from kokoro_link.infrastructure.messaging.inbound_placeholders import (
    localize_inbound_placeholder_text,
)

_LOGGER = logging.getLogger(__name__)


DEFAULT_BUSY_RETRY_ATTEMPTS = 3
"""Total ``send_message`` attempts before a busy conversation is handed back.

Only worth a small budget: the sibling turn holding the lease is an LLM turn
that usually runs for tens of seconds, so retrying here just catches the tail
of one that is about to finish. The real recovery is the transport's
re-delivery — but the Discord / WhatsApp gateways have no re-delivery at all,
which is why the budget is not zero."""

DEFAULT_BUSY_RETRY_DELAY_SECONDS = 1.5
"""Pause between busy attempts. Kept short: the webhook routes run the whole
turn inside the request handler, so this delay is spent against the platform's
own request timeout."""


class _ClaimOutcome(Enum):
    """What the durable receipt claim decided about this delivery."""

    OWNED = "owned"
    """This caller inserted the receipt — and is therefore the only one
    allowed to release it again."""

    DUPLICATE = "duplicate"
    """Another instance owns the delivery; drop it."""

    DEGRADED = "degraded"
    """The ledger is unwired or unreachable. Proceed on the in-process
    debouncer alone, and never release a row we cannot prove we wrote."""


class MessagingDispatcher:
    def __init__(
        self,
        *,
        account_repository: MessagingAccountRepositoryPort,
        binding_repository: ChannelBindingRepositoryPort,
        conversation_repository: ConversationRepositoryPort,
        chat_service: ChatService,
        adapters: dict[Platform, ChannelAdapterPort],
        debouncer: InboundDebouncer | None = None,
        receipt_repository: InboundReceiptPort | None = None,
        outbound_delivery_repository: OutboundDeliveryRepositoryPort | None = None,
        busy_retry_attempts: int = DEFAULT_BUSY_RETRY_ATTEMPTS,
        busy_retry_delay_seconds: float = DEFAULT_BUSY_RETRY_DELAY_SECONDS,
        public_base_url: str = "",
        public_base_url_provider: Callable[[], Awaitable[str]] | None = None,
        operator_language_resolver: (
            Callable[[str], Awaitable[str]] | None
        ) = None,
        nsfw_mode_service: NsfwModeService | None = None,
        character_repository: CharacterRepositoryPort | None = None,
        cloud_mode: bool = False,
    ) -> None:
        self._accounts = account_repository
        self._bindings = binding_repository
        self._conversations = conversation_repository
        self._chat = chat_service
        self._adapters = {p.value: a for p, a in adapters.items()}
        self._debouncer = debouncer
        # Durable cross-instance twin of the debouncer. ``None`` on the
        # no-DB / in-memory path, where behaviour stays exactly what it was:
        # a single process is fully covered by the debouncer alone.
        self._receipts = receipt_repository
        # Durable outbound ledger.  It is optional so small in-memory test
        # harnesses retain their historical adapter batching behaviour.
        self._outbound_deliveries = outbound_delivery_repository
        self._outbound_owner_id = f"dispatcher-{uuid4().hex}"
        self._busy_retry_attempts = max(1, busy_retry_attempts)
        self._busy_retry_delay_seconds = max(0.0, busy_retry_delay_seconds)
        # Relative URLs (``/v1/public/...``) become absolute before
        # delivery to external platforms or adapters that self-fetch
        # before upload. Empty base_url means "don't rewrite", which
        # suits local dev without public channel delivery.
        self._public_base_url = public_base_url.rstrip("/")
        self._public_base_url_provider = public_base_url_provider
        # Resolves a character's owning-operator content language (BCP 47)
        # so we can (a) localize the zh-TW inbound attachment placeholder
        # stored as the user turn text, and (b) tag the outbound message
        # locale for channel-wrapper localization. ``None`` → ship-first
        # ``zh-TW`` (the prior behaviour).
        self._operator_language_resolver = operator_language_resolver
        self._nsfw_mode_service = nsfw_mode_service
        self._character_repository = character_repository
        self._cloud_mode = bool(cloud_mode)

    @observed("messaging.inbound")
    async def handle_inbound(self, message: InboundMessage) -> None:
        if self._debouncer is not None and self._debouncer.should_drop(message):
            _LOGGER.debug(
                "dropping duplicate inbound %s/%s id=%s",
                message.platform.value,
                message.chat_ref,
                message.platform_message_id,
            )
            return

        claim = await self._claim_delivery(message)
        if claim is _ClaimOutcome.DUPLICATE:
            return

        account = await self._accounts.get(message.account_id)
        if account is None:
            _LOGGER.info(
                "inbound references missing account %s; ignoring",
                message.account_id,
            )
            await self._mark_receipt_outcome(message, state="rejected", failure_code="account_missing")
            return
        if not account.enabled:
            await self._mark_receipt_outcome(message, state="rejected", failure_code="account_disabled")
            return
        if not account.is_sender_allowed(message.sender_ref):
            _LOGGER.info(
                "dropping inbound from unauthorised sender %s on account %s",
                message.sender_ref, account.id,
            )
            await self._mark_receipt_outcome(message, state="rejected", failure_code="sender_not_allowed")
            return

        adapter = self._adapters.get(message.platform.value)
        if adapter is None:
            _LOGGER.warning(
                "no adapter registered for platform %s", message.platform.value,
            )
            await self._mark_receipt_outcome(message, state="rejected", failure_code="adapter_unavailable")
            return

        binding = await self._find_or_create_binding(account, message.chat_ref)
        if not binding.enabled:
            await self._mark_receipt_outcome(message, state="rejected", failure_code="binding_disabled")
            return

        if await self._maybe_handle_nsfw_command(
            account=account,
            binding=binding,
            adapter=adapter,
            message=message,
        ):
            return

        binding, conversation_id = await self._ensure_conversation(account, binding)
        operator_language = await self._resolve_operator_language(
            account.character_id,
        )
        # Rewrite the parser's canonical zh-TW attachment placeholder into
        # the operator's language before it is stored as the user turn —
        # otherwise a non-Chinese operator sees a Chinese "[使用者傳來…]"
        # line in their history and the LLM reads it as Chinese input.
        message_text = localize_inbound_placeholder_text(
            message.text, operator_language,
        )
        if account.is_stage and message.platform == Platform.WHATSAPP:
            message_text = normalize_whatsapp_stage_italics(message_text)
        presence_frame = (
            PresenceFrame.external_stage(
                platform=message.platform,
                has_attachments=bool(message.attachment_urls),
            )
            if account.is_stage
            else PresenceFrame.messaging(
                platform=message.platform,
                has_attachments=bool(message.attachment_urls),
            )
        )
        bind(character_id=account.character_id, conversation_id=conversation_id)
        event("messaging.accepted", account_id=account.id, platform_message_id=message.platform_message_id,
              binding_id=binding.id)
        request = SendChatMessageRequest(
            character_id=account.character_id,
            conversation_id=conversation_id,
            message=message_text,
            attachment_urls=list(message.attachment_urls),
            operator_persona_enabled=_persona_safe_for_account(account),
            presence_frame=PresenceFramePayload.from_domain(presence_frame),
        )
        try:
            reply = await self._send_turn(request, binding_id=binding.id)
        except ConversationBusyError:
            # Nothing was written: the lease refuses *before* the turn starts.
            # Give the delivery back so the transport can re-deliver it, and
            # let the caller map that to its own retry semantics.
            await self._rollback_delivery(message, claim)
            _LOGGER.warning(
                "inbound handed back to the transport — conversation busy "
                "binding=%s conversation=%s %s/%s id=%s",
                binding.id,
                conversation_id,
                message.platform.value,
                message.chat_ref,
                message.platform_message_id,
            )
            raise
        except ServerDrainingError:
            # Same shape as busy, different cause: this replica is going away
            # and refused the turn before it wrote anything. Hand the delivery
            # back so the platform re-delivers it to a live replica. Must sit
            # above the generic clause — swallowing a drain would keep the
            # receipt, answer the webhook 200, and lose the message silently.
            await self._rollback_delivery(message, claim)
            _LOGGER.warning(
                "inbound handed back to the transport — replica draining "
                "binding=%s conversation=%s %s/%s id=%s",
                binding.id,
                conversation_id,
                message.platform.value,
                message.chat_ref,
                message.platform_message_id,
            )
            raise
        except Exception as exc:
            # Every other failure keeps the dedup stamps: the turn may have
            # written partial state, and re-running it would double-charge.
            _LOGGER.exception("chat_service failed for binding %s", binding.id)
            await self._send_generation_failure_notice(
                adapter=adapter,
                message=message,
                account=account,
                locale=operator_language,
            )
            await self._mark_receipt_outcome(
                message, state="generation_failed", failure_code="chat_service_error",
                failure_message=f"{type(exc).__name__}: {str(exc)[:500]}",
            )
            return

        if reply.assistant_message is None:
            _LOGGER.info(
                "chat_service queued inbound without immediate outbound "
                "binding=%s conversation=%s",
                binding.id, conversation_id,
            )
            await self._mark_receipt_outcome(message, state="queued")
            return

        outbound_text = reply.assistant_message.content
        note_service = getattr(self._chat, "_community_note_service", None)
        if note_service is not None and reply.assistant_message.attachments:
            from kokoro_link.application.services.community_note_service import (
                format_note_plain_text,
            )
            for att in reply.assistant_message.attachments:
                if getattr(att, "kind", None) == "community_note" and getattr(att, "url", ""):
                    note_id = att.url.rstrip("/").rsplit("/", 1)[-1]
                    try:
                        note = await note_service.get_note(account.character_id, note_id)
                        if note is not None:
                            outbound_text = f"{outbound_text}\n\n{format_note_plain_text(note)}".strip()
                    except Exception:
                        _LOGGER.debug(
                            "community_note plain-text degrade failed character=%s note=%s",
                            account.character_id, note_id, exc_info=True,
                        )

        await self._deliver_outbound(
            adapter=adapter,
            account_id=account.id,
            interaction_mode=account.interaction_mode,
            message=OutboundMessage(
                platform=message.platform,
                chat_ref=message.chat_ref,
                text=outbound_text,
                credentials=account.credentials,
                attachments=await self._build_outbound_attachments(
                    reply.assistant_message.attachments,
                ),
                locale=operator_language,
                # Thread the inbound event's reply affinity through so
                # the adapter can answer on the platform's free reply
                # path (LINE) instead of burning push quota.
                reply_context=message.reply_context,
            ),
        )
        await self._mark_receipt_outcome(message, state="completed")

    async def _mark_receipt_outcome(
        self,
        message: InboundMessage,
        *,
        state: str,
        failure_code: str | None = None,
        failure_message: str | None = None,
    ) -> None:
        """Best-effort bounded outcome update for the durable receipt."""
        if self._receipts is None:
            return
        marker = getattr(self._receipts, "mark_outcome", None)
        if marker is None:
            return
        try:
            await marker(
                message.platform.value, message.account_id, message.chat_ref,
                message.platform_message_id, state=state,
                failure_code=failure_code, failure_message=failure_message,
                completed_at=datetime.now(timezone.utc),
            )
        except Exception:
            _LOGGER.exception(
                "inbound receipt outcome update failed %s/%s id=%s",
                message.platform.value, message.chat_ref,
                message.platform_message_id,
            )

    async def _send_turn(
        self, request: SendChatMessageRequest, *, binding_id: str,
    ):  # noqa: ANN202 — ChatReplyResponse, typed at the call site
        """Run the turn, retrying a bounded number of times while busy.

        Raises :class:`ConversationBusyError` once the budget is spent; the
        caller owns the rollback.
        """
        attempt = 0
        while True:
            attempt += 1
            try:
                with resource_priority_scope(ResourcePriority.P0_INTERACTIVE_CHAT):
                    return await self._chat.send_message(request)
            except ConversationBusyError:
                if attempt >= self._busy_retry_attempts:
                    raise
                _LOGGER.info(
                    "conversation busy for binding %s — retry %d/%d",
                    binding_id, attempt, self._busy_retry_attempts - 1,
                )
                if self._busy_retry_delay_seconds:
                    await asyncio.sleep(self._busy_retry_delay_seconds)

    async def _send_generation_failure_notice(
        self,
        *,
        adapter: ChannelAdapterPort,
        message: InboundMessage,
        account: MessagingAccount,
        locale: str,
    ) -> None:
        """Tell the player their message was received when generation failed.

        The inbound receipt remains consumed because a failed chat turn may
        already have written state or charged the provider. A deterministic
        channel notice is therefore safer than replaying the original turn and
        avoids the old experience where the player had to send another message
        just to discover the first one failed.
        """
        try:
            await self._deliver_outbound(
                adapter=adapter,
                account_id=account.id,
                message=OutboundMessage(
                    platform=message.platform,
                    chat_ref=message.chat_ref,
                    text=localized_fallback_text(
                        "channel.reply_generation_failed", locale,
                    ),
                    credentials=account.credentials,
                    locale=locale,
                    reply_context=message.reply_context,
                ),
            )
        except Exception:
            _LOGGER.exception(
                "failed to send generation-failure notice platform=%s chat_ref=%s",
                message.platform.value,
                message.chat_ref,
            )

    async def _deliver_outbound(
        self,
        *,
        adapter: ChannelAdapterPort,
        account_id: str,
        message: OutboundMessage,
        interaction_mode: str = INTERACTION_MODE_MESSAGING,
    ) -> None:
        """Deliver a reply, recording each bubble before its network call.

        A transport failure is deliberately contained here: the inbound turn
        has already been committed, so raising would make polling retry the
        update and either duplicate the LLM turn or have it suppressed by the
        inbound receipt.  The retry worker sends the exact stored payload.
        """
        is_stage = interaction_mode == INTERACTION_MODE_STAGE
        segments = (
            prepare_stage_outbound_messages(message)
            if is_stage
            else segment_outbound_message(message)
        )
        if not segments:
            return

        if self._outbound_deliveries is None:
            if is_stage:
                await adapter.send_many(segments)
            else:
                await send_segmented_outbound(adapter, message)
            return

        now = datetime.now(timezone.utc)
        batch_id = uuid4().hex if len(segments) > 1 else None
        drafts = tuple(
            OutboundDeliveryDraft(
                id=uuid4().hex,
                platform=segment.platform.value,
                account_id=account_id,
                chat_ref=segment.chat_ref,
                payload_json=serialize_outbound_message(segment),
                now=now,
                batch_id=batch_id,
                sequence_no=index,
            )
            for index, segment in enumerate(segments)
        )
        try:
            saved = await self._outbound_deliveries.create_pending_batch(drafts)
        except Exception:
            # The batch contract is atomic: either every bubble is durable or
            # no row is visible. That makes the old direct path safe as a
            # fail-open fallback when the ledger itself is unavailable.
            _LOGGER.exception(
                "outbound ledger unavailable; using direct delivery "
                "platform=%s chat_ref=%s",
                message.platform.value, message.chat_ref,
            )
            try:
                if is_stage:
                    await adapter.send_many(segments)
                else:
                    await send_segmented_outbound(adapter, message)
            except Exception:
                _LOGGER.exception(
                    "direct outbound delivery failed platform=%s chat_ref=%s",
                    message.platform.value, message.chat_ref,
                )
            return
        if len(saved) != len(segments):
            _LOGGER.error(
                "outbound ledger returned incomplete batch platform=%s chat_ref=%s",
                message.platform.value,
                message.chat_ref,
            )
            return
        pending = [(draft.id, segment) for draft, segment in zip(drafts, segments)]

        for delivery_id, segment in pending:
            now = datetime.now(timezone.utc)
            try:
                claimed = await self._outbound_deliveries.claim(
                    delivery_id,
                    owner_id=self._outbound_owner_id,
                    now=now,
                    lease_seconds=60.0,
                )
            except Exception:
                _LOGGER.exception(
                    "outbound delivery claim failed id=%s", delivery_id,
                )
                break
            if not claimed:
                _LOGGER.warning(
                    "outbound delivery claim lost before send id=%s", delivery_id,
                )
                continue
            try:
                await adapter.send(segment)
            except Exception as exc:
                # Telegram can have accepted a request before a timeout. Keep
                # the row pending: retrying is the only way to recover a lost
                # response, with a small unavoidable duplicate risk.
                try:
                    await self._outbound_deliveries.mark_retryable(
                        delivery_id,
                        owner_id=self._outbound_owner_id,
                        error=f"{type(exc).__name__}: {str(exc)[:240]}",
                        next_attempt_at=now + timedelta(seconds=5),
                        now=now,
                    )
                except Exception:
                    _LOGGER.exception(
                        "failed to mark outbound delivery pending id=%s",
                        delivery_id,
                    )
                _LOGGER.warning(
                    "outbound delivery pending retry id=%s platform=%s "
                    "error_type=%s",
                    delivery_id, segment.platform.value, type(exc).__name__,
                )
                # Do not attempt later segments in this turn. Their rows do
                # not exist yet; the failed segment's retry is the durable
                # continuation point, and preserving order is preferable.
                break
            else:
                try:
                    await self._outbound_deliveries.mark_delivered(
                        delivery_id,
                        owner_id=self._outbound_owner_id,
                        now=datetime.now(timezone.utc),
                    )
                except Exception:
                    _LOGGER.exception(
                        "failed to mark outbound delivery delivered id=%s",
                        delivery_id,
                    )

    async def _claim_delivery(self, message: InboundMessage) -> _ClaimOutcome:
        """Take the durable at-most-once claim on this inbound delivery.

        ``DUPLICATE`` means another instance already owns this delivery (a
        platform retry that landed on a different replica) and the caller must
        drop it, which is exactly the debouncer's drop semantics.

        A ledger failure (DB blip) must not swallow a real user message, so it
        degrades to the pre-existing in-process-only protection rather than
        dropping the turn — reported as ``DEGRADED`` so a later rollback knows
        there is no row of ours to delete.
        """
        if self._receipts is None:
            return _ClaimOutcome.DEGRADED
        try:
            claimed = await self._receipts.try_claim(
                message.platform.value,
                message.account_id,
                message.chat_ref,
                message.platform_message_id,
            )
        except Exception:
            _LOGGER.exception(
                "inbound receipt claim failed %s/%s id=%s — proceeding on "
                "in-process debounce only",
                message.platform.value,
                message.chat_ref,
                message.platform_message_id,
            )
            return _ClaimOutcome.DEGRADED
        if not claimed:
            _LOGGER.info(
                "dropping cross-instance duplicate inbound %s/%s id=%s",
                message.platform.value,
                message.chat_ref,
                message.platform_message_id,
            )
            return _ClaimOutcome.DUPLICATE
        return _ClaimOutcome.OWNED

    async def _rollback_delivery(
        self, message: InboundMessage, claim: _ClaimOutcome,
    ) -> None:
        """Un-stamp a delivery that produced no side effects.

        Both dedup layers have to be rolled back or the re-delivery is eaten:
        the durable receipt blocks other replicas for the retention window, the
        in-process debounce entry blocks this one for its TTL — and the polling
        connector re-delivers within seconds. ``DEGRADED``/``DUPLICATE`` claims
        are never released: we cannot prove the row is ours, and deleting
        another instance's claim would re-open a delivery it is still running.
        """
        if self._debouncer is not None:
            self._debouncer.forget(message)
        if claim is not _ClaimOutcome.OWNED or self._receipts is None:
            return
        try:
            await self._receipts.release_claim(
                message.platform.value,
                message.account_id,
                message.chat_ref,
                message.platform_message_id,
            )
        except Exception:
            # The delivery is now stuck behind its own receipt until retention
            # expires, so this is the diagnostic that explains a lost message.
            _LOGGER.exception(
                "inbound receipt release failed %s/%s id=%s — the platform's "
                "re-delivery of this message will be suppressed",
                message.platform.value,
                message.chat_ref,
                message.platform_message_id,
            )

    async def _resolve_operator_language(self, character_id: str) -> str:
        """Resolve the owning-operator content language for a character.

        Falls back to the ship-first ``zh-TW`` whenever no resolver is
        wired or resolution fails, so external delivery keeps working in
        dev / test setups without an operator-profile backend."""
        if self._operator_language_resolver is None:
            return "zh-TW"
        try:
            language = await self._operator_language_resolver(character_id)
        except Exception:
            _LOGGER.exception(
                "operator language resolve failed character=%s", character_id,
            )
            return "zh-TW"
        return resolve_fallback_language(language)

    async def _build_outbound_attachments(
        self, attachments,  # noqa: ANN001 — DTO list, typed at call site
    ) -> tuple[OutboundAttachment, ...]:
        """Convert chat DTO attachments → ``OutboundAttachment`` tuple.

        Promotes relative ``/v1/public/...`` URLs to absolute using the
        effective messaging public base URL. Platforms that fetch by URL
        and adapters that self-fetch before uploading can't resolve a
        relative path, so without a base URL we drop the attachment and
        log a clear warning rather than sending a broken URL.
        """
        result: list[OutboundAttachment] = []
        public_base_url = await self._resolve_public_base_url()
        for att in attachments:
            if getattr(att, "kind", None) == "community_note":
                continue
            url = att.url
            if url.startswith("/"):
                if not public_base_url:
                    _LOGGER.warning(
                        "dropping attachment %s for %s — messaging public "
                        "base URL is not set, external platforms cannot "
                        "fetch a server-relative URL. Set Admin Channel "
                        "settings Public Base URL or APP_BASE_URL to an "
                        "externally reachable URL.",
                        url, att.kind,
                    )
                    continue
                url = f"{public_base_url}{url}"
            result.append(
                OutboundAttachment(
                    kind=att.kind,
                    url=url,
                    mime_type=att.mime_type,
                    caption=att.caption,
                ),
            )
        return tuple(result)

    async def _resolve_public_base_url(self) -> str:
        if self._public_base_url_provider is None:
            return self._public_base_url
        try:
            resolved = await self._public_base_url_provider()
        except Exception:
            _LOGGER.exception(
                "messaging public base URL provider failed; using env fallback",
            )
            return self._public_base_url
        if not isinstance(resolved, str):
            return self._public_base_url
        resolved = resolved.strip().rstrip("/")
        return resolved or self._public_base_url

    async def _find_or_create_binding(
        self, account: MessagingAccount, chat_ref: str,
    ) -> ChannelBinding:
        """Return the binding for this chat, creating it on first contact.

        A binding is an implementation detail of "this chat has started
        talking to this account"; creating it automatically avoids
        asking operators to pre-declare every chat the bot might
        receive messages from.
        """
        existing = await self._bindings.find(account.id, chat_ref)
        if existing is not None:
            return existing
        binding = ChannelBinding.create(
            account_id=account.id, chat_ref=chat_ref, enabled=True,
        )
        await self._bindings.save(binding)
        return binding

    async def _maybe_handle_nsfw_command(
        self,
        *,
        account: MessagingAccount,
        binding: ChannelBinding,
        adapter: ChannelAdapterPort,
        message: InboundMessage,
    ) -> bool:
        """Handle exact ``/nsfw``, ``/nsfw on``, ``/nsfw off`` commands (I-47 Phase 4B).

        Runs strictly after account/sender/binding authorization. Commands never
        persist into ``messages`` and never invoke ``ChatService`` or ``post_turn``.
        """
        if message.attachment_urls:
            return False
        raw_cmd = (message.text or "").strip().lower()
        if raw_cmd not in {"/nsfw", "/nsfw on", "/nsfw off"}:
            return False

        operator_language = await self._resolve_operator_language(account.character_id)
        lang = resolve_fallback_language(operator_language)

        def _msg(zh: str, en: str, ja: str) -> str:
            if lang == "en-US":
                return en
            if lang == "ja-JP":
                return ja
            return zh

        async def _reply(text: str) -> None:
            try:
                await self._deliver_outbound(
                    adapter=adapter,
                    account_id=account.id,
                    message=OutboundMessage(
                        platform=message.platform,
                        chat_ref=message.chat_ref,
                        text=text,
                        credentials=account.credentials,
                        locale=lang,
                        reply_context=message.reply_context,
                    ),
                    interaction_mode=account.interaction_mode,
                )
            except Exception:
                _LOGGER.exception("failed to send /nsfw command reply account=%s", account.id)
            await self._mark_receipt_outcome(message, state="delivered")

        if self._cloud_mode or self._nsfw_mode_service is None:
            await _reply(_msg(
                "NSFW 模式在雲端模式或目前環境中不可用。",
                "NSFW mode is not available in cloud mode or this environment.",
                "NSFW モードはクラウドモードまたは現在の環境では利用できません。",
            ))
            return True

        user_id = await self._resolve_character_owner_id(account.character_id)
        if not user_id:
            await _reply(_msg(
                "找不到對應的角色擁有者帳號，無法切換 NSFW 模式。",
                "Could not resolve the character owner account for NSFW mode.",
                "キャラクター所有者アカウントを確認できないため、NSFW モードを切り替えられません。",
            ))
            return True

        status = await self._nsfw_mode_service.get_status(user_id=user_id)
        if raw_cmd == "/nsfw":
            if not status.configured:
                await _reply(_msg(
                    "NSFW 模式：尚未設定路由目標（請先到管理後台設定）。",
                    "NSFW mode: target not configured (please configure it in Admin settings).",
                    "NSFW モード：ターゲット未設定（管理画面で設定してください）。",
                ))
            elif status.active and status.expires_at is not None:
                rem_min = max(1, int((status.expires_at - self._nsfw_mode_service._now()).total_seconds() // 60))
                await _reply(_msg(
                    f"NSFW 模式：已開啟（剩餘約 {rem_min} 分鐘，傳訊會自動續命）。\n關閉請輸入：/nsfw off",
                    f"NSFW mode: ON (~{rem_min} min remaining, auto-extends on chat).\nSend /nsfw off to disable.",
                    f"NSFW モード：オン（残り約 {rem_min} 分、会話で自動延長）。\nオフにするには /nsfw off を送信。",
                ))
            elif status.active:
                await _reply(_msg(
                    "NSFW 模式：已開啟。\n關閉請輸入：/nsfw off",
                    "NSFW mode: ON.\nSend /nsfw off to disable.",
                    "NSFW モード：オン。\nオフにするには /nsfw off を送信。",
                ))
            else:
                await _reply(_msg(
                    "NSFW 模式：已關閉。\n開啟請輸入：/nsfw on",
                    "NSFW mode: OFF.\nSend /nsfw on to enable.",
                    "NSFW モード：オフ。\nオンにするには /nsfw on を送信。",
                ))
            return True

        if raw_cmd == "/nsfw off":
            await self._nsfw_mode_service.disable(user_id=user_id)
            await _reply(_msg(
                "已關閉 NSFW 模式，接下來的對話將回到一般模式。",
                "NSFW mode turned OFF. Subsequent turns return to normal mode.",
                "NSFW モードをオフにしました。以降は通常モードに戻ります。",
            ))
            return True

        if not status.configured:
            await _reply(_msg(
                "無法開啟 NSFW 模式：尚未設定路由目標，請先到管理後台完成設定。",
                "Cannot enable NSFW mode: routing target is not configured in Admin settings.",
                "NSFW モードを有効にできません：管理画面でターゲットを設定してください。",
            ))
            return True
        try:
            enabled = await self._nsfw_mode_service.enable(user_id=user_id)
        except NsfwModeTargetError:
            await _reply(_msg(
                "無法開啟 NSFW 模式：請先到管理後台確認路由目標設定。",
                "Cannot enable NSFW mode: please verify the routing target in Admin settings.",
                "NSFW モードを有効にできません：管理画面でターゲット設定を確認してください。",
            ))
            return True
        ttl_min = max(1, int(enabled.ttl_seconds // 60))
        await _reply(_msg(
            f"已開啟 NSFW 模式（閒置 {ttl_min} 分鐘後自動關閉，持續對話會自動續命）。\n關閉請輸入：/nsfw off",
            f"NSFW mode turned ON (expires after {ttl_min} min idle, auto-extends on chat).\nSend /nsfw off to disable.",
            f"NSFW モードをオンにしました（{ttl_min} 分間無操作で自動オフ、会話で自動延長）。\nオフにするには /nsfw off を送信。",
        ))
        return True

    async def _resolve_character_owner_id(self, character_id: str) -> str | None:
        if self._character_repository is None:
            return None
        try:
            character = await self._character_repository.get(character_id)
        except Exception:
            _LOGGER.exception("character lookup failed for /nsfw command character=%s", character_id)
            return None
        return getattr(character, "user_id", None) if character is not None else None

    async def _ensure_conversation(
        self, account: MessagingAccount, binding: ChannelBinding,
    ) -> tuple[ChannelBinding, str]:
        if binding.conversation_id is not None:
            existing = await self._conversations.get(binding.conversation_id)
            if existing is not None:
                return binding, existing.id

        source = (
            f"{account.platform.value}_stage"
            if account.is_stage
            else account.platform.value
        )
        conversation = Conversation.start(
            character_id=account.character_id,
            source=source,
        )
        await self._conversations.save(conversation)
        updated = binding.with_conversation(conversation.id)
        await self._bindings.save(updated)
        return updated, conversation.id


def _persona_safe_for_account(account: MessagingAccount) -> bool:
    """Allow persona learning only when one external human is identified.

    Kept as a name here because this is the inbound side's vocabulary,
    but the rule itself moved to
    :mod:`kokoro_link.application.services.persona_disclosure_gate` once
    the outbound composers needed the same test — one rule, one place.
    """
    return persona_safe_for_account(account)
