# Update and Progress Log

Entries are newest first. Work dated before 2026-09-01 is archived in
`docs/archive/PROGRESS_LOG_ARCHIVE_PRE_2026-09.md`.

### 2026-12-19 - Remove Playground link from player left sidebar footer (zero migration) (by Antigravity)

- Status: deployed and verified (zero migration). Source commit `d616f78` (`d616f786dcc0222ccfbad2df533b368aa969866b`) on `local/customizations`, pushed to `origin/local/customizations`.
- Image publication: verified on GHCR via `docker buildx imagetools inspect` — `ghcr.io/highpepsi826/yuralume-core/app:sha-d616f78` resolved to immutable index digest `sha256:b304c501993da62ac2e697613a1bcf529221e3c7a0ac6ae7442b5dce33c348e5` (built `2026-12-19T11:29:19Z`).
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-d616f78.yml` (`8,504` bytes); re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) from `sha256:02ffd8e05a48...` to `sha256:b304c501993d...` (`4` replacements) and restarted (`postgresql`, `storage`, volumes, secrets, and `alembic_version=r3l4ev0l10066` unchanged).
- Changes: removed `<RouterLink to="/prompt-playground">` and unused `RouterLink` import from `frontend/src/components/PlayerSidebar.vue`; retained backend entries in `AdminLayout.vue`, `PromptCustomizationsAdminPage.vue`, and `/prompt-playground` route.
- Checks: `frontend` `npm run build` (`vue-tsc -b && vite build`) exit 0 (16s); `atlas_check.py` 0 errors; `fork_delta_check.py` OK (282 anchors).
- Production verification: OVH `docker ps` 6/6 `(healthy)` (`b304c501993d` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3×); `/api/v1/system/version` `d616f786dcc0222ccfbad2df533b368aa969866b`; `/` HTTP 200 (`2,512` bytes); `/api/v1/characters/.../relationship-state` unauth HTTP 401; representative media HTTP 200 `image/png` (`2,143,578` bytes); `alembic_version=r3l4ev0l10066`; `runtime_process_heartbeats` all 4 roles `healthy` at `d616f786dcc0` (`coord=t`, `worker=t`, `conn=running`); both Telegram accounts enabled and `no_err=t`, single lock owner `telegram-polling-dc42d7fe-1b7e-47e5-af14-eaabd030e7a7`.

### 2026-12-19 - Polish mobile stacked layout for I-44 relationship state card (zero migration) (by Antigravity)

- Status: deployed and verified (zero migration). Source commit `f7f8c80` (`f7f8c800e6f2d75fd5777ad5f83a2c77251884cb`) on `local/customizations`, pushed to `origin/local/customizations`.
- Image publication: verified on GHCR via `docker buildx imagetools inspect` — `ghcr.io/highpepsi826/yuralume-core/app:sha-f7f8c80` resolved to immutable index digest `sha256:02ffd8e05a48f3802e5ff60fdcdc10674c4221209d6e941ff979cce5692cb57f` (built `2026-12-19T11:12:33Z`).
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-f7f8c80.yml` (`8,504` bytes); re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) from `sha256:ec113f9f9779...` to `sha256:02ffd8e05a48...` (`4` replacements) and restarted (`postgresql`, `storage`, volumes, secrets, and `alembic_version=r3l4ev0l10066` unchanged).
- Changes: updated `frontend/src/components/InitialRelationshipSettingsPanel.vue` so multi-line relationship state fields (`toneField`, `livingField`, `summaryField`, `evidenceField`) stack cleanly (`initial-relationship-settings__row--stacked`) with subtle top dividers, prevented narrow label wrapping (`flex-shrink: 0; white-space: nowrap`), added `overflow-wrap: anywhere` on values, and stacked all rows on viewports `<= 640px`. Also committed `I-44` archive docs (`IDEAS_BACKLOG.md`, `docs/archive/IDEAS_BACKLOG_ARCHIVE.md`, `RELATIONSHIP_EVOLUTION_ORIGIN_SPLIT_REFERENCE.md`).
- Checks: `frontend` `npm run build` (`vue-tsc -b && vite build`) exit 0 (16s); `atlas_check.py` 0 errors; `fork_delta_check.py` OK (282 anchors).
- Production verification: OVH `docker ps` 6/6 `(healthy)` (`02ffd8e05a48` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3×); `/api/v1/system/version` `f7f8c800e6f2d75fd5777ad5f83a2c77251884cb`; `/` HTTP 200 (`2,512` bytes); `/api/v1/characters/.../relationship-state` unauth HTTP 401; representative media HTTP 200 `image/png` (`2,143,578` bytes); `alembic_version=r3l4ev0l10066`; `runtime_process_heartbeats` all 4 roles `healthy` at `f7f8c800e6f2` (`coord=t`, `worker=t`, `conn=running`); both Telegram accounts enabled and `no_err=t`, single lock owner `telegram-polling-dc42d7fe-1b7e-47e5-af14-eaabd030e7a7`.

### 2026-12-19 - Deploy post-turn memory anti-re-extraction & playful banter salience tiers (F-33, zero migration) (by Antigravity)

- Status: deployed and verified (zero migration). Source commit `62b014f` (`62b014f1ec0e20dc759b6204db476307dccbb863`) on `local/customizations`, pushed to `origin/local/customizations`.
- Image publication: verified directly on GHCR via `docker buildx imagetools inspect` — `ghcr.io/highpepsi826/yuralume-core/app:sha-62b014f` resolved to immutable index digest `sha256:ec113f9f977971c945347f05769b8e4e75ecc9cc4fdef4eeae98f780881d90a2` (built `2026-12-19T10:58:39Z`).
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-62b014f.yml` (`8,504` bytes); re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) from `sha256:f37f2593ab0c...` to `sha256:ec113f9f9779...` (`4` replacements) and restarted (`postgresql`, `storage`, volumes, secrets, and `alembic_version=r3l4ev0l10066` unchanged).
- Changes: updated `src/kokoro_link/data/prompts/post_turn/processor.txt` with (1) `只記本輪新事，禁止重寫前情舊互動` (preventing re-extraction of prior-turn / proactive-message recollections that bypass bigram dedup and occupy Phase 3's 24h high-salience reserve slots), and (2) tiered handling distinguishing pure hypotheticals (`<= 0.35`, no schedule/promise side effects), live playful banter (`（開玩笑／打趣）`, `salience 0.40–0.55`, `audience="private"`), and factual life cues inside joking tone (`0.55–0.65`). Added unit test in `tests/unit/test_post_turn_processor.py`, registered `F-33`, and updated `docs/atlas/change-map.md` §9.
- Checks: `72 passed, 0 failed` (`test_post_turn_processor.py`, `test_i35_phase1_coherence.py`, `test_post_turn_negative_feedback.py`, `test_post_turn_address_changes.py`, `test_post_turn_promise_updates.py`, `test_post_turn_schedule_adjustments.py`); `atlas_check.py` 0 errors; `fork_delta_check.py` OK (282 anchors).
- Production verification: OVH `docker ps` 6/6 `(healthy)` (`ec113f9f9779` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3×); `/api/v1/system/version` `62b014f1ec0e20dc759b6204db476307dccbb863`; `/` HTTP 200 (`2,512` bytes); `/api/v1/characters/.../relationship-state` unauth HTTP 401; representative media HTTP 200 `image/png` (`2,143,578` bytes); `alembic_version=r3l4ev0l10066`; `runtime_process_heartbeats` all 4 roles `healthy` at `62b014f1ec0e` (`coord=t`, `worker=t`, `conn=running`); both Telegram accounts enabled and `no_err=t`, single lock owner `telegram-polling-1e538307-1183-4dc6-98a5-21d2d5f60573`.

### 2026-12-19 - Fix I-44 relationship evolution judge parser and loader adapters (zero migration) (by Antigravity)

- Status: deployed and verified (hotfix for `I-44` `POST /characters/{id}/relationship-state/evaluate` HTTP 500, zero migration). Source commit `0b201b4` (`0b201b4537891ab400addfe47807ebf5887207f3`) on `local/customizations`, pushed to `origin/local/customizations`.
- Image publication: verified on GHCR via `docker buildx imagetools inspect` — `ghcr.io/highpepsi826/yuralume-core/app:sha-0b201b4` resolved to immutable index digest `sha256:f37f2593ab0c025c69943366e29bf71a6c44123bb4b4b52531281b4a75a60ba3` (built `2026-12-19T08:58:38Z`).
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-0b201b4.yml` (`8,504` bytes); re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) from `sha256:173ef37bcb3a...` to `sha256:f37f2593ab0c...` (`4` replacements) and restarted (`postgresql`, `storage`, volumes, secrets, and `alembic_version=r3l4ev0l10066` unchanged).
- Changes:
  - Fixed `llm_relationship_evolution_judge.py::_parse_proposal` reading `outcome.value` instead of nonexistent `outcome.data` (direct cause of HTTP 500) and moved `_parse_proposal(raw)` inside the fail-soft `try` block.
  - Fixed `relationship_evolution_service.py`: `_load_reflection_lines` now calls `latest_for(character_id, operator_id)` and reads `row.narrative` (instead of `list_for_pair`/`summary`); `evaluate_for_pair` reads `InteractionStrength.total_user_messages`, `days_since_first_contact`, and unwraps `Familiarity.value`; `_resolve_language` calls `get_for_user(user_id)` (instead of `get_profile`).
  - Added real-entity unit tests in `tests/unit/test_relationship_evolution.py` covering `LLMRelationshipEvolutionJudge` + `_parse_proposal` and real `InteractionStrength` / `SelfReflection` / `get_for_user` wiring.
- Checks: `182 passed, 0 failed` (`test_relationship_evolution.py`, 24 `prompt_golden/`, `prompt_sections/`, `test_initial_relationship_routes.py`, `test_persona_dream_coherence_tail.py`); `atlas_check.py` 0 errors; `fork_delta_check.py` OK (281 anchors).
- Production verification: OVH `docker ps` 6/6 `(healthy)` (`f37f2593ab0c` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3×); `/api/v1/system/version` `0b201b4537891ab400addfe47807ebf5887207f3`; `/` HTTP 200 (`2,512` bytes); `/api/v1/characters/.../relationship-state` unauth HTTP 401; representative media HTTP 200 `image/png` (`2,143,578` bytes); `alembic_version=r3l4ev0l10066`; `runtime_process_heartbeats` all 4 roles `healthy` at `0b201b453789` (`coord=t`, `worker=t`, `conn=running`); both Telegram accounts enabled and `no_err=t`, single lock owner `telegram-polling-cd81a6f9-2fbd-4c1a-91d7-51849fb28894`. Pending: owner re-test of 「立即重新推演」.

### 2026-12-19 - Deploy I-44 relationship origin vs evolving current state (F-32, Alembic r3l4ev0l10066) (by Antigravity)

- Status: deployed and verified (`I-44` / `F-32`, 1 additive migration `c4p0s7ag10065 -> r3l4ev0l10066`). Source commit `7b79b10` (`7b79b101a3c217e8d8a50e20b5ac35ee7efde9a5`) on `local/customizations`, pushed to `origin/local/customizations`.
- Image publication: verified directly on GHCR via `docker buildx imagetools inspect` — `ghcr.io/highpepsi826/yuralume-core/app:sha-7b79b10` resolved to immutable index digest `sha256:173ef37bcb3a1ae0ea0740aacf7738d2dc21b42330f68fa9ee07702b77a8e65a` (`linux/amd64`: `sha256:7e4218bcda5f11663bad903229b3c3709e764f31f5c58b478649be56475110d0`, `linux/arm64`: `sha256:731081106b24f978e6d2bf9562a28d5983918d7342a9021c8b0cbe354bbc2c3e`, built `2026-12-19T08:04:36Z`).
- Pre-migration backup & Alembic migration (owner-authorized): confirmed live `alembic_version=c4p0s7ag10065`; created host PG custom-format backup `/home/ubuntu/backups/yuralume-postgresql/yuralume-20261219T084029Z-pre-i44-7b79b10.dump` (`pg_restore --list` `694` TOC lines) and verified local copy `C:\Entertainment\yuralume\backups\pre-i44-7b79b10.dump` (`319,846,776` bytes, SHA256 `fd5dd568a25c7ee8a7604b258b0a2092a86da11dc2c908f971c6d002d48d1ebc`, exact match); executed single-shot controlled `alembic upgrade head` (`c4p0s7ag10065 -> r3l4ev0l10066`), creating `character_operator_relationship_states` (PK `(character_id, operator_id)`, `ON DELETE CASCADE` FKs, initial row count `0`).
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-7b79b10.yml` (`8,504` bytes); re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) from `sha256:b15c6354b9c8...` to `sha256:173ef37bcb3a...` (`4` replacements verified) and restarted via `POST /services/.../restart` (`postgresql` `2358fcba361e`, `storage` `e92cd8b28e48`, volumes, and secrets unchanged).
- Changes: separated immutable `character_operator_relationship_seeds` from evolving `character_operator_relationship_states` (`RelationshipEvolutionState`, `SARelationshipEvolutionStateRepository`, CB0 `CARRY` backup DTO, `CharacterDataErasure`); extended `initial_relationship.py` (`render_relationship_context_lines`, `render_arc_planner_relationship_lines`; byte-identical when empty) and wired all 6 consumers; added `RelationshipEvolutionService` + `LLMRelationshipEvolutionJudge` + `relationship_evolution.txt` as fail-soft `PersonaDreamService` tail stage (default 48h cooldown, >=15 messages, mature-pair bootstrap, `manual_lock`, NSFW `content_mode`/`tags` filtering); added `GET`/`PATCH`/`POST evaluate` routes (`api/routes/relationship_state.py`, 409 when locked) and updated `InitialRelationshipSettingsPanel.vue`, `OperatorPersonaPanel.vue`, and 3-locale i18n. Registered `F-32`.
- Checks: backend pytest `212 passed, 0 failed` (including 24/24 `prompt_golden/` byte-identical and SQLite SA round-trip); `alembic heads` single head `r3l4ev0l10066`; frontend `npm run build` exit 0; `atlas_check.py` 0 errors; `fork_delta_check.py` OK (281 anchors).
- Production verification: OVH `docker ps` 6/6 `(healthy)` (`173ef37bcb3a` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `{"status":"ok","site_settings_overlay":"db"}` (3×); `/api/v1/system/version` `7b79b101a3c217e8d8a50e20b5ac35ee7efde9a5`; `/` HTTP 200 (`2,512` bytes); `/api/v1/characters` unauth HTTP 401; `/api/v1/characters/8b491064-97af-43b1-9124-c89977406120/relationship-state` unauth HTTP 401; representative media `/v1/public/feed/...8a764188f5b446489a942ec6ba1148a9.png` HTTP 200 `image/png` (`2,143,578` bytes); `alembic_version=r3l4ev0l10066`; `character_operator_relationship_states` count `0`; `runtime_process_heartbeats` all 4 roles `healthy` at `7b79b101a3c2` (`coord=t`, `worker=t`, `conn=running`); both Telegram polling accounts enabled, `no_err=t`, single lock owner `telegram-polling-e79ecf96-71c2-4d50-9acc-e648e9f11395`; container logs clean (only pre-existing `admin_prompt_template_overrides` warning and expected stale epoch 69 fencing rejections during handoff to epoch 70). Pending: owner admin login & UI playtest of 「目前關係現況」 (edit/lock/reset/evaluate).

### 2026-12-19 - Deploy Phase 3 chat coherence fixes (PF-27; F-31) — Phases 1–3 complete (by Antigravity)

- Status: deployed and verified (Phase 3 of `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md`, zero migration). Source commit `71e1a0a` (`71e1a0a24d3b5dadb470b06588c63ee9cac3a7de`) on `local/customizations`, pushed to `origin/local/customizations`.
- Image publication: verified directly on GHCR via `docker buildx imagetools inspect` — `ghcr.io/highpepsi826/yuralume-core/app:sha-71e1a0a` resolved to immutable index digest `sha256:b15c6354b9c8193d74fa42012f379c2830fdf8e53dd92175c799b15e9c2a7f20` (built `2026-12-19T07:38:35Z`).
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-71e1a0a.yml` (`8,285` bytes); re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) from `sha256:957824701129...` to `sha256:b15c6354b9c8...` and restarted (`postgresql` `2358fcba361e`, `storage` `e92cd8b28e48`, volumes, secrets, and `alembic_version=c4p0s7ag10065` unchanged).
- Changes:
  - `Fix 3A` (`PF-27`): `dialogue.py::_render_response_format_instruction` stage branch explicitly requires first-person `"我"` (or implicit first-person) inside `*...*` actions (forbids character name / third-person self-reference); texting/messaging branch byte-identical; regenerated 23 stage goldens (`stage_nudge_messaging.prompt.txt` unchanged).
  - `Fix 3B` (`PF-27`): added direct-question & intimate-continuity exemption to `data/prompts/novelty_gate/gate.txt`; scaled non-conflict `emotional_intensity` weight to `0.70` in `chat_service.py::_reply_quality_risk_score` (conflict modes, `vulnerable_disclosure`, and repetition signals unchanged).
  - `Fix 3C` (`PF-27`): extended `ranker.py::rank_hybrid` with `reserved_recent_slots` / `recent_window_hours` / `recent_min_salience`; expanded `chat_service.py::_MEMORY_PROMPT_TOP_K` `8 -> 10` (preserving all 8 semantic winners + 2 reserved last-24h high-salience slots, merging a recent high-salience query into semantic candidates and backfilling cleanly). Registered `F-31`.
- Checks: `260 passed, 0 failed` (`test_phase3_coherence_fixes.py` 6/6, `prompt_sections/`, 24 `prompt_golden/`, `test_chat_reply_quality_gate.py`, `test_novelty_gate.py`, `test_memory_ranker*.py`, `test_chat_service.py`); `atlas_check.py` 0 errors; `fork_delta_check.py` OK (255 anchors).
- Production verification: OVH `docker ps` 6/6 `(healthy)` (`b15c6354b9c8` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3×); `/api/v1/system/version` `71e1a0a24d3b5dadb470b06588c63ee9cac3a7de`; `/` HTTP 200 (`2512` bytes); `/api/v1/characters` unauth HTTP 401; representative media `/v1/public/feed/...png` HTTP 200 `image/png` (`1,886,388` bytes); `alembic_version=c4p0s7ag10065`; `runtime_process_heartbeats` all 4 roles `healthy` at `71e1a0a24d3b` (`durable_worker_alive=t`, `background_coordinator_alive=t`, `connector_runtime_state=running`); both Telegram polling accounts enabled, `polling_last_error IS NULL`, single lock owner `telegram-polling-e37a14f0-57c1-400f-ad38-d69dcb41f419`. Pending: owner admin login check; next step **`I-44`** (new table `character_operator_relationship_states`, will pause before prod backup + migration).

### 2026-12-19 - Deploy Phase 2 chat coherence fixes (PF-23, PF-26; F-30) & record I-44 approval (by Antigravity)

