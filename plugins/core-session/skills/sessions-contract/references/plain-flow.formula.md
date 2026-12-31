---
title: "plain 流程（CoverLaw）：一般 ACS 白話與中心白話的取材、認領、落檔、回報"
kind: reference
persona: fos
created: 2026-11-12
source:
  - .ai-core/tasks/260101-demo-c75237/references/r01-template-family-design.md
  - text-to-plain/SKILL.md（封存，本文逐字搬入）
---

# plain 流程（sessions-contract CoverLaw）

> 格式歸 `plain-template`／`hub-plain-template`，ACS 流程歸本檔；`$SV`＝`/text-to-template {x} …` 的 `resolve` 回傳之 `writer_path`（`sessions-contract/scripts/session_views.py`，XpkgLocateLaw）。
> 以下 CoverLaw 的逐輪流程適用未切換首頁的卡。

$$CoverLaw: plain(acs) = Mode→Gap（plain-claim：最新 plain 之後∪最近 20 輪未覆蓋）→Read→Render(`plain-template`|`hub-plain-template`)→`plain-write`→Confirm；已有 plain 的 turn 不重寫$$
$$PlainLedgerLaw: 子卡白話=item 帳（src=`{acs}/{turn}/{編號}`）；Cover⊥{hub 擱置,對話直出}：兩者只改顯示（不送中心、不畫卷軸、不響鈴、不列指標），白話照寫；免白話⇔RoutineNoPlainLaw；∵白話缺⇒item 身分斷、TASKLIST 無從同步$$
$$PlainItemSyncLaw: `plain-write`(ACSMode,¬中心卡)→`item_acceptance.sync_from_plain`=`bind_from_plain` (⚖️／🔧→建項目；provisional→白話類別接管)⊕`notify_writeback` (📣／📌→收尾)；⊥卷軸開關；回傳 items_sync| items_sync_error (¬擋落檔)；UnitIdLaw：src 輪號=提案出現輪 (T1 D{t}.k≡白話 D{turn}.k)$$

## 不變式（φ₁..φ₅；日期與使用者原話在 `resources/ledgers/cases.ndjson`）
$$φ_1: Gap 與輸出檔名只由 `plain-claim` 認領（O_EXCL 佔位）；來源 turn 只讀回傳的 turns_abs[ ]∵多窗同補會重複、字串排序會讀錯輪｜執 `sv_plain.py`$$
$$φ_2: plain 只經 `plain-write` 落檔（frontmatter、進度行、檔名由腳本注入）∵手寫會缺 frontmatter 與進度條｜執 h24$$
$$φ_3: T_2⊇ T_1 全部事實＋必要背景（資訊量守恆）；每塊以穩定編號開頭；引用他 turn／項目一律寫 scroll 指標∵使用者逐塊閱讀、對現況不熟｜執 `plain-write` 各 Gate$$
$$φ_4: AI 產、要給使用者看的 md⇒∃ plain；整輪只剩交棒／收尾／日常發佈且無待裁⇒免 plain（寫 plain-needless 標記）∵使用者時間有限｜執 `plain_skip.py`$$
$$φ_5: plain⊥session-send（預設分離）；對話只回指標，不貼內容∵寫與送是兩個決定｜自律$$

## 開發端收尾是否要叫醒本卡討論端

依 §二十二，本輪只有進度或符合免白話規則，且沒有續開、未結待裁、使用者或討論端待辦、回中心等理由，T1 只落檔。一般卷軸有實質結果缺白話就響。首頁模式改查 `item_plain`，項目缺白話、清單或首頁帳無法確認都照響。判不出時保留通知。省鈴不建立佔位、不推進已讀位置，不改 `plain-claim` 的補洞規則。

## 首頁模式

`hub_feed_live.card_live` 回傳中心名時，討論端只在項目有以下進度時寫 `item.plain`：

- 新的待裁或要使用者做的事。
- 項目做完。
- 狀態有使用者會在意的變化。

一般開發進度不寫白話。中心討論端負責首頁彙總。從 `plain-claim` 回傳的 `home` 與 `item_plain[]` 取材，對符合上列條件的項目執行 `tasklist_io.py {task} plain {id} 鍵=…`，鍵照該項 `keys`，內容依 `plain-template`。來源事實尚無所屬項目時，請開發端先建項目。首頁模式不轉逐輪白話或 callback 白話，也不跑下文舊卷軸步驟。本輪已寫好的項目依 `chat-template` 回報。

## 〇、中心 ACS（hub-plain）：腳本先行

