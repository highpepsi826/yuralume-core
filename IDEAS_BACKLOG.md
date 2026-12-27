# Yuralume Ideas Backlog

This file collects brainstormed ideas and development notes for this local
fork. It is shared by Claude Code, Codex, and Antigravity.

- **Next ID: I-58** (never reuse any active, archived, or retired ID).
- Completed, merged, and parked items (plus older Change Log entries) are
  archived in `docs/archive/IDEAS_BACKLOG_ARCHIVE.md` (read-only history).

## Purpose and Rules

- This is a **backlog, not an approved design**. An entry here does not
  authorize implementation.
- Before implementing an idea, follow `AGENTS.md`: write a dedicated design /
  implementation reference Markdown file, get explicit user approval, then
  implement. Link that file in the idea's `Ref` column and update its status.
- Add new ideas at the bottom of the table with the current `Next ID`, and bump
  `Next ID` by 1. Never reuse an ID.
- When changing an entry, update `Status` and `Updated`, and add a line to the
  Change Log marked `(by Claude)`, `(by Codex)`, or `(by Antigravity)`.
- When an entry reaches `done`, `merged`, or `parked`, move its row, notes, and
  older Change Log lines to `docs/archive/IDEAS_BACKLOG_ARCHIVE.md` periodically
  (or at closure) so this live file stays concise.
- Keep entries short and non-sensitive. Put details in the idea's notes section
  or in its design file.

### Status values

| Status | Meaning |
|---|---|
| `idea` | Raw brainstorm, not yet discussed |
| `discussing` | Scope being discussed with the user |
| `designed` | Design file written, awaiting approval |
| `approved` | Design approved, ready to implement |
| `in-progress` | Being implemented |
| `done` | Implemented, deployed, and verified |
| `parked` | Postponed or rejected (keep the reason) |

### Priority values

Use a rank number (`1` = do first) once priorities are agreed; otherwise `-`.

Rank 1-4 is the near-term set, 5-9 is next, 10-13 is later. See "Priority
Rationale" below. This is a working suggestion, not an approval.

## Backlog

| ID | Idea | Area | Status | Priority | Ref | Updated |
|---|---|---|---|---|---|---|
| I-07 | Primary/secondary API rotation: fail over to another API on error, optional per feature | Providers | idea | 2 | - | 2026-10-21 |
| I-02 | TTS integration | Voice | idea | 3 | - | 2026-10-21 |
| I-03 | Voice messages in Telegram and web chat | Voice / Telegram / Web | idea | 4 | - | 2026-10-21 |
| I-12 | More detailed player profile fields to improve character interaction | Player profile | idea | 5 | - | 2026-10-21 |
| I-08 | Increase otome feel (乙女感) | Character / Prompt | idea | 6 | - | 2026-12-26 |
| I-13 | Strengthen character worldbuilding | Character / World | idea | 7 | - | 2026-12-26 |
| I-05 | Character can proactively talk during co-presence (同場); player must receive a notification | Co-presence / Notifications | in-progress | 8 | `COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md` | 2026-12-20 |
| I-06 | Co-presence chat usable on mobile | Co-presence / Mobile | idea | 8 | - | 2026-10-21 |
| I-10 | Connect local models besides Strata (e.g. SD/ComfyUI, local LLM); assist setup for language/voice/video and analyse where local models fit | Providers / Local | idea | 9 | - | 2026-10-24 |
| I-14 | Otome-game style interface game mode | Game UI | idea | 10 | - | 2026-10-21 |
| I-01 | Real-time voice conversation | Voice | idea | 11 | - | 2026-10-21 |
| I-04 | Play games / read books / browse web pages together with a character in real time (gaming/reading companion) | Companion | idea | 12 | - | 2026-10-21 |
| I-11 | Real-time generated picture-book stories | Media / Story | idea | 13 | - | 2026-10-21 |
| I-16 | Improve image-generation prompt rules (wrong body features, extra objects) | Media / Prompt | idea | - | - | 2026-10-23 |
| I-19 | Scheduled promise messages still fire during an active co-presence chat, breaking immersion | Co-presence / Scheduling | in-progress | - | `PROMISE_DURING_CONVERSATION_REFERENCE.md` | 2026-11-22 |
| I-20 | Maximise existing messaging apps (Telegram/WhatsApp) with mode flags/prefixes before building an APP | Platform / Telegram | idea | - | - | 2026-10-25 |
| I-21 | Schedule slot changes override an ongoing interaction: shared co-presence activity forgotten, or active conversation abruptly ended ("busy, talk later") | Co-presence / Chat / Schedule | in-progress | - | `ONGOING_INTERACTION_HOLD_REFERENCE.md`, `ONGOING_INTERACTION_WRITEBACK_REFERENCE.md`, `COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md` | 2026-12-20 |
| I-23 | Interaction still feels thinner/degrades even with daily Telegram chat | Relationship / Emotion | idea | - | - | 2026-11-01 |
| I-24 | Hidden status bar (status values shown or hidden from the player) | Game UI | idea | - | - | 2026-12-26 |
| I-25 | Menstrual cycle tracking for characters | Character / Health | idea | - | - | 2026-11-01 |
| I-27 | Opt-in "玩家共同生活": the character lives a daily life with the player even when the player is absent (at least 1 activity/day) | Co-presence / Schedule / Proactive | idea | - | - | 2026-11-07 |
| I-28 | Full roleplay mode: long-form prose with scene description, expression/action beats and inner monologue, interactive | Chat / Prompt / Story | idea | - | - | 2026-12-26 |
| I-29 | Character travels abroad (leisure or business): temporary timezone and an out-of-town self-awareness | Schedule / Travel | idea | - | - | 2026-11-07 |
| I-32 | Other NPCs present in a co-presence chat never speak, even when the player addresses them directly; improve without affecting memory | Co-presence / NPC / Prompt | idea | - | - | 2026-11-22 |
| I-33 | Freeze vs. wall-clock time: on unfreeze player chooses to back-fill the gap as memories (unfreeze only after success) or treat it as going silent | Chat / Memory / Time | idea | - | - | 2026-11-22 |
| I-38 | Tune local ComfyUI Workflow (`F-20`) image generation quality (cluttered/noisy outputs; inspect CFG/temperature and prompt adaptation; deferred while GPT image covers SFW) | Media / Local | idea | 14 | `COMFYUI_WORKFLOW_PROVIDER_IMPLEMENTATION_REFERENCE.md` | 2026-12-12 |
| I-41 | Optional player personal schedule (need not be filled out); characters can autonomously decide whether to coordinate/adjust around player's entries | Schedule / Player / Prompt | idea | 7 | - | 2026-12-12 |
| I-43 | Image generation resilience & retry/fallback for LumeGram (and image providers): transient 5xx/504 timeouts drop feed post images to text-only with no retry | Media / Feed / Providers | idea | - | - | 2026-12-13 |
| I-45 | Speech diversity, anti-template rhythm rotation, sampling/retry bump, and natural Chinese prose (AI-prose detox) across chat & proactive | Chat / Proactive / Prompt / LLM | in-progress | 2 | `SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md` | 2026-12-19 |
| I-46 | Studio (short stories, branching drama, story-arc scenes) AI-prose detox, character voice preservation in Critic/Polisher, fiction cadence evidence, and optional style anchor | Studio / Prompt / LLM | in-progress | - | `STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md` | 2026-12-19 |
| I-47 | NSFW mode optimization: female-oriented proactive pacing without OOC, stage/messaging split, template customization, interference suppression, dedicated sampling, PF-08 summary retry, optional Telegram toggle | NSFW / Prompt / LLM / Messaging | in-progress | - | `NSFW_MODE_OPTIMIZATION_REFERENCE.md` | 2026-12-25 |
| I-48 | Creator Studio (Fusion Story & Branching Drama) NSFW mode support & single-slot local model rescheduling (hybrid + standalone local-only) | Studio / NSFW / LLM / Scheduling | in-progress | - | `STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md` | 2026-12-26 |
| I-49 | Unified provider-scoped resource slot gate (P0–P4 cross-process scheduling) and connector/coordinator/worker schedule consolidation for local models | Infrastructure / Scheduling / LLM / Media | in-progress | 1 | `UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md` | 2026-12-25 |
| I-50 | ChocoChip 1.5 (`mio的生巧克力v1.0`) writing aesthetics fusion across 2×2 matrix (Cloud/Local × SFW/NSFW): separate SFW/NSFW Studio writing styles (2 new SFW presets, 3 PO18 NSFW presets + 3 toggles), auto Cloud/Local tiering, default lightweight SFW stage aesthetics, and Cloud/Local NSFW stage split | Studio / Chat / Prompt / NSFW / Frontend | in-progress | - | `CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md` | 2026-12-26 |
| I-51 | Memory retrieval & factual reliability upgrade: Chinese bigram lexical + vector RRF hybrid recall with timeout fallback, verbatim-evidence guard on extracted facts, source-hash invalidation on edit/undo, and manual favorite excerpt pinning | Memory / Search / Quality | in-progress | - | `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md` | 2026-12-27 |
| I-52 | Per-character Author's Note (depth-injected) & lightweight player reply-preference toggles (e.g., no godmoding, more dialogue/less narration, shorter replies, higher proactivity, listen-first) without editing full prompts | Chat / Prompt / UX | in-progress | - | `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md` | 2026-12-27 |
| I-53 | Last-turn reply regeneration variants (Swipe) with non-destructive preview commit and synced post-turn/memory invalidation | Chat / UX | idea | - | - | 2026-12-26 |
| I-54 | Cross-provider model parameter compatibility matrix (Claude single-sampler, OpenAI reasoning `max_completion_tokens`, DeepSeek thinking rules, SSE `include_usage` graceful fallback) & auto-continuation on truncated long replies | Providers / LLM / Studio | in-progress | - | `TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md` | 2026-12-27 |
| I-55 | In-chat interactive community note card (Xiaohongshu/forum-style shared post with intent router, threaded NPC comments players can reply to, and discussion transcript feedback into main chat) | Chat / Social / Immersion | idea | - | - | 2026-12-26 |
| I-56 | Per-line story/reply illustration ("Paintbox") with AI visual prompt extraction, queued batch generation (via `I-49` gate), per-line image version gallery, and optional NovelAI provider | Studio / Media / UX | idea | - | - | 2026-12-26 |
| I-57 | Dedicated novel-style AIRP gameplay mode (under Creator Studio or a new standalone section): reuse the same Yuralume character across distinct playstyles (companion vs. novel-style AIRP vs. future otome mode `I-14`), with selectable memory isolation/sharing rules; reference `xfish987/mios-room` | Studio / RP / Character / Memory | idea | - | - | 2026-12-26 |

