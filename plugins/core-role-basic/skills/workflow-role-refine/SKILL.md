---
name: workflow-role-refine
description: "Workflow 角色：精煉（壓縮機制）。六轉（短化／formula 化／模板化×NL、Formula、Template）掃重複與膨脹→自家無損直改，FOS 出 🔧 優化 item。"
layer: 5
blocked-by: [workflows-contract]
blocks: []
references: [workflows-contract, ledgers-contract, templates-contract, formula-contract]
related: [task-run, distill-audit, ledger-audit, workflow-role-complete, workflow-role-truth, hub-scroll-ledger, entity-mark-observe]
type: role
context-cost: light
user-invocable: true
disable-model-invocation: true
argument-hint: "[-t T] \"persona:{slug} | skill:{name} | 路徑 | fos\""
persona: fos
scope: core
---

# Workflow Role: Refine（精煉／壓縮機制）
## 定義
$$\text{Name}=\texttt{refine}\mid\text{精煉}；\;\text{Refine}\perp\text{Complete}：\text{complete＝膨脹（補缺口）},\;\text{refine＝壓縮（去重複、併同類、退場）}；\;\text{兩者是槓桿兩端，恆成對使用}$$
## 規則
> 五機制對照見 `ledgers-contract` §0.2。

$$\text{Refine}(X)=\text{Scan}(X)\to\text{Candidates}\to\text{Route}(owner)\to\begin{cases}\text{自家帳本／模板}&\to\text{無損直改（迭代式）}\\\text{FOS／AI Core 內容}&\to\text{🔧 優化 item（背景／現況／建議）}\to\text{卷軸}\end{cases}\to\text{Report}$$
## 架構
無腳本／hook；純流程 skill，呼叫 `distill-audit/scripts/refine_lint.py`、`skill-update`
## 流程
## 六轉（精煉 ⊇ 模板化）
> 精煉與模板化是同一條壓縮軸的不同刻度，不再分兩支 role。

$$\text{Refine}\supseteq\text{SixAxis}=\{\underbrace{\text{NL}\to\text{NL}_{短},\;\text{F}\to\text{F}_{短},\;\text{T}\to\text{T}_{短}}_{\text{短化（同形式內去冗）}}\}\cup\{\underbrace{\text{NL}\to\text{F}}_{\text{formula 化}}\}\cup\{\underbrace{\text{NL}\to\text{T}_{NL},\;\text{F}\to\text{T}_{F}}_{\text{模板化（跨實例抽共形）}}\}$$

| # | 轉換 | 訊號（何時算候選） | 機械 | 落地 |
|---|---|---|---|---|
| ① | 長 NL→短 NL | 同義句重述、段落可刪而不失硬事實、使用者可見檔超出該模板長度 | `distill-audit scan`（NL 偏多前五）＋行數 | 改寫，前後 `lossless` |
| ② | NL→Formula | 內部檔（skill／references／帳本律）以 NL 描述條件分支、映射、流程 | `scan` formula 佔比 | 改寫為 formula（M2：使用者可見檔不轉） |
| ③ | 長 Formula→短 Formula | 律數／補丁行超棘輪、同律多處定義、一案例一律 | `law_lint.py` | 合併律、案例移 `cases.ndjson`（CasesLaw） |
| ④ | NL→NL Template | 同形 NL 產出 ≥ 3 次（回覆、報告、卡片）無模板 | `scan` 候選（gap_ledger `template:*` ≥ 3） | 出模板（`text-to-template` 入口登記），舊實例照模板重排 |
| ⑤ | Formula→Formula Template | 同骨架 formula 在 ≥ 3 個 skill 重抄（如 PhaseReady／OutputSpec／δ 行） | `refine_lint.py dup --skill {字首}`＋判斷 | 抽成 `*-template`／contract 一節，各 skill 改一行參照 |
| ⑥ | 長 Template→短 Template | 模板符合率低、30 天零套用、欄位從未被填、同偏離 ≥ 3 | `scan` 模板段（封存候選） | 刪欄／併模板／封存（可逆） |

$$\text{CoupleLaw}: \forall c\;\text{經 ①②③ 精煉} \to \text{同形實例}\ge3\;?\;\text{續查 ④⑤}；\;\forall t\;\text{經 ④⑤ 新建或既有模板} \to \text{恆續查 ⑥}；\;\text{一次 refine 跑完六轉，}\neg\text{另開模板化 role}$$

$$\text{AxisTag}: \text{每個候選標轉換編號}\;\texttt{🔧 精煉｜②NL→F｜\{對象\}}，\;\text{報告依 ①–⑥ 分組計數（零候選的轉換也列「0」，證明有掃）}$$

