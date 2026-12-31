---
name: ai-core-contract
description: "Constitutional Contract Layer 0：M1-M5元標準、10類實體全景、Skills L0-5分層。Auto-loaded by skill-create/audit。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [skill-audit, workflow-audit, ai-core-audit, ai-core-update]
related: [agents-contract, chats-contract, entities-sync, events-contract, formula-contract, memory-contract, note-archive, note-create, note-link, note-read, note-sort, note-update, projects-contract, repos-contract, schedule-contract, sessions-contract, skill-create, skills-contract, tasks-contract, thought-sphere-contract, workflows-contract]
type: contract
context-cost: heavy
references:
  - ".claude/skills/ai-core-contract/references/ai-core-entities.formula.md"
  - ".claude/skills/ai-core-contract/references/ai-core-behavior-laws.formula.md"
  - ".claude/skills/ai-core-contract/references/ai-core-directory.formula.md"
  - ".claude/skills/ai-core-contract/references/ai-core-skills-list.formula.md"
  - ".claude/skills/ai-core-contract/references/ai-core-format-law.formula.md"
  - ".claude/skills/ai-core-contract/references/ai-core-vision.formula.md"
  - ".claude/skills/ai-core-contract/references/ai-core-status.formula.md"
  - ".claude/skills/ai-core-contract/references/entity-layout-law.formula.md"
  - ".claude/skills/ai-core-contract/references/machine-branch-law.formula.md"
  - ".claude/skills/ai-core-contract/references/memory-consciousness/character-memory-seven-layer.formula.md"
  - ".claude/skills/ai-core-contract/references/plugin-layout-law.formula.md"
  - ".claude/skills/ai-core-contract/references/chaos-completion-theory.formula.md"
  - ".claude/skills/ai-core-contract/references/work-mode.formula.md"
scope: core
---

# AI Core Contract（核心理念憲法）

## 定義

AI Core 憲法（Layer 0）：M1–M5 元標準、10 類實體全景、Skills L0–5 分層；輸入＝任一 skill／實體設計問題，輸出＝其所依循的結構律與引用面。

$$\text{AI Core} = \underbrace{M_1 + M_2 + M_3 + M_4 + M_5}_{\text{五大元標準（Constitutional Layer）}} \times \underbrace{\texttt{.ai-core/}}_{\text{知識・記憶・任務・排程・專案・調研}} \times \underbrace{\text{Skills}}_{\text{按需載入的能力（Layer 0–5）}}$$

$$\text{設計律}: \text{一切都是 md，一切 md 都有 formula，一切 formula 都能被 AI 理解和執行，一切執行都通過原子化 Skills 完成}$$

$$\text{表示優先級（含 .ai-core/ 主檔取捨）}: \text{*.formula.md} > \text{*.md} > \text{其它格式}$$

## 規則