```
子卡討論端 plain ─(send 回報模式)→ 中心「開發端」
中心開發端：python3 "$SV_DIR/hub_intake.py" {中心} {回報 writer 檔}   # 分類＋缺欄＋hub-turn 草稿（＝原文／{補}）
            → 只補 {補} 欄、✂ 複核 → turn-write（hub-turn-template）；digest_only＝只記 hub-digest，不開 hub-turn；plain-pending＝子卡 plain 只有認領標記，稍後重跑、不入摘要帳；plain-needless＝免白話、不重跑、不入摘要帳，同輪 T1 的待裁與要你做仍照看
中心討論端：python3 "$SV_DIR/hub_render.py" {中心} --turn N [--out 本文檔] [--apply]
            → 從子卡 plain 搬「＝原文」欄（`plain_by: hub` 且有可用 T1 時優先取 T1，精煉欄進 needs_plain）＋填開發端補的欄＋六類排序＋句子層剝除；needs_plain 為空且無 own_lines 即直接 plain-write
            → 否則討論端只把 needs_plain 的精煉句翻成口語、own_lines（中心自己的輪）照 hub-plain-template 寫，再 plain-write --from-file
```

`$SV_DIR`＝`$SV` 所在目錄。中心 ACS 的白話一律照 `hub-plain-template`（七類 💬 自由格式→🔔 提醒→📣 通知→📌 待辦→⚖️ 待裁→🔧 優化→👀 觀察，依序；TypeFlowLaw；SSOT＝`hub_kinds.py`）；pareto／trim 雙軌、RelayCopyLaw「cp＋中心補註＋中心略」、CallbackPlainLaw（中心）退場。
- 一份 hub plain 只對一份來源回報；中心自己的輪用中心自己的編號。
- 一般 ACS 收 `--callback` 照舊走下文 CallbackPlainLaw（討論端轉白話）。

> 目的：開發端產物過於精煉，討論端以白話呈現其**完整內容與背景**，供使用者理解驗收。

## Step 1: Mode

$$Mode(A_1)=ACS id（`{[repo:]yyMMdd-[hhmmss-]slug}`）→ACSMode | 既存檔案路徑→FileMode | slug→FileMode，src=`tmp/{slug}.md`$$

## Step 2: Resolve

### ACSMode（Gap）

