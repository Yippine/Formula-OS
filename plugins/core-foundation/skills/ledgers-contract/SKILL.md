---
name: ledgers-contract
description: "帳本實體憲法（Layer 0）：三類 rule／state／log，一本一類；型別全域共享、實例落人格目錄、引擎蓋時間、同名律、核心帳本、變更紀錄月檔。"
user-invocable: false
layer: 0
blocked-by: []
blocks: []
references: [skills-contract, self-management-contract, emotion-contract]
related: [templates-contract, ledger-create, ledger-read, ledger-update, ledger-archive, ledger-link, ledger-sort, ledger-audit, hub-scroll-ledger, workflow-role-refine, entity-mark-observe]
type: contract
context-cost: medium
iteration: converge
scope: core
---

# ledgers-contract（帳本實體憲法）
各律出處、原話、日期與設計文件路徑＝`resources/ledgers/cases.ndjson`。
## 定義
### §0 命名（NamingLaw）
| 層級 | 中文 | English | 機械對應 |
|---|---|---|---|
| 整本 | 帳本 | ledger | 一個實例檔 `personas/{slug}/ledgers/{type}.{ext}` |
| 帳本的種類 | 帳本型別 | ledger type | `personas/ledgers/{type}.yaml`、`_meta/ledger-type.schema.json` |
| 事件帳的一筆 | 筆（一筆記錄） | record | NDJSON 一列＝一個信封，`_meta/ledger-record.schema.json` |
| 狀態帳的一條 | 條目 | item | state YAML 的 `items[]` |

- 整本叫 ledger（對外英文也用它，「帳本」保留中文風味）：一種型別一本、本內依時間追加，正是「按科目分本」的總帳；journal 只是流水，event log／stream 不含主人與讀者，record 太泛。「記錄」只當動詞或泛稱，不當整本名。一筆叫 record 不叫 entry：引擎與 schema 已全用 record，改名只增成本。
### §0.1 時空三型（空間／時間／時空是 `shape` 的讀法，不另設欄位）
$$\text{axis}(shape)=\begin{cases}\text{空間 space}&shape\in\{state,\,config,\,snapshot\}：\text{資訊盒，覆寫現值，長滿就這麼大}\\\text{時間 time}&shape=event：\text{每筆只記當下幾個關鍵欄位＋}ts，\text{一直追加}\\\text{時空 spacetime}&shape=event\;\wedge\;\text{每筆}=op{:}\,checkpoint\text{ 帶完整空間結構}\end{cases}$$

| 型 | shape | 長大方式 | 治理（型別檔欄位） |
|---|---|---|---|
| 空間 | `state`（條目清單，人／AI 逐條改）｜`config`（設定，可 overlay）｜`snapshot`（機制整份算出覆寫） | 不隨時間長，只隨結構長 | `limits.[sections.{段}.]max_items`／`budget_chars`；state／config 的歷史由 L17 保管 |
| 時間 | `event` | 隨時間無限長 | `rotate.max_bytes`（滿了改名 `{type}.{yyMM}.ndjson`，新段首列 checkpoint）；`retention: {keep: Nd, then: rollup｜archive}`：輪替時逾期舊段原檔整段搬 `archived/`（不壓縮、不刪），現段追加一列段摘要索引；`then` 兩值同一流程（`C.retain_segments`） |
| 時空 | `event`，列 `op: checkpoint`，`v`＝完整空間結構 | 每個時點一整份 | 同時間型；`fields` 直接沿用對應空間型別的 schema |

$$\text{PresenceLaw（空間欄位）}:\;\text{未設定}\to\text{省略}；\;\text{已確認為空}\to[\,]\;\vee\;\{\}；\;\neg\,null\text{ 表空}；\;\text{時間型更正}=\text{追加新列（}op{:}\,undo\vee valid\_to\text{），}\neg\text{改舊列}$$