## Priority Rationale

- **1 I-09 memory**: `done (core)` — archived in `docs/archive/IDEAS_BACKLOG_ARCHIVE.md`.
- **2 I-07 API rotation**: provider outages affect every feature; needed as a
  foundation before I-10 (local model with cloud fallback).
- **3-4 I-02 → I-03 TTS then voice messages**: each builds on the previous.
- **5 I-12 player profile**: feeds I-09's name/gender bugs and image
  consistency.
- **6-7 I-08 / I-13**: prompt-content work; most valuable once I-09 stops
  losing context.
- **8 I-05 / I-06 co-presence + mobile**: blocked on the web-vs-app decision;
  needs research first.
- **9 I-10 local models**: depends on I-07 and on the machine being online.
- **10 I-14 otome UI**: depends on I-05/I-06's platform decision.
- **11 I-01 real-time voice**: depends on I-02.
- **12-13 I-04 / I-11**: largest new subsystems, lowest certainty.

## Idea Notes

Add a section per idea when there are details worth keeping
(open questions, constraints, dependencies, related ideas).

Group notes:

- Voice (I-01/I-02/I-03): likely order TTS (I-02) → voice messages (I-03) →
  real-time voice (I-01).
- Co-presence (I-05/I-06): notification channel undecided (web push,
  Telegram, PWA). Must respect the single Telegram polling owner rule.
- Providers (I-07/I-10): both touch provider configuration; consider
  designing together.
- Platform strategy (I-20 → I-05/I-06/I-14): try to exhaust Telegram/WhatsApp
  before committing to a separate APP; the mode-flag mechanism is also the
  cheapest form of I-15's scene marker.

### I-01 即時語音對話

- 用戶想法：網上有新 project 可讓 AI 生成實時聊天（例：VivixA1）。想知道用不同的
  AI 組合能否做到差不多的效果。
- 待分析：參考 project 的做法；可用的 AI 組合（STT + LLM + TTS 串流，或原生語音模型）；
  延遲與成本。

### I-02 接駁 TTS

- 用戶想法：為角色們生成各自的聲音。目前只有 ElevenLabs（免費版）和 Sonix。
- 待分析：用線上服務（訓練/複製聲音）還是本地 TTS 模型節省成本；免費額度限制。

### I-03 語音留言

- 用戶想法：Telegram 角色 bot 由 BotFather 建立，現在只有文字和圖片互傳，想加入
  語音互傳。網頁版是否已有此功能有待了解。
- 待分析：現有 Telegram connector 與網頁聊天對語音/附件的支援；依賴 I-02（TTS）和 STT。

### I-04 遊戲/閱讀搭子

- 用戶想法：可跟角色即時玩遊戲、看書、看網頁。方向包括：
  - 參考現有 AI 遊戲搭子（用戶未用過）。
  - 在 Yuralume 內做簡單遊戲（小遊戲、超小型 MMORPG 等）。
  - 後台子程式「陪」玩外部遊戲（限制遊戲類型，AI 要能讀懂畫面並快速回覆）。
- 待分析：三個方向分開評估；外部遊戲需要螢幕擷取 + 視覺模型，延遲與成本是關鍵。

### I-05 同場時角色主動對話

- 痛點：同場聊天在網頁版，關掉頁面就收不到任何消息，角色也不能主動聯絡，失去臨場
  生活感。
- 用戶想過做成 APP，但限制多（用戶用 Apple 手機）。仍在找不同方案。
- 待分析：PWA + Web Push（iOS 16.4+ 加到主畫面後支援）、經 Telegram 通知、原生 APP 的成本比較。

### I-06 手機同場聊天

- 與 I-05 相關。問題：
  - 角色主動對話時，手機能否收到消息？還是只能收到通知後回 APP/網頁回應？
  - 時間停滯感如何解決（玩家不在時，角色的時間/生活是否繼續推進）？
- 仍在找不同方案。

### I-07 主副 API 輪換

- 痛點：現在的 API 經常不穩、斷線。既然已設定多個 API，應可輪換。
- 待設計的問題：
  - 如何判定真的不會再回應（timeout/重試次數），避免重覆回覆？
  - **需設定合理的單次請求／首字 timeout 上限**（2026-12-19 owner 補充，by Antigravity）：避免像 `hezubus.cc` 單次 `ConnectTimeout` 掛起數百秒（實測曾達 762.8s）才觸發輪換。
  - 主 API 掛了，下一個用哪個（優先順序/fallback 鏈）？
  - 不同 API 的功能（例：vision、tool call、上下文長度）是否對得上？
- 功能需可選擇性開啟。需仔細分析設計。

### I-08 增加乙女感（女性向特調）

- 背景：原作者是男生，很多設計偏男性向。已得到允許，在不商用的前提下可隨意修改。
- 用戶想法：在 prompt、語言風格、陪伴功能等各方面改成女性向特調。
- 待分析：盤點現有 prompt / 預設角色 / 功能中的男性向假設；與 I-13、I-14 相關。
- 2026-12-26 參考 `mios-room` 補充（by Antigravity）：可借鏡「男角色強化（`mio-focus-male`）」的女性視角近景感官筆法（以俯身時鬆開的領口、壓低停住的尾音等具體動作取代空洞形容詞，結合晉江關係推進、日乙近景與 DLsite 聲音距離），並可與 `I-52` 輕量回覆偏好開關、`I-55` 聊中分享社群貼文互動結合。

### I-10 接駁本地模型

- 用戶想法：研究哪些本地模型適合跑來支援 Yuralume（SD/ComfyUI、local LLM 等）。
- 已有：Cloudflare domain routing、OVH 上自己的 domain。
- 限制：本地電腦不一定長開 → 需要與 I-07 的 fallback 配合（本地離線時自動轉線上）。
- 補充（2026-10-24，原 I-17 併入）：輔助設定和接駁本地模型（語言 / 聲音 / 影片），
  並分析本地模型可以用在 Yuralume 的什麼地方。
  - 待分析：哪些功能（聊天、記憶整理、出圖、TTS/語音、影片預覽等）適合改用本地模型；
    本機硬件能跑什麼；接駁方式（OpenAI 相容 API、ComfyUI 等）。
  - 相關：I-02/I-03（聲音）。

### I-11 即時繪本故事

- 用戶想法：參考其他 AI 遊戲項目，隨故事發展即時生成配圖。開一個新 session 讓玩家和
  角色以接龍方式共同創作「繪本故事」。
- 待設計：什麼內容寫進長期記憶？全部、選擇性，還是 summary 後寫入？需再細想。

### I-12 玩家具體設定欄位

- 痛點：現在的玩家設定太單薄。
- 用戶想法：
  - 增加更多玩家設定欄位。
  - 生成圖片時玩家有固定形象，增加代入感。
- 背景：原作者設計是讓角色在聊天中慢慢「了解」玩家、補完「玩家檔案」，但用戶覺得不足夠。
- 待分析：現有玩家檔案結構；手動欄位與自動補完如何並存；與 I-09（性別/稱呼錯誤）相關。

### I-13 強化角色世界觀

