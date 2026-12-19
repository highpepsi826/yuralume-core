---
doc: index
tier: atlas
verified_at_commit: 3fc5836
verified_at: 2026-11-21
sources:
  - src/kokoro_link
  - docs/atlas
symbols:
  - src/kokoro_link/api/app.py::create_app
  - src/kokoro_link/bootstrap/container.py::build_container
---

# Index

一頁全貌。要細節請進對應頁面。

## 全貌

```mermaid
flowchart LR
    FE["frontend/<br/>Vue 3 + Vite"] --> API
    API["api/<br/>72 route 檔<br/>app.py 集中註冊"] --> APP
    API -.->|"53 處<br/>繞過 DI"| INF
    APP["application/<br/>253 個 service<br/>+ dto"] --> DOM
    APP --> CON
    APP ==>|"153 處<br/>重耦合"| INF
    INF["infrastructure/<br/>483 個適配器"] -.->|"97 處<br/>反向"| APP
    INF --> CON
    INF --> DOM
    DOM["domain/<br/>55 entity<br/>99 檔"] -.->|"4 檔<br/>反向"| CON
    CON["contracts/<br/>189 個 Port"] -.->|"4 檔<br/>反向"| APP
    BOOT["bootstrap/<br/>container.py 7,112 行"] --> APP
    BOOT --> INF
    CLI["cli/"] --> APP
    OUT["llm_output/<br/>標準庫 only"]
```

實線是主要方向，虛線是實際存在但不該擴大的反向邊。完整證據見
[layers.md](layers.md)。

## 分層速查

| 我要 | 去哪 | 說明 |
|---|---|---|
| 找改動落點 | [change-map.md](change-map.md) | 12 條最常改動路徑 |
| 確認不能破的規則 | [invariants.md](invariants.md) | HARD / CONVENTION / BROKEN |
| 判斷該放哪一層 | [layers.md](layers.md) | 12 個套件職責 + 實際依賴 |
| 查專案詞彙 | [glossary.md](glossary.md) | 實體與概念的實際名稱 |
| 知道 Atlas 怎麼維護 | [README.md](README.md) | 慣例與 staleness 機制 |

## 領域

| 領域 | 頁面 | 狀態 |
|---|---|---|
| 聊天回合 / 路由 | `domains/chat.md`, `domains/routing.md` | **待寫**（change-map #1、#9 已涵蓋大部分） |
| Prompt 組裝 | `domains/prompt.md` | **待寫**（change-map #2、#3） |
| NSFW / 內容流 | [domains/nsfw.md](domains/nsfw.md) | ✅ |
| 排程與主動訊息 | `domains/scheduling.md` | **待寫**（change-map #4、#5、#6；行程與聊天回合的交互見 `flows/chat-turn.md`） |
| 記憶 | `domains/memory.md` | **待寫** |
| 角色與人物 | `domains/character.md` | **待寫** |
| 媒體生成 | `domains/media.md` | **待寫** |
| 可觀測性 | `domains/admin.md` | **待寫**（change-map #10、#12） |

領域頁刻意不齊。只有真正被動到、且 change-map 一列不足時才開新頁——
寧可少而準，不要多而腐。

## 流程

| 流程 | 頁面 | 狀態 |
|---|---|---|
| 聊天回合 | [flows/chat-turn.md](flows/chat-turn.md) | ✅（含「行程如何影響一個回合」：忙碌延後、行程 prompt 段、post-turn 改寫行程、約定訊息的交互） |
| 主動訊息 | [flows/proactive-message.md](flows/proactive-message.md) | ✅（判斷層看得到什麼、為何「玩家說不再聯絡」會讓角色永不開口） |

## 現有 reference 歸屬對照

根目錄 `*_REFERENCE.md` 是**單一改動**的設計文件，不是常駐地圖。下表說明每一份
目前對應到哪個領域，以及它的狀態——避免從舊文件讀到已失效的設計。