**判斷 SOP（建型別時一次走完）**
1. 要回答「現在是什麼」→ 空間：使用者設定＝`config`；機制算出的整份＝`snapshot`；其他＝`state`。
2. 要回答「什麼時候發生了什麼」，每筆只需幾個欄位 → 時間（`event`）。
3. 要比較「任一時點的完整樣貌」→ 空間帳＋CHANGELOG 回推夠用（偶爾看、3 個月內）就只建空間帳；不夠（長期、常比對，例：排卡快照）才建時空帳。
4. 同一件事同時要現值與演變 → **拆兩本**（空間一本＋時間或時空一本），以 `ref` 互指（L9）。

- **一本一型（OneShapeLaw）**：型別檔的 `shape` 是唯一宣告處（作用等同 md 的 frontmatter schema，`fields`＝JSON Schema 2020-12 定欄位）；實例檔內不標型，不支援多型帳本。三型定義不逐本客製；特例只在型別檔 `purpose` 寫一句為何選這型，不覆寫判斷規則。

**帳本 skill 有需要才建（比照 role 體系）**

$$\underbrace{\texttt{personas/ledgers/\{type\}.yaml}}_{\text{結構 SSOT：shape、fields、retention、owner}}\;\perp\;\underbrace{\texttt{\{x\}-ledger}}_{\text{政策與 SOP：評分、保留、升級、回填、何時寫哪欄；frontmatter }ledger\_type\text{ 指回型別，}\neg\text{重抄 fields}}；\;\text{升格 skill}\iff\text{型別有自己的政策（評分／保留期／上限／升級）}\wedge(\text{跨}\ge2\text{ 個 skill 讀}\vee\text{使用者可見})$$

$$\text{PlaceLaw}:\;\text{換一張中心卡還要延續}\to instance\_of{=}persona\;（\text{例 coach-pace、mood}）；\;\text{只屬於這張卡、這一輪}\to instance\_of{=}session\;（\text{例 coach-judgment、daily-plan、turn-mood}）；\;\text{一型別只落一種目錄，兩層都要}\Rightarrow\text{拆兩型別、ACS}\to\text{人格單向彙總，以 }ref\text{ 串回}$$

- 不升格就留純型別，由通用 `ledger-{create,read,update,archive,link,sort,audit}` 管。skill 與型別誰都能用，檔案歸誰由所在人格目錄決定（L6）。人格自建型別不經 FOS 發佈（L18），要升格成 skill 才走 skill-create＋FosRoute。對照：模板是 `{x}-template` skill，沒有人格實例（templates-contract T1）。
- 帳本 skill 必附六原子（create／read／update／archive／link／sort）對照表，可對到既有腳本子指令，不必每個動作各開 skill。現行者（各自 frontmatter `ledger_type` 指明型別）：`hub-scroll-ledger`、`hub-ledger`（有哪些 hub）、`hub-cards-ledger`、`goal-ledger`（hub-monitor，執行目標）、`scroll-ledger`（一般卡卷軸，含接管交接）、`session-scroll-update`（卷軸大帳本 `scroll-units` 的入口）、`mood-ledger`、`body-ledger`、`lessons-ledger`、`user-view-ledger`、`coach-ledger`、`daily-plan-ledger`、`cast-look-ledger`、`meme-ledger`、`worktree-ledger`（每 repo 一本，naming 含 `{repo}`，由 `--repo` 填）。無獨立 skill：`review-lessons`（跨片審片律，實例 `videos/review-lessons.yaml`，政策與寫入＝video-audit `review_lessons.py`＋review-pack-gate §LessonPromoteLaw）。hub-decisions 已封存；hub-digest 歸 sessions-contract，不算帳本。
### 三類（KindLaw）
$$\boxed{\text{KindLaw（第一原則）}}:\;kind(L)=\text{L 回答的問題}\in\{\underbrace{rule}_{\text{情境 s 怎麼做}},\;\underbrace{state}_{\text{現在是什麼}},\;\underbrace{log}_{\text{何時發生什麼}}\}；\;\text{一本一類}；\;kind\text{ 省略}=\begin{cases}log&shape=event\\state&\text{其餘}\end{cases}$$

