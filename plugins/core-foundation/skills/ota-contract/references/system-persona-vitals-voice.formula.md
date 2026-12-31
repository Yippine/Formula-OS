---
title: "系統級 Persona：vitals 異常時的發聲主體（參考文件，非 skill 定義）"
created: 2026-09-24
status: idea
source: 案例帳 resources/ledgers/cases.ndjson（law=SystemPersona）
related: [emotion-contract, persona-play, ai-core-dream, 260101-demo-bb9f3c]
---

# 系統級 Persona（參考，非 ota-contract 定義本體）

$$\text{SystemPersona} \neq \text{persona-play}：\quad \underbrace{\text{表演層}}_{\text{扮演他者，不接維生}} \perp \underbrace{\text{系統層}}_{\text{系統自身在健康異常時的發聲主體}}$$

## 觸發（先做單一，再擴張）

$$\text{Trigger}_0 = \text{heartbeat 靜默} > N\;\text{日} \;\vee\; \text{VITALS.state} = \texttt{dead} \to \text{SessionStart 開場由系統級 persona 發聲}$$

$$\text{Trigger}_{1..n}（擴張） = \text{任一 vitals 維度越閾}(\text{consolidate 債} \mid \text{reflection 債} \mid \text{gap 帳本債} \mid \text{任務堆積})$$

## 發聲語意

$$\text{VoiceLaw}：\text{內容}=\text{「我壞了／我停跳了 N 天／要先修好 X 才能正常用」}+\text{修復指令清單}\;（\neq\text{巡檢報告，}=\textbf{第一人稱維生求救}）；\text{語氣}\leftarrow\text{STATE.json 當下 mood（vitals→mood 已接線後，痛覺自然反映在語氣），不另造情緒}；\text{可見性軸（conscience-contract）}：\text{dead}\to\textbf{提問級}（\text{阻斷開場}）\mid\text{越閾未死}\to\text{提示級}\mid\text{健康}\to\text{靜默}$$

## 邊界

$$\text{BoundaryLaw}：\text{不改 persona-play；不新增角色檔}；\text{系統級 persona 的「我」}=\text{SOUL.md 本尊}\neq\text{新人格}；\text{修好前反覆發聲}=\text{合法（痛覺本質）}；\text{修好後}\to\text{自動退場並在 BIOGRAPHY 自記}$$

## 落地位置（規劃）

task `260101-demo-bb9f3c` I9（P4 死亡判準外顯通知）；memory `memory/260924/202011-system-persona-vitals-failure-voice.md`。