- 痛點：現在沒有特別世界觀設定（原因是避免插入太多 token），對想玩特殊世界觀的玩家不友好。
- 用戶想法：至少提供一些常見的特殊世界觀選項（例：西幻、ABO、哨向等），或允許玩家自行補完。
- 待設計：平衡 token 插入與取捨（例：精簡核心設定常駐，細節按需注入）。
- 2026-12-26 參考 `mios-room` 補充（by Antigravity）：可借鏡雙層 Worldbook（角色內嵌 `character_book` ＋全域 `GlobalWorldBook`）按需注入設計——依近期對話 `scan_depth` 進行關鍵字／次關鍵字（`AND`/`NOT`）／正則觸發、支援遞歸掃描與 `token_budget` 預算裁剪、支援多位置與 `at_depth` 深度注入，並於匯入 SillyTavern CCv3 角色卡時保留 `character_book`，直接解決常駐塞太多 token 的痛點；後續亦可評估輕量條件條目（依關係階段或狀態開關觸發，無須引入 JS 沙盒）。

### I-14 乙遊介面

- 用戶想法：做另一個類乙遊的 Yuralume 介面與功能，將現有功能重新排版；初期未完善時
  可切回現有介面。逐步把 Yuralume 做成類乙遊的 AI 陪伴遊戲。
- 未決定：留在網頁版還是做 APP（與 I-05/I-06 的決定相關）。

### I-16 改善出圖 prompt 規則

- 目標：改善現在出圖用的 prompt 規則。
- 原因：目前生成的圖有時會畫錯角色身體特徵，或出現多餘的東西。
- 待分析：現有出圖 prompt 的組成方式、角色外觀資料來源、negative prompt 的使用情況。

### I-19 同場聊天時排程訊息照發，打斷臨場感

- 問題：與角色同場聊天時，如果有排程中的等待回覆，系統仍會照發。
- 例子：角色說晚上 10 時找我，我在 21:55 已主動找角色開始聊天；到了 22:00，系統仍
  照傳「我來找你了，你想聊什麼？」之類的句子，打破臨場感。
- 待分析：排程/約定訊息發送前是否檢查當前是否正在對話中，或約定是否已被提前履行；
  相關：COMMITMENT_RECONCILIATION_IMPLEMENTATION_REFERENCE.md（約定同步）、I-05。
- 2026-11-22 調查（by Claude）：放行時不檢查是否正在對話；聊天回合也看不到到期的
  約定。結構事實見 `docs/atlas/change-map.md` #6，設計見
  `PROMISE_DURING_CONVERSATION_REFERENCE.md`（等待 owner 批准）。

### I-20 開發 APP 前先「用盡」現有大眾通訊 app

- 2026-11-22 吸收 I-15（場次分界）：設計 mode flag 時一併決定場次標記，以及 I-15 現象 2（proactive 訊息只取 3 條、反重複框架）。

- 用戶想法：在考慮轉做 APP 之前，先試試用盡 Telegram（或 WhatsApp）這些現成 app 的
  能力。例如現在要區分「同場」或「電話聊天」，就在訊息前面加 flag 來分辨。
- 原因：做 APP 成本高，先驗證玩法；現成 app 已解決通知、語音、桌面/手機同步等問題。
- 待分析：
  - flag 的形式：文字前綴（例：`//同場`）、特殊符號、Telegram 指令（`/copresence`）、
    回覆某條錨定訊息、或按鈕/keyboard。
  - 模式狀態存哪裡：conversation 層的持久 mode，還是每條訊息即時判斷；如何自動離開。
  - WhatsApp 的可行性：官方 Business API 限制多（模板訊息、24 小時窗口），可能要
    第三方 bridge，成本與穩定性待評估。
  - Telegram 的限制：Bot API 不能主動撥號、語音通話不可用；只能靠語音檔交換（見 I-03）。
  - 與 I-05/I-06/I-14 的關係：若 flag 方案可行，可延後自建 APP 的決定；flag 亦是最
    輕量的場次標記（I-15）。
  - 待決定：新增（本項）還是併入 I-06 的「web-vs-app 決定」。

### I-21 行程切換凌駕正在進行的互動

- 共同根源：行程一切換，就蓋過了正在進行的互動。（原 I-22 已併入，I-22 不再使用）
- 現象 A（同場）：我在他的吃飯行程中跟他一起吃飯，但一旦他的行程跳到下一個，
  他就直接進行新活動，忘了正在跟我吃飯。
- 現象 B（同場或 Telegram）：一旦進入他忙碌的行程，明明上一句他還在問我問題挑起
  話題，下一句就回「我正在 xxx，等下再跟你聊這個話題」。
- 待分析：
  - 同場進行中的共同活動是否有被記錄成狀態；行程切換時 prompt 是否只看「當前行程」。
  - 忙碌行程的「延遲回覆/忙碌」規則是否沒有考慮對話正在熱烈進行。
  - 是否讓進行中的互動延長/暫緩行程，或加入過渡（先收尾話題、說明要去忙）。
- 相關：I-19、I-05、I-18（時間感）。
- 2026-11-22 補充（owner 重述，by Claude）：
  - 要保留的優點：玩家隨時出現或消失，角色都能接住，不追問「你去哪了」。
  - 現象 C（約會）：約會中玩家有事離開，角色照自己的行程走；玩家想回來繼續時，
    行程裡沒有玩家，角色當他「不在」。
  - 方向（owner 已同意）：不加玩家手動模式，改由「最近一次來回對話的時間」推導
    一個會自動過期的「互動中」狀態。互動中時行程不硬切；玩家沉默超過保持時間
    就失效，角色回到自己的行程。保持時間同場與 Telegram 共用一個值（預設 15 分鐘）。
  - 調查結果：
    - `_maybe_defer_reply`（`chat_service.py:3845`）沒有收到 `presence_frame`，
      同場回合也會進忙碌延後。只要 `busy_score` ≥ 0.7 就問判斷器。
    - 忙碌判斷器 prompt（`data/prompts/busy/decider.txt`）只收到較舊的對話摘要，
      不知道「上一則還在聊」，也不知道介面是同場。
    - 行程 prompt 段（`sections/schedule.py::_render_schedule_block`）把當前行程
      宣告為「唯一真實來源，衝突一律以本段為準」，行程一切換，上一個共同活動只剩
      一行「剛結束」（且只在當前為空檔時才顯示）。
    - owner 觀察到「系統偶爾會改下一個行程來配合進行中的活動」：那是 post-turn
      處理器的 `schedule_adjustments`（`post_turn/processor.txt:111` →
      `ScheduleService.apply_adjustments`）。偶爾才發生，是因為它只在對話明確
      表達行程變動時才動，預設不動。第二期應強化這條既有路徑，不必新建。
  - 分期：第一期只改判斷與 prompt，不寫行程、無 migration；第二期才讓共同活動
    寫回行程（與 I-27、I-19 一起考慮）。設計見
    `ONGOING_INTERACTION_HOLD_REFERENCE.md`。

### I-23 每天聊但互動仍然變少／降級

- 問題：明明每天在 Telegram 聊天，互動還是會少或降級。
- 初步判讀：與上下文無關（歷史抽取見 I-09 遺留第 7 項），較可能是關係／情緒狀態
  被衰減。`ExponentialDecayEmotionAggregator` 按半衰期把 `affection_delta` /
  `trust` 等事件衰減回基線，聊天密集但單次情緒事件強度不高時，累積會持續被稀釋。
- 待分析：衰減半衰期與基線的實際設定；每日聊天是否會產生任何情緒事件；是否應該
  有「持續互動」的保底或不同曲線；降級是指回覆品質、語氣，還是狀態數值。
- 相關：I-09（不同層：那是上下文，這是狀態）、I-08、I-12。

### I-24 隱藏狀態列

- 用戶想法：做隱藏狀態列。
- 待分析：隱藏的是哪些數值（好感／信任／情緒／行程）；是玩家可切換，還是預設隱藏；
  隱藏後是否仍影響回覆（應該仍然影響，只是不顯示）；與 I-14 乙遊介面的關係。
- 相關：I-14。
- 2026-12-26 參考 `mios-room` 補充（by Antigravity）：可參考其內建角色卡的可折疊 `<status>` 情境狀態列設計（預設收起，點開顯示時間／地點／事件／好感），並由玩家或角色層開關控制顯示與否。

### I-25 記生理期

- 用戶想法：讓角色記錄生理期。
- 待分析：需要新的資料模型（週期起日、長度、症狀）；屬於敏感資料，需要明確的
  存取與匯出邊界；是否只對部分角色啟用；與行程（不適/休息）、情緒、prompt 的聯動。
- 現況：目前沒有任何週期資料模型；`health_care` prompt section 只是固定的關心語，
  與生理週期無關。
- 相關：I-12（玩家資料欄位）、I-13。

### I-27 玩家共同生活（off-screen 日常模擬）