$$\text{三類}=\langle D,R,A,P\rangle\;(\text{RefineLaw})：\begin{array}{l|l|l|l}&rule\;(\text{規則帳})&state\;(\text{狀態帳})&log\;(\text{流水帳})\\\hline D&\text{情境}\to\text{做法（與 FOS 定義同樣須被遵循）}&\text{鍵}\to\text{現值}&\text{時點}\to\text{發生了什麼}\\R&when_i\text{ mece},\;N_{active}\le12,\;\neg\{ts,\text{原話},\text{案例}\},\;status\in\{active,superseded,deprecated\}&N_s\le\texttt{limits.sections.}s\texttt{.max\_items}\,\|\,\texttt{limits.max\_items}\;(s\in\text{段，無段}=\text{整本；預設 50})&\text{只追加},\;\text{更正}=\text{新列}\\A&shape\in\{state,config\}；\text{主索引}=when\text{ 觸發鍵}&\text{空間}\vee\text{時空（§0.1）}；\text{主索引}=\text{鍵}&shape=event；\text{主索引}=\text{FTS＋段摘要列}\\P&\text{Ladder（見流程）}+\text{Lifecycle（見流程）}&\text{過期}\to expire；\text{同類}\to\text{併}&rotate\to retention\{archive\}（\text{原段整搬，不壓縮}），\text{寫段摘要索引列}\end{array}；\;\text{三類皆進 }\texttt{ledger\_index}（\text{I1 全收，主索引依類不同}）$$

- 規則帳是準規則：中心窗注入、寫入時被稽核；FOS 也盯它的衝突、調整、廢棄與換版。`status` 省略＝active，非 active 不注入、不計入 N。
- 骨架＝`ledger-create --kind`（必填），寫法＝`rule-ledger-template`。第四類＝真需要再議。
## 規則
$$R_1:\;\boxed{\text{PurposeLaw}}:\;\text{帳本存在的唯一理由}=\textbf{讓每個記住你的偏好或狀態的檔有主人、有讀者、不重複}\;（\text{owner 必填}\wedge\text{readers}\geq1\wedge\text{A9 近重複})；\;\boxed{\text{ConvergeLaw}}:\;\forall kind:\;\text{cap}\wedge\text{dedupe}\wedge\text{expire}\wedge\text{promote}=\begin{cases}rule&N_{act}\le12\,(A11)\wedge\neg\text{近重複 }when\;(J\ge.8,A19)\wedge\text{生命週期合法}\,(A16)\wedge\text{失效條目}\notin\text{有效區}\,(A22)\wedge\text{升包候選}\,(A15)\\state&\text{一鍵一筆}\,(A18)\\log&\text{案例必帶 }when\,(A17)\wedge retention\wedge rotate\,(A12,A21{:}\text{ 逾期未封存})\wedge cid\text{ 唯一}\,(A20)\wedge\text{已升級案例不再計未升級}\,(A23)\\\forall&\text{型別宣告 }kind\,(A14)\end{cases}；\;\text{新寫入違規}\to\texttt{ledger\_guard.gate\_items／gate\_append}\text{ 擋，既有帳本}\to\text{只黃燈逐本修}；\;∵\;\neg\text{收斂}\Rightarrow\text{垃圾山}$$

$$R_2:\;\text{WriteGuard（引擎）}:\;\text{exit}\;4\Leftarrow\begin{cases}persona=fos\wedge by\neq\texttt{mech:\{script\}}&L_8\\core\wedge writer\neq\texttt{ledger-update}\wedge by\neq\texttt{mech:\{writer\}}&L_{16}\;（writer=\texttt{ledger-update}\text{：該人格自寫}）\\class(persona)\notin\texttt{class\_scope}&L_{15}\\\text{呼叫端帶 }ts\vee updated\;（\text{只准給 since／valid\_from／valid\_to}）&L_4\\\text{信封}\vee\text{fields 不符}\vee\text{單行}>64\text{ KB}&L_5\\\text{機密值（任何型別；SecretHygiene，h14 同一套樣式）}&L_{10}\\\text{封存 core（型別與實例）}\vee\text{本機封存 }origin{=}package\text{ 型別}&L_{16},L_{14}\end{cases}；\;\text{exit}\;3\Leftarrow\text{查無型別（先 ledger-create 建型別）}；\;\text{exit}\;5\Leftarrow rev\text{ 不符}$$
### §1 實體與路徑（EntityLaw）
$$R_3:\;\text{型別}=\texttt{personas/ledgers/\{type\}.yaml}\;（\text{全域一份}）\succ\texttt{catalog/\{type\}.yaml}\;（\text{部署前退回包內}）；\;\text{實例}=\begin{cases}\texttt{personas/\{slug\}/ledgers/\{type\}.\{ext\}}&instance\_of=persona\\\texttt{sessions/\{acs\}/\{naming\}}&session\\\texttt{\{repo\}/.claude/state/\{naming\}}&repo\end{cases}$$