| Reference | 領域 | 狀態（2026-11-21） | Atlas 對應 |
|---|---|---|---|
| `AIRP_IMAGE_DELIVERY_SCOPE_REFERENCE.md` | media | 無 Status 段 | `change-map` #8 |
| `CHARACTER_VIDEO_PREVIEW_REFERENCE.md` | media | 進行中 | — |
| `COMMITMENT_RECONCILIATION_IMPLEMENTATION_REFERENCE.md` | scheduling | source 已提交；migration `u2c6m8p10046` 已執行（文件自身的 Status 段仍寫未執行，已加註） | `change-map` #6 |
| `CROSS_CHANNEL_ARC_PLANNER_REFERENCE.md` | story | 已提交 `300218c`，2026-08-31 部署 | `change-map` #7 |
| `DIAGNOSTIC_COMPLETENESS_IMPLEMENTATION_REFERENCE.md` | observability | 2026-10-15 | `change-map` #10 |
| `FIRST_MEETING_PREMATURE_COMPLETION_FIX_REFERENCE.md` | story | 進行中 | `change-map` #7 |
| `FIRST_MEETING_REASSESSMENT_REFERENCE.md` | story | 已批准，source 與資料未動 | `change-map` #7 |
| `LIFELIKENESS_AND_LOGICAL_COHERENCE_REFERENCE.md` | chat / prompt / memory | **Phase 1（`e095082`）與 Phase 2A（`ae7d601`，`I-42`＋`E1`/`C2`/`D1`/`D2`/`B3`/`E2`，零 migration）均已部署驗證上線**；Phase 2B (`A2`) 見 `OPEN_LOOP_TRACKING_IMPLEMENTATION_REFERENCE.md`；C1 診斷已結案並清理 `FEATURE_MANUAL.md` | `flows/chat-turn.md`（對話視窗 `16`/`6`/`16`、三層反重複／語感防線、`EventCuratorService` 策展、天氣漂移閘門、`describe_calendar` 診斷） |
| `OPEN_LOOP_TRACKING_IMPLEMENTATION_REFERENCE.md` | chat / proactive / memory | 已部署並驗證上線 `71b0461`（`I-35 Phase 2B`／`A2`，`a2o9p3n10064`、`conversation_open_loops` ＋ `CB0`；2026-12-13，by Antigravity） | `flows/chat-turn.md`、`change-map` #2、#4、#9、#11 |
| `DEDICATED_COPRESENCE_CHANNEL_REFERENCE.md` | chat / messaging | 已部署並驗證上線 `76ff24c`（`I-40`／`F-28`，`c4p0s7ag10065`，全 4 平台支援 `messaging`/`stage`＋雙向原生斜體＋proactive 隔離；2026-12-13，by Antigravity） | `flows/chat-turn.md`、`change-map` #4、#11 |
| `CHAT_COHERENCE_7DAY_REMEDIATION_REFERENCE.md` | chat / proactive / scheduling / memory | **Phase 1–3（`a3f98f8` → `0017d34` → `71e1a0a`，全部零 migration）已部署驗證上線**；長期 `O1` 接續 `I-44`（2026-12-19，by Antigravity） | `flows/chat-turn.md`、`flows/proactive-message.md`、`change-map` #2、#4、#5、#8、#9、`PENDING_FIXES.md` `PF-22`–`PF-27` |
| `RELATIONSHIP_EVOLUTION_ORIGIN_SPLIT_REFERENCE.md` | relationship / prompt / persona | 已部署並驗證上線 `7b79b10`（`I-44`／`F-32`，`r3l4ev0l10066`；2026-12-19，by Antigravity） | `change-map` #2、#4、#5、#9、`IDEAS_BACKLOG.md` `I-44` |
| `SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md` | chat / proactive / prompt / llm | 已部署並驗證上線 `1736f24`（`I-45`／`F-34`，Phase A–E 零 migration；2026-12-19，by Antigravity） | `flows/chat-turn.md`、`flows/proactive-message.md`、`change-map` #1、#2、#4 |
| `STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md` | studio / prompt / llm | 實作完成、驗證中／待部署（`I-46`／`F-35`，Phase 1–4 零 migration；2026-12-19，by Antigravity） | `change-map` #13 |
| `WORLD_AWARENESS_CALENDAR_WEATHER_GATE_REFERENCE.md` | chat / character | Draft，owner 已選定重用現有旗標的方案（I-36）；等待 owner 確認此設計文件後才可實作 | `flows/chat-turn.md`（同上，三個呼叫點的缺口） |
| `ONGOING_INTERACTION_WRITEBACK_REFERENCE.md` | chat / scheduling | 已發布 `a37af30`、`53ab447`（I-21 第二期，2026-11-22）；待 owner 試玩 | `flows/chat-turn.md`、`change-map` #5 |
| `ONGOING_INTERACTION_HOLD_REFERENCE.md` | chat / scheduling | 第一期已發布 `2aa978a`（I-21，2026-11-22） | `flows/chat-turn.md`、`change-map` #2、#6 |
| `GENDER_AND_ADDRESS_SEPARATION_IMPLEMENTATION_REFERENCE.md` | character | **清單 1–12 在工作區完成；未 commit／未部署** | `change-map` #9 |
| `PROMISE_DURING_CONVERSATION_REFERENCE.md` | scheduling / chat | 已發布 `106bf4e`（I-19，2026-11-22）；待 owner 試玩 | `change-map` #6 |
| `PENDING_FOLLOW_UP_ADMIN_CRUD_REFERENCE.md` | scheduling | 已批准並部署 | `change-map` #6 |
| `PLAYER_IDENTITY_AND_SETTINGS_PLACEMENT_REFERENCE.md` | character | **已發布** 2026-10-24（`32090f1`、`968a1bd`） | `change-map` #9 |
| `PROACTIVE_AUDIT_RECORDING_FIX_REFERENCE.md` | proactive | 進行中 | `change-map` #4 |
| `PROACTIVE_INTENTION_JUDGE_PROMPT_FIX_REFERENCE.md` | proactive | 進行中 | `change-map` #4 |
| `PROMPT_CUSTOMIZATION_IMPLEMENTATION_REFERENCE.md` | prompt | 進行中 | `change-map` #3 |
| `PROMPT_PLAYGROUND_IMPLEMENTATION_REFERENCE.md` | prompt | 進行中 | `change-map` #3 |
| `PROMPT_STRUCTURE_AND_CACHING_REFERENCE.md` | prompt / llm | Phase A (`0bc80a4`) 與 Phase B (`bef71ac`) 已於 2026-12-13 部署驗證上線（`I-37` 完成，含回滾帳本與 digest） | `change-map` #2 |
| `SAME_SPACE_DETAIL_GUIDANCE_REFERENCE.md` | prompt / chat | 已批准，source-only prompt 調整 | `change-map` #2 |
| `SAME_SPACE_DURABLE_CHAT_IMPLEMENTATION_REFERENCE.md` | chat | P5 完成，全域觀察窗口 | `change-map` #1、#9 |
| `VIDEO_PROVIDER_GENERATION_TEST_REFERENCE.md` | media | 進行中 | `change-map` #8 |
| `ARCHITECTURE_ATLAS_DESIGN_REFERENCE.md` | atlas 自身 | 進行中（本工作） | — |