- Status: deployed and verified (Phase 2 of `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md`, zero migration). Source commit `0017d34` (`0017d34cbb7e20cfe83b0a69452c31b10f23e88b`) on `local/customizations`, pushed to `origin/local/customizations`.
- Image publication: verified directly on GHCR via `docker buildx imagetools inspect` — `ghcr.io/highpepsi826/yuralume-core/app:sha-0017d34` resolved to immutable index digest `sha256:9578247011291442cc7ad0f2f0f57b7ec022f6ee842272730f7ff17c7e3436e3` (built `2026-12-19T07:32:25Z`).
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-0017d34.yml` (`8,285` bytes); re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) from `sha256:57bf4f2be631...` to `sha256:957824701129...` and restarted (`postgresql` `2358fcba361e`, `storage` `e92cd8b28e48`, volumes, secrets, and `alembic_version=c4p0s7ag10065` unchanged).
- Changes:
  - `Fix 2A` (`PF-23`): `chat_service.py` deducts overlapping sleep/rest and `operator_confirmed_shared` blocks before `idle_drift` (preserving `> 48h` absences); `schedule_service.py::_build_overnight_carryover_note` + `llm_planner.py::_build_prompt` carry previous-night late shared stay / sleep location and late `stage` co-presence into `00:00` sleep & wake scheduling.
  - `Fix 2B` (`PF-26`): kept `HeuristicProactiveGate` 10-min cooldown unchanged; added `ProactiveDispatcher._effective_idle_minutes`, `_recent_stage_activity` (`【同場互動狀態】`), pre-delivery `_pre_delivery_freshness_block_reason`, and `has_recent_sent_attempt_in_window`; added `PendingFollowUpDispatcher._should_skip_duplicate_morning_promise` (skipping plain morning greeting promises when proactive already sent one that morning, preserving media obligations); added `FeedCandidateCollector._has_recent_stage_activity` suppressing silence and unverified solo sleep/routine posts during active co-presence.
  - Locked owner approval for `I-44` (`Q1`–`Q4`, sequence Phase 2 → Phase 3 → `I-44`) in `RELATIONSHIP_EVOLUTION_ORIGIN_SPLIT_REFERENCE.md`, `IDEAS_BACKLOG.md`, and `docs/atlas/INDEX.md`. Registered `F-30`.
- Checks: `244 passed, 0 failed` across Phase 2 + regression suites (`test_phase2_coherence_fixes.py` 7/7; 2 pre-existing unrelated `proactive_cadence_hint` tests deselected); `atlas_check.py` 0 errors; `fork_delta_check.py` OK (252 anchors).
- Production verification: OVH `docker ps` 6/6 `(healthy)` (`957824701129` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3×); `/api/v1/system/version` `0017d34cbb7e20cfe83b0a69452c31b10f23e88b`; `/` HTTP 200 (`2512` bytes); `/api/v1/characters` unauth HTTP 401; representative media `/v1/public/feed/...png` HTTP 200 `image/png` (`1,886,388` bytes); `alembic_version=c4p0s7ag10065`; `runtime_process_heartbeats` all 4 roles `healthy` at `0017d34cbb7e` (`durable_worker_alive=t`, `background_coordinator_alive=t`, `connector_runtime_state=running`); both Telegram polling accounts enabled, `polling_last_error IS NULL`, fresh `polling_last_update_at`.

### 2026-12-19 - Deploy Phase 1 chat coherence fixes (PF-22, PF-24, PF-25; F-29) (by Antigravity)

- Status: deployed and verified (Phase 1 of `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md`, zero migration). Source commit `a3f98f8` (`a3f98f8c9ab69fc9121b8f5b75a4483506664183`) on `local/customizations`, pushed to `origin/local/customizations`.
- Image publication: `gh` Actions API returned HTTP 403 rate limit during polling; verified published immutable image directly on GHCR via `docker buildx imagetools inspect` — both `ghcr.io/highpepsi826/yuralume-core/app:sha-a3f98f8` and `:local` resolved to index digest `sha256:57bf4f2be631525528a655245a54ac872cde91b0efe00b6cb4fd1583b3c0784a` (built `2026-12-19T06:39:35Z`).
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-a3f98f8.yml` (`8,288` bytes); re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) from `sha256:10058af7bd4e...` to `sha256:57bf4f2be631...` and restarted (`postgresql` `2358fcba361e`, `storage` `e92cd8b28e48`, volumes, secrets, and `alembic_version=c4p0s7ag10065` unchanged).
- Changes:
  - `Fix 1A` (`PF-22`): added `has_user_message_in_window` and `assume_confirmed_shared_occurred` to `shared_activity_evidence.py::derive_shared_activity_evidence`; wired interval cross-channel message checks and `assume_confirmed_shared_occurred=True` into `ScheduleMemorializer` and `FeedCandidateCollector._collect_schedule` (via `container.py`); aligned `llm_aftermath.py` wording for `VERIFIED` without `DURING_ACTIVITY`. `pending`/`expired`/`wish` remain strictly `SOLO_ONLY`.
  - `Fix 1B` (`PF-24`): added `_format_digest_timestamp` converting `material_digest` emotion/feed/novelty timestamps to operator local timezone; removed `upcoming_arc_beats` from `_digest_story_arc_lines`.
  - `Fix 1C` (`PF-25`): switched `InteractionStrengthCalculator` queries from pruned `TurnJournalRow` (`keep=5`) to `MessageRow` joined with `ConversationRow` (`role="user"`); updated `RelationshipMilestoneService._latest_band` to scan the latest 50 `RELATIONSHIP_MILESTONE` rows for the newest `band:*` tag.
  - Added `I-44` (immutable origin vs evolving relationship state), updated `I-07` with bounded per-request/first-token timeout requirement, registered `F-29`, and updated `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md` and `docs/atlas/`.
- Checks: `235 passed, 1666 warnings` across 11 unit test suites (including `test_phase1_coherence_fixes.py` + 3 new `test_shared_activity_evidence.py` tests); `atlas_check.py` 0 errors (8 staleness warnings); `fork_delta_check.py` OK (247 anchors).
- Production verification: OVH `docker ps` 6/6 `(healthy)` (`57bf4f2be631` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `{"status":"ok","site_settings_overlay":"db"}` (3×); `/api/v1/system/version` `a3f98f8c9ab69fc9121b8f5b75a4483506664183`; `/` HTTP 200 (`2512` bytes); `/api/v1/characters` unauth HTTP 401; representative media `/v1/public/feed/...png` HTTP 200 `image/png` (`1,886,388` bytes); `alembic_version=c4p0s7ag10065`; `runtime_process_heartbeats` all 4 roles `healthy` at `a3f98f8c9ab6` (`background_coordinator_alive=t`, `durable_worker_alive=t`, `connector_runtime_state=running`); both Telegram polling accounts (`messaging` & `stage`) enabled, `polling_last_error IS NULL`, single lock owner `telegram-polling-9a04a483-af4c-41af-be2a-f5cdffd0c545`. Note: logs still show the pre-existing `ignoring invalid stored prompt customization key=admin_prompt_template_overrides` warning (`O2`). Pending owner checks: admin login confirmation and Phase 1 playtest before Phase 2.

### 2026-12-13 - Render Telegram co-presence actions as quote blocks/parentheses & harden getUpdates polling (I-40, F-28) (by Antigravity)

- Status: deployed and verified (follow-up polish to `76ff24c`, zero migration). Source commit `d05fba8` (`d05fba85eda6810e3a2d361bbf788d932557c2cf`) on `local/customizations`; GitHub Actions `Publish container images` run `49118424289` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:10058af7bd4e8bb6bfc8322b95f6fcc5c4a5b0591a76bd9ef532586ca9bb6552`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-d05fba8.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets, and `alembic_version=c4p0s7ag10065` unchanged).
- Changes:
  - Production verification showed `outbound_message_deliveries` for Telegram `stage` sent `parse_mode="HTML"` with `<i>...</i>`, yet Telegram's CJK system fonts render upright `<i>` indistinguishable from spoken text. Updated `outbound_message_segments.py::format_stage_text_for_platform` (`_format_telegram_stage_html`) so standalone single-line `*action*` renders as `<blockquote><i>action</i></blockquote>` and inline mixed `*action*` renders as `<i>（action）</i>` (avoiding duplicate parentheses); updated `TelegramAdapter._plain_text_from_telegram_html` to strip both `<i>` and `<blockquote>` on HTTP 400 fallback. DB stays canonical `*action*` for Web `I-39`.
  - Hardened `TelegramAdapter.get_updates` with explicit long-poll HTTP timeout headroom `max(30.0, float(timeout_seconds) + 15.0)` (40s for 25s long poll), preserved exception type name in `_format_httpx_error` when `str(exc)` is empty (e.g. `ReadTimeout`), tagged `transport_error=True` on `getUpdates` network failures only, and suppressed UI-persisted `polling_last_error` in `TelegramPollingService` on single transient transport blips (`threshold=2`, warning-only on streak 1).
- Checks: `82 passed` across `test_dedicated_copresence_channel.py`, `test_telegram_adapter.py`, `test_telegram_adapter_attachments.py`, `test_telegram_polling_service.py`, `test_outbound_message_segments.py`, and `test_messaging_dispatcher.py`; `atlas_check.py` 0 errors; `fork_delta_check.py` OK (238 anchors).
- Production verification: OVH `docker ps` 6/6 healthy (`10058af7bd4e` on 4 app roles); `GET https://yuralume.tototoproject.com/health` HTTP 200 `{"status":"ok","site_settings_overlay":"db"}` (3 consecutive checks); `/api/v1/system/version` `d05fba85eda6810e3a2d361bbf788d932557c2cf`; `/` HTTP 200; `/api/v1/characters` HTTP 401; `object_storage.get_bytes` read `2,560,862 bytes`; `runtime_process_heartbeats` all 4 roles healthy at `d05fba85...`; both Telegram accounts (`messaging` & `stage`) hold healthy single-owner polling locks with empty `polling_last_error`.

### 2026-12-13 - Dedicated Co-Presence Channel (`stage`) & Symmetric Native Italic Rendering (I-40, F-28) (by Antigravity)

- Status: deployed and verified (I-40). Source commit `76ff24c` (`76ff24c58b57fc6af7781a518f2286a212d47cda`) on `local/customizations`; GitHub Actions `Publish container images` run `49083703664` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:3ec912953b8c1f13bdb441ca03bb05bd5130f2580532ebffb858f41f563b441f`.
- Pre-migration backup & Alembic migration: verified live `alembic_version=a2o9p3n10064`; created host backup `/home/ubuntu/backups/yuralume-postgresql/yuralume-20261213T102525170532Z.dump` and verified local copy `C:\Entertainment\yuralume\backups\pre-i40-76ff24c.dump` (`306,461,096 bytes`, SHA256 `bf9c2fcd97658d97049626a3bfa76e340331fbc6be6ddf0dcb2c908ca9966b13`, `pg_restore --list` 679 TOC entries); executed single-shot controlled `alembic upgrade head` (`a2o9p3n10064` → `c4p0s7ag10065`), adding `messaging_accounts.interaction_mode` (`NOT NULL DEFAULT 'messaging'`, 1 existing row preserved as `messaging|1`) and replacing `uq_messaging_accounts_platform_character` with `uq_messaging_accounts_platform_character_mode(platform, character_id, interaction_mode)`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-76ff24c.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets unchanged).
- Changes: added `interaction_mode` (`messaging` / `stage`, `MessagingAccount.is_stage`, `normalize_interaction_mode`) across Domain, ORM, Alembic `c4p0s7ag10065`, SA/InMemory repositories, `MessagingAccountService` (with WhatsApp `character-<id>-stage` `session_id` isolation), REST DTO/API, and 4-platform `ChannelBindingsPanel.vue` UI + 3-locale i18n; added `PresenceFrame.external_stage` and `ChatChannel.WHATSAPP`/`DISCORD` (`MessagingDispatcher` selects `WEB_STAGE` co-presence prompt, bypasses `busy-defer`, tags conversations `<platform>_stage`, and renders `*_stage` source labels in `ChatBubble.vue`); implemented symmetric native italic handling (DB stores canonical `*action*`; Telegram inbound UTF-16 `entities.italic` reconstruction and HTML `<i>` outbound with HTTP 400 plain-text fallback + `parse_mode` durable retry serialization; WhatsApp `_action_` bidirectional conversion; single cohesive stage message chunking only at platform limits); excluded `stage` accounts from proactive/follow-up pushes in `list_eligible_proactive_bindings` and UI.
- Checks: `tests/unit/test_dedicated_copresence_channel.py` 12 passed; `prompt_sections/` + `prompt_golden/` 153 passed (24 goldens byte-identical); messaging/Telegram/WhatsApp regression 411 passed (only 2 pre-existing unrelated issues: dirty workspace `diagnostic_events` in `test_character_backup_registry.py` and hardcoded `_NOW = 2026-08-25` in `test_outbound_delivery_retry.py`); `frontend` `vue-tsc -b && vite build` exit 0; `atlas_check.py` 0 errors; `fork_delta_check.py` OK (238 anchors).
- Production verification: Coolify `yuralume` 6/6 services `running:healthy` (`storage`, `postgresql`, `connector`, `app`, `coordinator`, `worker`); `GET https://yuralume.tototoproject.com/health` HTTP 200 `{"status":"ok","site_settings_overlay":"db"}` (3 consecutive checks); `/api/v1/system/version` reports `76ff24c58b57fc6af7781a518f2286a212d47cda`; `/` HTTP 200; `/api/v1/characters` HTTP 401; storage `/health` 200 and representative object `get_bytes` read (`2,560,862 bytes`) succeeded; `runtime_process_heartbeats` shows all 4 roles (`api`, `connector`, `coordinator`, `worker`) `healthy` at `76ff24c58b57fc6af7781a518f2286a212d47cda`; `messaging_accounts` shows 1 enabled Telegram `messaging` polling account with single lock owner `telegram-polling-5194011f-905b-4829-a6bd-0ea528d861c3` and clean `connector` logs. Pending owner interactive check: admin login and binding/testing a second dedicated `stage` Telegram bot.

### 2026-12-13 - Add conversation open-loop tracking ledger & chat/proactive surfacing (I-35 Phase 2B / A2, F-27) (by Antigravity)

- Status: deployed and verified (I-35 Phase 2B / A2). Source commit `71b0461` (`71b0461502eb4f17453a2cd608a48773c8a26071`) on `local/customizations`; GitHub Actions `Publish container images` run `49075168919` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:32574607f31108f3d8d191c2075da6c18e922e6ab2f98f2f44ed420e1e25cc6c`.
- Pre-migration backup & Alembic migration: verified live `alembic_version=p16c0n7act10063`; created host backup `/home/ubuntu/backups/yuralume-postgresql/yuralume-20261213T064446912318Z.dump` and verified local copy `C:\Entertainment\yuralume\backups\pre-i35-2b-71b0461.dump` (`306,196,209 bytes`, SHA256 `6b8ebfc9dc9ca1546363f6e72bfbd4a4804eb8d28d9bf5650b391af2bdd0b185`, `pg_restore --list` 688 TOC entries); executed controlled single-shot `alembic upgrade head` (`p16c0n7act10063` → `a2o9p3n10064`), creating `conversation_open_loops` and indexes `ix_open_loops_due_lookup` / `ix_open_loops_source_turn`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-71b0461.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets unchanged).
- Changes: added `OpenLoop` domain entity, `OpenLoopRepositoryPort`, `ConversationOpenLoopRow` ORM + Alembic `a2o9p3n10064`, `SAOpenLoopRepository` / `InMemoryOpenLoopRepository`, and `CB0` `CARRY` backup registration (`ConversationOpenLoopBackupRecord`); implemented `OpenLoopService` (max 5 active per `(character_id, operator_id)`, normalized-topic dedup, `+18h` follow-up / `+7d` expiry capped at `14d`, `48h` auto-expiry after `asked`, lazy expiry sweep, NSFW creation skip); integrated `new_open_loops` + `open_loop_updates` (verified-ID intersection & 8-char short IDs) into `post_turn` (`processor.txt`, `llm_processor.py`), `OpenLoopDeleteStep` into `TurnUndoService`, volatile `"open_loops"` prompt section (`sections/order.py` after `persona_curiosity`, returning `[]` when empty), `ChatService` (due limit 2, `_accepts_keyword` guard), `ProactiveDispatcher` / `LLMProactiveDecider` (soft limit 1, `mark_proactive_asked` only on `ProactiveOutcome.SENT`), and `bootstrap/container.py`.
- Checks: 460 passed across `test_open_loop_tracking.py` (11), `test_post_turn*.py`, `test_turn_undo*.py`, `prompt_sections/`, `prompt_golden/` (24 byte-identical snapshots), `test_chat_service.py`, `test_llm_proactive_decider.py`, and `test_i35_phase*.py`; `atlas_check.py` 0 errors; `fork_delta_check.py` OK (218 anchors).
- Production verification: all 6 Coolify services `running:healthy`; `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3 consecutive checks); `/api/v1/system/version` reports `71b0461502eb4f17453a2cd608a48773c8a26071`; `/` HTTP 200; `/api/v1/characters` HTTP 401; storage `/health` 200 and representative object read (`80,557 bytes`) succeeded; `alembic_version` `a2o9p3n10064`; all 4 runtime heartbeats healthy on `71b0461` (`connector` `running`, 1 enabled Telegram account, 0 poll conflicts). Pending owner interactive check: admin login & end-to-end chat/proactive open-loop playtest.

### 2026-12-13 - Add 3-layer anti-monotony defense & I-35 Phase 2A coherence upgrades (I-42, I-35 Phase 2A, F-26) (by Antigravity)

- Status: deployed and verified (Stage 4 / I-35 Phase 2A). Source commit `ae7d601` (`ae7d6018b37a1ea9245f596e5b9956ab8544b63e`) on `local/customizations`; GitHub Actions `Publish container images` run `49071512941` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:5d0bb1d23304158df627273a57b6a892dad66452148d4fd8ad1d0f386599be5d`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-ae7d601.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets unchanged; zero migration).
- Changes:
  - `I-42` + `E1` Layer 1: expanded `data/prompts/chat/instructions_footer_style.txt` and `sections/dialogue.py::_render_recent_self_lines_block` to break mechanical symmetry (`不是…而是…` etc.), consecutive question endings, and uniform response lengths, while adding `E1` asymmetric initiative (character-led tangents / mild disagreement).
  - `I-42` Layer 2: upgraded `data/prompts/self_repetition/extractor.txt` to flag syntactic skeleton & closing cadence habits even across differing topics; updated `ChatService` to interval `3` (`_DEFAULT_SELF_REPETITION_INTERVAL`), `character_id`-keyed cross-channel caching, and unified `recent_messages_for_character` + `dedupe_mirrored_messages` loading.
  - `I-42` Layer 3: added non-blocking `cadence_evidence_lines` (`contracts/reply_quality.py`, `reply_evidence.py`) observing question-ending streaks, repeated opening forms, and uniform lengths (`CV < 0.15`), wired into `register_blocks.py`, `llm_novelty_gate.py`, `_reply_quality_risk_score` (weight `0.7`), and `data/prompts/novelty_gate/gate.txt` `formulaic` rubric.
  - `C2` + `D2` + `D1` + `B3` + `E2`: added holiday anticipation/reflection wrapper (`sections/schedule.py::_render_calendar_block`) and weather salience guidance (`weather_freshness.py`) while keeping ports fact-only; tightened `EventCuratorService` default `match_threshold` (`0.30 -> 0.38`) and chat `peek` (`3 -> 2`); gated `ScheduleWeatherDriftService.vet` on `character.world_awareness_enabled` and added transition-note instruction to `data/prompts/schedule/weather_drift.txt`; added `E2` overnight carry-over verification test (`tests/unit/test_i35_phase2a_coherence.py`) and updated 24 golden snapshots.
- Checks: 730 passed across `test_i35_phase2a_coherence.py`, `test_i35_phase1_coherence.py`, `test_reply_diversity_evidence.py`, `test_self_repetition_extractor_prompt.py`, `test_novelty_gate.py`, `test_chat_reply_quality_gate.py`, `test_reply_quality_background_surfaces.py`, `test_prompt_weather_freshness.py`, `test_prompt_builder_calendar.py`, `test_prompt_builder_weather.py`, `test_prompt_builder_world_event.py`, `test_event_curator_service.py`, `test_schedule_weather_drift_service.py`, `test_llm_schedule_weather_drift.py`, `test_chat_idle_drift.py`, `test_chat_world_event_recall.py`, `test_world_awareness_calendar_weather_gate.py`, `prompt_sections/`, `prompt_golden/`, `test_chat_service.py`, and `test_prompt_*.py`; `atlas_check.py` 0 errors; `fork_delta_check.py` OK (205 anchors).
- Production verification: all 6 Coolify services `running:healthy`; `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3 consecutive checks); `/api/v1/system/version` reports `ae7d6018b37a1ea9245f596e5b9956ab8544b63e`; `/` HTTP 200; unauthenticated `/api/v1/characters` HTTP 401.

### 2026-12-13 - Widen verbatim dialogue window and add fact-vs-hypothetical & conflict-hierarchy rails (I-35 Phase 1, F-25) (by Antigravity)

