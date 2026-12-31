---
name: formula-contract
description: "Load when interpreting formula notation（→ × ~ & | Σ ∂ ∘）。formula def 的定義／規則／架構／流程＋CFDS＋OTA 引用。"
user-invocable: false
disable-model-invocation: false
layer: 0
blocked-by: []
blocks: []
references: [ai-core-contract]
related: []
type: contract
context-cost: heavy
scope: core
---

# Formula Contract（formula def 本身的 ⟨D,R,A,P⟩）

## 定義

$$FormulaDef(x)=⟨ D,R,A,P⟩=x 的最小生成規則：幾行不變式推得 x 全部行為（如牛頓用三條定律描述運動，不是一百萬條：少、正交、可推導），¬流水帳／事件帳；|R|≪|案例|$$

$$D=定義（名詞是什麼）, R=規則（不變量 ∀ s∈S: φ(s)）, A=架構（元件與關係）, P=流程（→序列）；精煉（簡單）↔完整（系統）=槓桿兩端：精煉恆是方向，但不是為壓而壓$$

$$AI Core = Formula(極簡精確) × Skills(按需載入) × Notes(原子扁平)；任何系統 = f(C, F, D, S), C = Code, F = Files, D = Data, S = State$$

## 規則（RefineLaw＝formula def 的定義）

$$R_1 (生成性): {c_1..c_n}_{案例}→〔MECE〕{S_1..S_k}_{情境}→〔歸納〕{φ_1..φ_k}, k≪ n；c_{new}∈S_i⇒φ_i 已涵蓋（只記案例）；c_{new}∉∪S_i⇒重切 MECE 改律，¬加條∧¬例外；∵律數隨案例線性長大＝規則海$$

$$R_2 (無時間性): φ_i¬∋{yyMMdd,turn／中心編號,使用者原話,事故敘述}→`{skill}/resources/ledgers/cases.ndjson`∨lessons 帳本，律文只留一行指標；∵時間戳記錄何時學到，不是律本身$$

$$R_3 (正交): 同義⇒一個 SSOT；推翻=改舊條，¬並列新條；規則帳=MECE 情境×FormulaDef（SOP：看架構即知怎麼做）⊥狀態帳=現值⊥日誌／事件帳=append-only 流水+索引+保留期；規則帳∋流水⇒RuleSea（型別 SSOT=`ledgers-contract`）；∵並列兩條＝兩個互斥真相$$

$$R_4 (原則句): φ_i=不變量（數學式）⊕∵一句⊕執行者（hook id｜自律）；SymbolLaw：給 AI 讀的公式直接寫 Unicode 符號（→∧¬ ∀≥）與反引號，¬LaTeX 排版標記（占 14–34% tokens，讀懂率沒有較高）；給使用者審的公式（影片 `formula-def.md`）維持 LaTeX；舊檔用 `scripts/delatex.py --apply` 轉，轉過的檔由 h43 擋回漲；∵沒有「為什麼」的條文推不到新案例，只能逐案再加$$

$$R_5 (更新＝review): c_{new}∉∪S_i⇒先 review ⟨ D,R,A,P⟩ 哪一格在 c_{new} 失效→改該格，¬append；|R|>7⇒`/task-run -w refine` 合併；∵append 讓錯的那格永遠不被修$$

$$R_6 (只降不升): RuleSea(x)⇔x∋{正面表列逐案條文（A 歸 X、B 應 Y）,事故日期／原話寫進律文,❌ 逐案禁令,`.formula.md` 以 NL 為主,流水帳行}；rs=patch+forbid+enum+prose+quote+log (`distill-audit/scripts/refine_lint.py`)；commit∋Δ `.claude/skills/**.md`∧rs(新)>rs(HEAD)→**擋** (`h43 RefineGate`)；修法=併入既有 φ_i∨事故移 cases.ndjson；∵量測不升，規則海才不會回漲$$

