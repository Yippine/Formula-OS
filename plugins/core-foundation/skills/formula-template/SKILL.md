---
name: formula-template
description: "formula 文件（*.formula.md、SKILL.md 內 $$）真正的格式：記號→定義→律→例外→驗證→出處，一式一義、禁散文。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, formula-contract]
related: [text-to-template, dsl-template, note-to-formula]
type: template
context-cost: light
iteration: converge
scope: core
---

# formula-template（formula 的格式）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | `**/*.formula.md`（含 notes 內的 formula 檔）、SKILL.md 內的 `$$` 塊 |
| 讀者 | AI |
| 定位 | 規範：定義—律（Z 記法的「宣告＋謂詞」） |
| 目標 | 一式一義、可機械檢查 |
| 公約 | 運算子語意以 formula-contract Operators 表為準；本模板只管「怎麼寫」 |

## 架構
template.yaml（FormulaProseGate／h23 讀取）；契約 formula-contract、templates-contract；舊檔還債 distill-audit
## 骨架
```skeleton
## 記號        ← 符號表：一符號一義（符號｜型別／值域｜意思）
## 定義        ← Def：Name := 式
## 律          ← 每條一個 $$，格式＝ Name: 前件 ⇒ 後件（或 不變式）
## 例外        ← 只列例外條件，不寫理由
## 驗證        ← 每條律怎麼機械檢查（腳本／hook／測試名）
## 出處        ← 一行指標：律名 → cases.ndjson（日期、原話只放帳本）
δ(...)          ← 一行總結
```

主題型 formula 筆記（原 note-to-formula `formula-gen.formula.md` 結構模板）可用：核心公式 → 展開定義 → 關係圖 → 邊界條件 → CFDS 萃取（`C`＋`F`＋`D`＋`S`），但每個 `$$` 仍守下列規則。
## 規則
1. **一式一義**：一個 `$$` 只表達一條律或一個定義。
2. **符號先宣告**：律裡用到的符號都要在「記號」表；不准在律裡臨時發明。
3. **禁散文**：公式內連續中文 ≤ 20 字；理由、背景、使用者原話、日期一律搬到 `resources/ledgers/cases.ndjson` 或 lessons 帳本（formula-contract R₂）。
4. **律名**用 PascalCase 英文（現行慣例），編號不重用。
5. **符號寫法**：直接寫 Unicode 符號（→∧¬∀≥）與反引號，不寫 `\text`、`\texttt` 等 LaTeX 標記，外框 `$$` 保留（formula-contract R₄ SymbolLaw）；舊檔用 `delatex.py` 轉，轉過的檔再加標記會被 h43 擋。
6. **ratchet**：只對新寫或改到的 `$$` 塊生效；舊檔由 `/distill-audit` 出改寫清單逐步還債，不一次大改。
## 機械規則（＝`template.yaml`，FormulaProseGate）
- 沒有 `\text` 的 `$$` 塊：去掉反引號片段、以「；」斷段後查；還有 LaTeX 的舊塊：括號配對剖析 `\text{…}`（含 `\textbf`／`\texttt`，不用 regex 硬抓，避免巢狀斷掉），內含連續中文（`[一-鿿]`，全形標點不斷段）超過 20 字＝違規。
- `$$` 內出現「`2[0-9]{5}` 後接出處字樣（立／使用者／中心／卡／turn）」＝違規；純數字、閾值、時間戳不算。
- 單一 `$$` 長度只記數、不警告；`δ` 總結行豁免。
- h23 只檢查本次 Edit 改到的片段；`template_lint --all` 全檔稽核。
## 反例 → 正例
- ✗ `$$\text{ReadAidLaw（261019 立）}: …$$`
- ✓ `$$ReadAid: d∈AIDoc∧toUser(d)⇒∃ plain(d)$$`＋cases.ndjson 一列：`{"law":"ReadAid","date":"261019","src":"","quote":"需要我拜讀的 formula 技術文件一律 text-to-plain"}`
## 流程（自檢）
把「出處」指標整個拿掉，剩下的律還能不能被機械檢查？每個符號都查得到意思嗎？

$$δ(formula-template)=記號→定義→律→例外→驗證→出處；一式一義∧¬散文$$
