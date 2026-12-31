---
name: send-template
description: "session-send 段 writer turn（T3）與結案回報信封：原話腳本逐字搬，模型只寫補充行。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, sessions-contract]
related: [text-to-template, hub-turn-template, plain-template]
type: template
context-cost: light
iteration: eternal
scope: core
---
# send-template（T3 段＋回報＋接續）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | `turns/discuss*/{n}-writer-*.md`（段每段一檔；`-writer-callback-*` 回報；`-writer-relay` 接續） |
| 讀者 | 對端開發端；回報模式＝中心**開發端** |
| 定位 | 原話逐字搬運＋少量補充 |
| 目標 | 原話不被 AI 重寫 |
| 寫入 | `session_views.py send`（原話由腳本搬，模型不改字） |
## 規則
$$R_1:\;\text{使用者原話}\xrightarrow{\text{一律腳本逐字搬}}\text{ `> ` 段}；\;\text{模型只寫 `+ ` 補充行}\wedge|\texttt{+}|\le3；\;∵\;\text{原話不被 AI 重寫，補充過量會淹沒原話}；\;\text{自律}$$
R_2：補充只寫原話沒說、但對端需要的上下文；不重述原話。
$$R_3:\;\text{segment 首行可省（}src\text{ 可帶 }\texttt{\{repo\}:}\text{）}；\;\neg\exists\,\texttt{>}\Rightarrow\text{檔內標明非使用者原話}；\;\because\text{收件端要分得出人與 AI}；\;\text{執 }\texttt{template.yaml}$$
## 架構
`session_views.py send`（原話搬運）→ `turns/discuss*/{n}-writer-*.md`；`relay_role_gate.py`（討論端送件機械擋）、`hub_intake.py`（回報分類）、`template.yaml`（head_re）；並列 `text-to-template`、`hub-turn-template`、`plain-template`；/session-reply 腳本抽取與拆段由 Feed 流卡實作，本模板只約定介面
## 流程
## 骨架：段（segment）
```skeleton:segment
⟨{src}|{mode}|seg {j}/{m}⟩ 使用者以 /session-send 明確交辦（原話逐字）
> {原話段，逐字}
+ {補充 ≤3 行，可省}
+ verdict: D{turn}.{n}={accept|silent|modify|reject|clarify|censored}
```
| mode | 寫法 |
|---|---|
| `--verbatim` | 只有 `>` 原話，無 `+` |
| 預設 | `>` 原話逐字＋`+` 補充（≤3 行，可省） |
| `--compact` | 原話壓成 formula＋`+` 補充；資訊守恆，不得丟語意或細節 |
`verdict` 行由討論端標註，不占 ≤3 行額度。
討論端送件（sessions-contract §十九 送件形狀，`relay_role_gate.py` 機械擋）：`+` 補充改放 `## 我和使用者討論如下（參考）` 段下，分 `### 原話明確要的`／`### 我的解讀（未驗證）` 兩欄（解讀照寫不省略）；原話可解成大範圍或不可逆動作時同列「窄解：」「寬解：」並推薦窄解；hook 提示不寫進參考段；不寫給開發端的做法、根因或步驟。
## 骨架：結案回報（callback，`callbacks.py fire` 產）
```skeleton:callback
⟨callback|{acs}|{cb}⟩ ← 結案回報 {writer_turn}
{子卡該輪 T1 全文}
```
| 內容自帶 `⟨develop|…⟩` 檔頭 | 不另加信封 |
|---|---|
| 收件端 | 中心**開發端**（`hub_intake.py` 分類＋找缺欄）；一般 ACS 要白話走 plain-template「結案回報」來源 |
## 骨架：接續交辦（relay，`sv_relay.py` 產）
```skeleton:relay
⟪relay R{n}/{max}⟫ 自動接續交辦（AI 產，非使用者原話）
免裁未完成項：
- {下一代開發端要續做的項目}
```
## 機械規則（正本＝`template.yaml`）
依檔名分流：`*-writer-callback-*`→callback、`*-writer-relay.md`→relay、其餘→segment；segment 只要看得出是使用者原話還是 AI 寫的，討論端兩欄檔頭（`### 我的解讀（未驗證）`）也算標明。
## 反例
- ✗ 把使用者回饋後放進 `>` 段
- ✗ `+` 補充寫了 8 行（超過 3 行改寫進 references 檔附路徑）
- ✗ 討論端寫「請開發端①②③」「討論端已查清的事實（請以此為準）」（`relay_role_gate.py` 拒寫）
## 自檢
把 `>` 段和使用者原輸入逐字比對，有沒有任何一字不同？
$$\delta(\text{send-template})=\text{段}\{\texttt{>}\,\text{逐字}+\texttt{+}\le3\}\oplus\text{回報}\{⟨callback|acs|cb⟩+T1\}\oplus\text{接續}\{⟪relay⟫+\text{清單}\}$$