- Status: deployed and verified (Stage 3 of `PROMPT_STRUCTURE_AND_CACHING_REFERENCE.md`). Source commit `e095082` (`e0950821ffd92d01f1242de88fd43b3bfdeef5ce`) on `local/customizations`; GitHub Actions `Publish container images` run `49002275139` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:796f7d7c94e2be8e11f121d055a607a2321b0143ee2c2fb649cff8e46661e8e7`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-e095082.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets unchanged; zero migration).
- Changes: raised `PROMPT_RAW_TAIL_MESSAGES` 3 → 6 (`dialogue_checkpoint/window.py`), `_RECENT_MESSAGE_LIMIT` 8 → 16 (`chat_service.py`), and `MINIMUM_DIALOGUE_WINDOW_MESSAGES` 8 → 16 (`bootstrap/settings.py`) (`A1`); added `事實與假設區分紀律` + per-field guards (`memories`, `schedule_adjustments`, `message_promises`) to `data/prompts/post_turn/processor.txt` (`B1` / `I-26`); added cached-prefix `事實衝突優先序` (`最新明確的對話決定與現場共識 ＞ 即時天氣與物理現實 ＞ 原訂今日行程 ＞ 較舊記憶或故事節拍`) + `假設與玩笑區分` in `sections/identity.py::_CORE_PRINCIPLES_LINES` and softened non-yielding `sections/schedule.py::_render_schedule_block` header (`B2`); removed stale `I-18` known-issue #7 from `FEATURE_MANUAL.md` (`C1`). Added `tests/unit/test_i35_phase1_coherence.py`, regenerated 24 golden snapshots (prefix shares `64.4%` `minimal`, `56.5%` `schedule_and_world`, `71.7%` `tools_and_outcomes`, `44.3%–47.9%` `full_material`/`material_digest_hit`; raw tail +132 est. tokens at 44 tok/msg), and updated `FORK_DELTA.md` (`F-25`), `IDEAS_BACKLOG.md` (`I-18`, `I-26`, `I-35`), `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md`, and `docs/atlas/`.
- Checks: 912 passed across `test_i35_phase1_coherence.py`, `test_dialogue_checkpoint_settings.py`, `dialogue_checkpoint/`, `prompt_sections/`, `prompt_golden/`, `test_prompt_*.py`, `test_turn_undo*.py`, `test_post_turn*.py`, and `test_chat_service.py`; `atlas_check.py` 0 errors; `fork_delta_check.py` OK (193 anchors).
- Production verification: all 6 Coolify services `running:healthy`; `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3 consecutive checks); `/api/v1/system/version` reports `e0950821ffd92d01f1242de88fd43b3bfdeef5ce`; `/` HTTP 200; unauthenticated `/api/v1/characters` HTTP 401.

### 2026-12-13 - Split chat prompt into cacheable system prefix + volatile turn & wire Anthropic cache_control (I-37 Phase B, F-24) (by Antigravity)

- Status: deployed and verified (Stage 2 of `PROMPT_STRUCTURE_AND_CACHING_REFERENCE.md`). Source commit `bef71ac` (`bef71acbd23c1c8f935699d02c754b0e5cbd6435`) on `local/customizations`; GitHub Actions `Publish container images` run `49000556079` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:74b97dffdd2c900f0bc390aa8fbbc8621f764db3dd84f445d7653ca60c35499a`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-bef71ac.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets unchanged; zero migration).
- Changes: split `emotional_overload_rules` (prefix) vs `emotional_overload_trigger` (volatile) in `sections/state.py`; hoisted immutable guardrails and time discipline into `core_principles` (`sections/identity.py`, auto-suppressed when `chat/instructions_footer` is overridden); shrunk `instructions_footer.txt` to a lean recency tail; moved `residue` to volatile zone and placed `birthday`/`tools` at the prefix tail (`sections/order.py`, `PREFIX_BOUNDARY_SECTION = "presence_frame"`, 65 sections); added `PromptParts`, `assemble_parts()`, and `build_parts()` (`default.py` with `nullcontext()` fallback preserving `request_template_overrides`); extended `ChatModelPort` with optional `system_prompt` across `AnthropicChatModel` (`cache_control: {"type": "ephemeral"}`), `OpenAICompatibleChatModel`, `CloudGatewayChatModel`, `FakeChatModel`, `ScriptNormalizingChatModel`, `MetadataCapturingChatModel`, and `MeteredChatModel`; wired `ChatService` (`_build_chat_prompt_parts`, combined diagnostic trace, vision prep on `volatile_turn` only). Regenerated 24 golden snapshots (prefix share rose from ~28–34% to 63.0% `minimal`, 55.5% `schedule_and_world`, 70.9% `tools_and_outcomes`, 43.3–46.9% `full_material`/`material_digest_hit`). Updated `FORK_DELTA.md` (`F-24`), `IDEAS_BACKLOG.md` (`I-37`), and `docs/atlas/change-map.md`.
- Checks: 859 passed across prompt, golden, adapter (`anthropic`, `openai_compatible`, `cloud_gateway`), metering, metadata, provider, customization, and `chat_service` suites; `atlas_check.py` 0 errors; `fork_delta_check.py` OK (186 anchors).
- Production verification: all 6 Coolify services `running:healthy`; `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3 consecutive checks); `/api/v1/system/version` reports `bef71acbd23c1c8f935699d02c754b0e5cbd6435`; `/` HTTP 200; unauthenticated `/api/v1/characters` HTTP 401.

### 2026-12-13 - Deduplicate & structure chat prompt rules and clean dead plumbing (I-37 Phase A, F-23) (by Antigravity)

- Status: deployed and verified (Stage 1 of `PROMPT_STRUCTURE_AND_CACHING_REFERENCE.md`). Source commit `0bc80a4` (`0bc80a449403db2de257405a950d3d3990432a08`) on `local/customizations`; GitHub Actions `Publish container images` run `48998986330` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:2a794f34d36339a579af70e65483766022df224893ddb8a7a027f29fdee6bbf0`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-0bc80a4.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets unchanged; zero migration).
- Changes: deleted duplicate `sections/honesty.py` (`honesty_discipline` removed from `SECTION_ORDER`, 65 → 64 sections) keeping `shared/role_boundary.txt` as single image-delivery authority; tightened `register_guidance_base.txt`; merged `另外兩條紀律` (`不准跳出戲框`) into `instructions_footer.txt` `最高原則之二` and broke line 5 into thematic bullets while keeping `(${response_format_instruction}, ${style_instruction})` unchanged; merged `character_state` duplicate `X/100` lines into `state_behavior`; fixed 4 broken directional references (`role_boundary.txt`, `state.py`, `dialogue.py`); removed dead `suppress_location` and gated empty-schedule `upcoming_days` boilerplate in `schedule.py`; removed duplicate top-level `PromptSectionContext.turn_register_profile`. Regenerated 24 golden snapshots; recorded Stage 0 rollback plan & digest ledger (`FORK_DELTA.md` `F-23`).
- Checks: `pytest tests/unit/test_prompt_*.py` 350 passed; `pytest tests/unit/prompt_sections tests/unit/prompt_golden test_intimacy_directive_section.py test_tools_block_guidance.py test_chat_service.py` 207 passed; non-chat `role_boundary` suites 242 passed (6 pre-existing `style_instruction` missing-kwarg failures unchanged in `test_chat_footer_time_discipline.py` + `test_chat_footer_uses_primary_language_fact_not_current_message_language`); `atlas_check.py` 0 errors; `fork_delta_check.py` OK (175 anchors).
- Production verification: all 6 Coolify services `running:healthy`; `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3 consecutive checks); `/api/v1/system/version` reports `0bc80a44...`; `/` HTTP 200; unauthenticated `/api/v1/characters` HTTP 401.

### 2026-12-13 - Display unified cross-channel history in web chat UI (I-39, F-22) (by Antigravity)

- Status: deployed and verified. Source commit `58502e5` (`58502e56ec9f9c11bdc624c8f406c948d8fa6936`) on `local/customizations`; GitHub Actions `Publish container images` run `48994104346` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:a3c88f3abf748ef1be298605241d9252cc8e9d06a707821e3fb6171b2f16c053`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-58502e5.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets unchanged; zero migration).
- Changes: added `unified_page_for_character` (`SAConversationRepository` + `InMemoryConversationRepository` twin) with `(created_at, id)` `before_cursor` pagination and `dedupe_unified_display_messages` (10-minute fan-out mirror dedup preferring `web`); kept `id` pinned to `web` conversation (or `None`); extended `ChatMessageResponse.source`, `ConversationResponse`, `ChatService.get_latest_conversation`, and `GET /api/v1/characters/{character_id}/conversations/latest` (opt-in `unified=true`, backwards-compatible `unified=false` default). Updated frontend (`StagePage.vue`, `ChatPanel.vue`, `ChatBubble.vue`, `chatHistoryScroll.ts`, `api/chat.ts`, `types/chat.ts`, 3 locales) with external-channel badges, tab-focus silent sync, manual refresh button, seam mirror dedup, web-only interrupted-turn recovery + post-recovery reload, and external-tail Undo guard.
- Checks: backend `pytest` (74 passed across `test_unified_channel_history.py`, `test_conversation_message_pagination.py`, `test_chat_prompt_mirror_dedup.py`, `test_chat_service.py`); frontend `vue-tsc -b` + `vite build` passed, targeted `vitest` 6 files / 133 passed (full 168-file vitest run passed 167/168 with 1 pre-existing parallel timeout in `uiImage.test.ts` which passed on targeted re-run); `atlas_check.py` 0 errors; `fork_delta_check.py` OK.
- Production verification: all 6 Coolify services `running:healthy`; `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3 consecutive checks); `/api/v1/system/version` reports `58502e56...`; `/` HTTP 200; unauthenticated `/api/v1/characters` HTTP 401.

### 2026-12-12 - Extend world_awareness_enabled gate to chat & life-context calendar/weather (I-36, F-21) (by Antigravity)

- Status: deployed and verified. Source commit `c23c8a7` (`c23c8a7096c6e87d96d5bb1baf8a6ed00976a0c8`) on `local/customizations`; GitHub Actions `Publish container images` run `48987284680` (`success`); immutable image `ghcr.io/highpepsi826/yuralume-core/app@sha256:8f9afd61fbccf68a4893d1def8f01aa046f3be6d782f7953e791ee252fe2d11c`.
- Coolify deployment: backed up prior compose to `C:\Entertainment\yuralume\backups\coolify-compose-pre-c23c8a7.yml`; re-pinned `app`, `coordinator`, `worker`, `connector` in service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) (`postgresql` & `storage` images, volumes, secrets unchanged; zero migration).
- Changes: threaded `character` into `ChatService._describe_calendar` and `_describe_weather` (plus both call sites) and added `getattr(character, "world_awareness_enabled", False)` checks returning `""` when disabled; added matching guard at the top of `CharacterLifeContextBuilder._ambient_lines`. Updated `FEATURE_MANUAL.md`, `FORK_DELTA.md` (`F-21`), `docs/atlas/flows/chat-turn.md`, `IDEAS_BACKLOG.md`, and `WORLD_AWARENESS_CALENDAR_WEATHER_GATE_REFERENCE.md`.
- Checks: `pytest` (163 passed across `test_world_awareness_calendar_weather_gate.py`, `test_character_life_context.py`, `test_chat_service.py`, `test_chat_world_event_recall.py`, `test_prompt_builder_calendar.py`, `test_prompt_builder_weather.py`, and `prompt_golden/`, byte-identical snapshots); `atlas_check.py` 0 errors; `fork_delta_check.py` OK.
- Production verification: all 6 Coolify services `running:healthy`; `GET https://yuralume.tototoproject.com/health` HTTP 200 `status=ok` (3 consecutive checks); `/api/v1/system/version` reports `c23c8a70...`; `/` HTTP 200; unauthenticated `/api/v1/characters` HTTP 401. Host SSH log check (`ovh_deploy_ed25519` Windows permission check), authenticated media read, and admin login left for owner confirmation.

### 2026-12-12 - Close PF-20 & PF-21, log F-20 quality note, and triage I-38–I-41 (by Antigravity)

- Closed & archived PF-20 (`docs/archive/AUX_LLM_NSFW_ROUTING_FIX_REFERENCE.md`) and PF-21 (`docs/archive/CHAT_SSE_HEARTBEAT_DETACH_FIX_REFERENCE.md`) after owner playtest verification.
- Logged F-20 local ComfyUI Workflow playtest feedback (cluttered/noisy image output; suspected high CFG/temperature and prompt adaptation mismatch) in `COMFYUI_WORKFLOW_PROVIDER_IMPLEMENTATION_REFERENCE.md` and `IDEAS_BACKLOG.md` as low-priority `I-38` (rank 14, while GPT image handles SFW).
- Added and prioritized new backlog items in `IDEAS_BACKLOG.md`: `I-39` (Web UI sync of Telegram/WhatsApp history, rank 2), `I-40` (dedicated Telegram/WhatsApp channel for co-presence, rank 3), and `I-41` (optional player personal schedule with autonomous character coordination, rank 7).
- Updated `docs/atlas/flows/chat-turn.md` and `docs/atlas/domains/nsfw.md` with verified baseline constraints (`SAConversationRepository` web-only default filter, `MessagingAccountRow` `UNIQUE(platform, character_id)` constraint, and archived PF-20 pointer).

### 2026-12-06 - Route aux chat LLM calls by content mode instead of custom provider tolerance (PF-20) (by Antigravity)

- Status: deployed and verified. Source commit `7190255`; immutable image
  `ghcr.io/highpepsi826/yuralume-core/app@sha256:8a773e2348a7d7402999dba466c5b48ff08184d0151d5a2428a2ca70352dcfc3`;
  Coolify service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) re-pinned for `app` /
  `coordinator` / `worker` / `connector` (postgresql & storage images, volumes,
  secrets unchanged; no migration).
- Root cause: when main `chat` used a custom provider (`custom_openai_compatible*`),
  `_content_tolerance_for_model` produced `community` even on `NORMAL` turns.
  `register_profile`, `novelty_gate`, and `prompt_material_digest` forwarded that
  provider-derived tolerance into `active_llm_provider.resolve()`, triggering the
  `nsfw_content` branch and hijacking all three onto the configured NSFW target
  regardless of `feature_models` or `structural_features`.
- Fix: aligned all three auxiliary calls with `image_recognition` by routing on
  content-mode-driven `routing_content_tolerance = _content_tolerance_for_content_mode(content_mode)`
  across streaming, tool, and post-turn digest precompute paths; added fail-closed
  `sanitize_messages_for_tolerance` guards in `_load_register_profile` and
  `_novelty_context_factory` so historical NSFW messages never leak to frontier
  providers on `NORMAL` turns.
- Checks: 4 new unit tests (`test_aux_llm_nsfw_routing_pf20.py`), 121 passed in
  routing/digest/novelty suite, 100 passed in `turn_aux`/`nsfw_mode`/`register_profile`
  sweep; `atlas_check.py` 0 errors; `fork_delta_check.py` OK.
- Production verification: all six services `running:healthy`; `/health` HTTP 200
  `status=ok` on 3 consecutive polls; `/api/v1/system/version` reports `71902551…`;
  representative media HTTP 200; unauthenticated `/api/v1/characters` HTTP 401;
  `connector` started cleanly with 0 errors.

### 2026-12-06 - Fix SSE heartbeat closing relay generator & decouple detached watchdog to 300s (PF-21) (by Antigravity)

- Status: deployed and verified. Source commit `b097484`; immutable image
  `ghcr.io/highpepsi826/yuralume-core/app@sha256:e1b4df65936c694c9c5b09bfb043fe39a8275c3f433e1a8df9d3fadaa0743bcb`;
  Coolify service `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) re-pinned for `app` /
  `coordinator` / `worker` / `connector` (postgresql & storage images, volumes,
  secrets unchanged; no migration).
- Root cause: `api/routes/chat.py` wrapped `anext(relay.frames())` in
  `asyncio.wait_for(..., timeout=15.0)`. On the first 15s keepalive timeout,
  `wait_for` cancelled `anext` and permanently closed the `TurnStreamRelay.frames()`
  async generator, causing an immediate `StopAsyncIteration` exit and premature
  `relay.detach()` at T=15s. Combined with the 180s detached watchdog, image
  generation turns (150–250s total) hit a hard 195s cutoff (`failed / stream_cancelled`).
- Fix (Plan B): added `TurnStreamRelay.next_frame(timeout=...)` waiting directly
  on `asyncio.Queue.get()` without closing any generator; switched
  `event_generator()` in `api/routes/chat.py` to `relay.next_frame`; decoupled
  `DETACHED_TURN_TIMEOUT_SECONDS` (`300.0s`) from `DEFAULT_TURN_LEASE_TTL_SECONDS`
  (unchanged at `180s`).
- Checks: 4 new unit tests + targeted regression suite (`32 passed` in
  `test_chat_stream_detached_completion.py`, `test_chat_tool_activity_stream.py`,
  `test_chat_turn_lease.py`); `atlas_check.py` 0 errors; `fork_delta_check.py` OK.
- Production verification: all six services `running:healthy`;
  `GET https://yuralume.tototoproject.com/health` returned HTTP 200 `status=ok`
  on 3 consecutive polls; `/api/v1/system/version` reports `b097484e…`;
  representative media HTTP 200; unauthenticated `/api/v1/characters` HTTP 401;
  `connector` started cleanly with 0 errors.

### 2026-12-04 - I-35 review, Phase 1 approval, C1 diagnosis + same-day correction (by Claude)

- Status: design/review only — no source changed, nothing deployed. This is
  documentation/atlas work on an in-progress design (`I-35`), not a release.
- Reviewed `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` (Antigravity's
  draft for I-35); resolved its Open Questions 3 and 4 against source and a
  read-only production query; owner approved Phase 1 scope (A1 + B1/B2 + C1,
  with `I-18`/`I-26` folded in — concurrent-edit risk per `AGENTS.md`, not
  convenience).
- Owner raised `I-36` (extend `world_awareness_enabled` to calendar/weather,
  currently news-only) and chose the reuse-the-flag approach; design file
  `WORLD_AWARENESS_CALENDAR_WEATHER_GATE_REFERENCE.md` written, **Draft,
  not yet approved for implementation**.
- C1 diagnosis of `describe_calendar`: first pass wrongly concluded the
  calendar toggle had no admin UI and no hot-reload (searched the wrong
  frontend file and queried the DB with the wrong key). Owner caught this.
  Corrected: `ReloadableCalendarProvider` exists and hot-reloads; production
  `site.calendar` = `{"enabled":true,"region":"HK"}` (set 2026-08-09). C1 is
  now fully closed — mechanism, toggle, and production state all correct.
- Owner raised `I-37` (review whether the prompt's overall batching/structure/
  composition still serves its purpose, given how much `I-35`/`I-36` are
  touching it) — recorded as an idea only; discussion resumes 2026-12-05.
- Atlas: `docs/atlas/flows/chat-turn.md` gained the window-floor coupling
  invariant, `world_awareness_enabled`'s per-frame default, the
  calendar/weather gating gap (3 call sites), and the full `describe_calendar`
  diagnosis (corrected). `docs/atlas/INDEX.md` reference table updated.
  `atlas-check` clean (0 errors) after every edit this session.
- No commit. Working tree still carries this session's doc edits plus other
  assistants' pre-existing uncommitted changes from session start; not yet
  triaged into separate commits.

### 2026-11-29 - Current-intent editor in the player sidebar (PF-15) (by Claude)

- Status: deployed and verified. Commit `50ca0f3`; image `sha256:68db0586…3c17`;
  six services `running:healthy`, `/health` ok on three consecutive polls plus
  independent 200.
- The intent textarea sat inside the state block that the player sidebar hides
  (`show-state-settings=false`). It now has its own section behind a new
  `showIntentEditor` prop (default true) with a plain-language hint
  (`characterEdit.state.currentIntentPlayerHint`, three locales). The
  affection/trust sliders stay in the state block.
- Checks: `vue-tsc -b` clean, `managedCharacterEdit.test.ts` 16 passed; the new
  i18n key does not appear among `check:i18n` warnings (the command's non-zero
  exit is three pre-existing ja-JP leaves, identical at HEAD).

### 2026-11-29 - Editable current intent; review threshold 12h → 6h (PF-15) (by Claude)

- Status: deployed and verified. Commit `a1c68a1`; image `sha256:45ef2dde…ebb4`;
  Coolify re-pinned for app / coordinator / worker / connector; six services
  `running:healthy`, `/health` ok on three consecutive polls plus independent 200.
- Admin can now edit a character's 當下意圖 in `CharacterEditPanel.vue`
  (new textarea; i18n keys `characterEdit.state.currentIntent` and
  `currentIntentHint` in all three locales). The form only posts text, so
  `character_service.py::_stamp_manual_current_intent` stamps the lifecycle on
  the server: a changed intent gets `updated_at`/`checked_at` = now,
  `source=manual`, status valid (or cleared if empty), and its candidate
  cleared. An unchanged intent is left untouched.