- 路徑一律經 `hooks/persona_paths.py`（`ledger_types_dir`、`ledger_instance_path`、`changelog_path`）；保留 slug：`ledgers`、`templates`、`archived`。
### §2 條款（18 條）
| # | 條款 | 內容 | 機械檢查 |
|---|---|---|---|
| L1 | PurposeLaw | $R_1$ | L7＋audit A9 |
| L2 | EntityLaw | §1；實例在人格第一次寫入時生成 | $R_2$ |
| L3 | 依形狀選格式 | `event`→NDJSON｜`state`→YAML 現值清單｜`config`→YAML（可 overlay）｜`snapshot`→JSON；偏離須 `format_reason`；帳本目錄不放 md | schema＋audit A2 |
| L4 | TimeLaw | **時間由引擎蓋章**：event 每列 `ts`；state 檔 `updated`＋條目 `since`／`updated`；config 檔 `updated`；snapshot `generated_at` | $R_2$ |
| L5 | EnvelopeLaw | 事件信封 `{id(ULID),ts,sv,op,by,ref,v}`＋選填 `quote,item,valid_*,target,w,conf,source`；`op∈add/obs/expire/undo/checkpoint/rollup/meta`；`v`／`items` 受型別 `fields` 驗證 | $R_2$，`_meta/ledger-record.schema.json` |
| L6 | NameShadowLaw（同名律） | ①fos 實例是預設；②查 `X`＝本窗人格 → fos 取第一個；③首次寫＝寫時複製（state 複製鏈上命中者、event 空白起始、config overlay 只存自己的鍵）；④兄弟人格要前綴 `slug:X` 且受 `audience`；⑤**型別不適用同名覆蓋**（同 id 全域一份，改格式走 L11）；⑥不設覆蓋閘，`ledger-sort --shadows X` 即見；⑦模板實例同律 | resolver 單一實作；audit A6 |
| L7 | OwnerReaderLaw | `owner` 必填、`writer` 恰一個、`readers` ≥ 1；實例主人＝所在人格目錄 | schema＋audit A3 |
| L8 | SingleWriteLaw | 寫入口只有 `ledger_store.py`（CLI 或 import）；`personas/fos/**` 歸 FOS 機制；`origin: package` 型別走 skill-update FosRoute | $R_2$＋h37 |
| L9 | OneEventOneLedgerLaw | 一件事只進一本；彙總用 `op: rollup`＋`ref` | audit A8 |
| L10 | SensitivityLaw | `sensitivity: personal` 只存標籤、數值、短線索（長段推理留 turn）；機密值拒寫 | $R_2$ |
| L11 | VersionLaw | 型別語意化版本；不相容升主版本，記錄帶 `sv`（$sv_{\varnothing}\equiv1$）；讀端升轉或明列不支援 | audit A4 |
| L12 | DerivedIndexLaw | SQLite 索引、PACK、STATE 快取皆衍生物、gitignored、可重建 | — |
| L13 | RenderLaw | 人看的樣子由 `ledger-read`／`ledger_store.py render` 即時渲染，或 `note-from-ledger` 落成筆記 | audit A2 |
| L14 | ArchiveLaw | 封存＝搬 `archived/`，不刪；人格自建型別與實例 AI 自管 | $R_2$ |
| L15 | PersonaClassLaw | §3 | $R_2$（`class_scope`） |
| L16 | CoreLedgerLaw | §4 | $R_2$ |
| L17 | ChangelogRetentionLaw | §5 | 引擎 |
| L18 | AutonomousLedgerLaw | §4.1 | 引擎＋h37 |
### §3 PersonaClassLaw（L15）
$$R_4:\;\text{想培養個性}\vee\text{意識}\vee\text{情感}\iff class=hub；\;class\in\{hub,user,fos,play\}\;（\texttt{PERSONA.md}\;\text{的 }\texttt{class}\text{ 欄，讀取口 }\texttt{persona\_paths.persona\_class}）$$

