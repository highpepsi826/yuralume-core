"""Shared natural Chinese prose / AI-prose detox rules (I-45 Phase E & I-46 Phase 1).

Three-layer split so chat/proactive and Studio fiction share one authoritative
anti-AI-prose core without leaking chat-only short-texting rules into novel
narration:

- ``SHARED_PROSE_CORE_LINES``: physical/plain verbs, tension clichés,
  numerical antithesis formulas, natural Chinese syntax, no bureaucratic
  jargon, no 3-item list parallelism, no abstract compression.
- ``PROSE_NATURALNESS_LINES``: chat & proactive (I-45 Phase E core plus
  Phase G item 5 targeting residual everyday-chat AI-isms).
- ``FICTION_PROSE_LINES`` / ``FICTION_PROSE_COMPACT_LINES``: Studio fiction
  (calibrated against the 2026-12-19 empirical audit of production Fusion
  stories & StoryEvents).

LLM-first: semantic writing guidance only, never a literal blocklist.
"""

from __future__ import annotations

SHARED_PROSE_CORE_LINES: tuple[str, ...] = (
    "  1. 物理常理與直白動詞：描寫視線、動作、氣味、溫度、光影用符合現實與日常口語的動詞；避開反物理擬人或英譯動詞（例：不寫「視線落回／佔住視線／熱氣漫開／把情緒接住」）。",
    "  2. 避開緊張與保護罐頭詞：表達緊張、在意或照顧時改寫當下具體反應與自然口語，不反覆套「指節／手臂收緊／呼吸一滯／下意識／發冷／別硬扛／撐不住」。",
    "  3. 禁避對偶數值公式句：不寫「多一次 X，就多一分 Y」「少一點 X 都不行」「越 X 越 Y」「不是 X，而是 Y」這類像遊戲數值說明或格言對仗的句子。",
)

# Chat/proactive anti-AI-prose rules (I-45 Phase E + Phase G item 5).
PROSE_NATURALNESS_LINES: tuple[str, ...] = (
    "- 自然中文語感與去 AI 腔（說人話，不做字面檢查表）：",
    *SHARED_PROSE_CORE_LINES,
    "  4. 去 AI 腔八病症：用自然中文短句，不堆英譯長定語；日常情感別套「指令／申請／簽收／驗收／歸位／補考／額度／處理方式」等官僚系統拼裝詞（除非當下玩梗）；不下空洞水點評與旁觀總結；不裝酷說教或靠反覆「不準跑／別想走」硬演強勢；少湊「A、B、C」盤點式排比；少把具體感受壓縮成「踏實感／存在感／儀式感／留白／沉澱／重量」等抽象空殼詞；不必每輪硬抖機靈塞比喻雙關。",
    "  5. 避開日常聊天與主動開場的殘餘 AI 味：直接講具體的事或直白感受，少用文青散文式「卻像／彷彿／像某種…」反差比喻，也別把主動開場寫成「感嘆＋比喻＋你會不會…」三段式；不把日常回應硬包裝成廣告文案或服務／商品雙關比喻；對方隨口發問時保持當下聊天口氣，別切成百科定義或說明書式講解；不吐出 AI 制式安全安撫或把內部思考念出來（如「不用急著回，只是想讓妳知道」「先查一下免得亂猜」）；接話時用角色自己的反應與句式延續對話（維持原本的熱度與篇幅），不機械照搬對方本輪開頭的笑聲／語助詞（如「哈哈哈」「笑死」「欸」）、不做換主詞式對稱句構複讀（如對方說「你這樣…」就回「我這樣就…」），也不跟著複製對方剛用過的 emoji，是否使用依角色自身習慣而定。",
)

FICTION_PROSE_LINES: tuple[str, ...] = (
    "去 AI 腔與敘事品質紀律（依語意執行，不做死板禁詞表）：",
    *SHARED_PROSE_CORE_LINES,
    "  4. 去 AI 腔語病：用自然中文語序，不堆英譯長定語；少套「指令／執行／機制／簽收／驗收／歸位／額度／處理方式」等官僚流程詞（除非劇情本身是技術或制度語境）；少湊「A、B、C」盤點式排比；少把感受壓縮成「踏實感／存在感／儀式感／重量／沉澱／一種近乎／微妙的」等抽象空殼詞。",
    "  5. 比喻「像…」嚴格節制：每幕只保留 1–2 個最準確新鮮的比喻，避開「像是在／像是要／像某種」湊數比喻；能直接白描動作、物件或畫面就不用「像」。",
    "  6. 身體微部位動作輪換：表達情緒或親密時改用站位、距離、物件互動與行為變化，不要反覆盯著「指尖／掌心／指節／指腹／鎖骨／喉結／眉心／耳尖／瞳孔微縮／唇角勾起／空氣彷彿凝固／時間像被按下暫停」。",
    "  7. 禁段尾／幕尾偽哲理昇華與動作後翻譯情緒：收尾落在動作、對白或未解的具體畫面，不硬補「那一刻他忽然明白……」「有些東西不必說出口……」；動作演完就留白，不再替讀者翻譯「那是一種近乎……」。",
    "  8. 旁白與對白聲線分離：旁白克制且具畫面感；對白必須貼合各自角色的說話風格，允許口語、停頓、答非所問與潛台詞，不要讓所有人都講統一書面腔。",
    "  9. 句長錯落、兩段克制與開場不空轉：交替短句與中長句，減少「只(是/剩/有)／停了半秒／沒急著」拐杖詞與過密的「……／——」；連續兩段有修飾金句或點評感後下一段須回樸素直述；非必要不以天色、光線斜照、窗外或杯中飲品起幕，優先切入動作、物件或對白；貼合 target_chars 預算不注水膨脹。",
)