- `_AUTO_REVIEW_MIN_AGE` is now 6 hours (shared by the candidate grace, the
  general-intent expiry and the LLM age gate), and the reconcile prompt's
  self-silencing rule says 6 hours to match.
- Not yet done: deterministic expiry — whether the intent is replaced is still
  the review model's call.
- Tests: `test_character_service.py`, `test_current_intent_reconciler.py`,
  `test_proactive_routes.py` 33 passed; broad `-k "character or intent"`
  4121 passed with the pre-existing backup-registry failure; frontend vitest
  16 passed, `vue-tsc -b` clean, `check:i18n` passes.
- No migration, no data change.

### 2026-11-29 - A self-silencing intent can no longer hold the cold war open (PF-15) (by Claude)

- Status: deployed and verified. Commit `7d187ef`; image
  `sha256:d58ca722…256d`; Coolify service `yuralume` re-pinned for app /
  coordinator / worker / connector.
- Type: prompt-only behaviour change (reconcile review), no code branch added.
- A 2026-11-28 post-turn wrote 「我想先停止傳訊息，尊重桃桃暫時不聯絡的界線」.
  With no further player message nothing overwrote it, and the review prompt's
  "不確定時 keep" kept it every cycle; current_intent feeds both proactive
  layers, so the character kept deciding not to speak.
- `current_intent_reconcile.txt` now requires replacing a self-silencing intent
  older than 12 hours with one that moves toward repair.
- Verification: six services `running:healthy`, `/health` `ok` on three
  consecutive polls plus an independent 200.
- Manual unblock for the existing row: any player message triggers a post-turn
  that rewrites the intent.

### 2026-11-29 - The reply gate sees the relationship mode (PF-14 §13.4) (by Claude)

- Status: deployed and verified. Commit `77fc83b`; image
  `sha256:0aca74d1…477e97`; Coolify service `yuralume` re-pinned for app /
  coordinator / worker / connector. Postgres and storage pins unchanged.
- Type: local behavior change (quality gate only; generation untouched).
- `_render_register_profile` now prints `relationship_mode` with its
  confidence, and `novelty_gate/gate.txt` treats an over-warm, lecturing or
  conceding reply as `register_mismatch` when the mode is
  `affectionate_conflict` or `genuine_conflict`. `profile is None` renders
  exactly as before.
- Verification: all six services `running:healthy`;
  `GET https://yuralume.tototoproject.com/health` returned `status=ok` on three
  consecutive polls plus an independent 200.
- This closes PF-14 (§13.1, §13.3, §13.2, §13.4 all shipped).

### 2026-11-29 - The proactive profiler gets the raw transcript (PF-14 §13.2) (by Claude)

- Status: deployed and verified. Commit `123cd98`; image
  `sha256:cfdb9531…15abc`; Coolify service `yuralume` re-pinned for app /
  coordinator / worker / connector. Postgres and storage pins unchanged.
- Verification: all six services `running:healthy` and
  `GET https://yuralume.tototoproject.com/health` returned `status=ok` on three
  consecutive polls; a separate check returned HTTP 200 with the same body.
- Type: local behavior change (proactive messaging only).
- `_summarize_recent_dialogue` already loaded up to 40 messages to summarise
  and then discarded them, so the proactive register profiler saw only the
  summary plus one line — enough for a character in a cold war to open with a
  light everyday register. `_RecentDialogue` now carries
  `recent_turns` (last 10 user/assistant turns, chronological) built from that
  same sanitised list: no extra query, no new `ProactiveContext` field.
- Feed composition and character encounters are deliberately not wired: neither
  holds raw player dialogue (pre-rendered snippets and beat topics
  respectively), and reconstructing turns from them would fabricate role
  attribution.
- Tests: `test_proactive_reunion_framing.py` 47 passed. `test_daily_limit_blocks_after_sent_today`
  fails, but it fails identically with `proactive_dispatcher.py` checked out at
  HEAD, so it is pre-existing and unrelated.
- No migration, no data change.

### 2026-11-29 - Conflict mode stops licensing tone, overload stops leaving (PF-14 §13.1, §13.3) (by Claude)

- Status: deployed and verified. Commit `174b3d3`; image
  `sha256:4805889c…f1b0bd`; Coolify service `yuralume` re-pinned for app /
  coordinator / worker / connector. Postgres and storage pins unchanged.
- Verification: all six services `running:healthy` and
  `GET https://yuralume.tototoproject.com/health` returned `status=ok` on three
  consecutive polls; a separate check returned HTTP 200 with the same body.
- Type: local behavior change (prompt text only, no logic branch added).
- In a conflict turn the state block now prints all four axes as bare
  numbers under 「慢變的長期底色；本輪語氣以上方語域為準」, so no absolute
  threshold (notably 精力 「語氣可以活潑、主動開話題」) can contradict the
  register block. Non-conflict and NSFW paths are byte-identical.
- The emotional-overload rail no longer authorises 「直接離開對話／逃跑／掛電話」
  — that reads as "I won't message again" in a messaging interface — and
  lists message-shaped equivalents instead (shorter messages, one-character
  replies, broken or trailing-off sentences, delayed replies).
- Tests: `test_prompt_builder_state_behavior.py` 25 passed, `prompt_golden`
  101 passed, broad `-k "prompt or state or register"` 1148 passed with the
  same 5 pre-existing failures. 24 golden snapshots changed: one line each
  for the overload bullet, plus the state block in the two conflict cases.
- No migration, no data change.

### 2026-11-29 - State block reads the turn's conflict mode (PF-12) (by Claude)

- Status: deployed and verified. Commit `749a58d`; image
  `sha256:a9ebd494…a5a7d82`; Coolify service `yuralume` re-pinned for app /
  coordinator / worker / connector. Postgres and storage pins unchanged.
- Verification: all six services `running:healthy` and
  `GET https://yuralume.tototoproject.com/health` returned `status=ok` on three
  consecutive polls; a separate check returned HTTP 200 with the same body.
- Type: local behavior change (prompt assembly).
- `PromptSectionContext` now carries `turn_register_profile`, and
  `_render_state_behavior_block` suppresses the "可以主動撒嬌、分享、開玩笑"
  wording (plus adds a tension line) when the turn's mode is
  `affectionate_conflict` or `genuine_conflict`. `None`, `neutral`, unknown
  modes and the NSFW branch render exactly as before.
- `post_turn/processor.txt` gains a negative-delta class for relationship
  conflict (repeated "I'm leaving", "I hate you", blocking threats).
- This is §12 of the PF-13 design; PF-12 is folded in and no longer has a
  reference of its own.
- Tests: `test_prompt_builder_state_behavior.py` 18 passed,
  `prompt_golden` 101 passed, broad `-k "prompt or state or register"`
  1142 passed with the same 5 pre-existing failures.
- No migration, no data change.

### 2026-11-29 - Affectionate-conflict register (PF-13) (by Claude)

- Status: deployed and verified. Commit `bdff13b`; image
  `sha256:b42c02ba…3061c87`; Coolify service `yuralume` re-pinned for app /
  coordinator / worker / connector. `POST /deploy` restarts the whole compose
  stack, so all six services pass through `starting:unknown` and `/health`
  returns 503 for several minutes — that window is normal, not a bad image.
- Verification: all six services `running:healthy`; `GET
  https://yuralume.tototoproject.com/health` returns `{"status":"ok"}` (200) on
  three consecutive polls. The compose still pins the original postgres
  (`2358fcba…`) and storage (`e92cd8b2…`) digests.
- Not yet checked by the assistant: admin login and representative media
  reads (need an authenticated session).
- Type: local behavior change (prompt + per-turn profiling).
- The per-turn register profiler now classifies `relationship_mode`
  (`neutral` / `affectionate_conflict` / `genuine_conflict`) and reads the raw
  recent transcript instead of only the LLM-compressed summary. When the mode
  is `affectionate_conflict` with confidence ≥ 0.5, the chat prompt swaps the
  warm/neutral register increment for a new retain rail and the footer gains
  two disciplines (no leaving the roleplay frame; respecting vulnerability is
  not the same as respecting a breakup signal).
- Motivation: on 2026-11-28 a character answered a performed tantrum first as a
  joke (14:34) and then as vulnerability (14:56), ending with "I won't message
  you again". A replay of that conversation through the new profiler classified
  15/15 turns correctly, flipping at 14:23.
- Tests: `tests/unit -k "register or prompt"` → 1027 passed, 5 pre-existing
  failures unrelated to this change. `atlas_check` 0 error, `fork_delta_check` OK.
- No migration, no data change.

### 2026-10-25 - Documentation consolidation and feature manual (by Claude)

- Status: completed. Documentation only; no code, migration, data, or
  deployment change.
- Type: local documentation maintenance.
- Archived ten completed or superseded references into `docs/archive/` with
  `git mv`, each with a stated reason in `docs/archive/README.md`:
  the three superseded diagnostic references, the old AIRP honesty boundary
  reference, the temporary same-space reliability plan, the Chinese Playground
  proposal, the three Zeabur-era documents, and the completed legacy commitment
  data repair draft. One relative link in
  `SAME_SPACE_DURABLE_CHAT_IMPLEMENTATION_REFERENCE.md` was repointed.
- Split `.codex-round.md` (1387 lines) into a 183-line live checkpoint and
  `.codex-round-archive.md` (1217 lines). The live file keeps the current
  I-09 session blocks and the Resume Protocol.
- Split `UPDATE_PROGRESS_LOG.md` (1934 lines) at 2026-09-01. 59 dated blocks
  stay live (1157 lines); 37 move to
  `docs/archive/PROGRESS_LOG_ARCHIVE_PRE_2026-09.md` (789 lines). Source order
  is preserved, `## Entry Template` stays live, and no block was dropped:
  96 dated headings before, 96 blocks across both files after.
- Created `FEATURE_MANUAL.md` (510 lines): current player-visible and operator
  behaviour of this fork, with fork-only features marked and a known-limitations
  section covering the I-09 leftovers, I-18 and I-19. No upstream standalone
  feature manual existed to update — upstream ships only `README.md` and
  `docs/changelog/`, and both stop at 2026-08-26.
- Added document-lifecycle and feature-manual rules to `AGENTS.md`; the same
  operational points were added to `CLAUDE.md`.
- Corrected the stale `Status` header in
  `PLAYER_IDENTITY_AND_SETTINGS_PLACEMENT_REFERENCE.md`, which still said
  "awaiting approval" although the work shipped on 2026-10-24.
- Verification: heading counts reconciled programmatically; `git status`
  shows the moves as renames, not delete/add pairs. No tests were run because
  no source file changed.
- Follow-up: `FEATURE_MANUAL.md` needs a read-through by the owner, especially
  the fork-only table in §14 and the limitations list in §16.

## Entry Template

### YYYY-MM-DD - Short update title

- Status: completed, partial, rolled back, or blocked
- Type: upstream update, local customization, deployment, or recovery
- Upstream base: release tag and/or commit
- Git result: branch and merge or commit result
- Backup: file name only, or `not required` with a reason
- Deployment: images or services changed
- Verification: build/test, Compose status, and health endpoint result
- Follow-up: `none` or a concise next action



### 2026-10-15 - Background trace and image build identity (source only)

- Added immutable image metadata with validated environment fallback, generated
  UTC time and explicit source digest when no verifiable commit SHA is supplied.
  Version API, diagnostic export, heartbeat details and events expose available identity.
- Background job/character scopes and metering preserve trace/operation/job
  correlation across async tasks and deferred streams; usage exports include
  allow-listed correlation only. Fixed cancellation status and context leakage.
- Verification: 292 primary regression tests passed; final targeted scope/
  lifecycle 32 passed, usage/context 31 passed and safe-log 12 passed (overlap);
  14 build helper/reader checks passed, diff check passed. Two unrelated existing
  proactive cadence assertions fail without instrumentation as well.
- No migration, commit, push, Docker image build or production deployment.
  Reference: DIAGNOSTIC_TRACE_BUILD_REFERENCE.md. Exact SHA remains unknown on
  builds that do not supply it; source digest is never presented as a Git SHA.

### 2026-10-15 - PostgreSQL diagnostic rehearsal passed

- User ran the prepared isolated local PostgreSQL runner; verified report
  `diagnostic-postgres-rehearsal-5bebe969c36b.json` records all checks passed.
- Verified migration upgrade/downgrade/re-upgrade, previous schema preservation,
  persistence/redaction/cleanup isolation, quota serialization and 16 concurrent
  writers. Owned disposable container was removed successfully.
- PostgreSQL rehearsal release gate is satisfied. No production migration,
  commit, push or deployment was performed by this verification.

### 2026-10-15 - Complete diagnostic evidence and bounded persistent logs (source only)

- Added manifest/coverage/truncation reporting, generation-failure health,
  bounded generation/feed/durable/fleet/routing projections, and feed media refs.
- Added sanitized persistent diagnostic events and application error locations,
  correlated runtime phases/provider attempts/config/feed evidence, 14/30-day
  retention, priority admission, logical quota and diagnostic-only cleanup.
- Admin UI reports collection/coverage and storage/cleanup gaps; message/prompt
  bodies remain explicit opt-ins. No Zeabur paid logs/alerts are required.
- Verification: backend integration 495 passed, final lifecycle set 32 passed,
  final feed/context set 68 passed, final export projections 20 passed (overlap);
  frontend API 8 passed, i18n and production/PWA build passed. Synthetic persisted
  event ZIP verified. SQLite migration roundtrip and single head x3l8n0p10061 pass.
- Not committed, pushed or deployed. PostgreSQL migration rehearsal remains a
  release gate: local Docker daemon is unavailable. No production data/settings,
  backups, notifications or services were changed. Admin browser visual smoke
  test has not been performed. Reference: DIAGNOSTIC_COMPLETENESS_IMPLEMENTATION_REFERENCE.md.

### 2026-09-26 - Make diagnostic bundle names collision-resistant

- Source-only repair: diagnostic downloads now use
  `yuralume-diagnostic-<quick|standard|full>-<YYYYMMDDTHHMMSSZ>.zip`.
  The selected preset is sent to the API, and the browser uses the server's
  `Content-Disposition` filename instead of replacing it with a character ID.
- Compatibility: callers that omit the preset default to `quick`; bundle
  contents, access control, time-window limits, and data retention are
  unchanged. No migration or production operation was performed.
- Verification: observability route tests 15 passed, frontend API tests 5
  passed, frontend production build passed, and `git diff --check` passed.

### 2026-09-26 - Add durable chat recovery end flow

- Source-only repair: a worker interruption can now be explicitly ended by the
  authenticated owner after `recovery_required` or an expired execution lease.
  The command is fenced and terminal without replaying unknown provider or
  billing effects; the frontend releases its sending lock and local receipt so
  the player can retry.
- Evidence: the current diagnostic bundle showed a persisted user message with
  no following assistant row and an API restart during the incident window.
- Verification: focused backend/frontend tests, Vue typecheck, production
  frontend/PWA build, i18n catalog/timezone checks, and diff checks passed.
  Production deployment and data resolution were not performed.

### 2026-09-26 - Deploy durable chat recovery end flow to hosted app

- Git result: committed as `d8af612` on `local/customizations` and pushed to
  the personal fork.
- Deployment: Zeabur rebuilt only the existing `app` service. The final
  deployment `6ab7d3184fe789a2e8fefb23` is `RUNNING` for commit
  `d8af612a53aa21ca6a519b702fc0e3d81c389a09`; the prior same-commit build was
  replaced after an explicit app-only redeploy refreshed the frontend cache.
- Verification: `https://yuralume-prod.zeabur.app/health` returned HTTP 200
  with `status=ok` and `site_settings_overlay=db`. The served StagePage bundle
  contains the recovery end-flow symbols. Existing storage, PostgreSQL,
  coordinator, worker, and connector services remained `RUNNING`; no
  migration, flag, storage, or user-data operation was performed.

### 2026-09-20 - Complete committed-SHA durable-chat release gate

- Rebuilt the rehearsal app image from committed source
  `1b72362cfda36c5e9fcd44849bfe88d4050b3367`; local digest is
  `sha256:bea05921ee5741c76edc6c16a37371d990107f9f344fec4d8324dc68b630156d`.
- Restored the previously verified derived custom dump into a new disposable
  PostgreSQL 18/pgvector container. The committed image upgraded it from
  `s7h3k9m10057` to `u9e7b2a11059`; both durable tables and expected indexes
  matched source.
- Internal-only `api`, `coordinator`, `worker`, and `connector` role health and
  route isolation passed. The pause/drain ownership barrier completed through
  distributed mode with exactly one coordinator lease owner, then returned to
  embedded mode.
- PostgreSQL duplicate, hash-conflict, conversation-busy, API restart
  persistence, single-attempt claim, lease fencing, and recovery-required
  behavior passed. Deliberately invalid commands created no effect rows.
- Verification: backend focused suite 74 passed; frontend durable suite 7
  passed; the image build completed the production frontend/PWA build.
  Disposable containers and networks were removed.
- Production remains unchanged. P5 still requires fresh authorization, a new
  migration-window Prod backup/restore proof, read-only schema gate, controlled
  migration, role cutover, and canary. All durable flags remain off.

### 2026-09-19 - Complete isolated PostgreSQL rehearsal

- Docker Desktop was made available and a temporary `pgvector/pgvector:pg16`
  container was started on localhost port `5545` with rehearsal-only
  credentials. It was never connected to Prod and was removed after testing.
- Full Alembic `upgrade head` passed through `u9e7b2a11059`; PostgreSQL
  confirmed the `vector` extension, both durable-chat tables, all expected
  indexes, and head revision `u9e7b2a11059`.
- `u9e7b2a11059` downgrade to `t8d6f1a10058` removed only the effect ledger;
  re-upgrade restored it successfully.
- Real PostgreSQL adapter rehearsal passed acceptance duplicate, hash conflict,
  conversation busy, claim race, lease heartbeat/fencing, generated/
  committed/completed transitions, effect pending/enqueued/running/completed,
  and executor completion/recovery fencing. Temporary rows were deleted.
- Production status remains unchanged: no backup, migration, Zeabur setting,
  deployment, flag, commit, push, or user data was changed.

### 2026-09-19 - Complete durable recovery and frontend outbox slice

- P2-2 completed source-only: post-turn effect intents now have a durable
  `running` checkpoint. A worker reclaimed after entering that state is fenced
  into `recovery_required`; it is never blindly replayed because memory,
  emotion, promise, and schedule writes are not all individually idempotent.
- Committed-turn recovery now uses the stable post-turn queue idempotency key
  only. A pending or unknown enqueue outcome becomes an explicit
  `recovery_required` effect; it does not call the post-turn implementation
  directly a second time.
- The durable frontend client now preserves `acceptance_unknown` on transport
  failure, classifies explicit 4xx refusals as `needs_input`, retries status
  reads with bounded jitter/backoff, accepts an abort signal, records terminal
  outbox states, and removes completed records after canonical history refresh.
- `ChatPanel` now gates durable storage on a settled owner identity, keeps the
  composer text until IndexedDB save succeeds, holds the sending gate while a
  cross-device active turn is processing, and wakes durable synchronization on
  login, conversation changes, `online`, and visibility resume. The legacy SSE
  path remains the default because `VITE_DURABLE_CHAT_ENABLED` is still off.
- Verification: backend durable/recovery/post-turn suite 81 passed; chat and
  external-turn compatibility suite 86 passed; frontend durable suite 7
  passed; production frontend/PWA build passed with `TEMP`/`TMP` redirected to
  an allowed workspace temp directory; Python compileall and `git diff
  --check` passed.
- Migration verification: direct isolated SQLite execution of `t8d6f1a10058`
  and `u9e7b2a11059` upgrade/inspect/downgrade/re-upgrade passed. After Docker
  Desktop became available, a real PostgreSQL/pgvector rehearsal completed the
  full Alembic chain, new migration downgrade/re-upgrade, adapter claim race,
  lease fencing, effect lifecycle, and executor recovery checks. No production
  schema or deployment operation was attempted.
- Production status is unchanged: acceptance, worker, and frontend flags are
  off; no commit, push, Zeabur setting, migration, backup, or user data was
  changed.

### 2026-09-19 - Record durable same-space chat design and verify hosted version

- Added `SAME_SPACE_DURABLE_CHAT_IMPLEMENTATION_REFERENCE.md`: durable receipt,
  dedicated PostgreSQL foreground worklist, independent worker, client outbox,
  cross-device recovery, billing/effect boundaries, staged rollout/rollback,
  and 25 acceptance scenarios. This is a plan-only change; implementation has
  not started.