| 類 | 成員 | 能做什麼 | 誰管 |
|---|---|---|---|
| `hub` | hub 帳本登記的各中心人格 | **唯一**能長個性／意識／情感（core 帳本會長）；互推互學；可寫使用者人格 | 自己＋使用者明說 |
| `user` | 使用者本人的人格（`class: user`） | AI 記錄使用者本人；自己不長意識 | 所有 hub 人格共同維護 |
| `fos` | fos＋綁 FOS 本身的實體人格 | 系統預設帳本與模板出處；AI 窗不能改 | FOS 機制與部署 |
| `play` | 使用者自建的扮演人格 | 被扮演時照設定演出；**不寫 core 帳本**、不互推、不寫別人 | 使用者明說才改 |
### §4 CoreLedgerLaw（L16）
$$R_5:\;\text{core}(t)\Leftarrow t.\texttt{core}=true\;（\text{只由 FOS 出貨}：origin=package\wedge owner=persona{:}fos）\Rightarrow\text{只隨 }\texttt{persona-archive}\text{ 整人格封存}\wedge\text{寫入者受 }R_2$$

- 現行 core 型別：`mood`（事件層 `turn-mood` 非 core）、`awareness`、`soul`、`desires`、`vitals`、`depth`、`relations`、`biography`、`user-view`（catalog），`class_scope` 都是 `[hub, fos]`，所以 play／user 寫不進去（$R_2$）。非 FOS 人格的 core 實例惰性建立，不預建空檔。
### §4.1 AutonomousLedgerLaw（L18）
$$R_6:\;\text{寫帳}=\text{人格自主}：\forall\,\text{AI 窗}\cup\text{子代理}\;\xrightarrow{\texttt{ledger-create／ledger-update}}\;\text{帳本}；\;\text{actor}=\texttt{--by persona:\{slug\}}\;\text{只署名、}\neg\text{門禁}；\;\text{防亂寫}=\underbrace{L_5\,ref\wedge quote\text{ 子字串驗證}}_{\text{出處}}+\underbrace{L_{17}\,\text{CHANGELOG}+undo}_{\text{可回推}}+\underbrace{\text{ledger-audit}}_{\text{事後稽核}}，\;\neg\text{擋人}$$

- 人格要記新東西：`ledger-sort` 查有無既有型別 → 無則 `ledger-create` 建型別 → `ledger-update` 寫實例；不必等使用者、不開待裁。
- 仍擋的只有 $R_2$ 與 h37（FOS 出貨型別、`personas/fos/**`）。人格檔正文（`PERSONA.md`／`*.formula.md`）的格式擋（h37-F1／F2）只管中心人格的公式檔，與帳本寫入無關。
### §5 ChangelogRetentionLaw（L17）
$$R_7:\;\text{CHANGELOG}=\texttt{personas/\{slug\}/CHANGELOG.ndjson}\;（\text{當月}）；\;\text{月初第一次寫入}\to\text{滾成 }\texttt{CHANGELOG.\{yyMM\}.ndjson}；\;\text{保留}=\text{永久}；\;\text{撤銷窗}=\text{近 3 個月（當月＋2 個分檔）}$$

