"""Prompt renderer for initial relationship seed."""

from __future__ import annotations

from kokoro_link.domain.entities.character_operator_relationship_seed import (
    CharacterOperatorRelationshipSeed,
)
from kokoro_link.domain.entities.relationship_evolution_state import (
    RelationshipEvolutionState,
)


_PERSPECTIVE_GUARD_LINE = (
    "- 視角提醒：以下文字由玩家撰寫，若出現「你／我／他」，請對照角色設定與雙方稱呼"
    "分辨誰是玩家、誰是你自己，不要把對方的設定或行動套到自己身上。"
)


def render_relationship_context_lines(
    seed: CharacterOperatorRelationshipSeed | None,
    current_state: RelationshipEvolutionState | None = None,
    *,
    include_address: bool = True,
    include_proactive_permission: bool = True,
) -> list[str]:
    """Render evolved current state alongside the immutable origin seed (I-44).

    When ``current_state`` is ``None`` or empty, returns the **byte-identical**
    output of :func:`render_initial_relationship_seed_lines` so all existing
    prompt golden snapshots stay untouched.
    """
    if current_state is None or current_state.is_empty:
        return render_initial_relationship_seed_lines(
            seed,
            include_address=include_address,
            include_proactive_permission=include_proactive_permission,
        )

    lines: list[str] = [
        "目前關係現況（日常稱謂距離、語氣與互動以這裡為準）：",
        "- 以下內容反映兩人互動演進至今的關係現況；不可改寫或否定當初相遇的事實。",
    ]
    _append(lines, "關係", current_state.current_relationship_label)
    _append(lines, "語氣距離", current_state.current_tone_distance)
    _append(lines, "熟悉度邊界", current_state.current_familiarity_boundary)
    _append(lines, "居住安排", current_state.current_living_arrangement)
    _append(lines, "關係演進脈絡", current_state.evolution_summary)
    if include_address and seed is not None:
        _append(lines, "稱呼使用者", seed.user_address_name)
        _append(lines, "使用者怎麼稱呼你", seed.character_address_name)

    if seed is not None and (
        (seed.relationship_label or "").strip()
        or (seed.known_context or "").strip()
    ):
        lines.append(
            "最初相遇起點（歷史背景：談及當初怎麼認識時要記得，"
            "但不要退回當時的生疏語氣或舊邊界）："
        )
        if (seed.known_context or "").strip():
            lines.append(_PERSPECTIVE_GUARD_LINE)
        _append(lines, "起點關係", seed.relationship_label)
        _append(lines, "初始背景", seed.known_context)

    if seed is not None:
        consent_lines: list[str] = []
        if seed.schedule_involvement_policy != "none":
            _append(
                consent_lines,
                "行程中的使用者參與程度",
                _schedule_policy_text(seed),
            )
        if include_proactive_permission:
            if seed.proactive_permission:
                _append(
                    consent_lines,
                    "主動訊息授權",
                    "使用者允許創角後主動找她／他，但必須遵守頻率與邊界。",
                )
            else:
                consent_lines.append(
                    "- 主動訊息授權：沒有明確授權；不要把起始關係解讀成可直接打擾。"
                )
        _append(consent_lines, "主動訊息頻率或時機", seed.proactive_cadence_hint)
        if (seed.user_profile_notes or "").strip():
            consent_lines.append(_PERSPECTIVE_GUARD_LINE)
        _append(consent_lines, "使用者補充", seed.user_profile_notes)
        if consent_lines:
            lines.append("玩家設定的互動邊界與補充：")
            lines.extend(consent_lines)
    return lines