- Read-only Zeabur API metadata confirms the active app deployment is `RUNNING`
  at `8d4d827dd71367a8d40a901e6dbf81c151409261`, matching local and GitHub
  `local/customizations`. The deployment finished at
  `2026-09-16T15:00:15.014Z`; one `READY` pod is observed. Desired replicas were
  not confirmed because the API field returned null.
- Public health returned HTTP 200 with `status=ok` and DB overlay. The public
  system/version build fields are null, so deployment SHA evidence comes from
  Zeabur metadata. No production DB/Alembic query was run; schema revision
  remains unverified.
- The September 7 app-deployment pending note is historical and does not
  describe the current app deployment. No redeploy or migration was repeated.
- Files changed are documentation only; no application code, cloud settings,
  credentials, user data, commit, or push was changed by this work.
- Verification: design review, UTF-8/local-link/numbering/whitespace checks,
  and `git diff --check` passed. Product acceptance tests remain future work.

### 2026-09-19 - Start durable same-space chat P1-1

- User approved starting implementation from the durable-chat reference.
- Current source-only slice: durable command receipt contract and repository
  parity; no production endpoint is enabled until a foreground worker can
  execute accepted commands.
- Migration execution, cloud settings, deployment, commit, and push remain
  outside this slice.
- P1-1 source checkpoint completed: command contract, owner/client idempotency,
  canonical payload hash, active conversation admission, in-memory and
  SQLAlchemy adapters, ORM model, additive migration `t8d6f1a10058`, and
  ServiceContainer wiring. The production submission endpoint remains closed.
- Verification: focused P1-1 suite passed 11 tests; SQLite adapter smoke,
  compileall, `.venv` Alembic heads/history, and `git diff --check` passed.
- Follow-up: implement and test the short acceptance/status API, then add worker
  claim/lease before switching the frontend or running a production migration.
- P1-2 completed: added the dark-by-default `POST /api/v1/chat/turns` and
  owner-scoped durable status lookup. The route fixes the conversation target,
  requires `client_message_id`, and returns explicit duplicate, busy, and hash
  conflict outcomes. `YURALUME_DURABLE_CHAT_ACCEPTANCE_ENABLED` stays off until
  the foreground worker and migration are deployed; the existing UI is unchanged.
- Verification: P1-1/P1-2 tests passed (13), existing stage/stream focused tests
  passed (39), compileall and `git diff --check` passed. The stale stream-relay
  expectation was updated to assert the existing terminal error frame and lease
  release behavior; the combined focused run passed 59 tests.
- P2 preparation: added server-only `durable_turn_id` propagation so a future
  worker can bind the command ID to the non-stream ChatService turn record and
  billing interaction without changing legacy web payloads. Compatibility,
  billing, stage, and acceptance focused tests passed 54; serialization hides
  the server-only field.

### 2026-09-19 - Start durable chat P2-1 lifecycle

- P2-1 scope: add phase/attempt/lease/recovery fields and fenced command
  transitions. Expired processing work is recorded as `recovery_required` and
  is never blindly re-run; no provider or billing effect is retried by this
  slice.
- The acceptance flag remains disabled. No worker process, migration execution,
  deployment, or production data operation is performed here.

### 2026-09-08 - Preserve diagnostic token counters

- Status: pushed as `e0049ec` on `local/customizations`; fixes redaction that
  treated numeric `prompt_tokens` and `completion_tokens` fields as secrets.
- Verification: focused diagnostic and observability tests passed (18).

### 2026-09-08 - Complete bounded diagnostic sources

- Status: source implementation committed and pushed as `2eab10d` on
  `local/customizations`; Zeabur redeploy is pending.
- Export now includes an incident summary, source completeness status, bounded
  redacted application WARN/ERROR ring-buffer records, and metadata for objects
  referenced by the selected character. It does not read object bytes or claim
  to include Zeabur Pod lifecycle events.
- Verification: focused observability, app logging, and diagnostic buffer tests
  passed (18); Python compilation and `git diff --check` passed.
- Follow-up: after deployment, download one full bundle covering a real chat
  turn and verify `application_logs.jsonl`, `storage_metadata.json`, and the
  `diagnostic_completeness` block.

This is the durable, non-sensitive operating record for this personal
Yuralume self-host. Add new entries at the top after the work is verified.
Do not record API keys, connection strings, chat content, character data, or
database rows.

### 2026-09-07 - Push same-space turn recovery

- Status: source commit `15df8e6` pushed to `origin/local/customizations`.
- Deployment: not completed. This release adds migration
  `s7h3k9m10057_turn_lifecycle`; production rollout is gated on a fresh,
  verified PostgreSQL custom-format backup and one controlled Alembic run.
- Verification: Python compilation, focused frontend chat tests (70), i18n
  checks, and the main frontend production build passed. The local full suite
  has one unrelated Windows sandbox timeout in `uiImage.test.ts`.
- Blocker: Docker CLI/daemon is unavailable in this environment, so no local
  migration rehearsal or production compose verification was performed.

### 2026-09-06 - Recover interrupted web chat streams

- Status: source implementation committed and pushed; deployment pending.
- Fix: when the browser loses an SSE stream before the final `done` frame,
  the same-space chat panel briefly polls the persisted latest conversation and
  restores the assistant reply automatically when it has landed.
- Fix: non-credit streaming failures now end with an anonymous structured
  `stream_failed` frame, while provider exception details remain server-side.
- Compatibility: billing, conversation ownership, same-space semantics, and
  the existing refresh fallback are unchanged.
- Verification: frontend chat API tests passed (25 tests), the frontend main
  production bundle built successfully, Python compilation and `git diff
  --check` passed. The PWA sub-build was blocked by the workstation sandbox
  denying `C:\Users\high_` metadata access after the main bundle completed.
- Deployment: not performed; deploy only after reviewing this source change.

### 2026-09-06 - Recover proxy-aborted chat transports

- Status: source implementation committed and pushed; deployment pending.
- Fix: generic browser/network failures after the SSE conversation id is known
  now use the same bounded persisted-conversation recovery as a clean stream
  close, covering the observed approximately two-minute proxy cutoff.
- Git result: committed `81cbb7e` on `local/customizations` and pushed to the
  personal fork.
- Verification: focused chat API tests passed (25 tests), the frontend main
  production bundle built successfully, Python compilation and `git diff
  --check` passed. The PWA sub-build remains blocked by the workstation
  sandbox denying `C:\Users\high_` metadata access.
- Deployment: pending Zeabur's automatic redeploy from the pushed branch.

### 2026-09-05 - Adopt `local` moving image tag

- Status: completed.
- Decision: `local/customizations` publishes both the moving `local` tag and
  immutable `sha-<commit>` tags; `latest` remains reserved for `main`/`master`.
- Deployment boundary: after the first successful `local` publication is
  verified, the existing Zeabur `storage` service can switch image reference
  without changing its `storage-data` volume or `/data` mount.
- Git result: committed `bed2820 local: use local moving image tag` and pushed
  to `origin/local/customizations`; GitHub Actions completed successfully and
  published the moving `local` tag plus the immutable commit tag.
- Deployment workflow: Zeabur storage was manually changed to `:local` by the
  operator. Automatic restart remains optional and skipped without
  `ZEABUR_TOKEN`; no health check was run in this follow-up by request.

### 2026-09-04 - Deploy pinned streaming storage image on Zeabur

- Status: completed.
- Deployment: kept the existing `storage` service and changed only its image
  to `ghcr.io/highpepsi826/yuralume-core/storage-local:sha-347c951`; added
  `YURALUME_STORAGE_MAX_OBJECT_BYTES=2147483648` and restarted the service.
- Data safety: the existing `storage-data` volume remained mounted at `/data`.
  The `objects/` and `metadata/` trees were retained; no database schema, row,
  Telegram setting, storage key, service identity, or public port changed.
- Verification: Zeabur pulled the pinned image and started Uvicorn; repeated
  storage `/health` probes returned 200; storage, app, and PostgreSQL are
  `Running 1/1`; public `/health` returned `status=ok` with database overlay;
  a representative pre-existing character image was readable through the app
  proxy.
- Topology cleanup: after explicit confirmation and active-database/backup
  checks, the obsolete suspended `postgres` service and its `postgres-data`
  volume were deleted. Active `postgresql` was unaffected.
- Follow-up: measure and set explicit Pod resource requests/limits. Do not run
  a multi-GB production backup solely as a smoke test.

### 2026-09-04 - Stream large backup transfers within bounded memory

- Status: source implementation complete; Zeabur deployment pending.
- Type: local source stability repair for hosted backup export/import.
- Git result: implementation committed as `af31c37` on `local/customizations`;
  this progress entry is recorded separately.
- Fix: added an optional raw `put_stream` object-storage capability, a shared
  bounded file uploader, HTTP chunked request transport, and storage-service
  atomic temp-file ingestion with incremental size/SHA-256 accounting. CB2
  encrypted artifact uploads and CB3 staged uploads now use the capability and
  retain `put_bytes` compatibility for legacy adapters.
- Compatibility: `.lumebackup` bytes, encryption, restore semantics, and
  existing multipart/small-object uploads are unchanged. Storage's default
  object cap is aligned to the 2 GiB backup import cap; Zeabur should set
  `YURALUME_STORAGE_MAX_OBJECT_BYTES=2147483648` on the storage service.
- Data safety: no database schema, storage volume, user data, Telegram state,
  or migration was changed.
- Verification: 97 storage/variant/uploader tests, 100 storage-service/backup
  export/import tests, Python compilation, and `git diff --check` passed.
- Deployment: not performed. Docker CLI/daemon is unavailable on this
  workstation; publish both the app and `storage-local` images from the same
  reviewed revision before changing Zeabur services. Pod resource values for
  the upgraded 4 vCPU / 8 GB / 70 GB host remain pending dashboard review.
- Follow-up: commit/push source, publish pinned images, apply measured Pod
  requests/limits, deploy, and verify health, media, admin login, one replica,
  and one Telegram polling owner.

### 2026-09-04 - Expose pending-follow-ups admin tool

- Status: source implementation committed and verified; Zeabur deployment not
  performed.
- Type: narrow frontend admin-navigation visibility fix.
- Scope: pending follow-ups remains protected by the existing admin routes and
  is now visible in the admin sidebar, admin home, and direct route even when
  `KOKORO_DEBUG_UI_ENABLED` is false. Other developer-only panels remain behind
  the debug flag.
- Data safety: no database, storage, Telegram, scheduler, or live user data
  was changed. No migration is needed.
- Verification: focused frontend navigation tests passed 14; `vue-tsc -b`
  passed; Vite production build passed; `git diff --check` passed.
- Follow-up: the Zeabur memory request/limit and end-to-end backup streaming
  work are recorded in `PENDING_ZEABUR_STABILITY_AND_ADMIN_MENU.md` and remain
  deferred to a separately approved implementation/deployment pass.

# 2026-09-16 - AIRP honesty boundary source repair

- Clarified the composer and outcome-claim judge prompts so actions inside the
  shared roleplay world, including fictional game interaction and in-scene
  recordings, are not treated as real computer or external-system operations.
- Kept real attachments, web access, and persistent product-data claims bound
  to matching tool evidence.
- Verification: `tests/unit/prompt_sections/test_honesty_section.py` and
  `tests/unit/test_outcome_claim_judge.py` (55 passed); `tests/unit/prompt_golden`
  (85 passed); `git diff --check` passed.
- Deployment: not performed.

# 2026-09-16 - AIRP scheduled-promise boundary source repair

- Extended the AIRP roleplay boundary to scheduled-promise composition. A
  deferred in-world game, object, or recording scene now continues as fiction
  instead of requesting real hardware or files.
- Real attachment delivery, web access, external services, and product-data
  changes remain tied to tool evidence.
- Verification: scheduled-promise, dispatcher, and honesty-loop tests (93
  passed); prompt-loader tests (25 passed with an explicit writable pytest
  base directory); `git diff --check` passed.
- Deployment: not performed.

# 2026-09-16 - AIRP boundary coverage audit

- Audited all player-visible composition paths. The AIRP roleplay exception now
  covers chat honesty, scheduled promises, busy follow-ups, proactive messages,
  feed output via the shared role boundary, and tool-enabled compose passes.
- Post-turn promise extraction remains unchanged by design; explicit promises
  still enter the shared scheduled-promise path and are rendered with the
  repaired boundary.
- Verification: 200 focused tests passed; the broader affected set had 290
  passes. Four pre-existing schedule-planner tests remain outside this change
  (one undefined `operator_primary_language`, three unrelated planner
  assertions).
- Deployment: not performed.

# 2026-09-19 - Same-space durable chat lifecycle and run-once executor

- Status: source implementation extended; no migration execution, deployment,
  production DB operation, commit, or push performed.
- Added SQL/in-memory durable command lifecycle transitions with atomic claim,
  strict lease deadline fencing, heartbeat, retry upper bound, terminal
  completion, and lease-expiry `recovery_required` handling. Unknown provider
  or billing outcomes are never auto-replayed.
- Added `DurableChatCommandExecutor.run_once` plus a ChatService adapter that
  reconstructs the accepted payload, injects server-owned `durable_turn_id`,
  publishes preparing/model/commit phases, maps conversation busy to bounded
  retry, and maps unknown exceptions to recovery.
- Status API now exposes phase, attempt count, max attempts, and next attempt
  time for durable receipts. `YURALUME_DURABLE_CHAT_ACCEPTANCE_ENABLED` remains
  disabled; no frontend or process-role worker wiring is active.
- Verification: durable lifecycle, SQL smoke, executor, adapter, and API
  focused suite — 24 passed; compileall and `git diff --check` passed. The
  existing P1/P2 compatibility suites remain green from the preceding slice.
- Next: wire the executor into a dedicated worker process role, then add
  generated/effect checkpoints and isolated migration/worker rehearsal before
  enabling any production traffic.

# 2026-09-19 - Same-space durable worker loop and generated checkpoint

- Status: source implementation extended; no migration execution, deployment,
  production DB operation, commit, or push performed.
- Added generated snapshot JSON/hash and fenced `generated -> committed ->
  completed` transitions to the durable command repositories and ORM/migration.
  The ChatService adapter serializes the returned `ChatReplyResponse` as a
  canonical snapshot; provider/billing unknown failures still enter recovery.
- Added `DurableChatWorker` start/stop/run-once loop and wired it into the
  existing `worker` process role behind `YURALUME_DURABLE_CHAT_WORKER_ENABLED`
  (default false). Lease and poll seconds are explicit env overrides, and the
  role-aware `/health` probe reports a started-then-dead durable chat worker as
  unhealthy.
- Verification: durable lifecycle, SQL checkpoint, executor, adapter, worker
  loop, migration, API, and health focused suite — 43 passed; compileall and
  `git diff --check` passed. Existing chat/service compatibility remains to be
  rerun after this wiring slice.
- Verification detail: after stamping an isolated SQLite database at the
  existing parent `s7h3k9m10057`, the new migration upgraded to
  `t8d6f1a10058`, downgraded, and upgraded again successfully. A full-chain
  SQLite rehearsal remains unsupported because the pre-existing
  `h9b6e3a20005` migration executes PostgreSQL-only `CREATE EXTENSION vector`.
- Compatibility verification: app role/process, health, ChatService, and busy
  route regression suite — 107 passed; compileall and `git diff --check` passed.
- Next: define effect-specific idempotency/finalizer boundaries. Acceptance
  flag and durable worker opt-in remain closed in the deployed environment.

# 2026-09-19 - Same-space P2-2 durable execution seam and effect ledger

- Status: source implementation extended; no commit, push, production migration,
  deployment, or production DB operation performed.
- Added `DurableChatTurnAdapter` for the foreground worker. User and assistant
  message appends use stable `{turn_id}:user` / `{turn_id}:assistant` keys and
  record exact row IDs and positions on the command receipt.
- ChatService durable execution now passes `external_turn`; generated snapshots
  are checkpointed immediately after model/tool generation and before assistant
  append. A lease takeover in `generated` or `committed` state finalizes from
  durable data without another ChatService/model call.
- Added `chat_turn_effects` SQL/in-memory ledger and `u9e7b2a11059` migration.
  Post-turn intent is recorded before enqueue/inline processing; the worker
  marks it completed. A crash after assistant commit can rebuild the post-turn
  intent from command payload plus assistant anchor.
- Status route exposes exact message anchors and `post_turn_effect_state` when
  available. Acceptance and worker flags remain closed.
- Verification: durable/effect/SQL suites 33 passed; executor including
  generated and committed recovery 7 passed; external-chat and scene seam
  regression 40 passed; ChatService/health/acceptance regression 56 passed;
  post-turn/background queue regression 44 passed; compileall and diff checks
  passed. Isolated SQLite stamp at `s7h3k9m10057` upgraded through
  `t8d6f1a10058` and `u9e7b2a11059`, downgraded to `t8d6f1a10058`, and
  re-upgraded successfully.
- Next: add PostgreSQL isolation/concurrency rehearsal and frontend IndexedDB
  outbox/active-turn recovery. Keep all production flags closed until those
  rehearsals and manual operational checks are complete.

# 2026-09-19 - Same-space durable client outbox and cross-device lookup

- Status: source implementation extended; no commit, push, production migration,
  deployment, or production DB operation performed.
- Added frontend IndexedDB outbox with per-owner isolation, stable
  `client_message_id`, `saved_local` / `submitting` / `acceptance_unknown` /
  `accepted` states, memory fallback for SSR/private browsing, and a short
  request `DurableChatClient` that can resubmit or refresh the original receipt
  without changing the client ID.
- Added `GET /api/v1/conversations/{conversation_id}/active-turn`, owner-scoped
  active-turn lookup, status fields for phases/leases/message anchors/effect
  state, and a feature-flagged ChatPanel durable path. The existing SSE path
  remains the default because `VITE_DURABLE_CHAT_ENABLED` is unset.
- The feature-flagged path saves locally before submission, treats a lost ACK as
  `acceptance_unknown`, polls durable status, then reloads the authoritative
  conversation. Reopening a conversation probes the active turn so another
  device can display processing state without sharing browser memory.
- Verification: frontend durable outbox/client tests 4 passed; existing chat
  API/turn-isolation tests in the same run 74 passed; `vue-tsc -b` passed;
  backend durable/acceptance/effect tests 15 passed; ChatService/external-chat/
  post-turn regressions 72 passed; compileall and diff checks passed.
- Frontend production build compiled the application bundle but the PWA service
  worker step is blocked in this Windows sandbox by Node `22.9.0` being below
  Vite's `22.12+` requirement and `EPERM lstat C:\Users\high_`; rerun with the
  supported Node version and normal filesystem permissions before deployment.
- Next: PostgreSQL isolation/concurrency rehearsal and a review of the durable
  UI copy/UX under the flag. Keep acceptance and worker flags closed.
- PostgreSQL integration rehearsal was attempted with the repository's
  testcontainers suites; the relevant tests were skipped because Docker is not
  available in this environment. No production or remote database was touched.

# 2026-09-20 - Same-space durable Zeabur backup and process-role rehearsal

- Created and verified Zeabur PostgreSQL backup job `6aaeac60f5be144f77d6724f`;
  native archive restored into disposable PostgreSQL 18/pgvector, then a
  derived custom-format dump passed `pg_restore --list` and a second restore.
- Live Prod read-only schema gate returned Alembic `s7h3k9m10057`, pgvector
  `0.8.6`, and no durable chat tables. No Prod migration or flag change ran.
- Isolated `api`, `coordinator`, `worker`, and `connector` roles passed health,
  headless-route, pause/drain/distributed ownership, resource, restart, and
  durable acceptance/duplicate/status/worker recovery checks. Synthetic test
  data only; no real provider or connector call was used.
- Evidence: `deploy/zeabur/SAME_SPACE_DURABLE_CHAT_REHEARSAL_20260920.md`.
- Next: rebuild the rehearsal image from a committed SHA before any new Prod
  migration or role-cutover confirmation.

# 2026-09-20 - Same-space durable P5 role cutover and canary hold

- Status: Prod migration and process-role cutover completed from committed
  SHA `7c62126e7f35ce53daf52fd413defc87eb3a5c99`; durable acceptance canary
  intentionally held and backend acceptance rolled back to `false`.
- Fresh backup/restore evidence: Zeabur backup job `6aaf9445c42213bc3a0e5057`,
  native archive `same-space-durable-20260920-080817-prod-native.zip`, derived
  custom dump SHA-256
  `7DE4E9AFA4D8B9FCE6D70353E1F753C5238A266D9F3EC747CDFA41FE97227F37`.