$$Gap = ( end(最新 plain), max{n|`TurnsDir(develop)/{n}-ai.md`} ]∪Backfill（最近 20 個 ai turn 內未被任何 plain 範圍涵蓋者；無 plain→自第 1 輪起；窗外舊洞不追）$$
$$Gap=∅→先跑 CallbackPlainLaw，仍無待轉者才 STOP，對話恰一行 無新檔。；只讀 `turns_dir(acs,develop)`；輸出=逐 turn 各一檔 `{n}-ai.plain.md` (T_2⊇ T_1；`--merge` 已移除，舊合併檔照常解析為已涵蓋)，與來源同級$$
$$ClaimLaw=φ_1：`python3 "$SV" plain-claim {acs} --apply`→{result,gap,turns[ ],turns_abs[ ],claim[ ]}；result=無缺口→STOP；ok| takeover→只讀 turns_abs（絕對路徑、數值排序）、只寫 claim 所列檔；空佔位逾 10 分鐘＝前窗中斷，可接手；**禁** 自算 Gap、自定檔名、`ls｜sort｜tail` 自挑最新輪$$
$$ReadAidLaw（φ₄）: AI 產（`*.formula.md` 或 frontmatter `author` 帶 AI 署名 `ai:{model}/{role}`、Claude／Opus／Sonnet／Haiku／Fable／worker／agent／子代理；排除 `*.plain.md`、turn 檔、無 frontmatter 或 author 為人名者）且要給使用者看的 md⇒∃ plain；**MUST** AI 寫此類 md 時帶 `author: ai:{model}/{role}`；使用者手寫與匯入原件免轉$$
$$RoutineNoPlainLaw（φ₄）: Gap 內 develop ai turn 整輪只剩交棒／換窗、收尾無新結果、FOS 日常小版本發佈或單行派工，且無 ⊢待裁／待批／推翻／你→plain-claim 以 O_EXCL 單行寫 `<!-- plain-needless reason={交棒|收尾|派工|日常發佈} ts=… -->`（回傳 no_plain[ ]；不入 claim、不響 plain 鈴、非卷軸單位；逾時佔位命中同判準亦轉免 plain）；寧顯示勿誤藏：任一內容行非上三類或發佈帶功能升級→照常寫；T1 元資料行 + goal:／+ verdict: 不算內容；交棒型中心指標指到無編號子卡白話不算缺來源（handoff_src[ ]）；入口 `session_views.py plain-needless {acs} --turn N.. --apply`，實作 `plain_skip.py`$$
$$ReadAid（收集）: plain-claim 回傳 read_aid[{src,plain,state}]（Gap 內 ai turn 之 ⊢ 行全收、其餘限 `.ai-core/tasks/` 產出或含拜讀／請看／審閱之 md，且過 ReadAidLaw；plain 缺=missing、早於 src=stale；`sv_discuss.formula_read_aids`）→turn plain 渲染完後逐檔 FileMode 補（stale 加 `--force`）；turn plain 引用該文件時連寫 plain 路徑；開發端自產這類文件時同輪自補 plain$$
$$RangeNameLaw（sessions-contract）: plain=附屬檔，¬取號、¬登 SESSIONLIST 回覆欄；end(最新 plain)=檔名範圍終點 b（舊式 `{a}-{b}.plain.md`、`{a}.plain.md` 同解析，不回溯改名）；只 plain `-ai` 檔，不 plain `-user`／`-writer-*`（唯一例外：`-writer-callback-*`，見 CallbackPlainLaw；`-writer-relay` 恆不 plain）$$
$$CallbackPlainLaw（結案回報要讓討論端轉白話給使用者；plain-claim 只掃 develop 側 `-ai`，不涵蓋此類，故由本 skill 自掃）: ACSMode 於 plain-claim 之後（含「無缺口」時）∀ f∈`InboxDir(acs)/{k}-writer-callback-{他 acs}.md`（`InboxDir`=`turns/discuss`，舊式無 turns/develop 者=`turns`）∧¬∃ 同名同目錄 `{k}-writer-callback-{他 acs}.plain.md`→FileMode 逐檔轉（命名同 FileMode：去 .md 加 .plain.md）；認領=`session_views.py plain-write {src} --claim --apply`（O_EXCL 建 `<!-- callback-plain-claim ccs={ccs8} -->` 佔位；回 result=已認領＝他窗認領→略過該檔；禁 shell `set -C` 重導向，h24 會擋）；Read=該回報全文；回報引用之目標 ACS turn／產出檔可唯讀補背景（DecisionContextLaw），不改他端；Render=T2（一句話＝哪個 ACS 結案了什麼；要你做／要你決定照 T2 規則）；frontmatter 照 plain-frontmatter 表，progress 省略；對話依 `chat-template` 分組；窗外不追：只轉尚無 plain 者，已有 plain 不重寫$$

### FileMode

$$stem=basename(src,`.md`)；plain_stem={contains(stem,`.`)｜→stem.rsplit(`.`,1)[0]+`.plain`； else｜→stem+`.plain`}；plain=dir(src)/plain_stem+`.md`$$

> 範例：`/tmp/260101-demo-c29902.md` → `/tmp/260101-demo-c29902.plain.md`；`xxx.formula.md` → `xxx.plain.md`。

## Step 3: Read

$$Read(Gap 內各 turn| src)→HighContent（完整讀取，逐檔單讀）$$

## Step 4: Render（T2，格式恆定）

> **StrongRef**：What＝T2 骨架（一句話／Q{i} 節／D{turn}.{k} 要你決定（必附背景）；落檔閘 PlainContentGate：標題不截半句、只丟路徑的節／同句重複／缺背景／要你做只丟指令沒附可審內容（TodoContentGate：T 塊提到清單、提案、空格等須逐項列或附檔連結）一律被 plain-write 拒絕，中心 plain 須 cp 子卡內容（D201.1）／T{k} 要你做／討論端補充＋直答、回報兩變體）／When＝Render 之前／**MUST** 讀取 `.claude/skills/plain-template/SKILL.md` 照填（骨架正本；落檔閘細則見 `sessions-contract/references/session-schemas.md` §二十 T2）。卷軸顯示時 frontmatter 會被剝除，本文須自足；路徑寫行內 `code`，不用 md 連結。
$$T2 恆為 md 渲染友善、非純文本；結構=## 分節（每 Q 一節）+清單／表格／引用；**粗體** 標關鍵詞（每段≤2）；`code` 標指令／路徑／變數；標記限{✅ 完成,🔄 進行中,⏸ 暫緩,⚠️ 注意,📌 要你做}；**禁** 花俏（HTML 色字、巢狀>2、裝飾性 emoji、空標題）；守恆律、FullPathInline 不變$$
$$ItemIdLaw／PointerLaw=session-schemas §二十 T2 ItemIdLaw：每塊 ## 標題以穩定編號開頭（`Q{i}｜`、`D{k}｜⚠️ 要你決定：…`、`T{k}｜📌 要你做：…`；一句話／討論端補充不編號），**禁**同 plain 重號、用 ### 當編號塊、多條待裁塞同一塊；T1 ⊢你對照行（形如 D{n}.{k}→看 turn {n}）不產 D 塊、不新編號，只在一句話下或 T 塊列一行指路$$
$$SourceLinkLaw: ∀ plain：出處／檔案引用=`[{檔名}](/.ai-core/…)` 連結，¬反引號純路徑；`plain-write` 自動轉換（程式碼區塊除外）$$
$$標記行律: T1 ⊢自決→一句話節下每筆恰一行 `🤖 已自決 {D}：{題白話}→{rec 白話}（不同意回「{D} 推翻」）`；⊢接續 R{g}/{cap}→恰一行 `🔄 自動接續第 {g}/{cap} 代：{免裁項白話摘要}`（觸頂／斷路之 ⊢待批照 T 塊；禁為 `-writer-relay` 寫 plain）；只講換窗的 Q／S 且無可動作項→恰一行 `🔁 本窗交棒：{一句白話}`（同輪有 ⊢待裁／待批照常成塊；`hub_handoff.py` HandoffOut 保底）；三者皆不成編號塊、不成卷軸單位$$

