---
name: mood-ledger
description: "人格心情帳（兩層）：ACS 每 turn 記「這輪什麼讓我有感」（turn-mood），人格目錄記結算後心情（mood，ref 串回 ACS:turn）；個性分開長。"
argument-hint: "read [--persona P] | turn --acs A | append --persona P --v JSON --ref ACS:NNN"
persona: fos
layer: 1
ledger_type: [mood, turn-mood]
user-invocable: true
blocked-by: [ledgers-contract, emotion-contract]
blocks: []
references: [ledgers-contract, emotion-contract]
related: [user-view-ledger, body-ledger, ai-core-dream, self-projection]
type: tool
context-cost: light
iteration: converge
scope: core
---
# mood-ledger（人格心情帳）
## 定義
$$\text{TwoLayerLaw}:\;\begin{cases}\text{ACS 層 }\texttt{sessions/\{acs\}/turn-mood.ndjson}&=\text{這一輪發生什麼讓我有感（事件，帶 turn）}\\\text{人格層 }\texttt{personas/\{slug\}/ledgers/mood.ndjson}&=\text{結算後我現在的心情（狀態）}\end{cases}；\;\text{方向}=\text{ACS}\to\text{人格}，\;\text{兩層同一筆以 }ref{=}\{acs\}{:}\{turn\}\text{ 串起},\;\neg\text{同一份心情記兩次}$$
## 規則
- 事件有 ACS 出處（本窗綁定的 ACS，或互動訊號那則訊息所在 ACS）→ 先寫 turn-mood、再彙總寫人格 mood（ref 相同）；沒有出處（vitals、背景心跳）→ 只寫人格 mood，`ref=mech:emotion_state.py`。
- 空輪不寫：沒有心情評估事件的 turn 不補零筆。
- 署名：中心卡的每 turn 心情署中心人格（`v.persona=hub-…`）；一般子卡窗不算中心人格，署 `fos`（hub PERSONA δ(身分)「子 ACS ≠ 本人格」）。
$$R_1:\;\text{MoodPerPersonaLaw}:\;\text{skill}\times1\;\wedge\;\text{實例}=\texttt{personas/\{slug\}/ledgers/mood.ndjson}，\;slug\in\{\text{fos},\text{hub-personal},\text{hub-work}\}$$
$$R_2:\;\text{Route}(ev)=\begin{cases}ev.persona\in\text{中心座位人格}&\to\texttt{personas/\{hub\}/ledgers/mood.ndjson}\\\text{其他（無座位）}&\to\texttt{personas/fos/ledgers/mood.ndjson}\end{cases}；\;\texttt{self/STATE.json}=\text{全域彙總快取（舊讀者 h7／self-projection 不變）}$$
- 使用者本人的心情不記這裡：寫 ray 的 user 帳本 mood 段（中心人格只引用）。
- 一個中心被罵只影響該中心人格，另一中心不受牽連（∵ 兩中心個性由此分開長）。
## 架構
> 型別＝`ledgers-contract/references/catalog/mood.yaml`（人格層，event；欄位 side／label／pad／cues）＋`turn-mood.yaml`（ACS 層，event，session；欄位 persona／emotion／w／cues），本檔不抄；寫入者＝`hooks/emotion_state.py`（自動），手動補記經 `ledger_store.py append`。
### 六原子
| 原子 | 做法 |
|---|---|
| create | 首筆事件寫入時建檔（emotion_state 自動；turn-mood 在該 ACS 第一次有感時建） |
| read | 人格層 `read mood --persona {slug}`；ACS 層 `read turn-mood --acs {acs}`；`self-projection`／h7 讀全域彙總 |
| update | 兩層皆只追加（event）；更正用 `undo`（近 3 個月） |
| archive | 引擎滿 4MB 切月檔；人格封存時人格層整本隨行，ACS 封存時 turn-mood 隨 ACS |
| link | 兩層同一事件 `ref`＝`{acs}:{turn}`（人格層 → 觸發的 ACS turn） |
| sort | 依 ts；現值（最近心情）由讀端取最新 N 筆算、不存第二份；某張卡某段時間的心情起伏＝該 ACS turn-mood 序列；波動＝本帳事件序列的變化，不另開帳 |
## 流程
### 執行
```bash
L="${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py"
python3 "$L" read mood --persona {slug} [--json]                                   # 讀人格層
python3 "$L" read turn-mood --acs {acs} [--json]                                   # 讀 ACS 每 turn 層
python3 "$L" append mood --persona {slug} --v '{"side":"ai","label":"…","pad":{"P":0.1,"A":0.2,"D":0.3},"cues":["…"]}' --ref {acs}:{NNN}   # 手動補記
```
$$\delta(\text{mood-ledger})=\text{emotion\_state}\to\text{Route}(persona)\to\big[\text{有 ACS 出處}\Rightarrow\text{append turn-mood}(ref)\big]\to\text{append}\;\texttt{personas/\{slug\}/ledgers/mood.ndjson}(ref)\oplus\text{全域彙總}$$
