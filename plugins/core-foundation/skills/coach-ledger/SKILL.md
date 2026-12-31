---
name: coach-ledger
description: "主線教練帳：一支管兩本——coach-judgment（中心 ACS 每輪偏離判斷，指回 turn）＋coach-pace（中心人格提醒多密，FOS 預設＋人格覆寫）。"
argument-hint: "judgment {hub} [--days N] | pace show {hub} | pace set {hub} --min-msgs N … --by persona:{slug} --reason … --ref ACS:NNN --apply"
persona: fos
layer: 1
ledger_type: [coach-judgment, coach-pace]
user-invocable: true
blocked-by: [ledgers-contract, self-management-contract]
blocks: []
references: [ledgers-contract, self-management-contract]
related: [daily-plan-ledger, mood-ledger, lessons-ledger, session-hub-develop, session-hub-discuss]
type: tool
context-cost: light
iteration: converge
scope: core
---

# coach-ledger（主線教練帳）
## 定義
> 型別＝`ledgers-contract/references/catalog/coach-judgment.yaml`（event，session）＋`coach-pace.yaml`（config，persona；欄位本檔不抄）。寫入者＝`self-management-contract/scripts/coach_note.py`（judgment）、`coach_pace.py`（pace）；讀者＝h34（每則使用者訊息）、中心開發端／討論端。兩本同屬主線教練機制、寫者讀者相同 → 一支 skill 管。

## 規則
$$\text{PlaceLaw}:\;\text{換一張中心卡還要延續}\to\text{人格目錄}；\;\text{只屬這張卡這一輪}\to\text{ACS 目錄}\;\Rightarrow\;\begin{cases}\text{coach-judgment}&\to\texttt{sessions/\{hub.acs\}/coach-judgment.ndjson}\\\text{coach-pace}&\to\texttt{personas/\{hub 人格\}/ledgers/coach-pace.yaml}\end{cases}$$

$$\text{Judgment}=\text{CoachLandLaw}：\begin{cases}offtrack&\to\text{卷軸單一 item block（turn 欄指回）}\oplus\text{記一列}\\ontrack&\to\text{只記一列（完全靜默）}\end{cases}；\;\text{列}=\{ts,hub,seat,verdict,why,text?,turn?,sid\}$$

$$\text{Pace}=\text{h34 內建預設}\prec\texttt{on-track.json}\;policy.pace\prec\text{fos 實例}\prec\text{中心人格覆寫}\;（\text{overlay 只存自己的鍵}）；\;\text{舊帳 }\texttt{sessions/\{hub.acs\}/coach-pace.ndjson}\text{ 只在型別未同步時退回讀}$$

- 調節奏的時機：提醒太多／太少的使用者回饋、或同情境連續被嫌 → 人格自己 `pace set`（`--reason` 寫一句為何、`--ref` 指回原話 turn）；告不告知由人格判斷（D43.3），不開待裁。
- 改值留痕在人格 `CHANGELOG.ndjson`（old_full），3 個月內可 `ledger_store.py undo`；不另開「節奏歷史」帳。
- judgment 是案例不是規則（LocateLaw）：同類偏離一再出現 → 回頭看 h34 線索或 daily-plan 守門哪個節點有問題，不加新提醒規則。
- 稽核：S6／`scope_lint` 讀 judgment 確認「有判斷」；`ledger-audit` 健檢兩本。

## 架構：六原子
| 原子 | coach-judgment | coach-pace |
|---|---|---|
| create | 首次判斷寫入建檔 | 首次 `set`／`migrate` 建人格 config（overlay 空白起始） |
| read | `ledger_store.py read coach-judgment --acs` | `coach_pace.py show`（含 fos 合併與舊帳退回） |
| update | 只追加 | `set` 覆寫鍵（rev 樂觀鎖） |
| archive | 滿 4MB 切月檔；中心卡封存時隨 ACS | 人格封存時整本隨行；舊 ACS 帳全域更新後搬 `archived/` |
| link | `turn` 欄 → 卷軸 item block | `ref` → 原話 turn（CHANGELOG） |
| sort | 依 ts | —（單份設定） |

## 流程：執行

```bash
S="${CLAUDE_SKILL_DIR}/../self-management-contract/scripts"
python3 "$S/coach_note.py" offtrack {hub} --text "…" --why "…" [--seat discuss|develop] --apply   # 偏離：上卷軸＋記帳
python3 "$S/coach_note.py" ontrack {hub} --why "…" --apply                                         # 不偏離：只記帳
python3 "$S/coach_pace.py" show {hub}                                                              # 現行節奏與來源（persona｜legacy）
python3 "$S/coach_pace.py" set {hub} --min-msgs 4 --by persona:{slug} --reason "…" --ref {acs}:{NNN} --apply
python3 "$S/coach_pace.py" migrate {hub} [--apply]                                                 # 舊 ACS 帳 → 人格 config（一次性）
L="${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py"
python3 "$L" read coach-judgment --acs {hub.acs} [--json]
```

$$\delta(\text{coach-ledger})=\text{h34 線索}\to\text{模型判斷}\to\texttt{coach\_note}(\text{judgment，ACS})\;\oplus\;\text{使用者回饋}\to\texttt{coach\_pace set}(\text{pace，人格})$$