以**使用者 locale 語言（`.ai-core/personas/{user}/ledgers/locale.json`；{user}＝使用者人格，由 `persona_paths.config_path` 解析）之白話**渲染，須滿足：

$$守恆律（φ₃）: 不得因精簡損失語意或細節；T_2⊇ T_1 全部事實＋必要背景；normal plain 不受精煉律約束；口語化、術語先提名再白話解釋、補經驗脈絡（之前做過什麼→當初遇到什麼問題→現況→有哪些方案→為何選這個），T1 未寫者回原檔補、補不到才標開發端未說明；重述提問只在 T1 刪、T2 必帶背景；不只寫編號代稱、不以名稱解釋名稱；中心 plain 依上方 hub_render 流程與 hub-plain-template$$
$$TurnRefLinkGate: 提到別的 turn 一律寫 scroll 指標 `{acs} | {turn}`（裸 turn N 由 plain-write 補連結，對不到實檔拒寫）$$
$$讀者律：見 sessions-contract §二十 DecisionContextLaw（T_1 漏附白話由 T_2 回原檔補，¬照抄編號）$$

## Step 5: Write

$$ScriptWriteLaw（φ₂）: plain 只經 `python3 "$SV" plain-write {acs|src} --from-file {本文檔|-} [--turn N] [--title T] [--force] --apply` 落檔；模型只交本文（自 `## 一句話` 起），frontmatter、ProgressHead 進度行（本文第一行，禁手寫）、認領與檔名（沿用 ai turn 號 `{n}-ai.plain.md`）一律腳本注入，自帶者被剝除；已有實質內容者需 `--force`；stdout＝JSON{result,path,turn,progress}；**禁** Write 整份手寫與 Bash `cat <<EOF／echo／tee／python open` 寫 `*.plain.md`（`h24_plain_guard.py` deny）；草稿先寫 `$CLAUDE_JOB_DIR/tmp/` 暫存檔（名稱勿以 .plain.md 結尾）或 `--from-file -` 經 stdin；落檔後小修用 Edit（保留 frontmatter）；不覆寫 src、不在對話顯示內容；plain 恆以 YAML frontmatter 開頭，本文無 `>` 註解頭$$

> 欄位表 `plain-template`〈檔頭〉（原 plain-frontmatter.formula.md；notes 同名欄位＋plain 專屬欄位）由 plain-write 依表注入；模型不手填，僅在需要時以 `--title` 指定標題。

## Step 6: Confirm

對話分組依 `chat-template`，然後結束。

## 與 session-send 分離

$$plain 流程⊥session-send：預設分離；唯使用者本次對話顯式要求連續動作方可接續$$

## FORBIDDEN

$$FORBIDDEN=¬{回溯重譯最新 plain 以前的 turn; ACSMode 讀 develop 側以外的來源（不讀 discuss 側自身舊檔以外之他端目錄；例外：CallbackPlainLaw 之 `writer-callback-*` 及其引用檔唯讀）; 以精簡為由刪減事實、細節、背景; 路徑只集中文末、只寫編號代稱; 繞過 `plain-write` 手寫 plain（Write 整份、`cat <<EOF >`、echo、tee、python open()；h24 會擋）}$$