$$R_7 (無損精煉): Distill(x)=argmin_{x'}|x'| s.t. Info(x')⊇Info(x)，目標=max(解釋力)/(長度)；LosslessGate=硬事實{路徑,數字／日期,編號,代碼,使用者原話}〔`distill_audit.py lossless`〕+邏輯{裁決,條件／例外,因果}〔AI 逐條自檢〕，缺一→退回；∵壓縮丟資訊＝換一種錯$$

$$六趨勢: NL→NL' | F→F' | NL→T_{NL} | F→T_F | T→T' | NL→F（內部 md）；使用者可見 NL 不受精煉約束（SSOT＝plain-template 守恆律）$$

## 架構

| 元件 | 與 formula def 的關係 |
|---|---|
| 本契約 ⟨D,R,A,P⟩ | formula def 的定義與 R₁..R₇（SSOT） |
| `skill-def-template` | 把本契約實例化成 SKILL.md 四段骨架；create／update／audit 共用 |
| `{skill}/resources/ledgers/cases.ndjson`／lessons 帳本 | R₂ 移出的案例、日期、原話；律文只留指標（schema＝distill-audit CasesLaw） |
| `distill-audit/scripts/refine_lint.py` | R₆ 量測器：rs 六分項（log＝流水帳行）、drap 四格、gate |
| `scripts/delatex.py` | R₄ SymbolLaw 轉換器：純機械去標記；字與運算符號順序、程式碼片段逐字比對都過才寫回；判斷不了的寫法擋下不猜，重跑不變 |
| `distill_audit.py lossless` | R₇ 硬事實驗證 |
| `h43` | 提交與寫入時執行 R₆＋DRAP 棘輪 |
| `skill-create`／`skill-update`／`skill-audit` | 新建套骨架（A6）／更新走 R₅ ReviewFirst／稽核 A13 drap＋rs |
| `ledgers-contract` | R₃ 三類帳型別 SSOT |
| `templates-contract`／`formula-template`／`dsl-template` | 模板律／書寫格式 |
| `references/operators.formula.md` | Operators 表與完整運算子定義（→ × + () ~ & \| Σ ∂ ∘ > < *） |
| `references/cfds.formula.md`／`references/patterns.formula.md` | CFDS 完整定義／常用 Patterns |
| `ota-contract`（Layer 0） | M0 OTA 循環 SSOT，本契約只留下方引用 |

$$OTA = M_0 宿主循環，完整定義（三相 SSOT + 閉環判定 + 載體律 + Seam Registry）→`ota-contract`；引用：O(感知，含 A_{n-1}回饋)→T(formula 推導)→A(Skill-First + 輸出 *.md)→O(回饋)；續環 default=continue, halt⇐C∨U→`conscience-contract`$$

$$OTA vs ReAct: { OTA｜→AI Core 設計律閉環（O: *.md 感知，T: formula 推導，A: Skill-First + 輸出 *.md），通用基底 ； ReAct｜→tool-grounded 探索特化，Act 必須真實工具調用，Obs 禁止 LLM 自生 }$$

## 流程

$$P_{update}: c_{new}→c_{new}∈∪S_i?〔R_1〕{是→律不動，案例進帳本 (R_2)；否→review 失效格→改該格（重切 MECE／改舊條）(R_5,R_3)}→`refine_lint.py file` rs 只降 (R_6)→`distill_audit.py lossless OLD NEW` (R_7)→`git commit`→`h43`$$

$$P_{create}: `skill-create`→`skill-def-template` 四段→`refine_lint.py drap` 缺格=∅∧|R|≤7∧rs=0 (R_4,R_6)$$

$$P_{audit}: `refine_lint.py scan [--sort log]`→取前 N→`/task-run -w mece`（分情境）→`-w refine`（φ_{1..k}）→`lossless`→`gate`；`skill-audit` A_{13}=`drap`+rs$$

## Contract δ 傳播

$$δ(formula-contract) = FormulaDef⟨ D,R,A,P⟩(最小生成規則；R_{1..7}=生成性·無時間性·正交·原則句·review 更新· rs 只降（h43）·LosslessGate) + OTA(→`ota-contract` M0 基底，本契約留 pointer) + Operators(→× + ~ & | > < *) + CFDS(C,F,D,S)；模板律→`templates-contract`，格式→`formula-template`／`dsl-template`$$