- Schema: Prod advanced once from `s7h3k9m10057` through `t8d6f1a10058` to
  `u9e7b2a11059`; durable tables and required constraints/indexes were verified.
- Existing `app` service `6a983bc2573ada8b3bbe4938` was cut over to
  `YURALUME_PROCESS_ROLE=api`, `YURALUME_BACKGROUND_BACKEND=postgres`, and
  `YURALUME_REALTIME_BACKEND=postgres`; deployment
  `6aafb4bd342483d22ad8862d` for the recorded docs commit is `RUNNING`, and
  public `/health` returned 200.
- Dedicated services created from the same source/image: `coordinator`
  `6aafa78e477bfd0030146976`, `worker` `6aafa794477bfd0030146998`, and
  `connector` `6aafa79a477bfd00301469bc`. Their final docs-commit deployments
  were `6aafb4bf342483d22ad8862e`, `6aafb4c2342483d22ad8862f`, and
  `6aafb4c5342483d22ad88631`. All have no public domain and private
  `/health` returned 200. Coordinator logs show the scheduler/coordinator
  responsibility; worker logs show `durable chat worker started` only after
  `YURALUME_DURABLE_CHAT_WORKER_ENABLED=true` was set on the dedicated worker.
- Backend acceptance was enabled only for an unauthenticated smoke check
  (`401` as expected), then set back to `false`. Frontend
  `VITE_DURABLE_CHAT_ENABLED` was never enabled. A read-only search found no
  explicit Prod identity marked `canary`/`test`, so no durable command,
  message append, billing action, or effect was created; both durable tables
  remain empty.
- Follow-up: provide a dedicated authorized test account/character before
  temporarily enabling backend acceptance for the bounded canary. Keep the
  frontend flag off until receipt, duplicate, status, restart, append, and
  post-turn effect checks pass.

# 2026-09-20 - Same-space durable production backend canary

- Created the dedicated `Durable Chat Canary` character under the explicitly
  authorized test account. Proactive and feed activity are disabled; no
  existing project or character was modified or deleted.
- Temporarily enabled backend acceptance while the frontend durable flag
  remained off. Disabled the durable worker, submitted a command, repeated the
  exact `client_message_id`, and verified `202`, `duplicate=true`, the same
  `turn_id`, queued status, and active-turn lookup.
- Restarted the API while the worker remained off. The original queued command
  and active-turn lookup survived with the same IDs. Re-enabled and redeployed
  the dedicated worker; it claimed and completed that command without an API
  resubmission under a new ID.
- Completed three canary turns in one conversation. Turn IDs were
  `12dd1e80be62478abf12712f771f511b`,
  `d6134049800946f89dea8573248b374a`, and
  `11c71bdd366749f9a5503c17e7e70836`.
- Read-only SQL verified each turn has state/phase `completed`, attempt count
  `1`, lease generation `1`, no failure code, exactly one user append, exactly
  one assistant append, one turn record, and one `post_turn` effect in
  `completed` state with attempt count `1`. Conversation positions are
  contiguous `0` through `5`; all message and effect idempotency keys use the
  expected stable turn suffixes.
- Backend acceptance was set back to `false` after the canary. The dedicated
  worker remains enabled and the frontend `VITE_DURABLE_CHAT_ENABLED` flag
  remains off. Existing players therefore continue to use the legacy SSE path
  until a separate frontend rollout decision.

# 2026-09-20 - Multi-service diagnostic bundle design checkpoint

- Added `MULTI_SERVICE_DIAGNOSTIC_BUNDLE_IMPLEMENTATION_REFERENCE.md`.
- Confirmed the current diagnostic ZIP reads shared durable database sources,
  but its deployment block and WARN/ERROR ring buffer describe only the API
  process that generated the bundle. Dedicated coordinator, worker, and
  connector process-local state is not aggregated.
- Proposed a redacted PostgreSQL heartbeat/fleet snapshot, bounded durable
  queue/effect aggregates, coordinator lease evidence, UI coverage reporting,
  and D1-D5 implementation slices. Zeabur management credentials and platform
  mutations remain outside the application trust boundary.

# 2026-09-20 - Same-space durable frontend global cutover

- Enabled `YURALUME_DURABLE_CHAT_ACCEPTANCE_ENABLED=true` and the build-time
  `VITE_DURABLE_CHAT_ENABLED=true` on the production `app`; retained
  `YURALUME_DURABLE_CHAT_WORKER_ENABLED=true` only on the dedicated worker.
- The app deployment `6aafd36b342483d22ad892dc` from commit `8a9cdd2` reached
  `RUNNING`. Public `/health` returned 200. The coordinator, worker, and
  connector deployments `6aafd17f342483d22ad8924a`,
  `6aafd182342483d22ad8924c`, and `6aafd185342483d22ad8924e` were also
  `RUNNING` from the same commit.
- A cache-busted public fetch resolved `index-C2qOB9UN.js` and service-worker
  precache entry `StagePage-1OHIXzKQ.js` (298,069 bytes). The public StagePage
  chunk contains `chat/turns`, `active-turn`, `client_message_id`, and
  `acceptance_unknown`, proving the Vite build flag reached the served bundle.
- Post-cutover canary `p5-canary-20260920-04` produced turn
  `0a4a67665147456987d3216f69fe5014` and correctly took the existing busy-defer
  branch: one durable command and one user/brief-assistant append pair. That
  branch intentionally has no turn record or post-turn effect; the next test
  turn cancelled its pending follow-up.
- Full-turn canary `p5-canary-20260920-05` produced turn
  `dd29674eae6747ec838859804c399f82`. Initial and repeated submits both returned
  202; the repeat returned `duplicate=true` and the same turn ID. Final status,
  phase, and post-turn effect were `completed`; active-turn returned null.
  Read-only SQL verified one command, one user append, one assistant append,
  one turn record, and one completed post-turn effect. Attempt count, lease
  generation, and effect attempt count were all 1, with no failure/error.
- Per the operator decision, both labelled cutover canaries remain in the
  dedicated test conversation as durable production evidence. The rollout is
  now in the normal daily-cycle observation window; the legacy route remains
  available through a frontend rollback build.

# 2026-09-20 - Restore distributed background execution after role cutover

- Investigated the reported gap in proactive-attempt history, pending follow-up
  releases, and LumeGram posts after the dedicated services were introduced.
  Chat remained healthy because durable foreground chat has its own worker loop.
- Read-only production SQL showed no `background_execution_mode` row (therefore
  the default `embedded/epoch 0`), no coordinator lease, no background jobs,
  and no tick journal. Since `app` already ran as the `api` role, no process
  owned the embedded scheduler. The 20:43 proactive record was consistent with
  the API's manual evaluate endpoint, which also records `trigger=tick`; it did
  not prove automatic scheduling had resumed.
- Used the admin-gated transition API under the explicitly authorized test admin
  account to move `embedded/0 -> paused/1`, observe two separated zero-claimed
  drain samples, and enter `distributed/2`. The coordinator then acquired the
  sole `background-coordinator` lease and seeded both character job chains.
- The first worker claims exposed a second issue: the Zeabur hostname made the
  generated worker ID longer than `background_jobs.lease_owner VARCHAR(64)`, so
  every claim UPDATE rolled back with `StringDataRightTruncationError`. No job
  attempt or domain side effect committed during these failures.
- Updated coordinator and worker wiring to use the existing bounded runtime
  owner-ID helper, preserving the per-incarnation PID/UUID suffix while limiting
  the full value to 64 characters. Added a long-hostname regression test;
  background shadow wiring and execution backend suites passed 18 tests.
- Pushed hotfix commit `81a9dc8`. App, coordinator, worker, and connector
  deployments `6aafdeaa342483d22ad896b9`, `6aafdead342483d22ad896bd`,
  `6aafdeb0342483d22ad896be`, and `6aafdeb3342483d22ad896c1` all reached
  `RUNNING`. The new worker started without another owner-ID truncation error.
- Post-fix production evidence showed 23 completed jobs at the observation
  snapshot, attempt count 1 and no failed/dead jobs. Completed kinds included
  `proactive_evaluate`, `pending_follow_up_release`, `feed_compose`,
  `feed_comment_reply`, schedule upkeep, story timeout, peer knowledge, persona
  dream, and goal review. An automatic proactive evaluation produced `sent` at
  21:29:50 Asia/Hong_Kong.
- The overdue busy-defer release job completed with `not_released`: this is the
  expected busy/frozen re-gate, so the row remains queued and the reconciler
  re-enqueues it later. Two LumeGram `feed_compose` jobs completed without a new
  post because no eligible source was selected in those rounds; the execution
  chain itself is healthy.

# 2026-09-20 - Cutover ownership correctness fixes

- Split distributed container wiring so API roles receive the durable
  follow-up, post-turn, and deferred-video enqueue paths while coordinator-only
  reconcilers remain coordinator-owned. Added API wiring assertions.
- Extended `/health` liveness checks to connector polling, outbound delivery
  retry, and API realtime dispatcher loops, including compatibility with their
  existing `running`/task state surfaces.
- Made the coordinator provider-capable because it owns world-event RSS
  ingestion and curation; cloud env validation now requires its Gateway
  credentials. Dedicated connector boot now requires `DATABASE_URL` so leases,
  receipts, and delivery ledgers cannot silently become process-local.
- Added ownership guards to world-event manual triggers, distributed pending
  follow-up admin ticks, encounter manual ticks, and non-dry-run memory
  consolidation. Manual distributed work now queues or fails closed instead of
  racing worker-owned execution.
- Added `v1w2x3y40001` to widen queue, realtime outbox, and external delivery
  tenant columns from 64 to the authoritative 128 characters. Bounded pair-lease
  names and social worker owner IDs now remain valid for long imported IDs and
  hostnames.
- Updated the Zeabur role matrix/template so dedicated services explicitly set
  process, background, shadow, realtime, and durable-chat flags.
- Focused validation passed: 15 pair-lease tests, 28 health/wiring tests, 5
  world-event tests, 15 memory/consolidation tests, and 3 tenant migration
  tests. Full suite remains to be run before deployment.

# 2026-09-20 - Non-focused regression cleanup after cutover

- Fixed honesty-repair promise identity: repair rows no longer reuse the
  character-wide scheduled delivery slot, so separate conversations retain
  separate repairs while ordinary scheduled promises keep their dedupe window.
- Registered the new `chat_turn_commands` acceptance table in the character
  backup runtime boundary and stabilized the authenticated routing-preference
  test harness with explicit in-memory test storage.
- Fixed schedule planner regressions: invitation fallback now receives the
  operator language, same-day beats are all rendered, and gap-day plans remove
  premature future-event attendance and unconfirmed player co-presence.
- Made failed image-tool turns use the localized honest failure fallback even
  when the model's final hop falsely claims delivery; proactive relationship
  context now retains the cadence hint after cold start.
- Validation: targeted regression group `99 passed`; isolated full unit suite
  `48,407 passed, 13 failed`. The remaining 13 are known contract/environment
  gaps (legacy stream/probe expectations, missing external feature-manifest
  artifacts, a real-clock retry fixture, and the pre-migration FX1 assertion),
  with no test errors when using a writable pytest base directory.

# 2026-09-20 - Multi-service diagnostic bundle D1 heartbeat contract

- Added additive migration `w2k7m9n10060` for `runtime_process_heartbeats`.
  Rows identify one process incarnation and record build identity, bounded
  health/liveness flags, and allow-listed aggregate counters only. Database
  check constraints bound process roles and health states; stale rows remain
  available until retention pruning.
- Added the shared heartbeat contract, in-memory parity repository, and
  SQLAlchemy repository with idempotent upsert, list, get, and retention
  pruning operations. Unknown detail keys and oversized scalar values are
  rejected before persistence.
- D1 validation passed the heartbeat contract/repository/migration tests,
  the existing tenant-width and execution-mode migration tests, and
  `compileall`. No service publishers or production deployment were changed.

# 2026-09-21 - Multi-service diagnostic bundle D2 heartbeat publishers

- Added a best-effort runtime heartbeat publisher with one process-incarnation
  identity, immediate startup observation, periodic refresh, and graceful
  `stopping` observation. Repository failures are logged and never block the
  application lifecycle.
- Wired the publisher into the shared FastAPI lifespan and exposed the D1
  repository from the service container. Dedicated roles publish bounded
  liveness flags for durable acceptance, coordinator/worker loops, and
  connector runtime state; legacy `all`/`background` map to the D1-compatible
  `api`/`coordinator` diagnostic roles.
- Added lifecycle and publisher tests. Focused D2 validation passed 92 tests;
  `compileall` and diff checks remain part of the checkpoint verification.

# 2026-10-07 - AIRP image delivery scope repair (source only)

- Documented the approved image-only scope before implementation in
  `AIRP_IMAGE_DELIVERY_SCOPE_REFERENCE.md`; linked the earlier broad boundary
  reference as historical.
- Restricted shared outcome judging and new correction/repair instructions to
  completed real image attachment delivery. Removed broad search/web/product
  outcome checks and always-on browsing incapability wording; search tools,
  actual tool-result flow and character knowledge/memory guidance remain.
- Added explicit usable image counts and bounded recent dialogue to chat,
  proactive and scheduled/busy composer evidence. Non-image attachments cannot
  establish image delivery. Historical NSFW input uses safe context summaries
  without changing the original community compose inputs.
- Aligned the media-quality rubric with fictional/in-game photos and ordinary
  video/news discussion, retaining real media prompt quality checks.
- Verification: 703 integrated tests passed; 20 intentional prompt snapshots
  regenerated/reviewed; UTF-8/LF and diff checks passed. Independent review
  findings were fixed. No live provider call or production data change.
- Existing queued repairs and automatic image intent heuristics are unchanged.
  The user subsequently authorized commit/push on 2026-10-07; the existing
  Zeabur branch integration is expected to rebuild the app. Deployment
  completion is not asserted in this source checkpoint.
- The authorized checkpoint could not stage: automatic approval review failed
  twice with local proxy HTTP 404 for unavailable `gpt-5.6-luna`. Neither Git
  staging command executed; source remains uncommitted and unpushed.

# 2026-10-15 - build metadata read-status probe (source only)

- Added bounded, non-sensitive metadata-file status and byte count to version,
  heartbeat, lifecycle diagnostics, and diagnostic ZIP heartbeat projections.
- Missing, unreadable, oversized, malformed, and invalid-schema files remain
  fail-soft and are distinguishable without exposing paths or file contents.
- Verification: 15 build/version tests and 21 heartbeat/persistence/export tests
  passed. Not committed, pushed, or deployed.

# 2026-10-16 - provider video generation preview (source only)

- Added an explicit video capability-card generation action with editable
  prompt, cost confirmation, busy/error state, local playback, and MP4 download.
- Reuses runtime video adapters and matching saved credentials; draft settings
  and newly entered credentials take precedence. Test clips and synthetic
  characters are not persisted or published. Shallow connectivity tests remain
  unchanged. Admin and cloud-mode restrictions apply to the new endpoint.
- Verification: 95 focused Python tests, 22 frontend tests, Vue type checks,
  locale checks, production/PWA build, and diff checks passed. No real paid API
  call or live browser playback test. Hosted proxy timeout behavior is unverified.
- Not committed, pushed, or deployed. Implementation details are recorded in
  VIDEO_PROVIDER_GENERATION_TEST_REFERENCE.md.

# 2026-10-16 - model-compatible video controls and character album preview

- Added custom video size/duration controls. Blank preserves existing behavior;
  provider_default omits the parameter so a gateway can use model defaults.
  Explicit duration is validated before persistence; no automatic paid retry.
- Added Character > Memory album video trial, sharing LumeGram's character-aware
  provider resolution, visual style, portrait framing and runtime-state inputs.
  Shows available effective request settings and an editable scene; previews are
  playable/downloadable without album/feed publication or persistent media writes.
- Corrected provider test prompt textarea theme styling. Existing self-host
  rendering remains text-to-video, without album reference-frame conditioning.
- Verification: 114 provider/preview tests; 88 character-preview/feed/trigger tests
  (overlapping suites); request-control compatibility tests; 25 frontend tests;
  type/locale checks and production/PWA build passed. No paid API or live browser
  playback test, no migration, commit, push or deployment.
- Details: CHARACTER_VIDEO_PREVIEW_REFERENCE.md. Ignored test temp cleanup was
  blocked by approval-service reviewer model HTTP404; temporary files retained.

# 2026-10-16 - distinguish video defaults from placeholder text (source only)

- Replaced misleading video size/duration placeholders with explicit blank-field
  behavior and added per-field Use provider defaults buttons. The UI confirms
  when a field actually contains provider_default and will be omitted upstream.
- Existing saved settings and adapter defaults are unchanged. Screenshot suggests
  an empty size field; no live input value or upstream success was asserted.
- Verification: Vue type checks, locale checks, production/PWA build and diff
  checks passed. No paid API request, commit, push or deployment.

# 2026-10-19 - prompt customization release to OVHcloud

- Published `2947918` (`local: add bounded prompt customization`) and
  `c3ab6bb` (`local: document Coolify release workflow`) on
  `local/customizations`. Both GitHub Actions image-publication runs passed.
- Updated Coolify's four app-role services (`app`, `coordinator`, `worker`,
  `connector`) to immutable app digest
  `sha256:c3da3e296d13fcb4fe61e82c802492530f826806488be83c1215338747f7025c`.
  PostgreSQL and storage images/volumes were preserved. Protected before-change
  compose copies exist on the host and in Coolify's local storage.
- All six production services were healthy after deployment. Public health
  returned `status=ok`; the version endpoint reported build commit `c3ab6bb`.
  Recent role logs had no error lines and the enabled Telegram polling account
  count remained one. No schema migration or data operation was performed.

# 2026-10-19 - Prompt Studio release preparation

- Replaced additive preferences with direct editing of five style templates;
  all other registered templates are administrator-only with impact warnings.
- Admin defaults refresh in all four process roles every 10 seconds. Chat,
  feed, comment, storyboard and proactive paths apply owner-scoped style edits.
  Dynamic facts remain injected and template variables are validated.
- Release review fixed a missing tool-cycle binding and removed obsolete
  Zeabur restart automation. Unconfigured defaults reproduce original prompts.
- Verification: integrated suite 228 passed; consumer/golden suite 204 passed
  (overlap); frontend production/PWA build, compilation and diff checks pass.
- User authorized commit/push/publication and four-role Coolify rollout.
  Production rollout pending; no migration is needed.

## Prompt Studio production rollout verified

- Pushed source commit `e3ecc19abdc09e1ecb09d0fb29f9ea312b6b9f4e`.
  GitHub Actions `Publish container images` run `39161956226` succeeded for
  all four images. Pulled immutable app digest
  `sha256:c5499b1e90fca26bcc3cc54e09a8634e3db8a5a660181a49a26c531d5c693c8a`;
  OCI revision and public version both match the source commit.
- Backed up Coolify raw/generated compose and role image metadata inside its
  protected storage (`prompt-studio-before-e3ecc19.json`) and host compose
  (`docker-compose.before-prompt-studio-e3ecc19.yml`). Aligned raw/generated
  compose and application records, then recreated exactly app/coordinator/
  worker/connector. Coolify configuration hash synchronized after verification.
- All six services healthy. Support container IDs, mounts and runtime settings
  unchanged (application build metadata updated with the image). Schema remains
  `x3l8n0p10061`; no migration run. Provider settings still decrypt.
- Public health 200/status ok, authenticated admin identity 200, player catalog
  200 with five style templates, admin catalog 200 with 68 entries and warnings,
  all five style editors readable; unauthenticated admin request correctly 401.
  Representative existing image 200. Telegram enabled/polling lease counts 1/1,
  zero polling errors; four role recent logs had zero detected error lines.
- No paid generation or fresh user web/Telegram conversation was triggered.
  Existing Zeabur services were not restarted. Release accepted by operational
  checks; browser visual acceptance and player taste tuning remain user follow-up.

## Prompt Studio editing-label rollout verified

- Published `e62a77e` (`local: improve prompt studio editing labels`) through GitHub Actions run `39200050839`; four app roles use immutable digest `sha256:1c4b43e891b335daf0cfebfc6a94d9d6bef308e454d0940746fb8cc6fec2e346`.
- Admin editor is before the template chooser. Templates/categories display technical path followed by Chinese explanation in parentheses. Production version reports build commit `e62a77e`.
- Raw/generated Coolify Compose and application records were aligned and config hash synchronized. Host/Coolify backups use `e62a77e` suffixes. All six services healthy; PostgreSQL/storage IDs, mounts and settings unchanged. Health/auth/catalog/media/provider/schema and Telegram ownership checks passed; no migration or paid generation occurred.