- 用戶想法：可開啟「玩家共同生活」功能，就算玩家沒找角色，也用 AI 模擬角色跟玩家的日常
  （最低限度一日一個活動）。
- 與 I-05 的分別：I-05 是「同場時角色主動開口並通知玩家」，是單次事件；本項是一條持續的
  off-screen 生活線，玩家不在場也照樣發生，並且會累積成隔天可聊的近況。
- 現有基礎：
  - `ScheduleActivity.participant_refs` 已能標記「與玩家一起」的活動
    （`has_live_operator_commitment` / `has_expired_operator_commitment`）。
  - `proactive_scheduler` 的 tick 已能定時觸發評估；`CharacterLifeContextBuilder`
    已能提供「自己最近的生活」給角色引用。
  - `character_encounter_service` 已有角色之間的碰面模擬，機制可參考。
- 待分析：
  - 開關的粒度：全域／每角色；關閉後既有累積的活動記錄如何處理。
  - 每日最少一個活動是否寫回 schedule（會影響 I-21 的行程切換行為）。
  - 模擬出的活動要不要通知玩家（每日摘要？還是只在對話中被引用）。
  - 成本：每日一個 LLM 活動 × 角色數，與 I-10 本地模型/離線 fallback 的關係。
- 相關：I-05、I-21、I-23、I-04、I-33（凍結解凍時的空白期間補記憶，可共用生成機制）。

### I-28 正統 RP 模式

- 用戶想法：正統的 AIRP mode——長篇、有場景、表情動作、內心戲、互動。
- 現況：已有的相近能力是「起幕」story scene（`story_scene_service`，開場旁白＋
  場景畫面＋角色第一句，落地在一般對話串）與 `fusion_story`；但這是**事件式**的
  場景，不是一個常駐的敘事模式。
- 待分析：
  - 是「每一回合都用長篇敘事」，還是「進入場景後才用」（與現有 story scene 的差別）。
  - 分段規則：場景描寫／角色台詞／內心戲各佔多少；避免每回合都變長篇獨白。
  - 與 Telegram 的相容性：長篇文字在手機訊息介面是否可用（與 I-20 的 flag 構想相關）。
  - 與 I-14 乙遊介面的關係；是否與 I-08 乙女感共用 prompt 規則。
  - token 成本與 I-09 的窗口限制（8 則、3 則原文）是否足夠支撐長篇。
- 相關：I-11、I-14、I-08、I-09。
- 2026-12-26 參考 `mios-room` 補充（by Antigravity）：可借鏡其閱讀模式（`book`）與「小說演繹模式（Novel Mode）」的關鍵體驗：
  - 一則一頁／沉浸排版（點擊正文收合上下欄、對白引號獨立著色、`<time>` 場景時間條）；
  - 結構化「高密度場記卡」（時空與在場／本輪事件鏈／衣著道具狀態快照／定格與伏筆）維持長線空間與衣著連續性；
  - `<w2g>` 附情緒 emoji 的 3 個行動建議按鈕（點選僅填入輸入框，與現有起幕 chips 互補）；
  - 選配「小說演繹模式」（將玩家輸入視為本輪劇情原綱，依事件順序文學化擴寫而不擅自續寫後續）、「魚骨式自適應篇幅（`mio-adaptive-length-v1`）」及「創作偏誤校準（`mio-writing-bias-v1`）」寫作指令。

### I-29 角色旅行／出差的行程與時區

- 用戶想法：角色到國外旅行或工幹的行程——暫時改時區，並讓角色意識到自己 out of town。
- 現況（2026-11-07 調查）：
  - `ScheduleService._resolve_operator_timezone` 只從**玩家**的
    `operator_profile.timezone_id` 取時區（`schedule_service.py:997`），角色本身沒有
    時區／地點欄位；`Character` 也沒有 location 欄位。
  - 因此角色一旦「出國」，其行程、時間錨、問候時間都會維持玩家時區，說不通。
- 待分析：
  - 資料模型：是給角色加 `travel` 期間（目的地、時區、起迄日），還是給 schedule
    加 per-day 時區覆寫。
  - 誰決定旅行：玩家指定、行程 AI 自行產生，還是角色主動提及後由系統建立。
  - 影響面：行程生成、時間錨（I-18）、主動訊息時間（避免半夜傳訊）、
    問候語的「早晚」、航班/時差造成的疲倦。
  - 回程後如何收尾（旅行記憶寫入）。
- 相關：I-18（時間感）、I-13（世界觀）、I-27。

### I-32 同場時其他 NPC 不說話

- 用戶想法：同場聊天時，若有其他 NPC 在場，他們從不開口——即使玩家把話題直接引到
  他們身上也一樣。希望改善，但**不能影響記憶**。
- 「不影響記憶」的初步理解（待與用戶確認）：NPC 的台詞不應被寫成主角色的記憶事實、
  不應污染主角色的長期記憶／關係值，也不應讓 NPC 產生獨立的記憶寫入。
- 待分析：
  - 現況：聊天 prompt 已有 `companion_roster`（私人 NPC 名單，見 I-09 進度），但回覆
    是否被規定只能以主角色身分發言；NPC 在場資訊從哪裡來（排程／故事場景）。
  - 方案方向：A) 主角色回覆內允許轉述／帶出 NPC 台詞（敘事式，單一回覆）；
    B) NPC 以獨立訊息發言（需區分發言者、顯示名稱，及寫入歷史的標記）。
  - 記憶隔離：NPC 台詞在對話歷史中如何標記，讓記憶抽取跳過或只當背景。
  - 觸發條件：玩家點名／提問 NPC 時才發言，避免 NPC 搶話。
- 相關：I-05、I-28、I-09。

### I-33 凍結與時間感的衝突（解凍時補不補記憶）

- 背景：官方版逐字稿沒有時間，凍結再解凍角色能自然接住對話與情感進度。本 fork 加了
  逐行時間錨、空白分隔線與 idle-drift，全部以牆鐘計算，凍結期間照樣算進空白，
  與「凍結」的語義衝突。現況機制見 `docs/atlas/flows/chat-turn.md`「長時間空白在聊天
  中如何呈現」。
- 現況（凍結 3 年後解凍）：角色**會**意識到空白——最後一行帶「約 36 個月前」、插入
  「已經隔了約 36 個月」分隔線、idle-drift 依空白長度改情緒；但沒有任何「這段期間發生
  了什麼」的內容，也不知道是凍結造成的。
- **已決定（2026-11-22）**：解凍時只有兩個選項，不做「暫停／當作沒經過」。
  1. **補上空白**：生成空白期間的記憶後才解凍，時間照實計算；
  2. **不補＝失聯**：照現狀以牆鐘時間解凍，角色以「突然失聯」看待。
  - 不做「暫停」的理由：陪伴型玩法下，把凍結期間當成沒發生，之前的回憶與時間錨很容易
    出現邏輯矛盾。
- **已決定（2026-11-22）：凍結角色只能由玩家人手解凍。** 未解凍前，web 與 Telegram
  等 channel 收到的訊息一律不進聊天流程，回覆「角色凍結中，請先解凍」之類的提示。
  補上／不補的選擇在人手解凍時出現。這會改變現行行為：目前 `idle` 凍結在聊天時自動解凍，
  `manual` 凍結則可以照常聊天、只是不解凍。
  - 已決定：**自動凍結同樣適用**（`character_freeze_reaper` 依閒置門檻以 `idle` 凍結的
    角色，也必須人手解凍並選擇補上／不補）。需同步修改 reaper 的「前台聊天會自動解凍」
    假設與管理端的自動凍結說明。
- **硬性要求**：選了「補上」而生成失敗（LLM 錯誤、逾時、輸出無效）時，**角色維持凍結**，
  不得退化成「不補」直接解凍；空白必須處理完成才開始聊天。需能重試，並明確告知玩家失敗。
- 待設計：
  - 需要保留凍結起點（目前 `frozen_at` 解凍即清空），才知道要補多長。
  - 補上的內容形式：寫入長期記憶、近況摘要，或一則落地在對話串的回顧；對 idle-drift 的影響。
  - 人手解凍的入口（web 按鈕；Telegram 是否也提供指令）與「凍結中」提示的文案與語言。
  - 凍結期間積壓在 queued 的約定訊息解凍後如何處理（見 change-map 約定放行段）。
  - 「年」級別的時間標籤（目前最大單位為月）。
- 相關：I-27（共用「不在場期間生成經歷」的機制，誰先做誰建）、I-15/I-20、I-18。

### I-38 本地 ComfyUI Workflow 生圖品質調校（F-20 後續）

- 現象（2026-12-12 實測）：`comfyui_workflow` 生成的圖片畫面雜亂、不理想。
- 初步假設：工作流採樣參數（CFG / temperature 過高）以及 prompt 格式／長度與目標模型不匹配。
- 優先序說明：目前 GPT image 生圖效果良好（僅 NSFW 無法生成），因此列為低優先（rank 14），待高優先項目告一段落再回頭調校。
- 相關：F-20、`COMFYUI_WORKFLOW_PROVIDER_IMPLEMENTATION_REFERENCE.md`、I-10、I-16。

