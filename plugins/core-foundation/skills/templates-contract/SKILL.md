---
name: templates-contract
description: "文字模板家族憲法（Layer 0）：模板＝{x}-template skill（非實體），單一入口 text-to-template，一路徑一模板。"
user-invocable: false
layer: 0
blocked-by: []
blocks: []
references: [skills-contract, formula-contract]
related: [text-to-template, turn-template, hub-turn-template, plain-template, hub-plain-template, scroll-template, hub-scroll-template, send-template, chat-template, note-template, formula-template, dsl-template, daily-review-template]
type: contract
context-cost: light
iteration: converge
scope: core
---
# templates-contract（文字模板家族憲法）
## 定義
$$\text{TemplatesContract}=\text{SkillTemplateLaw}+\text{SingleEntryLaw}+\text{UniquenessLaw}+\text{新建門檻}+\text{ExemptLaw}+\text{DriftLaw}+\text{人格模板}+\text{SkeletonLaw}$$
> 設計 SSOT：`.ai-core/tasks/260101-demo-c75237/references/r01-template-family-design.md`（業界依據 `r01-truth-best-practices.md`）。比照 `agent-role-*`／`workflow-role-*`：`{x}-contract` 管「該守什麼」，`{x}-template` 管「長什麼樣」。
## 規則
$$R_1:\;\text{模板}=T_x(\text{SKILL.md}+Y_x)\;\text{skill，非實體}，\neg\texttt{template-\{create,read,update,archive,link,sort,audit\}}；\;∵\;\text{兩套機制並存＝兩個真相}；\;\texttt{template\_lint}\text{ schema（T1,T7）}$$
$$R_2:\;\text{套用入口}=\texttt{/text-to-template \{x\} \{input\}}\;\text{唯一}，\neg\texttt{/text-to-\{x\}}\;\text{捷徑}；\;∵\;\text{新增模板只建 }T_x\text{ 入口即自動可用}；\;\texttt{text\_to\_template.py（T2）}$$
$$R_3:\;\forall\,path:\;|\{T_x\mid path\in applies\_to_x\wedge path\notin exclude_x\wedge when_x(path)\}|\le1；\;∵\;\text{同路徑兩模板＝互斥真相}；\;\texttt{template\_lint.uniqueness\_conflicts（T3）}$$
$$R_4:\;\text{同形}\ge3\to\text{才新建，復活}\succ\text{擴充}\succ\text{新建（人格要新模板走同一關）}；\;∵\;\text{模板是演化結果，不是選項}；\;\text{gap\_ledger（T4,T8）}$$
$$R_5:\;\text{對話原文型 turn 免檢（T5）}；\;\text{同偏離}\ge3\to\text{先疑模板過時（T6）}；\;∵\;\text{原文不可改寫，重複偏離多為模板過時}；\;\texttt{template\_lint.exempt\_reason}\text{／h23}$$
$$R_6:\;\texttt{iteration}（\text{skill 演化節奏}）\perp\texttt{work\_mode}（\text{做前要不要審}）；\;∵\;\text{兩套欄位不混用}；\;\text{自律}$$
$$R_7:\;\texttt{check}(\texttt{render}(\text{骨架}_x,slots_x),rules_x)=\emptyset；\;∵\;\text{骨架與規則分開手寫會各自漂移}；\;\texttt{template\_skeleton.self\_check}$$
### 律
| # | 律 | 內容 | 機械檢查 |
|---|---|---|---|
| T1 | SkillTemplateLaw | $T_x$＝`SKILL.md`（規格：讀者宣告、對象／角色／定位／目標、骨架、寫法規則、反例、自檢）＋$Y_x$（唯一機械 SSOT：`applies_to`、`exclude`、`when`、`rules`、`inputs`、`writer`、`render`、`post`、`variants`）。改模板走 skill-update FosRoute；退場走 skill-archive | schema；`template_lint.py --all` |
| T2 | SingleEntryLaw | 套用入口只有 `/text-to-template {x} {input}`（步驟見〈流程〉；有 `writer` 一律經它），不另做 `/text-to-{x}` 捷徑 | `text_to_template.py` |
| T3 | UniquenessLaw | $R_3$ 以「glob＋when」判：`plain`／`hub-plain`、`scroll`／`hub-scroll` 同 glob、`when.hub` 互斥。寫檔檢查與稽核列檔共用同一套比對（`*` 可跨目錄） | `template_lint.uniqueness_conflicts()`；`template_files.managed_files()`；`--all` |
| T4 | 新建門檻 | 新建門檻見 $R_4$。**轉 template 判準**：跨 ≥ 2 個 skill 讀、或對使用者可見且有機械閘 → 轉 $T_x$；只有一個 skill 用的私有範本 → 留在該 skill `references/` | AI 判斷＋`gap_ledger --kind repeat --key template:{shape}` |
| T5 | ExemptLaw | 對話原文型 turn {mirror 回填, direct 使用者直接對話（同號 -user.md）, burst 程式整批匯入（≥ 3 份／120s）} 免檢（D050.1／D053.1）；$Y_x$ 以 `exempt_mirror: true` 宣告 | `template_lint.exempt_reason()` |
| T6 | DriftLaw | 同一種偏離 ≥ 3 → 先疑模板過時 → 提議更新模板（IterateFirstLaw）≻ 硬改產出 | h23 提示語；`template_lint.drift()`（U6） |
| T7 | （舊機制退場紀錄） | 過渡已結束：舊實體機制（見下）皆封存；`template_lint.py` 移到本 skill `scripts/`，舊登記簿缺檔即只讀 $Y_x$（`supersedes` 欄留作出處） | `template_lint.load_registry()` |
| T8 | 人格模板 | 人格要新模板走同一關：同形 ≥ 3（T4）→ `/task-run` DSL 孵化或 `-w complete｜truth` 定骨架 → skill-create＋FosRoute 建 $T_x$；建好**所有人格與 FOS 都能用、不分歸屬**；SKILL.md `persona:` 只記誰建立維護（PersonaTagLaw）。模板沒有人格實例，人格要的差異寫成 `variants` | T3／T4 同檢 |
### 區分：`iteration` ≠ 工作模式
`iteration`（模板 frontmatter：eternal／converge／static）＝skill 自身的演化節奏；`work_mode: iterate|review|observe`（迭代式／審核式／觀察中）＝做之前要不要先審，SSOT＝`ai-core-contract/references/work-mode.formula.md`。
## 架構
$$\text{ReflowSafety}（\texttt{scripts/reflow.py}）: \text{編號「1.」「a.」（行首／**／標籤後，或後接中文）與連續句點}\neq\text{句界}；\;\text{斷行落在成對行內標籤中間}\to\text{逐行閉合重開}；\;\text{單行路徑查檔拋系統錯誤}\to\text{當一般文字}；\;\text{改引擎必附「排第二次不變」測試}$$
### 記號
| 符號 | 意思 |
|---|---|
| $T_x$ | 模板 skill `.claude/skills/{x}-template/` |
| $Y_x$ | 其機械規則 `template.yaml`（schema＝`references/_meta/template.schema.json`） |
| $path$ | 被寫的檔案 |
| $when$ | 路徑以外的條件（目前只有 `hub`：讀最近 `SESSION.md` 的 `hub:`／`hub_temp:`） |
### 骨架記號（SKILL.md 圍欄，或變體 `skeleton:` 指到的 md 檔內圍欄）
| 記號 | 意思 |
|---|---|
| ` ```skeleton `、` ```skeleton:{variant} ` | 這個圍欄是骨架；沒標的圍欄（範例、指令）不檢查 |
| `{名}` | 佔位；樣本值取 `template.yaml` `slots.{名}`，沒有就用名稱本身 |
| `{甲｜乙}` | 擇一，樣本取第一個 |
| 兩個以上空白＋`← 說明` | 註解，不輸出；前面只有一個空白的 `←` 是正文 |
### 家族（第二階段 12 份）
| id | 對象 | 讀者 | 目標 |
|---|---|---|---|
| `turn` | 一般 ACS 開發端 ai turn | 討論端低階模型 | 高階 token 只花在結論與裁決 |
| `hub-turn` | 中心開發端 ai turn | 中心討論端（腳本＋低階模型） | hub-plain 幾乎全由腳本搬 |
| `plain` | 一般 ACS 白話（含直答、結案回報） | 使用者（非技術） | 能自己複述「之前怎樣、現在怎樣、為什麼這樣選」 |
| `hub-plain` | 中心白話（兩中心同一份） | 使用者（時間很少） | 只看到七類（依序）：自由格式（? 提問塊、對話直出）→提醒→通知→待辦→待裁→優化→觀察（TypeFlowLaw）；六類 SSOT＝`sessions-contract/scripts/hub_kinds.py` |
| `scroll` | 一般卡卷軸 `SCROLL.md`（item block 串） | 使用者（編輯器） | 每塊可獨立回覆、指標不斷 |
| `hub-scroll` | 中心卷軸 `SCROLL.md`（版首兩張表＋item block） | 使用者（編輯器，同時看很多卡） | 一眼看到各卡進度、每塊可獨立回覆 |
| `send` | send 段 writer turn（含回報模式） | 對端／中心開發端 | 原話不被 AI 重寫 |
| `chat` | session-mode 對話輸出 | 使用者（終端） | 不在對話重複 turn 內容 |
| `note` | `.ai-core/notes/**` 筆記 | 使用者＋AI 檢索 | schema 齊、可檢索 |
| `formula` | `*.formula.md`、SKILL.md 內 `$$` | AI | 一式一義、可機械檢查 |
| `dsl` | Pipeline DSL 文法 | AI＋transpiler | 可 parse、可 transpile |
| `daily-review` | 中心早上覆盤 | 使用者 | 主線三件與守門一眼可見 |