## Prompt template Draft rollout verified (2026-10-19)

- Published `758c28191c22270f049ee6de5ba64ba59d17304f` (`local: add prompt template drafts`) through GitHub Actions run `39207302917`, which completed successfully at 06:07 UTC.
- Updated Coolify Compose so exactly `app`, `coordinator`, `worker`, and `connector` use immutable app digest `sha256:ace89a8d719585bf044b53ba1869d183466707f0b8922a903e3d304307254437`. PostgreSQL and storage retain their existing immutable images and persistent configuration.
- Coolify required a stack-wide redeploy to apply the saved Compose. User explicitly authorized it; all six services subsequently reported Running (healthy). Public health returned `status=ok`, and `/api/v1/system/version` reported the expected full source commit `758c28191c22270f049ee6de5ba64ba59d17304f`. No migration or production data operation occurred.

## Prompt Playground implementation (2026-10-19, local only)

- Added private Draft/effective chat comparison, read-only character listing,
  player/admin Prompt Studio links, and an in-memory result page. Selected
  character context is copied once and both prompts render before generation.
  No formal chat, post-turn, scheduler, memory writes, tools, media or connector
  paths are invoked. No Draft produces one call and a null Draft result.
- Verification: 101 backend tests and 3 frontend API tests passed; frontend
  typecheck/production/PWA build passed. Includes real in-memory-container
  fake-model calls with game/preference writes fenced. No paid model calls,
  database migration, production connections, commit, push or deployment.
- Details and first-release limits (fallback memory ranking, process-local
  limits and pending browser visual acceptance) are recorded in
  `PROMPT_PLAYGROUND_IMPLEMENTATION_REFERENCE.md`.

## 2026-10-19 — Prompt Playground publication

- User authorized commit, push and Coolify deployment. Scoped commit
  `45601abf7208d94b82dbcbbb4fd2d07b06daf3c5` pushed to `local/customizations`.
- GitHub Actions publication run `39215660557` is in progress. Production
  remains on prior digest `sha256:ace89a8d719585bf044b53ba1869d183466707f0b8922a903e3d304307254437`.
- Validation: 101 backend tests, 3 frontend API tests and production/PWA build
  passed. No schema migration or paid generation test. Other dirty work excluded.

### Prompt Playground deployed — 2026-10-19

- Commit `45601abf7208d94b82dbcbbb4fd2d07b06daf3c5`; GitHub Actions
  `39215660557` succeeded for all four image jobs.
- Updated exactly four app image references to immutable index digest
  `sha256:053543ef6b6b91d82f4788bc637ae9665df936e9f0ee3d91e63dc7c66131915b`.
  Exact replacement verified; PostgreSQL/storage images, volumes and role
  configuration preserved. Coolify stack Restart applied the saved configuration.
- All six resources healthy; configuration-not-applied indicator cleared.
  Public health status ok/db overlay, root HTTP 200, version commit matches
  `45601abf7208d94b82dbcbbb4fd2d07b06daf3c5`. Brief HTTP 503 during restart resolved.
  Playground character API unauthenticated HTTP 401; login page renders.
- No schema migration or paid model call. Browser lacked Yuralume login session;
  authenticated Playground visual acceptance, representative media and Telegram
  ownership checks remain unverified for this release. Coolify session remained
  authenticated. Screenshot: temp/playground-deployed-45601ab.jpg.

### Usability follow-up local verification — 2026-10-19

- Added player sidebar/admin navigation entries, scoped Draft preview/list,
  actual run template titles/source hashes and unused Draft labels. Trace is
  task-local and only includes nonempty rendered output retained in final text;
  it does not claim model attention. Non-template dynamic context is separate.
- Studio shows saved Draft count/list and publishes own collection in one
  validated merged effective map write. Admin confirmation lists impacts.
  Effective-map write and Draft cleanup use existing separate preference writes;
  this is not a database transaction across the two keys. No schema migration.
- Verification: 109 backend tests, 5 frontend API tests; Vue typecheck and
  production/PWA build passed. git diff --check passed. No paid calls.
- Browser visual acceptance not performed for this follow-up. Local changes
  only; no new commit, push or production deployment. Preserve unrelated edits.

### Prompt Playground visibility release deployed — 2026-10-19

- Commit `c9b3c155fe01c50b501bdee2981858b7db70831a`; GitHub Actions
  `39249105928` succeeded. Immutable application index digest:
  `sha256:1e6e60dc4e13c5cc89cb69de609a74d90565ddd1bacf1c9b4e15f9351cd8956d`.
- Replaced exactly four application role image references; PostgreSQL and
  storage images, volumes, secrets and configuration were preserved. Coolify
  restart completed with all six resources healthy.
- Public health returned `status=ok` with DB overlay; root returned HTTP 200;
  version endpoint reports commit `c9b3c155fe01c50b501bdee2981858b7db70831a`.
  Unauthenticated Playground endpoint returns HTTP 401. No migration or paid
  model call was run. Authenticated UI, representative media and Telegram
  ownership were not re-tested for this release.

### DH3 dialogue checkpoint enabled — 2026-10-21 (by Claude)

- Enabled `KOKORO_DIALOGUE_CHECKPOINT_ENABLED=true` with
  `WINDOW_MESSAGES=30`, `PROMPT_BUDGET_TOKENS=2400`,
  `BACKLOG_TRIGGER_TOKENS=400` on the `app`, `coordinator`, `worker` and
  `connector` roles, in both the on-disk compose and Coolify's stored copies.
- No source commit, no image change, no migration (the `dialogue_checkpoints`
  table already existed; Alembic remained at `x3l8n0p10061`), and no data write.
  PostgreSQL and storage images, volumes, secrets and mounts were untouched.
- Pre-change backup retained at
  `/data/coolify/services/lg4wotyohbnhgs5y2mlhwb5z/dh3-enable-backup-20261021.json`.
- Verified: all four roles carry the four variables, all six services healthy,
  public health returns `status=ok`. The feature only starts writing checkpoint
  rows after enough turns accumulate, so no behavioural confirmation yet.

### Chat transcript time anchors deployed — 2026-10-22 (by Claude)

- Commit `a4951f01b0857ddb6ce9a7c5627c7fba871a1ed1`; GitHub Actions
  `39643700531` succeeded. Immutable application index digest:
  `sha256:7187e024a43e294d9926fa55b64a695632ab8354bd7775a1040d29123323e2a2`.
- Replaced exactly the four application role image references; PostgreSQL and
  storage images, container IDs, volumes and mounts were preserved (verified).
  All six services healthy.
- Public health returned `status=ok`; build reports commit `a4951f0`; admin
  `/api/v1/auth/me` 200; 24 provider secrets decrypted; schema unchanged at
  `x3l8n0p10061`; Telegram still shows one enabled account with one active
  lease and no errors; representative media readable (1.9 MB). No migration.
- Previous release backups were renamed to `*.previous` (copies kept as
  `*.keep-c9b3c15`) so this release could write its own.

### Private NPC companions in chat prompt deployed — 2026-10-22 (by Claude)

- Commit `5372ae9365ece1b4c1990c6ce9502e0f0f683daf`; GitHub Actions
  `39648264446` succeeded. Immutable application index digest:
  `sha256:22c623fddb7b705e088eb984f474add8b8eaf0ae0a84f5bb0572f12b8edd5224`.
- New `companion_roster` prompt section renders `Character.companions` (name,
  role, brief profile, personality sketch, relationship snippet) between
  `peer_roster` and `character_profile`. Capped at 1200 characters, dropping
  whole trailing entries. Empty roster renders nothing.
- Replaced exactly the four application role image references; PostgreSQL and
  storage images, container IDs, volumes and mounts preserved. All six
  services healthy.
- Verified: build reports commit `5372ae9`, health `status=ok`, admin auth 200,
  24 provider secrets decrypted, schema still `x3l8n0p10061`, Telegram one
  enabled account / one active lease / no errors, representative media 1.9 MB.
  No migration and no data change.
- 5 new unit tests in `tests/unit/test_companion_roster_prompt.py`.

### I-09 session wrap-up — 2026-10-22 (by Claude)

- Session closed with two releases deployed (commits `a4951f0`, `5372ae9`)
  and one production configuration change (DH3 checkpoint enabled on
  2026-10-21). All three are live and verified on the hosted deployment.
- Remaining I-09 work is recorded in `IDEAS_BACKLOG.md` under I-09 progress
  (2026-10-22) and is not started: player name/gender injection, proactive
  message time anchoring, and session boundaries (I-15, deliberately parked).
- `dialogue_checkpoints` is still empty, which is expected until enough turns
  accumulate; the chain is unverified end to end until then.
- NPC roster: `_MAX_COMPANIONS` is 12 and the character Jc already holds 12,
  so the 糰子 companion entry cannot be added until the user prunes the list.
  No production data was written.

### Node 22.23.4 security base image — 2026-10-22 (by Claude)

- Trigger: Node.js 2026-10-21 security release (incl. CVE-2026-111497).
  PHP CVE-2026-109618/109619 not applicable (no PHP in the stack).
- Commit `f966a6d`: `docker/app/Dockerfile` (frontend build stage only) and
  `docker/whatsapp-sidecar/Dockerfile` pinned to
  `node:22.23.4-bookworm-slim@sha256:de170b39…f38d`.
- Actions `Publish container images` #58 succeeded; app image
  `ghcr.io/highpepsi826/yuralume-core/app@sha256:410ac03f…2169`.
- Coolify: app/coordinator/worker/connector set to that digest by the user
  and applied with "Pull latest and restart"; postgresql/storage digests
  unchanged. No migration.
- Verified: all six services Running (healthy); `/health` returns `status=ok`.
  Admin login and media read left to the user's manual check.

### Player gender learned / address evidence guard deployed — 2026-10-23 (by Claude)

- Commit `e9339a760d9fea47064cbf7965dea9c907e7dde3`; Actions
  `Publish container images` run `39815526105` succeeded. Immutable application
  digest `sha256:7575f0484d0b48ae4127f075b3dd5aa997312bc3faa26cbd32c33a3f3b451769`
  (tag `sha-e9339a7`).
- Root cause from bundle `3fd36fce…` (window 2026-10-19 23:00–23:30 HKT): the
  chat prompt carried no operator-gender fact and persona layer 1 had no gender
  key, so a character could only infer gender from context; the same turn's
  correction was stored as a rename to 「女朋友」. Full analysis and the B-lite
  decision are in `GENDER_AND_ADDRESS_SEPARATION_IMPLEMENTATION_REFERENCE.md`.
- Source: `gender` added as a learned layer-1 field requiring `operator_self`
  attribution (separate `_SELF_FACT_FIELD_KEYS`, `_IDENTITY_FIELD_KEYS`
  untouched); mirrored into the consolidator's independent whitelist; rendered
  in the prompt and the player-facing projection; label added to the persona
  panel and three locale bundles. Address changes now drop entries whose
  `source_text` is empty or not a verbatim substring of the player's message.
  No migration; no data write.
- Design/local review only; `/code-review` was not run, per the updated
  `CLAUDE.md`. Targeted suites passed (134); the full unit run's single failure
  (`test_fx1_hardening::test_the_tool_path_crashed_on_this_before_the_migration_too`)
  was confirmed pre-existing on a clean HEAD worktree.
- Coolify: the four application roles were set to the digest above and
  redeployed by the user; postgresql/storage unchanged. Verified: `/health`
  returns `status=ok`; `/api/v1/system/version` reports commit `e9339a7…` with
  `metadata_source=environment+image`.
- Still to confirm by the user: six services healthy, admin login, one Telegram
  polling owner, and that the persona panel shows 「性別」.
- Pending, not blocking: read-only check whether the 10/19 「女朋友」 rename is
  still live; any repair is a separate approved data write.

### Player pronoun setting / persona-write gate deployed — 2026-10-24 (by Claude)

- Commit `32090f1`: pronoun field writing the existing `OperatorProfile.pronouns`,
  Playground studio moved to the end of the 全域體驗偏好 group, post-turn address
  renames gated on `persona_enabled`, and a visible warning for an empty or
  multi-entry channel allowlist. Design and accepted scope:
  `PLAYER_IDENTITY_AND_SETTINGS_PLACEMENT_REFERENCE.md`.
- Root cause chain (bundle from 2026-10-19, plus read-only production SQL):
  the Telegram allowlist was empty, so `persona_safe_for_account` returned False,
  so every Telegram turn ran with `operator_persona_enabled=False`. The prompt
  correctly withheld the persona, the persona note and the resolved address, but
  the post-turn body loaded the operator unconditionally and committed a durable
  rename to 「女朋友」 anyway. Reads were gated; writes were not. The 10/19 row is
  still live in `operator_address_change_log`; no repair was performed.
- Source: no backend field work was needed — `pronouns` already reached the chat
  prompt through both `_render_operator_block` branches. The measurement that
  mattered was that no frontend component had ever sent it. `persona_safe_for_account`
  is unchanged; the allowlist gap is addressed in the UI, not by loosening the gate.
- Publication: Actions `Publish container images` run `39979390277` succeeded.
  Immutable application digest
  `sha256:290a84fa3c93eeb9381930cc6fdd914d3b2f303bdc8261d262b378b7d937e228`
  (tag `sha-32090f1`).
- Coolify: the four application roles were repointed to that digest via the
  service compose definition; the pre-change compose is backed up at
  `C:\Entertainment\yuralume\backups\coolify-compose-pre-32090f1-20261023.yml`.
  `postgresql` (`pgvector@sha256:2358fcba`) and `storage`
  (`storage-local@sha256:e92cd8b2`) images, volumes, secrets and environments
  were preserved. No migration.
- Verified: all six services Running (healthy); `/health` returns `status=ok`;
  `/api/v1/system/version` reports commit `32090f1…` with
  `metadata_source=environment+image`; one Telegram polling owner holds the
  lease; app/worker/connector logs show no traceback in the deploy window.
- Checks before release: targeted backend 53 passed, new frontend suites 24
  passed, `vue-tsc -b` clean. Full frontend suite has one pre-existing
  load-sensitive timeout (`tests/uiImage.test.ts`, reproduced on clean HEAD) and
  `check:i18n` reports three ja-JP leaves that all exist verbatim at HEAD.
- Still to confirm by the user: admin login, representative media read, and that
  the settings page shows the 代名詞 field at the top and the Playground at the
  bottom of the preferences group.
- Pending, not blocking: whether the 10/19 「女朋友」 seed should be corrected;
  that remains a separate approved data write.

### Collapsed-card allowlist warning deployed — 2026-10-24 (by Claude)

- Commit `968a1bd`; Actions `39995034252` succeeded; immutable application
  digest `sha256:55c1cf231e9da9f4ac25f6341cd101fce9c83580747122a4a3f4298e018b01b6`
  (tag `sha-968a1bd`).
- Why: the previous release put the allowlist persona warning only inside
  `account-detail`, which is gated by `v-if="expandedAccountId === account.id"`.
  A collapsed card therefore showed only 「啟用」 plus 「最近一次成功連線：N 秒前」 —
  the exact pair that made a 2026-08 migration which dropped the allowlist look
  configured. The owner's persona was silently withheld for two months because
  of it. Both warnings now also render between the summary row and the
  connection status, in a compact variant; the full explanation stays in the
  expanded block. Presentation only — no write path, gate, or account change.
- Coolify: the four application roles were repointed by the user to the digest
  above. `postgresql` (`pgvector@sha256:2358fcba`) and `storage`
  (`storage-local@sha256:e92cd8b2`) images, volumes, secrets and environments
  were preserved. No migration.
- Verified: all six services Running (healthy) on the expected images;
  `/health` returns `status=ok`; `/api/v1/system/version` reports commit
  `968a1bd…` with `metadata_source=environment+image`; app/worker/connector logs
  show no traceback in the deploy window.
- Checks before release: `channelAllowlistSurface` + `allowlistWarning` 16
  passed; `vue-tsc -b` clean; full frontend suite 2139 passed with the one
  pre-existing load-sensitive `tests/uiImage.test.ts` timeout; `check:i18n`
  unchanged on three pre-existing ja-JP leaves.
- Production state after this: the Telegram allowlist is `["7434175332"]`, so
  `persona_safe_for_account` now returns True and the persona, the persona note
  and the resolved address should reach Telegram turns again.

## 2026-11-21 — Architecture Atlas established (by Claude)