### I-41 玩家可選填個人行程（角色自主決定是否配合）

- 想法：玩家可以有自己的行程表，不需像角色一樣每天填滿（可留空或只填特定時段）；若玩家放上行程，角色可自行決定要不要配合、加入或調整自己的行程。
- 設計要點：需新增玩家行程資料模型與 migration、前端玩家行程編輯 UI，並將玩家行程安全注入角色的每日排程規劃（`ScheduleService` / `llm_planner`）與聊天 prompt 區段，同時守住每 `(character, date)` 僅一份角色行程的不變式。
- 相關：I-21、I-35、I-27。

### I-43 生圖穩定性與 LumeGram 掉圖優化（5xx／504 重試與備援）

- 現象（2026-12-13 實測）：LumeGram 行程貼文（`b0baa8319dc64e6694b508634f1a0cd2`，`kind=work`、`source_kind=schedule`）呼叫 `image.aijws.com`（`gpt-image-2.6-free`）約 50.8 秒後遇 Cloudflare `504 Gateway time-out`，因無重試機制而依 fail-soft 直接降級為純文字貼文（`image_url=None`，僅保留 `image_prompt`）。
- 技術基線（已查證於 `fd18a9f`，見 `docs/atlas/change-map.md` §8）：
  - `OpenAIImageProvider.generate`（`infrastructure/image/openai_provider.py`）對非 200（含 5xx／504）不重試，直接拋出 `ImageGenerationError`。
  - `FeedComposerService._maybe_generate_image`（`application/services/feed_composer_service.py`）遇失敗立即降級為純文字發佈。
- 待日後評估的優化方向（尚未定案）：
  - 針對暫時性 5xx／504／連線逾時加入有限次退避重試（例如最多 1–2 次，避免重複計費與拉長單次 worker tick）。
  - 結合 `I-07`（主副 API 輪換）設定次選生圖供應商 fallback。
  - 評估 LumeGram 貼文「已保留 `image_prompt` 但 `image_url=None`」是否提供延後補圖或手動補生圖能力。
- 相關：`I-07`、`PENDING_FIXES.md`（`PF-18` 同類 LLM 無重試問題）、`docs/atlas/change-map.md` §8。

### I-45 角色說話多樣性與自然語感修正（去模板＋去 AI 腔）

- 痛點（2026-12-19 7 天 353 則去重發言審查＋owner 補充）：主動訊息鎖死「稱呼＋剛…＋……＋二選一」填空公式；Telegram 聊天 75.9% 鎖死兩段報備體；同場 69% 為多段動作交錯三明治；且 `phrase_habit` 自我強化重複語助詞／稱呼、反物理英譯動詞、緊張保護罐頭詞、對偶數值公式句、與八類 AI 腔病症影響自然語感。
- 方向：Phase A（`phrase_habit` 去重淨化冷卻、`retry_directive` 排在 footer 後且動態組尾句、格式指引鬆綁、去雙重貼上＋結構指紋摘要）＋ Phase B（主動訊息反重複鏈路、開場形狀正向輪換、同日 `story_event` 防重發）＋ Phase C（擴充 cadence 觀測與正向替代 extractor）＋ Phase D（`SamplingOverrides`、重試昇溫與模型 A/B 對照）＋ Phase E（自然中文語感與去 AI 腔三層寫作紀律）。零 migration。
- 設計文件（`Status: Deployed & Verified` at `1736f24`）：[SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md](SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md)（Phase A–E 全數上線、Jc 48 列重複／泛用 `phrase_habit` 清理與 `speaking_style` 更新完成；待 owner 試玩驗收後標記 `done`）。
- 相關：`docs/atlas/flows/chat-turn.md`、`docs/atlas/flows/proactive-message.md`。 (by Antigravity)

### I-46 創作專區（短篇小說／分歧劇場／劇情弧場景）去 AI 腔與敘事品質優化

- 痛點（2026-12-19 程式碼盤點＋2025–2026 AI 小說實務對照）：
  1. **Critic／Polisher 角色聲線盲區**：`fusion_story_critic.py::_build_prompt`、`fusion_story_polisher.py::_build_whole_prompt` / `_build_spot_prompt`、`branching_drama_critic.py::_build_prompt` 全都只傳 `cast`（角色名字字串），未傳 `speaking_style` 或性格聲線；`branching/critic.txt` 要求審「對白是否貼合角色說話風格」卻根本看不到說話風格。
  2. **三條創作管線全面欠缺中文去 AI 腔紀律**：`fusion`、`branching`、`story` 均未接入 `PROSE_NATURALNESS_LINES`，也缺小說專用反 AI 腔規範（禁段尾偽哲理昇華、禁動作後替讀者翻譯情緒、言情／緊張生理罐頭庫、禁每幕天色光影空轉起手）。
  3. **分歧劇場初稿與互動回合無描寫紀律**；`_build_scene_response_prompt` 更無 Critic／Polisher 複審。
  4. **缺乏跨幕節奏觀測證據**、`fusion_story_service.py` 檔頭 `_MAX_POLISH_ROUNDS` docstring 過時、無獨立於聊天的文風樣本（Style Anchor）與保守創作採樣控制。
- 方向：整合 2025–2026 實務（結構化約束、解耦規劃／散文、多代理聲線指紋、Few-Shot 文風錨點），規劃 Phase 1（拆分 `prose_naturalness.py` 共用底層＋創作敘事層接軌）→ Phase 2（修復 Critic／Polisher 聲線盲區）→ Phase 3（輕量節奏觀測器 `fiction_evidence.py`＋幕間接縫優化）→ Phase 4（可選：Style Preset／Few-Shot 文風樣本／獨立創作採樣）。Phase 1–3 零 migration。
- 設計文件（`Status: Draft`）：[STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md](STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md)（待與 owner 討論拍板 §10 `Q1`–`Q5`）。
- 相關：`docs/atlas/change-map.md` #13、`I-45`（`SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md`）。 (by Antigravity)

### I-47 NSFW mode 全面優化（女性向主動引領 × 不 OOC × 模板化與管線對齊）

- 痛點（2026-12-25 review ＋ owner 反饋）：(1) 角色在 NSFW 情境過於被動，常要女性玩家自行帶節奏、等指導才懂做前戲與愛撫；(2) `intimacy_directive` 寫死「她」與身體反應，與 `presence_frame`/`instructions_footer`「禁虛構玩家反應」及第一人稱 `*...*` 撞車；(3) 同場與 `messaging` 純文字指令互嗆；(4) `state_behavior` 仍印冷淡文字、位置偏前被日常尾端稀釋、`turn_register` 未區分親密語境、與去 AI 腔用詞撞詞；(5) Prompt 硬編碼、缺 NSFW 獨立採樣、`novelty_gate` 與日常干擾段未適配、`PF-08` 摘要靜默失敗、Telegram 無快捷開關；(6) **本地單槽模型瓶頸**：單輪目前發 7–13 次呼叫（多組並發）、實戰上下文達 18k–24k chars（基準 `full_material` 已 13,063 chars）、停圖時仍走阻塞 tool 路徑撞 `read=300s`。
- 方向：`Q1`–`Q5` 已拍板（Phase 1–3＋4A/4B 全做、強化前戲與身體官能刺激、`novelty_gate` Option A、`/nsfw` 雙通道指令、TTL 維持 30 分鐘）；新增 **Phase 5（`local_friendly` 本地單排程友好化：呼叫壓至 3 次串行含合併摘要、CAS lease 單槽鎖前台優先、上下文瘦身 50–60% 保 KV-cache、停圖解鎖真串流＋可調 `max_tokens`/`request_timeout_seconds`）**。零 DB migration、NORMAL golden 零回歸、`PF-19` 安全。
- 設計文件（`Status: Implemented & Verified`）：[NSFW_MODE_OPTIMIZATION_REFERENCE.md](NSFW_MODE_OPTIMIZATION_REFERENCE.md)（Phases 1–5 實作與驗證完成，待 deploy 後供 owner 試玩驗收）。
- 相關：`docs/atlas/domains/nsfw.md`、`NSFW_INTIMACY_DIRECTION_REFERENCE.md`、`PENDING_FIXES.md`（`PF-08`）。 (by Antigravity)

### I-48 創作專區（短篇小說／分歧劇場）NSFW 支援與本地單槽重新排程