標為「進行中」的是沒有明確 Status 結論段的文件；讀之前先確認它描述的設計是否
已經落地，不要假設。

## 開始改動前的五步

1. `git status` + 最新 commit — 確認工作區狀態。
2. `.codex-round.md` — 是否有未完成的任務、`Next action` 是什麼。
3. 本頁 `INDEX.md` — 定位領域。
4. [change-map.md](change-map.md) — 找到列，讀「不可違反」與「必跑測試」。
5. 只有在以上不足時，才讀 `src/` 原始碼。

第 5 步之前就跳去讀程式碼，是這個 atlas 想省下的成本。

## Atlas 自身狀態

| 頁面 | 狀態 |
|---|---|
| `README.md` | ✅ |
| `INDEX.md` | ✅ |
| `layers.md` | ✅ |
| `invariants.md` | ✅ |
| `change-map.md` | ✅ |
| `glossary.md` | ✅ |
| `domains/nsfw.md` | ✅ |
| `flows/chat-turn.md` | ✅ |
| 其餘 domain / flow 頁 | 待寫 |

驗證：`make atlas-check` 應回報所有頁面 0 error。

## 這次盤點挖出的缺陷

Atlas 的第一個產出不是文件，是三條具體發現：

1. **`scripts/check_clock_guard.py` 目前失敗** — exit 1，61 個未列入 allowlist
   的檔案，且不在 CI 裡跑。文件稱它守護新程式碼，實際上沒有。
2. **「恰好一個 Telegram polling owner」只存在於文件** — 程式只實作每帳號租約，
   N 個程序可以各自輪詢互斥的帳號子集。
3. **沒有機器強制的分層方向** — `application ↔ infrastructure` 雙向耦合，
   `contracts` 有 4 個檔反向 import `application`。

詳見 [invariants.md](invariants.md) §E、§H 與 [layers.md](layers.md) §已知缺口。