- Added `docs/atlas/` as a fourth document tier: a stable map of the code as it
  is now, distinct from root `*_REFERENCE.md` (one change's design) and from
  `FEATURE_MANUAL.md` (user-visible behavior). Atlas pages are never archived;
  they are updated in place.
- Pages: `README.md`, `INDEX.md`, `layers.md`, `invariants.md`, `change-map.md`,
  `glossary.md`, `domains/nsfw.md`, `flows/chat-turn.md`. The `change-map.md`
  scope was chosen from the last 90 days of commit heat (140 commits); that
  data selects the rows only and does not appear in the page bodies.
- Added `scripts/atlas_check.py` and `make atlas-check`. Every page carries
  YAML frontmatter with `verified_at_commit`, `verified_at`, `sources` and
  `symbols`; the checker verifies that every source path exists, every
  `path::Symbol` anchor resolves, the commit is reachable, and reports
  freshness at the 30/100-commit tiers. Standard library only.
- `AGENTS.md`: document lifecycle is now four tiers, a new "Architecture Atlas"
  section states the update obligation, and the per-task inventory step reads
  `docs/atlas/INDEX.md` before scanning `src/`.
- Verified: `atlas_check` → 8 pages, 0 errors, 0 warnings, exit 0. Negative
  test (missing source path + missing symbol) → 2 errors, exit 1.
- Inventory findings recorded in the atlas, not fixed: the clock guard
  currently fails with 61 unlisted violations and is absent from CI; the
  "exactly one Telegram polling owner" rule exists only as a per-account
  lease in code; no enforced dependency direction (`application ↔
  infrastructure` is bidirectional).
- Docs and tooling only. No application code, migration, data, image or
  Coolify change.

### NSFW 寫作方向（`intimacy_directive`）已發布 — 2026-11-21 (by Claude)

- Commit `055580b`；設計與驗收：`NSFW_INTIMACY_DIRECTION_REFERENCE.md`（I-30、F-14）。
- 問題：NSFW mode 只換路由與資料流，system prompt 與 NORMAL 逐位元組相同
  （`infrastructure/prompt/` 全目錄 `nsfw` 出現 0 次），所以輸出仍受同一份
  克制、循序漸進、有界線的角色扮演指令約束。唯一知道 NSFW 的 prompt 是事後
  記憶蒸餾，且方向是更保守（born-safe）。
- Source：新增 `sections/intimacy.py`（只在 `content_mode == "nsfw"` 渲染，
  位於 `turn_register` 之後、可快取前綴之下）；`content_mode` 由 `chat_service`
  既有的 prelude 傳入 `DefaultPromptContextBuilder` → `RailsContext`；
  `state_behavior` 的「互動界線」加 NSFW 變體（強勢／粗魯語氣不再算越界，
  保留侮辱人格與明確停止訊號；角色卡 `禁忌` 不變）；post-turn 記憶仍
  born-safe，但新增必須保留雙方已發生親密程度的事實。無 migration、無資料寫入。
- 驗收：targeted 250 passed；prompt golden 對既有 19 個快照零 diff，新增
  `nsfw_intimacy_directive` ↔ `normal_boundary_variant` 孿生案例；全套 unit
  唯一失敗 `test_fx1_hardening::test_the_tool_path_crashed_…` 為 Python 3.14
  既有問題，與本次無關。`atlas_check` 0 error／0 warning；`fork_delta_check` OK。
- 發布：Actions `Publish container images` run `44918660890` 成功；不可變 digest
  `sha256:9fca4c9b43a4d0d341d1e87912d68c1aafa7f176ab42bb444628c5cadd3078cd`
  （tag `sha-055580b`）。
- Coolify：`app`、`coordinator`、`worker`、`connector` 四角色改指上述 digest；
  改動前 compose 備份於
  `C:\Entertainment\yuralume\backups\coolify-compose-pre-055580b-20261121-raw.yml`
  （及的 `-generated.yml`）。`postgresql`、`storage` 映像、volumes、secrets
  均未變更。無 migration。
- 部署觀察：全堆疊重建後約 20 分鐘 `starting:unknown` 且 `/health` 503，
  期間 app／coordinator／worker 日誌停在「Waiting for application startup」；
  postgres 18.6 完成啟動後各角色依序轉為 healthy，最終六個服務全部
  `running:healthy`、`/health` 回 `status=ok`、`/api/v1/system/version`
  回報 commit `055580b…`。
- 未由本次驗證（需要帳密或主機存取）：admin 登入、代表性媒體讀取、
  Telegram polling 擁有者。SSH 22 在此執行環境被阻擋，未能做主機端檢查。

### NSFW 路由分流（結構性任務不跟隨 NSFW target）已發布 — 2026-11-22 (by Claude)

- Commit `6da0c57`；設計與驗收：`NSFW_ROUTING_CARVE_OUT_REFERENCE.md`（I-31、F-15）。
- 問題：NSFW 分支原本無條件生效，模式期間連排程規劃、story arc、feed 生成
  這些不讀對話原文、但需要穩定結構化輸出的任務也全部改用本地模型。
- Source：`NsfwModeTarget.structural_features` allowlist（空值 = 與舊行為完全
  相同）；`_nsfw_target_for` 單一判斷點套用在四個 NSFW 分支；前端新增勾選群組
  與「套用建議組合」，三語系同步。
- 安全修正（本次最關鍵）：`content_tolerance_for_llm_provider` 只要
  `content_mode` 是 NSFW 就回 community，不論 provider。分流後若某 feature
  解析到 frontier 模型，會拿到未清洗的露骨原文。新增
  `content_tolerance_for_route`，改由「這一呼叫實際路由到誰」決定；舊函式與其
  20+ 呼叫端未變更。
- 首批 allowlist 為 11 項（排程 2、劇情弧 5、feed 2、記憶／目標 2）。翻譯類、
  場景寫作、判斷類、圖片生成列為灰區，預設不放行，待實測其真實輸入後再評估。
- 驗收：後端 targeted 261 passed（含 T1–T5、T7）、前端
  `nsfwStructuralFeatures` 5 passed；`atlas_check` 0 error／0 warning；
  `fork_delta_check` OK。全套 unit 的既有失敗在 clean HEAD 上同樣重現，與本次無關。
- 發布：Actions `Publish container images` run `44925254306` 成功；不可變 digest
  `sha256:1bcaac27feafed773267f61bc9f9206f668d74c360628f8c61c9c9841e332be6`
  （tag `sha-6da0c57`）。改動前 compose 備份於
  `C:\Entertainment\yuralume\backups\coolify-compose-pre-6da0c57-20261122-raw.yml`
  及 `-generated.yml`。`postgresql`、`storage` 映像、volumes、secrets 未變更。
- Coolify：四角色改指上述 digest 並部署；全堆疊重建期間 `/health` 短暫 503
  （postgres 一併重建，屬預期），最終六個服務全部 `running:healthy`、
  `/health` 回 `status=ok`、`/api/v1/system/version` 回報 commit `6da0c57…`。
- 未由本次驗證（需帳密或主機存取）：admin 登入、代表性媒體讀取、
  Telegram polling 擁有者。SSH 22 在此執行環境被阻擋。

## 2026-11-22 — I-21 第一期：互動中不被行程切換打斷 (by Claude)

- 設計：`ONGOING_INTERACTION_HOLD_REFERENCE.md`（owner 批准，含 §4.1 修訂）。
  由訊息時間戳推導 15 分鐘自動過期的「互動中」狀態；同場回合不進忙碌延後；
  忙碌判斷器收到「對話狀態」；行程 prompt 段在互動期間以對話為準。
  無 migration、無資料寫入、無前端改動。
- Source commit `2aa978a`。主 session 讀 diff 並重跑相關測試 346 passed；既有
  golden prompt 無變動；`atlas_check` 0／0；`fork_delta_check` OK。
- 發布：Actions run `44997248724` 成功；不可變 digest
  `sha256:59d968fb4bb93eba7c77ba6c2d2542a2eaf0c253eb05087c45849d1ec60de8fd`
  （tag `sha-2aa978a`）。改動前 compose 備份於
  `C:\Entertainment\yuralumeackups\coolify-compose-pre-2aa978a-20261122-152058.yml`。
  `postgresql`、`storage` 映像、volumes、secrets 未變更。
- Coolify：四角色改指上述 digest 並部署；約 4 分鐘後六個服務全部
  `running:healthy`、`/health` 回 `status=ok`、`/api/v1/system/version` 回報
  commit `2aa978a`。部署前 `connector` 曾短暫回報 unhealthy 並自行恢復
  （日誌中健康檢查持續 200、無錯誤）。
- 未由本次驗證：admin 登入、代表性媒體讀取、Telegram polling 擁有者（需帳密
  或主機存取）；新 prompt 在真實模型下的實際表現，待 owner 試玩。
- 同日另有文件變更：atlas `flows/chat-turn.md` 新增「行程如何影響一個回合」；
  `AGENTS.md` 新增「Investigation findings」規則。

## 2026-11-22 — I-21 第二期 Part B：聊天 prompt 顯示共同活動 (by Claude)

- 設計：`ONGOING_INTERACTION_WRITEBACK_REFERENCE.md` §4.2（owner 批准，含互動中
  措辭的修訂）。當前活動是玩家已答應的共同活動時，行程 prompt 段多一行說明。
  無 migration、無資料寫入、無前端改動。
- Source commit `a37af30`。主 session 讀 diff 並重跑相關測試通過；既有 golden
  prompt 無變動；`atlas_check` 0／0；`fork_delta_check` OK。
- 發布：Actions run `45000527216` 成功；不可變 digest
  `sha256:b81343f177e417dd52f3fbf4d831ad8a5657dbc15a42ee185008595761e97908`
  （tag `sha-a37af30`）。改動前 compose 備份於
  `C:\Entertainment\yuralumeackups\coolify-compose-pre-a37af30-20261122-160450.yml`。
  `postgresql`、`storage` 映像、volumes、secrets 未變更。
- Coolify：四角色改指上述 digest 並部署；六個服務全部 `running:healthy`、
  `/health` 回 `status=ok`、`/api/v1/system/version` 回報 commit `a37af30`；
  四個應用角色重啟後日誌無錯誤。
- 未由本次驗證：admin 登入、代表性媒體讀取、Telegram polling 擁有者；新 prompt
  在真實模型下的表現，待 owner 試玩。Part A 與行程表標記尚在實作。

## 2026-11-22 — I-21 第二期 Part A 與行程表標記 (by Claude)

- 設計：`ONGOING_INTERACTION_WRITEBACK_REFERENCE.md` §4.1、§4.2b（owner 批准；
  owner 於部署前另行明確同意此發布，因為它會讓系統更常寫入今日行程）。
  互動跨越行程邊界時，post-turn 處理器收到明確的事實與提問，經既有的
  `schedule_adjustments` 路徑寫回行程；行程表對玩家已答應的共同活動顯示
  「和你一起」。無 migration、無 persistence 變更。
- Source commit `53ab447`（實作）＋ `cc96f6b`（僅 checkpoint 文件）。`53ab447` 的
  映像發布被後一次 push 取消，實際部署的是 `cc96f6b`，程式碼相同。
- 主 session 審查：讀完整 source diff；後端相關測試 509 passed；`vue-tsc` 乾淨；
  新前端測試 6 passed；`atlas_check` 0／0；`fork_delta_check` OK。
  `check:i18n` 的 catalog 檢查回報三個 ja-JP 鍵與 zh-TW 相同，非本次改動
  （自 `2aa978a` 起語系檔只多三行 `withYou`；未在舊版本上實跑驗證）。
  `tests/uiImage.test.ts` 在全套平行執行時超時，單獨執行 47／47 通過兩次。
- 發布：Actions run `45002762051` 成功；不可變 digest
  `sha256:c02d425b2951220a8b29d4e44a618edb3161a4ca2850bff52c4062f5fbd9f79c`
  （tag `sha-cc96f6b`）。改動前 compose 備份於
  `C:\Entertainment\yuralume\backups\coolify-compose-pre-cc96f6b-20261122-163415.yml`。
  `postgresql`、`storage` 映像、volumes、secrets 未變更。
- Coolify：四角色改指上述 digest 並部署；六個服務全部 `running:healthy`、
  `/health` 回 `status=ok`、`/api/v1/system/version` 回報 commit `cc96f6b`；
  四個應用角色重啟後日誌無錯誤。
- 未由本次驗證：admin 登入、代表性媒體讀取、Telegram polling 擁有者；真實模型
  是否照指示改寫行程；行程表新標記在瀏覽器中的實際顯示。待 owner 試玩。

## 2026-11-22 — I-19 約定訊息跟上對話：發布 (by Claude)

- Source commit `106bf4e`（`local/customizations`）。設計：
  `PROMISE_DURING_CONVERSATION_REFERENCE.md`。無 migration、無資料操作。
- 內容：post-turn 看得到未發的約定並可判為已履行／取消／改期；約定到期時對話
  進行中則不放行，改由聊天 prompt 帶入或對話結束後補發；post-turn 的 `remove`
  可指向未來日子的活動。另記錄 PF-10 與「動到 atlas 的回合要在結尾回報」規則。
- 檢查：約定、post-turn、prompt builder、行程、回合復原相關套件 669 passed。
  `tests/unit` 全套有 22 個失敗，實作代理在乾淨的 HEAD worktree 上重現同樣 22
  個（外部檔案缺失、編碼、一個主動訊息冷啟動測試），與本次改動無關；主 session
  只重跑並確認了其中 `test_feature_key_manifest`、`test_proactive_dispatcher`
  的失敗原因。`atlas_check` 0 error；`fork_delta_check` OK。
- 發布：Actions run `45027075771` 成功；不可變 digest
  `sha256:2b6eff914d737c848a3cf35355dcc1e7cf85a73beb05aa0aa0409c74a2344e31`
  （tag `sha-106bf4e`）。改動前 compose 備份於
  `C:\Entertainment\yuralumeackups\coolify-compose-pre-106bf4e-20261122-2128.yml`。
  `postgresql`、`storage` 映像、volumes、secrets 未變更。
- Coolify：四角色改指上述 digest 並部署；六個服務全部 `running:healthy`、
  `/health` 回 `status=ok`、`/api/v1/system/version` 回報 commit `106bf4e`；
  四個應用角色重啟後日誌無錯誤。
- 未由本次驗證：admin 登入、代表性媒體讀取、Telegram polling 擁有者；真實模型
  是否照指示判定約定與改寫行程；託管佇列中改期後的 release job。待 owner 試玩。

## 2026-11-29 — PF-16 口頭封鎖、建議制主動訊息與玩家聯絡設定 (by Claude)

- Source：`local/customizations` 本回合 commit；設計：
  `CHARACTER_CONTACT_BOUNDARY_POLICY_REFERENCE.md`。**新增 migration
  `p16c0n7act10062`，尚未部署。**
- 內容：footer 最高原則拆成兩條；post-turn 禁止自我封口與氣話固化；判斷層
  `hold_reason`、口頭封鎖與訊號年齡；無動機 skip 補 12 小時重評；聯絡欠帳、
  carry-over、玩家安靜時段、追求強度、最長沉默。
- 檢查：`tests/unit -k "register or prompt or intent or proactive"` 2546 passed，
  5 個既有失敗（cold-start ×2、backup registry、feed composer、chat footer
  language）；24 個 golden 重生且 diff 只含預期變更；`vue-tsc`、`vite build`、
  `vitest`（1 個既有 flaky 單獨重跑通過）；`atlas_check` 0 error；
  `fork_delta_check` 0 missing anchor。
- 部署：未部署。新 migration 需先做 PostgreSQL 備份、確認 Coolify 六服務、
  取得 owner 明確同意；之後再更新四個應用角色並做健康／登入／媒體／
  Telegram polling 檢查。

## 2026-11-29 — PF-16 補完 §14.4 關係衝突姿態 (by Claude)

- Source：`local/customizations` 本回合 commit；設計：
  `CHARACTER_CONTACT_BOUNDARY_POLICY_REFERENCE.md` §14.4／§15.11。
- 內容：新增角色欄位 `conflict_response_style`（auto／soothe／assertive／
  cool），角色卡 `CharacterCardProfile` 可帶預設；聊天 prompt 的每個語域
  分支都帶入「關係衝突時的行為」，挽留模板與 footer 同步改成服從它；
  主動訊息判斷層與組稿層也讀同一個值。玩家 UI 新增「關係衝突時的角色反應」。
  新增 migration `p16c0n7act10063`。
- 檢查：`tests/unit -k "register or prompt or intent or proactive or conflict or
  character_proactive"` 2589 passed，5 個既有失敗（cold-start ×2、backup
  registry、feed composer、chat footer language）；24 個 golden 重生且 diff
  只含預期變更；`vue-tsc`、`vite build`、`vitest`（1 個既有 flaky 單獨重跑
  通過）；`atlas_check` 0 error；`fork_delta_check` 0 missing anchor；
  `alembic heads` 只有 `p16c0n7act10063`。
- 部署：未部署。`p16c0n7act10062` 與 `p16c0n7act10063` 需先做 PostgreSQL
  備份、確認 Coolify 六服務、取得 owner 明確同意，再更新四個應用角色。

## 2026-11-29 — PF-16 部署與 migrations (by Claude)

- Source `2a17997`；immutable digest
  `sha256:b330228e4d514d5c61ba0fd3ddc09673a7158b09201bb3b0566adac471c75103`；
  Coolify 只更新 `app`、`coordinator`、`worker`、`connector`，postgresql／
  storage 映像、volumes、secrets 未變更。
- 部署前備份：`C:\Entertainment\yuralume\backups\pre-pf16-2a17997.dump`
  （273,237,032 bytes，SHA256 `3917e0d4...`）；主機
  `/home/ubuntu/pre-pf16-2a17997.dump`；`pg_restore -l` 677 TOC entries。
- Migrations `p16c0n7act10062`、`p16c0n7act10063` 已套用；Alembic head
  `p16c0n7act10063`；四個新欄位存在。
- 驗證：六服務 `running:healthy`、`/health` 200、version commit `2a17997`、
  代表性媒體 200、未授權 characters 401、Telegram 1 enabled／1 polling
  lease／0 errors；四個 app 角色在 migration 後重啟且日誌 0 錯誤。
- 待 owner：admin login、Telegram round trip。
- 主機：production IP 改為 `57.129.175.76`；舊 `54.39.231.18` 已 retired、
  不再可達；deploy key 已重新加入 `/home/ubuntu/.ssh/authorized_keys`。
- 待修：`yuralume-postgresql-backup.service` 在 03:30 失敗；本次用人工 dump。
  修好前，每日自動備份不可依賴。

## 2026-11-29 — 修復每日 PostgreSQL 自動備份 (by Claude)

- 原因：03:30 時 postgres 容器不在運行，舊腳本 `docker exec` 直接失敗。
- 修法：`/usr/local/sbin/yuralume-postgresql-backup` 改為等待容器最多 15 分鐘、
  `pg_dump` 失敗重試 3 次；舊版保留為 `.bak-20261129`。來源模板同步更新：
  `deployment/ovh-yuralume/backup-postgresql.py`。
- 驗證：手動 `systemctl start` 成功，產生
  `yuralume-20261129T074416960866Z.dump`（273,258,283 bytes，SHA256
  `12906024...`，retained 7）；manifest 與 `pg_restore --list` 驗證通過；
  `wait_for_container` 對運行中與缺失容器都測過。

## 2026-11-29 — PF-16 收緊聯絡欠帳門檻 (by Claude)

- Owner 定案：24 小時沉默已是玩家考慮棄遊的極限，門檻改為
  gentle 24h／standard 12h／intense 6h（原 36／24／12）。
- 新增 `effective_threshold_hours(character)`：以上述門檻與玩家的
  `proactive_max_silence_hours` 取較大值，讓「最長沉默」承諾優先。
- §6 的「一天最多一次」改由追求強度門檻與每日上限共同決定。
- 檢查：`test_proactive_contact_debt` 等四檔 87 passed；`atlas_check` 0 error；
  `fork_delta_check` OK。無 migration。
- 部署：source `a57babe`，immutable digest
  `sha256:91563833f5548d38a4d1e2d9d3fa272218c79f81d4263294fff58d2815c205ac`。
  部署前 compose 備份於 `C:\Entertainment\yuralume\backups\coolify-compose-pre-a57babe.yml`。
- 事故與處置：Coolify deploy 把六個容器都停在 `Created`、舊 connector 獨自運行，
  公網 `/health` 回 503。處置：停掉舊 connector，依序 `docker start`
  postgresql/storage → app → coordinator/worker/connector；六服務轉 healthy，
  `/health` 200。**沒有回滾、沒有動資料**。
- 驗證：version commit `a57babe`、Alembic head `p16c0n7act10063`、四個角色
  錯誤 0、Telegram 1 enabled／1 lease／0 errors、媒體 200、未授權 401。

## 2026-11-29 — PF-17 分流訊息只算一則 (by Claude)

- 問題：一次組稿會送到每個通道，合併後的對話時間軸因此有兩筆相同 assistant
  訊息；判斷層讀成「近半小時連續兩則相同道歉」而拒絕下一次開口。DB 只有一筆
  `proactive_attempt` `sent`，玩家實際只收到一則。
- 修法：`_collapse_fanout_duplicates` 在 sanitize 後把「內容相同、時間相差
  ≤10 分鐘的 assistant 行」收成最早一筆；玩家訊息不套用。
- Source `26ee8e0`；digest
  `sha256:38bc1c56a8ad349f6df48df841fda8949b0006e4dcee6b134ed5eec75a17028b`。
  部署前 compose 備份 `C:\Entertainment\yuralume\backups\coolify-compose-pre-26ee8e0.yml`。
- 部署再次遇到 Coolify 把六個容器停在 `Created`（公網 503）；同樣以停舊
  connector、依序 `docker start` 恢復，六服務 healthy、`/health` 200、
  version commit `26ee8e0`。

## 2026-12-03 Antigravity 加入協作（by Antigravity）

- 新增 `GEMINI.md` 與 `.agents/agents/`（`scanner`、`implementer`，Sonnet）；
  `AGENTS.md`、`CLAUDE.md` 加入 `(by Antigravity)` 標記；`FORK_DELTA.md` F-12、
  `docs/atlas/invariants.md` §2 同步。
- I-34 Vertex AI 擱置（`parked`）。
- 僅文件變更，無 source／映像／Coolify 部署。`atlas_check` 0 error、
  `fork_delta_check` OK。


# 2026-12-06 - ComfyUI Workflow（自架）通用生圖 Provider 上線 (F-20) (by Antigravity)

- Source commit: `3e8ac31` (`local: add generic ComfyUI Workflow self-hosted image provider (F-20)`) on `local/customizations`.
- Published immutable image: `ghcr.io/highpepsi826/yuralume-core/app@sha256:b2653f2a4f13ddc87fb6954b6d3a5d906e6770606b9f9c86706540c2146e84fd`.
- Changes: Added `comfyui_workflow` (`ComfyUI Workflow（自架）`) image provider in Admin Provider Settings with inline API-format Workflow JSON, declarative Bindings JSON + `/api/v1/system/comfyui/detect-bindings` auto-detection, text-to-image & image-to-image reference image upload (`/upload/image` + unused `LoadImage` pruning), static + dynamic LoRA (`LoraLoader`/`LoraLoaderModelOnly`), encrypted Bearer + custom header auth, `/history/{id}` → `/api/jobs/{id}` auto-fallback, and `429` retry. Zero DB migration; all image surfaces (chat, LumeGram, portrait, scene) supported via `ImageProfileRegistry`.
- Checks: `tests/unit/test_comfyui_workflow_provider.py` 7/7 passed; regression suite 170 passed (2 pre-existing OpenAI LLM probe failures unrelated); frontend `npx vue-tsc -b` + `npx vite build` passed; `atlas_check.py` 0 error; `fork_delta_check.py` OK.
- Production deployment: Updated Coolify `yuralume` (`lg4wotyohbnhgs5y2mlhwb5z`) four app roles (`app`, `coordinator`, `worker`, `connector`) to the new digest (`postgresql` and `storage` untouched); `/health` 3x 200 `ok`, `/api/v1/system/version` reports `3e8ac314...`, unauthorized `/api/v1/characters` returns `401`.