- 痛點（2026-12-25 程式碼查證）：8 個創作 LLM 執行器皆未傳 `character` 導致 `active_llm_provider._read_nsfw_target` 恆回 `None`（但分歧劇場生圖有傳，造成文圖路由不一致）；無作品級 NSFW 標記且受全域 30m TTL 影響；短篇 `polish_whole` 單次 6,400–10,000+ 字易超時（全流程 10–42 次呼叫）；分歧劇場 `_OUTLINE_CONCURRENCY=5`、預抓 2 層大綱＋4 張圖搶 VRAM 且每次選擇 3 連擊阻塞；未接入單槽排隊。
- 已拍板決策（`Q1`–`Q4`）：(1) 短篇小說與分歧劇場一起改；(2) 支援「雲端結構＋本地正文」混合模式，同時保證純本地單槽也能獨立跑通；(3) 短篇本地採直出（1 次規劃＋N 次撰寫，0 輪潤稿）；(4) 分歧劇場保留自動預生圖但一次只生 1 張，且 NSFW 設 `image_profile_id=None` 時嚴格不出圖不 fallback。零 DB migration。
- 設計文件（`Status: Implemented & Verified`）：[STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md](STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md)（已完成 `F-41` 實作與驗證：611/611 pytest + `frontend npm run build` 通過；零 DB migration，部署驗證後待 owner 實測本地模型 `max_concurrency=1`）。
- 相關：`docs/atlas/change-map.md` §13、`docs/atlas/invariants.md` §D、`I-46`、`I-47`。 (by Antigravity)

### I-49 統一供應商資源槽排程器與跨進程排程整理

- 痛點（2026-12-25 盤點）：正式機 4 容器皆直接打 LLM／媒體服務，且背後有 6 套互不相通的鎖／上限（`LLMSerialisationGate` 僅接 `persona_dream`、`NsfwLocalExecutionGate` 僅限 NSFW 聊天、`coordinator` `WorldEventScheduler` 繞過 `worker`、`connector` 仍設 `YURALUME_BACKGROUND_BACKEND=embedded`、`post_turn`／`pending_follow_up` 豁免 `DEFAULT_CAPABILITY_CAPS`、`ShadowDryRunWorker` 預設 2 並發且與 `DurableChatWorker` 各自跑）。
- 設計（零 DB migration）：(1) 在 LLM／Image／Embedder provider 連線新增選填 `max_concurrency`、`resource_pool`、`request_timeout_seconds`（雲端留空零開銷直通，預設各連線獨立計算槽位）；(2) Adapter 出口統一跨進程 `ResourceSlotGate`（重用 `background_runtime_leases` 原子 SQL CAS＋30s 心跳續期＋`P0–P4` `contextvars` 優先權與串流開啟前持鎖），收斂 `NsfwLocalExecutionGate` 與孤兒 `LLMSerialisationGate`；(3) `worker` 對 `P4` 忙線退讓 `+30s`（不扣重試）、`WorldEventScheduler` 掛 `P4`、Coolify `connector` 改 `YURALUME_BACKGROUND_BACKEND=postgres`、`chat_turn_aux` Wave 2 在單槽自動改串行。
- 設計文件（`Status: Approved`，實作部署中）：[UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md](UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md)（完成後再依實況調整並接上 `I-48`）。
- 相關：`docs/atlas/invariants.md` §D、`I-47`、`I-48`。 (by Antigravity)

### I-50 女性向美學／PO18 文風融合（`mio的生巧克力v1.0`）與 SFW／NSFW × 雲端／本地分層

- 來源：owner 提供的 SillyTavern 預設 `mio的生巧克力v1.0.mio.json`（ChocoChip 1.5，64 模組）。抽離精華（繁體去醫學化 PO18 動詞名詞詞庫、魚骨寫作法不水時間軸、女性向美型肖像與材質光影、擬聲詞去標題化、可選粗口／內心獨白、防崩人設底線），剔除英文 `Pre-analysis` COT、正則隱藏、Gemini Jailbreak／無視年齡條文、`<Comments>`／`<Theater>`。
- 已鎖定決策（`D1`–`D3`）：創作專區與聊天兩邊一起做；SFW 聊天 `stage` 預設輕量融入女性向美型與感官細節（`messaging` 位元組不變）；創作專區 NSFW 採選項 1（獨立 3 個 PO18 預設＋3 個獨立勾選開關）。零 DB migration，雲端／本地自動分層。
- 設計文件（`Status: Implementing`，owner 已核准）：[CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md](CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md)。 (by Antigravity)

### I-51 記憶檢索與事實可靠性升級（詞法＋向量 RRF、逐字證據校驗與摘錄收藏）

- 來源：參考 `mios-room`（`LongMemory.kt`、`LongMemoryRunner.kt`）。
- 痛點：Yuralume 目前 `memory/ranker.py` 純靠向量餘弦＋salience/recency/access，在 Embedder 逾時／未索引或精確專有名詞／暗號／數字檢索時容易漏召回；`post_turn` 抽取事實缺少原文逐字校驗；玩家亦無法直接「長按摘錄某段對話收藏並釘選為置頂記憶」。
- 方向：(1) 加入中文 2-gram TF-IDF 詞法檢索＋向量餘弦 RRF 混合排序與領域同義詞擴充，Embedder 異常或逾時自動降級詞法；(2) 對抽取的高價值事實（承諾／關鍵屬性／偏好）加「逐字證據子字串校驗」防 LLM 幻覺造記憶，並區分 `event`（已發生）／`statement`（自述）／`promise`（約定）／`state`（當時狀態）；(3) 編輯／撤回／重生成訊息時以來源雜湊自動失效關聯衍生記憶；(4) 支援玩家手動選段「收藏摘錄（`pinned` 置頂權重）」。
- 相關：`docs/atlas/change-map.md` #9、`F-33`、`I-53`。 (by Antigravity)
- 設計文件（`Status: Draft`，待 owner 確認 §11 `Q1`–`Q5`）：[TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md](TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md)。 (by Antigravity)

### I-52 角色級「作者註（Author's Note）」深度注入與玩家輕量回覆偏好開關

- 來源：參考 `mios-room`（`WorkshopDraft.kt::ReplyPreference`、`PromptEngine.kt` `depth_prompt`）。
- 痛點：Yuralume 的 Prompt Studio 面向進階模板覆寫，玩家在日常聊天／同場中若臨時想調手感（如「這幾輪多說話少旁白」「回覆短一點」「不搶話」「加強主動性」「先聽我說」「男角色近景強化」），缺乏一鍵開關或角色級輕量作者註。
- 方向：在角色設定／聊天快速面板新增可即時勾選的回覆偏好晶片＋簡短自訂「作者註（Author's Note）」，於 volatile 尾端（近歷史深度）注入以避開破壞 `stable_prefix` KV-cache；可與 `I-08` 乙女感選項整合。
- 相關：`I-08`、`I-28`、`F-24`。 (by Antigravity)
- 設計文件（`Status: Draft`，待 owner 確認 §11 `Q1`–`Q5`）：[TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md](TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md)。 (by Antigravity)

### I-53 末輪回覆多版本重生成與左右切換（Swipe / Variants）

- 來源：參考 `mios-room`（`Models.kt::withGeneratedVariant`/`steppedVariant`、`ReviewActions.kt`）。
- 痛點：Yuralume 目前僅有「撤回最近一輪」毀滅性刪除，無法對同一個玩家輸入「多骰幾版並左右切換比較」。
- 方向：保留末輪助理回覆的多個候選版本（含耗時／token 統計），重生成時以非破壞式預覽串流，中途取消不覆蓋原回覆；需與 Yuralume 既有 `TurnUndoService` 與 `post_turn` 協同（切換版本時回滾舊版衍生副作用並以選定版本重跑 `post_turn` 或延遲提交）。
- 相關：`I-28`、`I-51`。 (by Antigravity)

### I-54 跨模型家族參數相容護欄與長回覆防截斷自動續寫

- 來源：參考 `mios-room`（`GenerationControls.kt`、`AiClient.kt` `twintail` 雙馬尾續寫）。
- 痛點：不同雲端／中轉／本地模型對採樣與長度參數規則各異（如 Claude 4.x 禁同時傳 `temperature` 與 `top_p`、Opus 4.7/4.8 固定採樣、OpenAI 推理模型須用 `max_completion_tokens` 且拒採樣、DeepSeek 思考模式對 `temperature`/`top_p` 的限制、部分中轉不支援 `stream_options.include_usage` 或送出 `"error": null`）；另創作專區長篇或正統 RP 遇 `finish_reason="length"` 或未閉合區塊時易攔腰截斷。
- 方向：(1) 在 LLM Adapter 層建立模型家族參數相容矩陣與 `include_usage` 400/422 自動降級、首字前暫時過載單次重試；(2) 新增可選防截斷自動續寫（偵測 `finish_reason=length` 或未閉合 Markdown/標籤，在上下文預算內自動補發最多 1 次無縫續寫並合併為同一回覆，特別造福創作專區與長篇 RP）。
- 相關：`I-07`、`I-46`、`I-48`、`I-28`。 (by Antigravity)
- 設計文件（`Status: Draft`，待 owner 確認 §11 `Q1`–`Q5`）：[TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md](TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md)。 (by Antigravity)