`readable` 不是模板（沒有骨架），是所有「給人看」模板的後處理工具；模板以 `post: [readable]` 宣告串接（P2 拆出排版純函式後生效）。
### template.yaml 規則語意（`template_lint.check`）
| 鍵 | 意思 |
|---|---|
| `head_re` | 第一個非空行須符合 |
| `need_any_re` | 至少一行符合其中一條 |
| `need_all_re` | 每條都至少一行符合 |
| `forbid_re` | 任一行符合即違規 |
| `script` | 模板自帶的檢查程式（相對 `template.yaml`），提供 `check_text(text) → [違規]`；清單放在使用者層設定時用；程式跑不起來＝違規 |
| `need_field` | `block_re` 命中的區塊（到下一個 `#`／`##` 標題前）須含 `all` 每條、`any` 至少一條 |
| `line_fields` | `line_re` 命中的行須含 `all` 每個標籤字串 |
| `order` | 依 `re` 判出現順序，須照 `label` 列表先後（沒命中的行不參與） |
| `fm_required` | frontmatter 須有這些欄位 |
| `formula` | 套 FormulaProseGate（formula-template）；h23 只查本次改到的片段（ratchet） |

模板層另有 `h23: false`（寫檔當下不提示，只在 `--all` 稽核出現）、`variants`（帶 `when`／`applies_to`／`rules` 者展開為獨立比對條目 `{id}:{variant}`；只帶 `skeleton` 者是純內容變體，由 `text-to-template --variant` 取用）。
### 舊實體機制（P5 封存前仍可讀，不再新增）
舊版把模板當實體（型別 yaml＋人格實例＋同名覆蓋＋rev 鎖＋`template-*` 七支 skill＋人格模板子目錄）；引擎、型別目錄、登記簿等各自封存在 `archived/`，NameShadowLaw／人格實例／rev 鎖隨之退場（兩中心差異改寫成 `variants`）。新需求一律改 $T_x$。
## 流程
$$P:\;\texttt{/text-to-template}\to\text{Resolve}\to\text{Input}\to\text{Render}\to\text{Lint}\to\text{Write}\to\text{Post}\to\text{Confirm}\;(R_2,R_3)$$
### 檢查器
```bash
python3 "{templates-contract}/scripts/template_lint.py" FILE... [--json]   # h23 同一支
python3 "{templates-contract}/scripts/template_lint.py" --all|--list [--json]
```
$$\delta(\text{templates-contract})=T_x(\text{SKILL.md}+Y_x)\to\text{text-to-template}\to\text{template\_lint}(\text{glob}+when\;\text{唯一})\to\text{writer}\to\text{post}$$
