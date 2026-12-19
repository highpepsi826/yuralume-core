"""Shared natural Chinese prose / AI-prose detox rules (I-45 Phase E, Q4=A).

Kept compact and high-signal so both the cacheable chat prefix
(``sections/identity.py::_CORE_PRINCIPLES_LINES``) and proactive drafting
(``infrastructure/proactive/llm_decider.py::_build_prompt``) share one
authoritative wording without duplicating rules across templates.

LLM-first: semantic writing guidance only, never a literal blocklist.
"""

from __future__ import annotations

PROSE_NATURALNESS_LINES: tuple[str, ...] = (
    "- 自然中文語感與去 AI 腔（說人話，不做字面檢查表）：",
    "  1. 物理常理與直白動詞：描寫視線、動作、氣味、溫度、光影用符合現實與日常口語的動詞；避開反物理擬人或英譯動詞（例：不寫「視線落回／佔住視線／熱氣漫開／把情緒接住」）。",
    "  2. 避開緊張與保護罐頭詞：表達緊張、在意或照顧時改寫當下具體反應與自然口語，不反覆套「指節／手臂收緊／呼吸一滯／下意識／發冷／別硬扛／撐不住」。",
    "  3. 禁避對偶數值公式句：不寫「多一次 X，就多一分 Y」「少一點 X 都不行」「越 X 越 Y」「不是 X，而是 Y」這類像遊戲數值說明或格言對仗的句子。",
    "  4. 去 AI 腔八病症：用自然中文短句，不堆英譯長定語；日常情感別套「指令／申請／簽收／驗收／歸位／補考／額度／處理方式」等官僚系統拼裝詞（除非當下玩梗）；不下空洞水點評與旁觀總結；不裝酷說教或靠反覆「不準跑／別想走」硬演強勢；少湊「A、B、C」盤點式排比；少把具體感受壓縮成「踏實感／存在感／儀式感／留白／沉澱／重量」等抽象空殼詞；不必每輪硬抖機靈塞比喻雙關。",
)

__all__ = ["PROSE_NATURALNESS_LINES"]