$$R_1:\;\text{同檔名映射律與 resources 律：主檔 `A.md｜A.formula.md` 必存在其一；映射檔（A.mermaid.md、A.html、A.pdf、A.xlsx…）須主檔已存在才能建立；`resources/` 內檔皆須在 references/ 有同名主檔入口；不合併成 actions/ 萬能實體}；\;∵\;\text{目錄分離是 AI 導航的最優架構，不是設計缺陷}；\;\text{執行者}=\text{`ni_pair_check.py`｜自律}$$
$$R_2:\;\text{ContractTierLaw}=\begin{cases}\text{Constitutional（M1–M5，固定 5）} & \to\delta\text{ 傳播所有 subagent（Π，§三），隨 M 層變動需同步 ai-core.md}\\ \text{Entity（實體，動態增長）} & \to\text{按需 auto-loaded，登記於本 skill，不入 δ}\end{cases}；\;\text{改哪個檔}\to\text{§六}；\;∵\;\text{δ 值與結構分離才不會雙處漂移}；\;\text{執行者}=\text{h26｜自律}$$
$$R_3:\;\text{Skills 分層命名律：Layer 0–5（§四）；`{entity}-contract｜ai-core-*｜{entity}-{crud}｜{entity}-role-{name}｜{entity}-to/from-{type}` 依序為 L0 憲法（type:contract）｜L0 管理工具（管理對象為 constitutional layer）｜L1–4 實體操作｜L5 預定義角色｜L5 格式轉換；`*-role-*` 恆 user-invocable: true；每個實體的 Skills＝{create,read,update,archive,link,sort}，Archive≠Delete}；\;∵\;\text{命名即語意，免查表導航}；\;\text{執行者}=\text{`skill-audit`｜自律}$$
$$R_4:\;\text{RelationLaw（§五）：實體 frontmatter ⊇ `{references,related}`，連結雙向寫入，舊 related\_* 分型欄位禁新建}；\;∵\;\text{單向連結會讓 backlink 斷鏈}；\;\text{執行者}=\text{link skills｜自律}$$
$$R_5:\;\text{PersonaTagLaw（§五）：`.ai-core`／`.claude` 下新建文件須標 `persona`（使用者本人內容＝`ray`、AI 撰寫＝本窗人格）；舊檔不補、讀取端缺欄視為 `fos`}；\;∵\;\text{檔案須可追溯是誰建立維護}；\;\text{執行者}=\text{h38 PersonaTagWatch（提醒不擋）}$$
$$R_6:\;\text{HealthContract（§七）}:\forall s\in\text{Skills}:HL_1\wedge\cdots\wedge HL_6\to s\in\text{HealthySkills}；\;\text{另守 Budget Law}；\;∵\;\text{description 預算超限會讓 skill 清單被 defer}；\;\text{執行者}=\text{`ai-core-audit`｜`ai-core-update`}$$
$$R_7:\;\text{SpherePromotionLaw（§八：建球須 G1、G2、G3、G4 全過且恆需 user-verdict）、AuthorityOrderLaw（§十）、LayerLaw（§十一）}；\;∵\;\text{憲法層裁決與使用者授權不可由 AI 代行}；\;\text{執行者}=\text{自律}$$

## 架構

`references/` 十二份 formula（entities／behavior-laws／directory／skills-list／format-law／vision／status／entity-layout-law／plugin-layout-law／chaos-completion-theory／work-mode／memory-consciousness）＋ `scripts/`（`xpkg.py`、`media_plan.py`）；下游 `blocks: skill-audit｜workflow-audit｜ai-core-audit｜ai-core-update`；Constitutional 層 `output-styles/ai-core.md`；h26 自 references 注入常駐層。

## 流程

## 一、統一原則：一切實體都是 notes 的特化

$$\text{AI Core} = \bigcup_{e \in \text{Entities}} \text{notes}_e \quad \text{（差異在「它能做什麼」，結構都是 frontmatter + formula body）}$$

$$\text{固定名稱律}: SKILL.md \parallel TASK.md \parallel PROJECT.md \parallel REPO.md \quad \text{（非 *.formula.md，但內容為 formula 格式）}$$

$$\text{目錄即類型律}: \texttt{.ai-core/tasks/} \to \text{每個子目錄都需要 agents}$$

> 實體全景（10 entities）+ WorkItem 判決 → `references/ai-core-entities.formula.md`
> 完整目錄架構 + directory tree → `references/ai-core-directory.formula.md`
> 圖文影音四實體目錄（共用 domain 層）＋frontmatter（provenance／resource_status／backup）＋MediaBinaryLaw → `references/entity-layout-law.formula.md`
> 混沌完備理論（分化／整合／再開放、五道終止閘、whole／sharp／plain、公開揭露三句）通用定義 → `references/chaos-completion-theory.formula.md`；各實體域實例引用之（note 域＝`notes-contract/references/note-completion.formula.md`）
> 實體 Status 全景（枚舉值 + 初始值 + 語意差異 + 分類公式）→ `references/ai-core-status.formula.md`

## 二、五大元標準（M1–M5）× 行為律