## Scan（只讀，先跑機械再判斷）
| 對象 | 機械 | 看什麼 |
|---|---|---|
| 帳本 | `ledger-audit`（A9 近重複、A2 格式、A8 一事多本）＋`ledger_store.py sort` | 同義條目、同節點案例反覆（LocateLaw：該改架構，不是加規則）、event 帳該 rollup |
| 模板 | `distill-audit scan`（符合率、閒置、唯一律） | 30 天零套用、同偏離 ≥ 3（DriftLaw） |
| skill／contract | `distill-audit/scripts/law_lint.py`（律數、補丁行）＋`scan`（NL 佔比） | 律文帶日期補丁、一案例一規則、跨 skill 重複定義（兩套 SSOT）；跨 skill 同骨架（⑤） |
| 使用者可見產出（中心 plain、報告、卡片） | `scan` 模板候選 | 同形 ≥ 3 無模板（④）、超長（①）；只轉 NL 模板，不 formula 化 |

## Route（誰的東西誰改）
$$owner(c)=\begin{cases}\text{本窗人格}&c\in\texttt{personas/\{本人格\}/**}\;\vee\;\text{本人格自建型別}（origin\neq package）\\ fos&c\in\texttt{.claude/**}\cup\texttt{personas/fos/**}\cup\{origin=package\}\end{cases}$$

- **自家**：照 WorkModeLaw 的有效值走（預設迭代式＝先改後報）；改法只有四種——合併近重複（`ledger-update` 一進一出）、過期（`expire`）、event 段 `rollup`、整本封存（`ledger-archive`，archive≠delete）；改前後必跑 `distill-audit lossless OLD NEW`（硬事實缺漏＝不改）。
- **FOS／AI Core**：本 role 不動檔；每個候選寫成一則 🔧 優化 item（`hub-plain-template` iterate 型：**背景**＝哪裡、為何算膨脹；**現況**＝數字證據（重複幾條／律數／零套用天數）；**建議**＝合併成什麼、封存哪條、改哪個 skill／hook），並 `work_mode.py note obs:refine-{slug} --uid {acs}/{turn}` 記一次；第 3 次 `promoted` → 照升級值轉迭代式或審核式（ObserveLedgerLaw）。
- 禁：為精煉新增規則或開關；刪檔；改他人格帳本（兄弟人格只出 item）；把使用者可見檔 formula 化（②只對內部檔）。

## Pipeline DSL 模板
```python
# task-based（-t T）
(-t T): task-read({T})
    -> ledger-audit(scope) & distill-audit(scan|law_lint, scope)           # 機械掃描並行
    -> SixAxis(①–⑥ 逐轉判候選；CoupleLaw ①②③→④⑤→⑥)                     # 每候選標轉換編號
    -> agent-role-mece(candidates > agents/refine-mece.md)[sub]            # 去重：哪些是同一件事
    -> agent-role-pareto(candidates > agents/refine-pareto.md)[sub]        # 先做哪 20%
    -> Route(owner): own -> ledger-update|ledger-archive (lossless 前後必過)
                     fos -> item(🔧 背景/現況/建議) + work_mode.note(obs:refine-*)
    -> note-create({T}/references/{item-id}-refine-report.formula.md)

# ad-hoc
~(-t T): Scan(scope) -> Route -> refine-report.formula.md
```

## 範例
```bash
/task-run -w refine "persona:hub-personal"          # 中心人格自我精煉帳本
/task-run -w refine "skill:hub-scroll-ledger"       # 只出 🔧 優化 item，不改 FOS 檔
/task-run -t my-task -w refine "fos"                # 全域掃，結果進 task references
```

## Output Spec
```
content output:
  task-based:  tasks/{T}/references/{item-id}-refine-report.formula.md
  ad-hoc:      refine-report.formula.md
  卷軸：       FOS 候選 → 🔧 優化 item（由所在 ACS 開發端寫進 plain，中心照常轉述）
tracking files（由 task-run 管理，role MUST NOT 寫入）:
  workflows/{item-id}_refine.{def.md, md, log}
```

## Completion Gate
$$\text{done}\Leftarrow\text{Scan 全跑}\wedge\text{六轉皆有計數}\wedge\forall c:\;(\text{自家}\to\text{lossless 通過且已寫})\vee(\text{FOS}\to\text{item 已出＋觀察已記})\wedge\text{report 已落}$$

---

$$\delta(\text{workflow-role-refine})=\text{Scan}(\text{ledger-audit}\oplus\text{distill-audit}\oplus\text{law\_lint})\to\text{SixAxis}(①\text{–}⑥,\;\text{CoupleLaw})\to\text{mece}\to\text{pareto}\to\text{Route}(own\to\text{lossless 直改}\mid fos\to\text{🔧 item}+\text{obs})\to\text{report}；\;\neg\text{新增規則}\wedge\neg\text{刪檔}$$