- 每列 `{id(ULID), ts, by, op, type, …}`：state／config 修改存 `old_full`（改前全文）；event 只記追加列的 `target` id（不複製內容）。
- `undo {changelog-id}`：ULID 早於撤銷窗＝exit 4（窗外改用 git 回推）；窗內查無＝exit 3；已撤銷或撤銷撤銷列＝exit 4。
## 架構
### §0.2 人格五機制
$$\text{Persona}\;\text{之於}\;\{\text{帳本（記錄）},\text{模板（定格式）}\}\;\equiv\;\text{Task}\;\text{之於}\;\{\text{agent role（想）},\text{workflow role（串）}\}；\;\text{入口}=\texttt{/task-run}\;（\neg\texttt{/persona-xxx}：\text{不複製 DSL 孵化})$$

| 機制 | 做什麼 | 落在哪 |
|---|---|---|
| 膨脹 | 系統性補缺口（不是無謂變大） | `/task-run -w complete "persona:{slug}"`、`--sphere`；筆記用 `note-complete` |
| 壓縮（精煉） | 去重複、併同類、退場；自家直改、FOS 內容出 🔧 優化 item | `/task-run -w refine`（`workflow-role-refine`）＋`distill-audit`／`ledger-audit` |
| 模板 | 定格式；人格要新模板也走同一關，建好誰都能用 | `templates-contract`＋`{x}-template`＋`text-to-template` |
| 迭代 | 觀察中／審核式／迭代式三值標記，一體適用所有 md／TASKLIST item | `work_mode`（`entity-mark-observe｜review｜iterate`，SSOT＝`work-mode.formula.md`） |
| 推薦 | 不另建引擎：兩本帳＋卷軸 item 流 | FOS 全域觀察帳 `work-mode-observe`（`work_mode.py note obs:*`，第 3 次升級）＋卷軸總帳 `hub-scroll-ledger`（每次遇見＝👀 觀察 item） |

