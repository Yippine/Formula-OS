---
name: workflow-role-rsi
description: "Workflow 角色：演進（改善產生成果的能力）。先鎖評分與基準→一次一個假設跑 iterate→獨立評分→留或退→新樣本驗證；新增 skill／設定只提案。"
layer: 5
blocked-by: [workflows-contract]
blocks: []
references: [workflows-contract, workflow-role-goal, workflow-role-iterate, sessions-contract]
related: [task-run, workflow-role-goal, workflow-role-iterate, workflow-role-review, workflow-role-complete, workflow-role-strategy-tree, thought-sphere-contract, system-sphere-contract]
type: role
context-cost: medium
user-invocable: true
disable-model-invocation: true
argument-hint: "[-t T] [--budget N] [--check \"指令\"] [--dir pass|max|min] [--target X] \"要改善的能力\""
persona: fos
scope: core
---
# Workflow Role: RSI（演進＝讓下一次同類工作做得更好）
## 定義
$$\text{Name}=\texttt{rsi}\mid\text{演進}；\;\text{RSI}(C)=\text{Baseline}(C_0)\to\big(H\to\texttt{iterate}(C)\to\text{Score}\to\{\text{留}\mid\text{退}\}\big)^{*}\to\text{Transfer}\to\text{Close}$$

$$C=\text{可重用能力}\in\{\text{skill},\text{hook},\text{workflow},\text{role},\text{球},\text{策略方法}\}；\;H=\text{一個改善假設}；\;\text{演進成立}\Leftarrow\Delta\ge\text{事先訂的最小改善}\wedge\text{保留題不退步}\wedge\text{既有測試全過}\wedge\text{真實消費端已用到新版}\wedge(C\in\text{FOS 自身}\Rightarrow\text{外部指標已回查且有改善})$$

> 四模式邊界、選用、互轉 SSOT＝`task-run/references/composition-grammar.formula.md` ModeLaw。外圈（綁目標、次數、監督、換窗、停手）全照 `workflow-role-goal`，施工全照 `workflow-role-iterate`；本 role 只加評分、假設與留退。
## 規則
$$R_1（\text{先有考題}）:\;\text{改動前鎖評分與基準}：\begin{cases}\texttt{role\_eval.py}\;(\text{公開}\ge2,\text{保留}\ge1) & C\in role\\ \texttt{check-set}\text{（整卡）}\mid\texttt{item\_check.py set}\text{（單項，卡上已有目標時）} & \text{其餘}\end{cases}；\;\text{施工者}\neg\text{讀保留題}；\;\text{改的是評分器本身}\to\text{用另一組已標答案的固定樣本量漏判與誤判}；\;\text{建不出評分}\to\text{退回 }\texttt{iterate}，\neg\text{宣稱演進}；\;C\in\text{FOS 自身}\to\text{每輪另照 }\texttt{workflow-role-iterate}\text{ ExternalMetricLaw：上述評分只決定留或退，不能代替外部指標；後值「待量」}\Rightarrow\text{先留著，}\neg\text{宣稱演進成立}；\;\because\text{自己出題自己考會高估}$$

$$R_2（\text{一次一個假設}）:\;\text{Score}\to\begin{cases}\text{KEEP} & \text{過最小改善}\wedge\text{保留題不退}\to\text{提交，成為新基準}\\ \text{REVERT} & \text{否則}\to\text{用新提交還原}\\ \text{UNKNOWN} & \text{不可比、評分故障、排隊中}\to\text{先修評分，}\neg\text{當通過}\end{cases}；\;\text{連 2 次 REVERT}\to\text{換方向（架構表選法）}$$

$$R_3（\text{不擴權}）:\;\text{只改已授權的既有能力}；\;\{\text{新增 skill／hook／設定},\text{放寬人審或閘},\text{自提且 Tier}\ge L1\}\to\text{只提案，拆成一則 ⚖️ 待裁，使用者決定；沒回就不做，其餘續做}；\;\text{NeverFree 照舊}$$

$$R_4（\text{不算進步}）:\;\{\text{skill 變多（不設上限，也不當分數；skills-contract ScaleLaw）},\text{提交變多},\text{待審變少},\text{自評},\text{只有公開題變好}\}$$
## 架構
| 要做什麼 | 用什麼 | 何時用 |
|---|---|---|
| 找盲點、定問題框架 | `thought-sphere-contract` 選格→該格 `agent-role-*` | 說不出 $H$ |
| 定位工程階段、影響範圍 | `system-sphere-contract` 選格→該格 `agent-role-ss-*` | 改動跨 skill 或 hook |
| 兩案擇一 | `agent-role-val-core`＋`agent-role-steelman`＋`agent-role-critic` | 剛好兩案 |
| 多案相剋、連 2 次 REVERT | `workflow-role-strategy-tree` | 有 task；到深度閘照其規定交人 |
| 取證、前例 | `workflow-role-research` | 缺外部依據 |
| 施工／外圈 | `workflow-role-iterate`／`workflow-role-goal` | 每段／全程 |

$$\text{球}\Leftarrow\exists\,\texttt{\{x\}-sphere-contract}\text{（沒有契約的球與策略網不可引用）}；\;\text{預設最簡：}H\text{ 已明}\Rightarrow\text{直接施工，不繞球與樹}；\;\text{判斷節點留主窗，取證與施工可派 [sub]}$$
## 流程
```python
(-t T): task-read({T})
  -> Pick(C: 使用者點名 | gap_ledger 同鍵 ≥3; graph-query 找消費端)
  -> Baseline(R1: 鎖評分, 量 C0, 寫最小改善量)
  -> workflow-role-goal 的 Bind（已有目標則沿用；自選者照 AutoBind）
  -> *(H（架構表選法，一句話寫明預期哪題變好）
       -> workflow-role-iterate(C, H) -> Score -> KEEP | REVERT | UNKNOWN,
       until: 能力分數達標 | goal 的停止條件)
  -> Transfer(沒用過的新樣本 | 真實消費端)[sub] > {T}/references/{item-id}_rsi.md
  -> workflow-role-goal 的 Close（達標清空 | 如實回報差距）＋📣 通知
~(-t T): 同一圈在本窗內跑，不綁帳本、不續開
```

```bash
/task-run -t my-task -w rsi --budget 3 "review 角色常漏掉連帶檔"
```

## Output Spec
```
tasks/{T}/references/{item-id}_rsi.md
  #baseline    評分指令、題數、C0 分數、最小改善量
  #hypotheses  每個 H 一行：改哪裡／分數前後／KEEP|REVERT|UNKNOWN／提交
  #transfer    新樣本結果
  #metric      外部指標（格式照 ExternalMetricLaw，與 T1 同列）
  #proposals   只提案未做的項（⚖️ 待裁編號）
```
$$\text{done}\Leftarrow\text{goal 的完成條件}\wedge\text{演進成立}；\;\text{未成立}\to\text{寫最佳點、差距、排除過的 }H，\neg\text{寫成達成}$$

$$\delta(\text{workflow-role-rsi})=\text{Baseline}(\text{評分先鎖})\to(H\to\texttt{iterate}\to\text{Score}\to\text{留}\mid\text{退})^{*}\to\text{Transfer}\to\text{Close}；\;\text{外圈}=\texttt{goal}；\;\neg\text{擴權（新增只提案）}$$