$$\text{Constitutional Layer} = \texttt{.claude/output-styles/ai-core.md} + \{M_1,\; M_2,\; M_3,\; M_4,\; M_5\}\text{-contract}$$

| M | 型別 | 元標準 | Contract Skill（皆 ✅） |
|---|---|---|---|
| M0 | **基底型** | OTA 宿主循環（自主意識基底，⊃ M1-M5） | `ota-contract` ⊕ `attention-contract`（二階 O）⊕ `conscience-contract`（二階 T）⊕ `self-management-contract`（二階 A） |
| M1 | 能力型 | 思考 = 思維球 | `thought-sphere-contract` |
| M2 | 能力型 | 表達 = Formula | `formula-contract` |
| M3 | 能力型 | 執行 = Skills | `skills-contract` |
| M4 | 能力型 | 代理協調 = Agents | `agents-contract` |
| M5 | 能力型 | 協作 = Workflows | `workflows-contract` |

> **元標準二型律（A01）**：M0=基底型（宿主循環，定義 M1-M5 在時間中如何序列化）≻ M1-M5=能力型（faculties）。M0 序號 0 + 型別「基底」⇒ 地基非平輩；OTA.Think 相寄生 M1 思維球。二階 OTA = continuity（ota）+ 二階 O（attention，朝外掃 Ω）+ 二階 T（conscience，審查 C∨U）+ 二階 A（self-management，朝內治理）= AI Core 自我意識四週期。

$$\text{實體級 Contract（Layer 0 子類）} = \{memory,\; sessions,\; tasks,\; projects,\; repos,\; schedule,\; events,\; chats,\; plugins\}\text{-contract}$$

> M1 是「Dispatch 那個人」（思維球本身）；agent-role-\* 是「被 Dispatch 的角色」，兩者不同。

$$\text{行為律五律（操作性公理）} = \begin{cases}
M_1 \text{ 洞察律} & \to \text{Frame}(X) \xrightarrow{\text{質疑}} \begin{cases} \sim\text{Valid} \to \text{ReDefineX} \\ \text{Valid} \to X \end{cases} \to \text{PriorityRank}_{16} \to D_{key} \to \text{Dispatch} \\
M_2 \text{ 語言律} & \to \text{OTA：實體感知} \to \text{formula 推導} \to \text{Skill-First 執行 + 輸出 *.md} \\
M_3 \text{ 執行律} & \to \text{DNA 最小設計律} \times \text{雙 Gate 前置（task-sort + agent-sort PhaseReady）} \\
M_4 \text{ 協調律} & \to \text{建立即執行（無 pending）} \times \text{WriteObligation（status = observable state）} \\
M_5 \text{ 協作律} & \to \text{DSL}(\text{Skill 節點 + 四原語 + Forward Rule}) \times DataFlow(\text{explicit}[sub] / \text{implicit main}) \times \text{PhaseReady Gate}
\end{cases}$$

> 各律完整展開（子公式 + 決策樹 + 邊界說明）→ `references/ai-core-behavior-laws.formula.md`

## 三、子代理人傳播協議（Π）

$$\Pi: \forall s \in \text{subagent},\quad \text{prompt}(s)[0] \ni \delta(M_{0..5})$$

> δ(M0..5) 完整內容見 `references/ai-core-resident.formula.md`（常駐層，行為層 SSOT；h26 注入主線與每個子代理）。
> 本文定義 Π 概念；常駐層定義 δ 值，`output-styles/ai-core.md` 只留指路行。結構性變動→更新本文，行為性變動→只更新常駐層。

## 四、Skills 分層命名律

$$\text{Layer} = \begin{cases}
0 & \{M_1\text{-}M_5\text{-contracts}\} \cup \{\text{entity-contracts}\} \cup \{\text{ai-core-*}\} \\
1 & \{note, memory, repo, event, session, chat\}\text{-*（各 6）} = 36 \\
2 & \{task, project, plugin\}\text{-*（各 6）} = 18 \\
3 & \{agent, workflow\}\text{-*（各 6）} = 12 \\
4 & \{skill, hook\}\text{-*（各 7；元管理層：skill 能力治理 + hook 執行強制）} \\
5 & \text{note-to/from-*} + \text{agent-role-*} + \text{workflow-role-*} + \text{tools}
\end{cases}$$