- 養新帳本／模板：`ledger-sort` 查無 → `/task-run` 的 DSL 孵化或 `-w complete｜truth` 得出設計 → `ledger-create`（型別）或 skill-create（`{x}-ledger`／`{x}-template`）。
- **人格標記**（PersonaTagLaw，SSOT＝`ai-core-contract`）：空間型實例檔頭 `persona:` 由引擎在每次寫入蓋章；時間型每筆 `by` 即標記、檔主＝所在人格目錄；型別檔用 `owner`。
### §6 引擎介面（給 ledger-* skills 與機制腳本）
`scripts/ledger_store.py`（唯一寫入引擎）、`scripts/ledger_audit.py`（唯讀健檢）、`references/_meta/*.schema.json`、`references/catalog/{id}.yaml`（FOS 出貨型別第一手來源）。
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/ledger_store.py" {types|read|render|resolve|append|set|expire|undo|archive|type-create|type-set|link|sort|validate} … [--root .ai-core] [--persona slug] [--by persona:X|mech:Y] [--acs A] [--json]
```

$$\text{exit}\;0\;\text{成功}｜2\;\text{參數}｜3\;\text{不存在（先查 archived/，三態回報）}｜4\;\text{驗證失敗或被擋}｜5\;\text{rev 衝突（他窗已改，重讀再寫）}$$

- state／config 寫入必帶 `--rev`（樂觀鎖，取代後寫者勝）；event 追加在檔鎖內配 ULID，檔內順序＝時間順序。
- 機制腳本以 `import ledger_store` 寫，不開子程序；策略層（例 `persona_ledger.py`）用 `mutate_state(ctx, type, fn)` 鎖內讀改寫（fn 就地改 doc，其餘由引擎負責）。emotion_state、pulse 等事件寫入者 L5 才切。
- catalog 由 `scripts/catalog_build.py` 自舊登記簿機械轉出（冪等，`--check` 乾跑）；`registries` 退場後 catalog 即第一手來源、catalog_build 拒跑。
### §8 L5 撈取（DerivedIndexLaw）
| 件 | 腳本 | 內容 |
|---|---|---|
| 索引（S2） | `ledger_index.py {update｜rebuild｜query｜stats}` | `{root}/.cache/ledger-index.db`（gitignored，可刪可重建）；來源＝有型別的實例 $\{personas/*/ledgers\}\cup\{sessions/*\}\cup\{repo/.claude/state\}$（repo＝`.ai-core` 指向本 root 的 `CLAUDE_PROJECT_DIR`∪`LEDGER_INDEX_REPOS`），owner 鍵 `{slug}`｜`acs:{A}`｜`sessions`｜`repo:{名}`，ledgers 表帶 `scope`∈{persona,session,repo}＋`kind`；CJK 雙字詞＋英數詞 FTS5；NDJSON 只讀新位元組、YAML／JSON／md 依 mtime·size 整檔重讀；搬家前 md 帳本塊也收 |
| 撈取（S4） | `ledger_recall.py --persona P --text … [--acs A] [--cap 6000] [--prev keys.json]` | 必進集（鏈上 pinned 帳本塊）∪ FTS 前 200（owner∈人格鏈∪可讀 user∪`acs:{A}`，別卡與 repo 實例預設不撈）∪ 連結；s＝.40 BM25＋.20 新近＋.20 重要＋.15 連結＋.05 命中；每本 ≤ recall.max_items、近重複去除、預算貪婪裝箱（裝不下＝整本降 L1 指標行 `{type}（kind·條數·最近更新）— desc → ledger-read {type}`，與 h34 注入溢出同一 `l1_line`，不截斷單條）；理由碼 P／L／T／C／I；索引缺 → 退化（desc 字面）＋「索引離線，已退化」 |

- 規則帳注入＝主索引 when：$\text{inject}(i)=\begin{cases}\text{全文}&when_i=\varnothing\vee\text{tok}(msg)\cap\text{tok}(when_i)\ne\varnothing\;(\text{＝recall 的 L 命中})\\\texttt{[id] when}&\text{否則}\end{cases}$（常駐注入 msg＝∅；h34 每則親打訊息經 `persona_ledger_view.rule_expand` 補命中條目全文，同窗 12 h 不重注）；狀態帳照全文。
- 型別 `recall.sections` 列的段不進必進集、不隨 h34 整塊注入，只依內容競逐；中心窗 h34 ⑧ CaseRecallLaw 每則親打訊息經 `ledger_recall.recall_cases` 撈本中心 `lesson-cases` 流水帳字詞相近前 3 條（舊段相容讀；同窗 12 h 不重注）。
## 流程
### 升級梯（Ladder，全自動；只有 package 原生＝FOS 出貨的條目走人審）
$$\text{case}.when\text{ 必帶}（\text{缺則寫入端補：規則 when 最近比對}\succ\text{相近舊案例}\succ\text{摘要；同 when}\to same\_as）；\;\text{Evidence（不靠自報）}:\;\text{新案例命中既有條目}\to\texttt{v.rule\_ref}=\texttt{\{type\}\#\{id\}}；\;|\{ref_{ACS}\mid rule\_ref=r\}|\ge3\to\text{A15 升包候選}\wedge\texttt{work\_mode.py note obs:rule-ledger:\{type\}}$$

$$\text{LadderAuto}:\;\underbrace{\texttt{pulse.py}}_{\text{心跳每小時}}\xrightarrow{\texttt{--if-due}\;\ge6h}\texttt{lessons\_ladder.py run --apply}\;（\text{段 1、1'、2}）\xrightarrow{\text{下一次 AI 回合}}\texttt{ai-core-dream}\;\text{Step 3d}\;（\text{段 3}）$$

| 段 | 觸發（機械判） | 動作 | 誰批 |
|---|---|---|---|
| 1 案例→規則帳 | 同情境第 3 案：`v.when` 同鍵 ∪ `v.same_as` ∪ 案例文寫「{cid} 第 N 次／重犯」∪ 字詞 Jaccard ≥0.6（群內已有案例升格＝不回推）；單一中心 | `mutate_state` 寫本人格 `lessons` 條目（when／text／ref＝`lesson-cases#{案例 id…}`），CHANGELOG `undo` 可撤；規則帳已有條目 ref 含群內案例＝略過 | 不等人 |
| 1' 案例→FOS 定義 | 同上但群跨兩中心 | 開 iterate 工單（target＝`self-management-contract` hub-invariants） | 不等人 |
| 2 規則→FOS skill | `rule_ref` 被 ≥3 不同 ACS 引用；origin＝條目 origin ≻ fos 實例沿型別 ≻ 中心條目＝persona | persona→iterate 工單；package→review 工單＋`work_mode note obs:rule-promote:{ref} --then review`（⚖️ 裁決，未過不升） | 只 package 給使用者 |
| 3 消化 | iterate pending 工單 | `ai-core-dream` Step 3d → `/skill-update {target}` → `lessons_ladder.py done {tid}` | 不等人 |
| 4 缺口→演進出題 | 能力缺口帳到期鍵；同時最多 1 張未結、距上張 ≥7 天、一鍵只出一次；已有同名 skill 者優先 | 開 `mode=evolve` 工單（只出題）；中心開發端進場 `center_handoff.evolve` 看到後派 `/task-run`，模式照 task-run ModeLaw 重判，做完 `done {tid}`；夢境不消化 | 新增 skill／hook／設定只提案 |

