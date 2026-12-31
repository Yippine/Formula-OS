---
name: body-ledger
description: "使用者身體狀態帳（ray 人格）：部位＋短標籤＋狀態（新發／持續／好轉／痊癒）附原話出處；中心窗聽到身體詞就記一筆，現況取每項最新一筆。"
argument-hint: "now | log [--key K] | add --key K --part 部位 --label 標籤 --status onset|ongoing|better|healed --ref ACS:NNN --quote 原話"
persona: fos
layer: 1
ledger_type: body
user-invocable: true
blocked-by: [ledgers-contract]
blocks: []
references: [ledgers-contract]
related: [mood-ledger, user-view-ledger, persona-update]
type: tool
context-cost: light
iteration: converge
scope: core
---

# body-ledger（使用者身體狀態帳）
## 定義
> 型別＝`ledgers-contract/references/catalog/body.yaml`（event；欄位 key／part／label／status，本檔不抄）；實例＝`personas/ray/ledgers/body.ndjson`。261114 D137.3自 ray 的 user 帳本 body 段拆出，舊 BD1–BD4 已搬入並在 user 帳本標失效。

## 規則
$$\text{BodyLaw}:\;\text{使用者原話提到身體}\;（h34\;\text{BodyCueLaw 提示}）\to\text{一筆}\{key,\,part,\,label{\le}24\text{ 字},\,status\}\;\wedge\;ref{=}\{acs\}{:}\{NNN\}\;\wedge\;quote{=}\text{原話片段}；\;\text{詳情留 turn}，\neg\text{病歷}$$

$$\text{Now}=\{\text{每個 }key\text{ 最新一筆}\}\setminus\{status=healed\}；\;\text{趨勢}=\text{同 }key\text{ 事件序列}$$

| status | 何時 |
|---|---|
| onset | 第一次提到（新發） |
| ongoing | 再次提到仍在（持續） |
| better | 說好一點了 |
| healed | 說好了；之後不再提醒 |

- key 用英文小寫連字號（throat、right-eye、sleep、overtime），同一件事沿用同 key；誰都能寫（任何中心人格、子代理），署名由引擎蓋。
- 提醒用途：中心人格看到 Now 非空 → 照 I2 依當輪內容輕提醒（例：熬夜時提一句早睡），不另開提醒規則。
- 機敏：只存短標籤、會進 git；診斷、藥名、數值不寫。

## 架構：六原子
| 原子 | 做法 |
|---|---|
| create | 首筆 `append` 建檔 |
| read | `read body --persona ray`；Now＝每 key 最新且非 healed |
| update | 追加新狀態（better／healed），不改舊筆；誤記用 `undo` |
| archive | 滿 4MB 切月檔；healed 筆保留當趨勢 |
| link | `ref` → 原話 turn |
| sort | 依 ts；同 key 聚合 |

## 流程：執行

```bash
L="${CLAUDE_SKILL_DIR}/../ledgers-contract/scripts/ledger_store.py"
python3 "$L" append body --persona ray --v '{"key":"throat","part":"喉嚨","label":"發炎","status":"onset"}' --ref {acs}:{NNN} --quote "{原話片段}"
python3 "$L" read body --persona ray [--json]
```

$$\delta(\text{body-ledger})=\text{身體詞}\to\text{append}\{key,part,label,status\}(ref{+}quote)\to\text{Now}$$