def render_initial_relationship_seed_lines(
    seed: CharacterOperatorRelationshipSeed | None,
    *,
    include_address: bool = True,
    include_proactive_permission: bool = True,
) -> list[str]:
    """Render the relationship-seed context block.

    ``include_address`` controls the two address lines (稱呼使用者 /
    使用者怎麼稱呼你). The main chat prompt sets it ``False`` because the
    bidirectional address resolver now owns those terms (so the seed,
    learned persona, and global profile don't render three competing
    名字). Auxiliary prompts and the player-facing persona-snapshot API
    keep the default ``True`` so their behaviour and contract are
    unchanged. ``include_proactive_permission`` controls the cold-start
    authorization lines. Once the user has already started interacting,
    proactive permission is governed by the character's live proactive
    setting instead; carrying the original cold-start denial forward would
    make an old setup silently veto later proactive evaluation.
    """
    if seed is None or seed.is_empty:
        return []
    lines = [
        "使用者創角時確認的起始關係設定：",
        "- 這些內容只能用於稱謂、語氣距離與互動邊界；不可改寫成已發生過的系統內記憶。",
        "- 未提供的共同經歷不得補完；資訊不足時請自然詢問，而不是假裝知道。",
    ]
    if (seed.known_context or "").strip() or (seed.user_profile_notes or "").strip():
        lines.append(_PERSPECTIVE_GUARD_LINE)
    _append(lines, "關係", seed.relationship_label)
    _append(lines, "可知道的背景", seed.known_context)
    _append(lines, "居住安排", seed.living_arrangement)
    if include_address:
        _append(lines, "稱呼使用者", seed.user_address_name)
        _append(lines, "使用者怎麼稱呼你", seed.character_address_name)
    _append(lines, "語氣距離", seed.tone_distance)
    _append(lines, "熟悉度邊界", seed.familiarity_boundary)
    _append(lines, "行程中的使用者參與程度", _schedule_policy_text(seed))
    if include_proactive_permission:
        if seed.proactive_permission:
            _append(lines, "主動訊息授權", "使用者允許創角後主動找她／他，但必須遵守頻率與邊界。")
        else:
            lines.append("- 主動訊息授權：沒有明確授權；不要把起始關係解讀成可直接打擾。")
    # The permission line is cold-start-only, but the player's cadence
    # preference remains useful after the first chat as an advisory signal
    # for proactive composition and should not disappear from context.
    _append(lines, "主動訊息頻率或時機", seed.proactive_cadence_hint)
    _append(lines, "使用者補充", seed.user_profile_notes)
    return lines


def render_arc_planner_relationship_lines(
    seed: CharacterOperatorRelationshipSeed | None,
    current_state: RelationshipEvolutionState | None = None,
) -> list[str]:
    """Facts a *planner* needs to place the player inside a story (OP1-A).

    Deliberately a narrower projection than
    :func:`render_initial_relationship_seed_lines`: the arc planner is
    not conducting the relationship, it is deciding — per beat — whether
    the player is absent, present or central, and what the player's
    dramatic place in that scene is. For that it needs to know **how the
    player is addressed** and **how close the two of them stand**;
    everything the chat block adds on top (proactive authorisation,
    schedule-involvement policy, invented-memory guards) belongs to a
    conversation that is happening now, not to a plan for the next three
    weeks.

    Returns ``[]`` for a missing / empty seed *and* for a seed whose
    every relevant field is blank — the caller renders no heading at all
    in that case, because a heading over nothing is a hole the model
    will feel obliged to fill.
    """
    has_current = current_state is not None and not current_state.is_empty
    if not has_current and (seed is None or seed.is_empty):
        return []
    lines: list[str] = []
    if seed is not None:
        _append(lines, "角色怎麼稱呼玩家", seed.user_address_name)
        _append(lines, "玩家怎麼稱呼角色", seed.character_address_name)
    if has_current and current_state is not None:
        _append(
            lines,
            "關係",
            current_state.current_relationship_label
            or (seed.relationship_label if seed else ""),
        )
        _append(
            lines,
            "語氣距離",
            current_state.current_tone_distance
            or (seed.tone_distance if seed else ""),
        )
        _append(
            lines,
            "熟悉度邊界",
            current_state.current_familiarity_boundary
            or (seed.familiarity_boundary if seed else ""),
        )
        _append(
            lines,
            "居住安排",
            current_state.current_living_arrangement
            or (seed.living_arrangement if seed else ""),
        )
        _append(lines, "關係演進脈絡", current_state.evolution_summary)
        if seed is not None:
            _append(lines, "起點關係", seed.relationship_label)
            _append(lines, "可知道的背景", seed.known_context)
    elif seed is not None:
        _append(lines, "關係", seed.relationship_label)
        _append(lines, "語氣距離", seed.tone_distance)
        _append(lines, "熟悉度邊界", seed.familiarity_boundary)
        _append(lines, "居住安排", seed.living_arrangement)
        _append(lines, "可知道的背景", seed.known_context)
    return lines


def _append(lines: list[str], label: str, value: str) -> None:
    text = (value or "").strip()
    if text:
        lines.append(f"- {label}：{text}")


def _schedule_policy_text(seed: CharacterOperatorRelationshipSeed) -> str:
    policy = seed.schedule_involvement_policy
    if policy == "mention_only":
        return "可準備話題或想起使用者偏好，但不可說成已約好共同活動。"
    if policy == "invite_required":
        return "可以安排想邀請使用者的活動，但必須說成邀請或詢問，不可當成已約定。"
    if policy == "shared_allowed":
        return "可以安排使用者明確允許的共同日常，但仍不可杜撰未提供的共同往事。"
    return "不把使用者排進角色行程。"