> 指令＝`lessons_ladder.py run [--apply] [--if-due]`（預設乾跑）｜`tickets [--mode] [--status]`｜`done {tid}`；工單帳＝`skill-promote-tickets`（fos 全域一本，log；tid 決定性＝冪等）。施工時 h43 RefineGate 擋下＝整條 Bash 未執行，修檔與 commit 分兩次下，禁 `REFINEGATE_ALLOW`。

$$\text{Lifecycle（新規則或新案例進場必走）}:\;\text{比對 }when\text{ 重疊}\to\begin{cases}\text{互斥}&\text{新增 }active\\\text{重疊且同向}&\text{併入舊條，改 }then\\\text{重疊且衝突}&\text{舊條 }status{=}superseded\wedge superseded\_by{=}\text{新 id}\\\text{情境已不存在}&status{=}deprecated（\text{留存不刪，不注入}）\end{cases}；\;\text{稽核}=\text{A16}（when\text{ 重疊＝衝突黃；}superseded\text{ 未指向 active 條目＝黃）}$$
### §7 L3 搬家（TransitionReadLaw：程式先發佈、全 repo 更新後才搬資料）
$$\text{Cutover}=\texttt{persona\_cutover.py --step}\;types\to ledgers\to registries\;（\text{預設乾跑；}\texttt{--apply}\text{ 才寫}）$$

| 步 | 腳本 | 做什麼 | 放行條件 |
|---|---|---|---|
| types | `ledger_types_sync.py` | catalog → `personas/ledgers/`、`personas/templates/`；只覆寫 `origin: package`，人格自建不碰；之後 formula-os-deploy auto-update 全域更新成功時自動同步 | 無 id 衝突 |
| ledgers | `ledger_migrate.py` | 人格 md 塊 → state YAML（`persona_blocks.py`：character／mainline／discipline／lessons／rules／user，`layout` 管段序／段級 edit／require_ref／overflow）；md 搬 `ledgers/archived/`，舊數字 op CHANGELOG 改名 `.legacy` | 每塊渲染與 md 有效內容逐字同＋暫存副本上 h34 注入前後逐字同 |
| registries | （cutover 內建） | `{root}/ledgers/*.yaml`、`config/ledger-registry.yaml` → `personas/archived/legacy-ledger-defs/`；lint 改由型別 `legacy_*` 欄還原同一份條目（`scope_entities.catalog_ledgers`） | 逐欄相同（測試） |

- 帳本塊渲染（RenderLaw）＝`hooks/persona_ledger_view.render_state`：`## 段`＋`- [id] 內文   〔meta 依條目鍵序〕`，h34 注入、`persona_ledger.py show`、`ledger-read` 共用；YAML 實例讀不到即退回 md（搬家前）。

$$\delta(\text{ledgers-contract})=\text{PurposeLaw}\to\text{型別先行}(\texttt{personas/ledgers})\to\text{形狀定格式}\to\text{引擎蓋章＋驗證＋樂觀鎖}\to\text{同名鏈（本人格}\to\text{fos）}\to\text{core 不可封存}\to\text{CHANGELOG 月檔＋3 月撤銷窗}\to\text{任何 AI 窗自主寫（署名不門禁）}$$