$$\text{Audit-Layer律}: \{entity\}\text{-audit} \to \text{layer} = \text{layer}(\text{被審計實體}) \quad \text{（workflow-audit/agent-audit L3；skill-audit L4；hook-audit L4；ai-core-audit L0）}$$

$$\text{type:tool 層中性律}: type = tool \text{ 適用於 L0+L3–L5；表意 = 單一用途工具，無 CRUD 語義}$$

> skills 完整清單 → `.claude/skills/index.json`（`ai_core_indexer.py --skills` 產生；數量不寫死在本檔）
> 格式律（json/md/log）+ DomainIndexLaw（T1/T2/T3）→ `references/ai-core-format-law.formula.md`

## 五、實體關係律（RelationLaw）

$$\forall e \in \{task,\; schedule,\; project,\; repo,\; plugin,\; event,\; session,\; chat,\; note,\; memory,\; skill\},\quad e.\text{frontmatter} \supseteq \{references: [],\; related: []\}$$

$$\text{語意律}: \begin{cases}
related: [] & = \text{雙向對等連結（任意實體類型，彼此操作性相關）} \\
references: [] & = \text{單向引用（我消費此知識，來源不必追蹤我）}
\end{cases}$$

$$\text{路徑型別律（TypeLaw）}: \text{TypeOf}(T) = \text{path-based},\quad T \in \texttt{.ai-core/\{type\}/} \Rightarrow \text{EntityType} = type$$

$$\text{雙向寫入律（BiLinkLaw）}: A.\{related \mid references\} \mathrel{+}= B \to B.related \mathrel{+}= A \quad \text{（references 時 B 收到 backlink）}$$

$$\text{禁止律}: \text{`related_tasks｜related_schedules｜related_projects｜related_events｜related_repos｜related_notes` 全部廢棄，禁止新建}$$

> Link skills 統一寫法：T ∈ notes/ or memory/ → 來源寫 `references`，目標寫 `related`；其餘全部雙向寫 `related`。

### PersonaTagLaw

$$\forall\,doc_{new}\in\text{範圍}:\;\texttt{fm.persona}=\begin{cases}\texttt{ray}&\text{內容出自使用者本人}\\ p_{win}&\text{AI 撰寫；}p_{win}=\texttt{python3 "\$H/persona\_paths.py" current}\;(\text{hub-personal}\mid\text{hub-work}\mid\text{fos})\end{cases}；\;doc_{old}\text{ 不補，讀取端缺欄一律 `fm.get("persona") or "fos"`}$$

- 範圍：`.ai-core/`、`.claude/` 下所有 md（含 `.formula.md`、SKILL.md、references）、`.dsl`、獨立 yaml／json 文件；**排除程式碼與機器狀態**（scripts、hooks、tests、state、`.cache`、`self/`、config、settings、schema、plugin 清單）。
- 載體：md／dsl＝frontmatter `persona:`；獨立 yaml／json＝頂層鍵 `persona`；帳本空間型實例＝引擎每次寫入蓋章檔頭 `persona`、時間型（NDJSON）＝每筆 `by`；型別檔＝`owner`。
- 免標（繼承）：turn／plain／SCROLL（歸屬由卡推得）、實體目錄內附屬 yaml／json（如 `TASKLIST.json` 繼承同目錄 `TASK.md`）、`personas/{slug}/**`（路徑即主人）、使用者原檔（`resources/`）。
- 標記≠專屬：帳本／模板 skill 誰都能用；`persona` 只說「這份檔是誰建立維護」，不限制別的人格用同一 skill 在自己目錄建同名檔（ledgers-contract L6）。
- 各 create skill 的 FrontmatterGen 負責帶；**監控＝h38 PersonaTagWatch**（PostToolUse Write：新建檔缺欄只提醒、不擋；`h38_persona_tag.py --audit [--days N]` 列近 N 天缺欄檔）。`$H` 見下〈跨包 hook 定位〉。

