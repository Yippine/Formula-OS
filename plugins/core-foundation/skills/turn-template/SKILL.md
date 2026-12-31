---
name: turn-template
description: "一般 ACS 開發端 ai turn（T1）骨架：讀者＝討論端低階模型；行式精煉、裁決自帶背景。"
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
# turn-template（一般開發端 turn，T1）
## 定義
$$\text{TurnTemplate}=\text{一般 ACS 開發端 turn（T1）骨架}：\text{事實＋證據＋裁決}\to\text{討論端低階模型}；\;\text{行式精煉，裁決自帶背景}$$
| 項 | 內容 |
|---|---|
| 對象 | 一般 ACS `turns/develop/{n}-ai.md`（中心 ACS 改用 `hub-turn-template`） |
| 目標 | 高階 token 只花在結論與裁決；段落級背景交 plain 回原檔補（使用者讀翻譯後的 plain） |
| 寫入 | `session_views.py turn-write`（t1_lint 拒寫；h23 提示） |
## 架構
骨架（code block）＋`template.yaml`（機械 SSOT）＋`session_views.py turn-write`／`t1_lint`／h23。
### 骨架
```skeleton
⟨develop|{model}|{ccs8}⟩ ← turns {a}–{b}
進度：{pct}% {bar} 項目執行：{done}/{total}      ← turn-write 依 TASKLIST 注入，勿手寫
item {k} {名稱}                                  ← 有 task 才寫
Q{i} {關鍵字}（{使用者 turn 號}）→ {結論 ≤2 行：事實＋證據} [{repo 根相對路徑}]
Q{i} {解釋題} → 原本：…｜現在：…｜差在：…（sessions-contract §二十 DecisionContextLaw）
⊢ 問題 {一句話} 背景：…｜現況：…｜建議：…
⊢ 待裁 D{turn}.{k} [#routine|#arch|#value]: {問題（背景：原本怎樣／為何要你決定）} → rec {案}（理由；例：{具體例子}；選了會怎樣）| alt {案}（選了會怎樣）
⊢ 待批 D{turn}.{k}: {要核可的方案（是什麼／為何要你決定）} → rec 可（理由；例：{具體例子}）
⊢ 推翻 {卡} 的 {規則}：{理由}
⊢ 待批 {n} 條 pending-auth：{逐條 command＋理由}
⊢ 你: {動作＋內容}｜不用動作；舊待裁只列對照「D{n}.{k} → 看 turn {n}」
```
## 規則
$$R_1:\;\text{Q 行}=\text{事實＋證據（不展開段落級背景、不承載問題）}；\;\text{未決但不需選}\to\texttt{⊢ 問題}\;(\text{同一行 背景：}\wedge\text{現況：}\wedge\text{建議：；AI 照建議處理，使用者可反對})；\;∵\;\text{它是 plain／hub-plain「❓ 問題」型的乾淨來源}；\;\texttt{t1\_lint}$$
$$R_2:\;\texttt{⊢}\;\text{行自帶背景與後果}（\text{DecisionContextLaw}）；\;∵\;\text{拿掉他檔只看一行，討論端要能翻成白話}；\;\texttt{t1\_lint}\text{／h23}$$
$$R_3:\;\text{引用他檔編號（C／D／item／§／turn）同處附一句白話，路徑依 RepoRelPathLaw}；\;∵\;\text{編號本身不帶語意}；\;\text{自律}$$
$$R_4:\;\text{不寫對話輸出內容、過程旁白、客套、重述提問}；\;∵\;\text{高階 token 只花在結論與裁決}；\;\text{自律}$$
### 寫法規則
1. 本模板是 T1 骨架唯一正本；流程細則與落檔閘見 `sessions-contract/references/session-schemas.md` §二十。
2. D 塊相容：舊 `⊢ 待裁` 只有背景／建議／備選即可；「現況」新寫的才建議補（選填相容）。
3. `⊢ 你` 比照 `⊢ 待裁`：要使用者審／填／照做的東西，同行附內容、內容所在檔、或帶內容的 Q 行（TodoContentGate）。
### 機械規則（＝`template.yaml`）
首行檔頭（`head_re`，與舊登記簿逐字相同）；至少一行 Q 或 `⊢`（`need_any_re`）；`#` 章節不寫（`forbid_re`）；`⊢ 問題` 行缺 `背景：`、`現況：`、`建議：` 三標籤之一即違規（`line_fields`）。
`exempt_mirror`：mirror／direct／burst 三類對話原文型 turn 免檢（D050.1／D053.1）。`supersedes: [t1-develop-turn]`：過渡期取代舊登記簿條目。
## 流程
$$P:\;\texttt{turn-write}\to\texttt{t1\_lint}（\text{拒寫}）\to\text{h23 提示}\to\text{自檢}\;(R_1..R_4)$$
### 反例
- ✗ `⊢ 你: 報告 5 空格回『都照暫填』`（沒附內容，TodoContentGate）
- ✗ `Q3 照 D1654.1 收斂` （只寫編號，沒白話）
- ✗ `⊢ 問題 外掛快取舊版`（缺 背景／現況／建議）
### 自檢
拿掉其他檔，只看這一行，討論端能不能翻譯成白話？
$$\delta(\text{turn-template})=\text{T1 骨架}\times\text{t1\_lint}\times(\text{Q 行＝事實}\perp\text{⊢ 問題＝未決不需選}\perp\text{⊢ 待裁＝需選})$$