### I-55 聊中互動社群貼文卡片（共看貼文與樓中樓討論）

- 來源：參考 `mios-room`（`CommunityIntent.kt`、`CommunityNote.kt`）。
- 痛點：Yuralume 已有 `LumeGram`（角色自己發的動態牆）與 RSS 新聞，但聊天中尚未有「角色順手轉發一篇模擬社群／小紅書趣帖，兩人一起吃瓜看評論區」的互動玩法。
- 方向：新增輕量意圖分流（`CHAT` / `CHAT_AND_POST` / `POST`，避免一般閒聊亂觸發）與結構化分享貼文卡片（虛構作者、標題、正文、地點、標籤、多層評論）；玩家可直接點進卡片樓層回覆網友，由 AI 以該網友口吻接話，並將貼文與討論紀錄轉為摘要回流主聊天脈絡。需評估與現有 `LumeGram` 及外部通道（Telegram 純文字降級）的呈現銜接。
- 相關：`I-08`、`I-04`。 (by Antigravity)

### I-56 創作專區／長回覆「按行選段配圖」與同位歷史圖庫挑選

- 來源：參考 `mios-room`（`Paintbox.kt`、`PaintboxScreen.kt`、`DrawingQueue.kt`）。
- 痛點：目前創作專區僅整幕單圖、聊天僅 `/pic` 單張即時圖，無法針對長故事或精采 RP 回覆中的「特定幾段／幾行」事後補畫插圖並在同一位置保留多版候選圖切換。
- 方向：允許玩家在短篇小說、分歧劇場或長回覆中勾選 1 至多行原文，選用「AI 提煉畫面描述」（依 Provider 自動輸出自然語言或英文視覺標籤），透過既有 `I-49` `ResourceSlotGate` 排入背景佇列逐張生圖，錨定於指定段落下方並提供同位置歷史圖庫一鍵替換（原文變更時以雜湊防錯掛）；同時可評估於生圖 Provider 增援 NovelAI（含 `v4_prompt` 與 ZIP 解包）。
- 相關：`I-11`、`I-16`、`I-48`、`I-49`。 (by Antigravity)

### I-57 獨立「小說式 AIRP 玩法」模式（同角色多玩法切換，參考 `mios-room`）

- 用戶想法（初步概念，待後續細磨）：雖然小說式 AIRP 與 Yuralume 核心的「真人陪伴式」定位不同，但既然 Yuralume 的記憶與角色系統已相對獨立，可以讓**同一個角色支援多種不同玩法**（例如日常真人陪伴、小說式 AIRP、以及未來的 `I-14` 乙遊模式）。
- 入口定位待定：放在「創作專區」內成為互動長篇玩法，或另開獨立新分區（與日常陪伴聊天清楚分開，不互相干擾）。
- 核心設計待細磨問題：
  - 記憶邊界：與主陪伴模式的記憶要「完全獨立（獨立存檔／平行世界）」、「唯讀承接既有記憶與關係但預設不回寫主世界」，還是「可選結算寫回」？
  - 與 `I-28`（正統 RP 模式）的分工：`I-28` 偏聊天串內的長篇 RP 語體／模式，本項偏「同角色可開啟獨立小說式 AIRP 玩法場次」的產品框架。
  - 行程與主動訊息隔離：進入小說式 AIRP 場次時不應受現實牆鐘行程、忙碌延後或日常主動訊息打斷。