#### 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。

## 六、演化更新律

$$\text{ai-core-contract} = \text{Single Source of Truth（唯一真相來源）}$$

$$\text{演化更新律}: \begin{cases}
\text{新增 / 移除 M 層 contract（含 M0 基底型）} & \to \text{更新本 skill} \land \text{更新 references/ai-core-resident.formula.md（δ(}M_{0..5}\text{)）} \\
\text{新增 / 移除 Entity contract} & \to \text{只更新本 skill（常駐層不動）} \\
\text{行為性變動（δ 值更新）} & \to \text{只更新 references/ai-core-resident.formula.md}
\end{cases}$$

## 七、Skills 健康律（Skills Health Laws）

$$\underbrace{\text{律定義（ai-core-contract §VII）}}_{\text{WHAT}} \xrightarrow{\texttt{blocks}} \underbrace{\texttt{ai-core-audit}(\text{scan/score/report})}_{\text{純讀取}} + \underbrace{\texttt{ai-core-update}(\text{fix/archive/patch})}_{\text{有副作用}}$$

| Law | 名稱 | 規則 |
|---|---|---|
| HL1 | desc 上限律 | 依型別分級，數字只寫在 `skills-contract` Law 14 |
| HL2 | context-cost 必填律 | frontmatter 的 `context-cost` REQUIRED：`context-cost: light\|medium\|heavy` |
| HL3 | trigger 唯一律 | 跨 skills 觸發詞不得完全重疊（Issue #10668） |
| HL4 | orphan 審計律 | `ref_count=0` → `/ai-core-audit complete` 複查 |
| HL5 | destructive 標記律 | `is_destructive(s)` → `destructive: true` REQUIRED |
| HL6 | dedup 聲明律 | Layer 0 Contracts MUST declare `dedup: session_singleton` |

$$\text{Budget Law}: \text{`n_skills × avg_desc / 4 ≤ 10,000 tokens`（defer 閾值）}；\;\text{超過}\to\text{縮 desc（HL1）或移出清單（}L_{15}\text{、}L_{16}\text{）；現值}=\texttt{skills-context-budget}$$

## 八、球體晉升律（SpherePromotionLaw）

$$\text{Sphere}(X)\;\text{允許建立} \Leftrightarrow G_1 \wedge G_2 \wedge G_3 \wedge G_4 \quad \text{（任一 Fail} \to \text{REJECT + 指向正解）}$$

$$\begin{cases}
G_1\;\text{process⊥structure} & X \in \text{靜態知識域（分類名詞，可任意序訪問）}；X \in \text{迴路/時序謂詞} \to \text{REJECT} \to \text{正解} = \text{迴路工程/contract 深化} \\
G_2\;\text{覆蓋率} & \text{候選格} \times \text{既有結構（TS/SS/contracts）重疊} \leq 50\%；> 50\% \to \text{REJECT（結構重複）} \\
G_3\;\text{導航 vs 檢索} & \text{使用模式} = \text{「我在哪個格」定位；「查具體解法」檢索} \to \text{REJECT} \to \text{正解} = \text{notes+graph} \\
G_4\;\text{效率} & \nexists\;\text{更低成本等效解（contract 補丁/skill/checklist/graph）；}\exists \to \text{REJECT}
\end{cases}$$

$$\text{程序律}: \text{過四 Gate} \to \text{PCA 雙層} \to \text{mece/sese 逐維檢驗} \to \text{contract} \to \text{roles 派生；建球} = \text{憲法層裁決} \to \text{恆需 user-verdict，禁 AI 自裁}$$

$$\text{判例庫}: \text{能量球}(G_4\text{✗}) \mid \text{意識球}(G_1\text{✗}) \mid \text{學習球}(G_1{+}G_2\,100\%\text{✗}) \mid \text{演算法球}(G_3\text{✗}) \mid \text{TS/SS}(\text{四 Gate 通過正例})$$