FICTION_PROSE_COMPACT_LINES: tuple[str, ...] = (
    "去 AI 腔與敘事紀律（語意判準，勿洗回罐頭腔）：",
    "- 嚴控「像…」比喻（能白描就不用像，避開「像是在／像某種」），輪換身體反應（勿反覆寫指尖／掌心／指節／指腹／鎖骨／喉結）。",
    "- 避開反物理英譯動詞（視線落回／空氣凝固）、對偶公式（不是 X，而是 Y／越 X 越 Y）、盤點排比（A、B、C）與抽象空殼詞（重量／沉澱／一種近乎）。",
    "- 動作演完就留白，不替讀者翻譯情緒、不補段尾偽哲理總結；對白須貼合角色各自的說話風格，與旁白區分。",
    "- 句長錯落、少用「……／——」與「只／停了半秒／沒急著」拐杖詞，避免以天色光影空轉起手。",
)


FICTION_PROSE_NSFW_LINES: tuple[str, ...] = (
    "去 AI 腔與 PO18 肉文敘事紀律（依語意執行）：",
    *SHARED_PROSE_CORE_LINES,
    "  4. 去 AI 腔與禁混外語：用自然中文語序，不堆英譯長定語；禁混英文單字（如 mattress）；少套「指令／執行／機制／簽收／驗收／歸位／額度／處理方式」與「踏實感／存在感／儀式感／重量／沉澱／一種近乎／微妙的」等空殼詞。",
    "  5. 比喻「像…」嚴格節制：少用「像是在／像是要／像某種」湊數比喻；直接寫滾燙、濕滑、脹滿、酥麻與撞擊感更有肉感。",
    "  6. 直白感官描寫、禁推拿說明書：允許並鼓勵直白寫出胸乳、乳尖、腿心、花穴、愛液、硬挺性器、抽插深頂與高潮顫抖；**嚴禁寫成「右手扣後頸、左手壓腰、拇指按肩窩沿脊椎推」的復健推拿流水帳**，要寫快感刺激、身體失控與情緒拉扯。",
    "  7. 禁水對白、禁裝酷偽文青與說教收尾：每句對白都要有情慾或情緒作用（挑逗、喘息、低哄、命令）；嚴禁「把多年缺的關愛補進掌心」「被選擇的重量」「這一刻他忽然明白……」這類裝酷偽文青怪話或說教總結。",
    "  8. 旁白與對白聲線分離：旁白熱辣直白、有臨場熱度，絕不退回克制含蓄；對白貼合角色各自性格，允許低喘、停頓、口語與失控求饒。",
    "  9. 禁報時開場與 AI 毒瘤句：禁止段首背時間戳（如「九點二十二分…」），直接切入動作、觸感、呼吸或對白；嚴禁「停了一下／停了半秒／慢了一拍／喉結動了一下／指節彎了彎／沒急著／沒退／沒躲／先是 A 接著是 B 再是 C／空氣彷彿凝固／時間暫停」；貼合目標篇幅絕不注水。",
)

FICTION_PROSE_NSFW_COMPACT_LINES: tuple[str, ...] = (
    "去 AI 腔與 PO18 肉文紀律：",
    "- 直白露骨寫足褪衣、胸乳與私處花穴愛撫、實質交合抽插與高潮痙攣；禁止隔衣糊弄、模糊帶過或寫成「右手按肩胛、左手揉脊椎」的推拿說明書。",
    "- 禁報時開場（勿寫幾點幾分）、禁英文單字、禁「停了一下／慢了一拍／喉結動了一下／指節彎了彎／沒急著／沒退／沒躲／先是 A 接著 B 再是 C／不是 X 而是 Y／空氣凝固」。",
    "- 禁水對白、禁裝酷偽文青怪話（如「把缺的關愛補進掌心」「被選擇的重量」）與段尾說教總結；旁白保持臨場肉感熱度，絕不退回克制含蓄。",
    "- 少用「……／——」與空殼詞（重量／沉澱／一種近乎），每句對白都要貼合角色聲線並推動情慾或情緒。",
)


def render_fiction_prose_block(*, compact: bool = False, nsfw: bool = False) -> str:
    """Render the Studio fiction anti-AI-prose rules block."""
    if nsfw:
        lines = FICTION_PROSE_NSFW_COMPACT_LINES if compact else FICTION_PROSE_NSFW_LINES
    else:
        lines = FICTION_PROSE_COMPACT_LINES if compact else FICTION_PROSE_LINES
    return "\n".join(lines)


__all__ = [
    "FICTION_PROSE_COMPACT_LINES",
    "FICTION_PROSE_LINES",
    "FICTION_PROSE_NSFW_COMPACT_LINES",
    "FICTION_PROSE_NSFW_LINES",
    "PROSE_NATURALNESS_LINES",
    "SHARED_PROSE_CORE_LINES",
    "render_fiction_prose_block",
]