- 參考專案：朋友自製開源 Android AIRP App [`xfish987/mios-room`](https://github.com/xfish987/mios-room)（參考其同角色 `book` 閱讀模式 vs `chat` 聊天模式雙會話分流、獨立記憶存檔切換／合併、一則一頁沉浸排版、對白著色、場記卡／情境狀態列、`<w2g>` 行動選項、世界書按需觸發與小說演繹模式）。
- 相關：`I-28`、`I-14`、`I-11`、`I-13`、`I-51`、`I-52`、`I-53`、`I-56`。 (by Antigravity)

## Change Log

Earlier Change Log entries (2026-10-21 through 2026-12-13 `I-40 → done`) are
archived in `docs/archive/IDEAS_BACKLOG_ARCHIVE.md`.

- 2026-12-27 Implemented & verified Tier 1 AIRP enhancements (zero DB migration, owner approved `Q1`–`Q5` = all `A`): `I-54`/`F-43` (`85adbf5`, 144/144 pytest), `I-52`/`F-44` (`deef864`, 4/4 + 22/22 + 109/109 pytest + frontend build), and `I-51`/`F-45` (`8515475`, 9/9 + 19/19 + 6/6 + 109/109 pytest + frontend build, w/ dual-gate NSFW excerpt exclusion); moved `I-51`, `I-52`, `I-54` to `in-progress` pending Coolify 4-role deployment & owner playtest. (by Antigravity)
- 2026-12-26 Drafted unified zero-migration Phase 1 design reference [TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md](TIER1_AIRP_ENHANCEMENTS_I54_I52_I51_REFERENCE.md) covering Track A (`I-54`), Track B (`I-52`), and Track C (`I-51`) with decision questions `Q1`–`Q5`; moved `I-51`, `I-52`, `I-54` to `designed` awaiting owner approval. (by Antigravity)
- 2026-12-26 Added `I-57` (`idea`) for a dedicated novel-style AIRP gameplay mode (under Creator Studio or a standalone section) allowing the same character to be played across multiple modes alongside companion chat and future `I-14` otome mode, noting `xfish987/mios-room` as reference; bumped `Next ID: I-58`. (by Antigravity)
- 2026-12-26 Analyzed external AIRP app `xfish987/mios-room` and integrated transferable ideas into backlog: updated `I-08`, `I-13`, `I-24`, `I-28` notes, added `I-51` (hybrid RRF memory + verbatim evidence guard + excerpt pinning), `I-52` (per-character Author's Note + lightweight reply-preference toggles), `I-53` (last-turn reply variants / swipe), `I-54` (cross-provider parameter compatibility matrix + anti-truncation auto-continuation), `I-55` (in-chat interactive community note card & threaded replies), and `I-56` (per-line story/reply illustration paintbox + gallery + optional NovelAI); bumped `Next ID: I-57`. (by Antigravity)
- 2026-12-26 Added `I-50` (`designed`) and drafted [CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md](CHOCOCHIP_WRITING_AESTHETICS_AND_STYLE_SPLIT_REFERENCE.md) (2×2 Cloud/Local × SFW/NSFW fusion of ChocoChip 1.5 craft across Studio and Chat: separate SFW/NSFW Studio writing styles w/ 2 new SFW presets & 3 PO18 NSFW presets + 3 toggles, auto Cloud/Local tiering, default lightweight SFW `stage` aesthetic hint keeping `messaging` byte-identical, Cloud/Local NSFW `stage` template split; zero DB migration); bumped `Next ID: I-51`; awaiting owner approval before implementation. (by Antigravity)

- 2026-12-26 Implemented & verified `I-48` (`F-41`, `STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md`, zero DB migration): per-work `studio_nsfw_store` (TTL-safe `configured_target`), 3 externalized NSFW Studio addons, all 8 executors routed with `max_tokens >= 2048` floor + NSFW sampling precedence + hybrid memory filtering & local planner fallback, self-host `_build_scene_image_port` wired to `ActiveProviderSceneImageAdapter` with strict `image_profile_id=None` skip/refuse (zero fallback), `BranchingDramaService.start_session` `P0` scope fix, single-slot serial scheduling (Fusion direct-output + 1-round `spot_only` manual polish; Branching `concurrency=1` + `initial_outline_depth=1` + `prefetch=1` + skip critic/polish), `StudioNsfwOptions.vue` + 3-locale i18n, 611/611 pytest & `frontend npm run build` green; moved `I-48` to `in-progress` pending deploy & owner playtest. (by Antigravity)
- 2026-12-26 Revised `I-48` ([STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md](STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md), v2) on top of live `I-49` (`fcb7f7d`): reuse `ResourceSlotGate`/`GatedChatModel.is_single_slot` & `StudioLeaseSession` heartbeat, fix self-host `_build_scene_image_port` bypass + TTL-safe `configured_target` image routing, add `start_session` `P0` scope, `hybrid` NSFW memory filter & cloud-refusal fallback to local planner, `max_tokens >= 2048` floor, 3rd addon (`nsfw_interact_addon.txt`), and Fusion manual-polish 1-round `polish_spots` cap; recorded 3 verified Studio facts in `docs/atlas/change-map.md` §13; awaiting owner sign-off on `A`/`B` before implementation. (by Antigravity)
- 2026-12-25 Implemented `I-49` (`F-40`, `UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md`) across all 3 layers (zero DB migration): unified cross-process `ResourceSlotGate` on `background_runtime_leases` (`P0`–`P4`, heartbeat renewal, re-entrancy guard), `GatedChatModel`/`GatedImageProvider`/`GatedEmbedder` (zero overhead when unset), `max_concurrency`/`resource_pool`/`timeout_seconds` catalog + validation + 3-locale i18n, `NsfwLocalExecutionGate` convergence + orphan `LLMSerialisationGate` removal, `ShadowDryRunWorker` P4 `+30s` busy-defer, `WorldEventScheduler` P4 scope, `chat_turn_aux` single-slot Wave 2 serialization; moved `I-49` to `in-progress` pending deploy & owner playtest. (by Antigravity)
- 2026-12-25 Added `I-49` (`designed`, priority 1) and drafted [UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md](UNIFIED_PROVIDER_SCHEDULING_AND_LOCAL_GATE_REFERENCE.md) (3-layer unified cross-process `ResourceSlotGate` on `background_runtime_leases` w/ P0–P4 priority, heartbeat renewal, zero-overhead cloud pass-through, optional `resource_pool`, worker P4 `+30s` defer, `WorldEventScheduler` P4 scoping, `connector` `BACKGROUND_BACKEND=postgres` alignment, converging `NsfwLocalExecutionGate` & orphan `LLMSerialisationGate`; zero DB migration); bumped `Next ID: I-50`; awaiting owner approval before implementation. (by Antigravity)
- 2026-12-25 Added `I-48` (`designed`) and saved [STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md](STUDIO_NSFW_AND_LOCAL_SCHEDULING_REFERENCE.md) capturing owner decisions `Q1`–`Q4` (both Fusion Story & Branching Drama, hybrid + standalone local-only, Fusion direct-output 0 polish rounds, Branching serial 1-at-a-time auto-prefetch images honoring `image_profile_id=None`); bumped `Next ID: I-49`; paused pending full-system scheduling/concurrency review. (by Antigravity)
- 2026-12-25 Implemented & verified `I-47` (`F-39`, `NSFW_MODE_OPTIMIZATION_REFERENCE.md`, Phases 1–5: 6 externalized female-oriented NSFW templates w/ stage/messaging split & proactive foreplay, bare numeric state + boundary template, compact intimate register, footer anchor, interference suppression, `novelty_gate` Option A, `NsfwModeTarget` sampling/`local_friendly`/limits + Admin UI + 3-locale i18n, `LLMNsfwSafeSummarizer` retry + `nsfw.safe_summary` event + batched JSON w/ serial fallback clearing `PF-08`, `NsfwLocalExecutionGate` CAS lease w/ foreground priority wrapping stream open/prefill, lean context `13,306 -> 5,229` chars, Telegram `/nsfw` commands; also caught & fixed `build_parts()` missing `nsfw_local_friendly` and `schedule.py::_schedule` undefined `_loc`); moved `I-47` to `in-progress` pending deploy & owner playtest. (by Antigravity)
- 2026-12-25 Refined `I-47` (`NSFW_MODE_OPTIMIZATION_REFERENCE.md`) against owner's actual Strata `qwen3.8-flash-next-sc117-abliterated-iq3_xxs` specs (32K resident KV / 64K max, 6000-token reasoning budget, `IQ3_XXS`): locked `L1`, bumped lean context defaults to `12` messages / `8` memories, documented disabling reasoning override to prevent timeout/over-deliberation, and tightened §4.1 prompts into positive high-density `IQ3_XXS`-friendly phrasing; awaiting final go-ahead on `L3`. (by Antigravity)
- 2026-12-25 Updated `I-47` (`NSFW_MODE_OPTIMIZATION_REFERENCE.md`): locked `Q1`–`Q5` decisions (Phases 1–3 + 4A/4B all in, strengthened foreplay & female sensory stimulation, `novelty_gate` Option A, `/nsfw` command approved, 30m TTL unchanged) and added **Phase 5 (local single-slot model friendly mode)** backed by code audit (7–13 calls/turn → 3 serial calls w/ batched safe-summary, CAS lease single-slot gate w/ foreground priority, lean context 13k–24k → 4.5k–7.5k chars preserving KV-cache, unlock streaming when image disabled + configurable `max_tokens`/`request_timeout_seconds`); awaiting final sign-off on `L1`–`L3`. (by Antigravity)
- 2026-12-25 Added I-47 (designed) and drafted `NSFW_MODE_OPTIMIZATION_REFERENCE.md` (female-oriented proactive pacing without OOC, stage/messaging split, 6 prompt templates for customization, conflict fixes & recency anchors, interference suppression, `novelty_gate` mode awareness, dedicated `NsfwModeTarget.sampling`, `PF-08` summary retry/metrics, and optional `/nsfw` command; zero DB migration, `PF-19`-safe); bumped `Next ID: I-48`. (by Antigravity)
- 2026-12-20 Implemented Phase 1 (`I-21` stage schedule writeback + `operator_wish` guard fix) and Phase 2 (`I-05` co-presence proactive messaging routing external stage → WebUI fallback with 15m idle / 2h window, `ChannelBindingsPanel.vue` `🔔/🔕` toggle, zero migration) as `F-37`; moved `I-05` to `in-progress` pending deployment and owner playtest. (by Antigravity)
- 2026-12-20 Drafted `COPRESENCE_SCHEDULE_AND_PROACTIVE_REFERENCE.md` (Phase 1: stage-aware post-turn schedule writeback + `operator_wish` guard fix for `I-21`; Phase 2: co-presence proactive messaging routing external stage → WebUI fallback with 15m idle / 2h window for `I-05`, zero migration); marked `I-05` `designed` awaiting owner approval. (by Antigravity)
- 2026-12-19 Added I-46 (designed) and drafted `STUDIO_PROSE_AND_FICTION_QUALITY_REFERENCE.md` (Studio AI-prose detox, Critic/Polisher voice-blindness fix, fiction cadence evidence, and optional style presets/anchors backed by 2025–2026 AI fiction practices) plus recorded verified Studio pipeline facts in `docs/atlas/change-map.md` #13; bumped `Next ID: I-47`. (by Antigravity)
- 2026-12-19 Deployed & verified I-45 (`F-34`, commit `1736f24`, digest `sha256:02bd0e4443a5...`, zero migration, Coolify 6/6 healthy, HTTPS/media/heartbeats/Telegram verified, `site.llm_sampling` Admin UI sliders live, Jc 48 duplicate/generic `phrase_habit` rows cleaned `473 -> 425` and `speaking_style` updated); set `in-progress` pending owner playtest before marking `done`. (by Antigravity)
- 2026-12-19 Added I-45 (designed) and drafted `SPEECH_DIVERSITY_AND_NATURAL_PROSE_REFERENCE.md` (Phases A–E: phrase_habit loop fix, retry/footer order, proactive diversity, cadence/positive framing, sampling/retry bump, and natural Chinese prose / AI-prose detox) plus synced verified structural findings to Atlas; bumped `Next ID: I-46`. (by Antigravity)
- 2026-12-19 Owner verified I-44 live («立即重新推演» succeeded); marked I-44 done and archived to `docs/archive/IDEAS_BACKLOG_ARCHIVE.md`. (by Antigravity)

- 2026-12-19 Deployed & verified I-44 (`F-32`, commit `7b79b10`, digest `sha256:173ef37bcb3a...`, PG backup verified, single-shot Alembic `c4p0s7ag10065` → `r3l4ev0l10066`, Coolify 6/6 healthy, HTTPS/media/heartbeats/Telegram verified); pending owner UI playtest before marking `done`. (by Antigravity)
- 2026-12-19 I-44 (`F-32`) implementation completed (backend, Alembic `r3l4ev0l10066`, prompt renderer + 6 consumers, Dream hook, API, frontend UI + i18n, 212 passed pytest + `npm run build` exit 0); awaiting production PG backup & migration approval. (by Antigravity)
- 2026-12-19 Owner approved I-44 (Q1–Q4 locked, sequence Phase 2 → Phase 3 → I-44). (by Antigravity)
- 2026-12-19 Raised I-44 priority to 1, marked designed, and drafted `RELATIONSHIP_EVOLUTION_ORIGIN_SPLIT_REFERENCE.md` (awaiting owner approval on Q1–Q4 and Phase 2/3 sequencing). (by Antigravity)
- 2026-12-19 Updated I-07 (added owner requirement for bounded per-request / first-token timeout before failover) and added I-44 (separate immutable relationship origin from evolving current relationship state); bumped `Next ID: I-45`. (by Antigravity)
- 2026-12-13 Added I-43 (image generation resilience & LumeGram text-only fallback optimization after production feed post hit transient upstream 504 with no retry; baseline recorded in docs/atlas/change-map.md §8, relates to I-07 and PF-18). (by Antigravity)
- 2026-12-13 Archived 13 completed/merged/parked items (I-09, I-15, I-18, I-26, I-30, I-31, I-34, I-35, I-36, I-37, I-39, I-40, I-42) and historical Change Log entries (2026-10-21 to 2026-12-13) into `docs/archive/IDEAS_BACKLOG_ARCHIVE.md`; set `Next ID: I-44`. (by Antigravity)