## 九、記憶-意識引用面（memory-consciousness）

七層心智模型 L0–L6 逐層對照（FOS 現況覆蓋約 5.5/7 層）、與一般 agent memory 框架的結構性差異 → `references/memory-consciousness/character-memory-seven-layer.formula.md`（原始完整研究：`.ai-core/notes/learning/references/character-memory-seven-layer-mind-model.md` + `data-layer-config-layer-isomorphism.md`）。核心洞察：

$$\boxed{\text{記憶} \cong \text{程序}}\;（\text{memory} \cong \text{skills}）：\text{skills 本身即程序記憶（CoALA procedural），skill-create/晉升律} = \text{程序記憶固化}$$

> 用語：此處是心智模型比喻（實體記憶與 skill 程序同構），**不是**目錄分層；「資料層／設定層」的正式定義見 §十一 LayerLaw。

## 十、權威序通則（AuthorityOrderLaw）

$$\text{權威序}: \text{使用者原話／旗標} \succ \text{派工 prompt} \succ [sub]\;\text{推斷}；\;\text{派工 prompt}\;\textbf{禁}\;\text{覆寫 skill 預設模式（除非轉達使用者原話）}；\;[sub]\;\textbf{禁}\;\text{自我核可 Gate}\to\text{回交 main 呈使用者}$$

$$\text{NoSilentDowngrade}: \text{點名之 skill／旗標} \to \text{不得靜默降級或替換}；\;\text{例外}=\text{使用者明示授權降級}；\;\text{需省略}\to\text{先說明再取得同意}$$

## 十一、LayerLaw（資料層／設定層用語）

| 東西 | 層 | 稱呼 |
|---|---|---|
| 實體（task／note／ACS／memory 等）、帳本、`SCROLL.md`／plain 等模板產物 | 資料層 `.ai-core/` | ai core {實體}：ai core task、ai core 帳本…… |
| `.claude/skills/*` | 設定層 `.claude/` | fos skills |
| skills 以外的 hooks、scripts、output-styles、settings 等 | 設定層 | fos 機制 |
| hub（帳本＋模板產物的組合：cards、hub scroll、hub plain） | 資料層 | ai core hub；管它的 skill 稱 fos hub skills |

- 判準：檔案放哪一層就是哪一層；同名不同層不混稱（例：`hub-scroll-ledger` 是 fos hub skill，它寫的 `hub-scroll.json` 是 ai core 帳本）。

## δ(ai-core-contract)：Subagent 傳播摘要

$$\delta(\text{ai-core-contract}) = \text{Entities}(10) + \text{Dir}(\text{docs/} \cdot \texttt{.claude/} \cdot \texttt{.ai-core/}) + \text{Layer}(0\text{-}5) + \text{Format}(json \cdot md \cdot log) + \text{Map}(\text{同檔名映射律}) + \text{DomainIndexLaw}(T_1\text{:LIST} \cdot T_2\text{:UPPERCASE} \cdot T_3\text{:index}) + \text{StatusRef}(\texttt{references/ai-core-status.formula.md}) + \text{HealthLaws}(HL_{1..6}) + \text{SpherePromotionLaw}(G_{1..4}\text{：process⊥structure} \cdot \text{覆蓋率}{\leq}50\% \cdot \text{導航非檢索} \cdot \text{效率；建球恆需 user-verdict}) + M_0(\text{ota}\oplus\text{attention}\oplus\text{conscience}\oplus\text{self-management 二階 OTA}) + \text{AuthorityOrderLaw}(\text{使用者原話}\succ\text{派工 prompt}\succ[sub]；\text{禁靜默降級}) + \text{LayerLaw}(\texttt{.ai-core}=\text{資料層}\cdot\texttt{.claude}=\text{設定層：fos skills}\oplus\text{fos 機制}) + \Pi(\delta M_{0..5})$$
