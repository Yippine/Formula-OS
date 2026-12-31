---
name: audio-update
description: audio-update
desc-omitted: grammar
argument-hint: "[md path | keyword] [--transcribe] [--status local|refetch|backup-only] [--move-domain d] [--rename new-stem] [--fm key=value]..."
layer: 1
user-invocable: true
blocked-by: [audio-contract]
blocks: []
references: [audio-contract]
related: [audio-create, voice-transcribe]
type: crud
context-cost: medium
scope: core
---
# Audio Update
## 定義
$$\text{AudioUpdate} = \text{TargetResolve} \to (\text{Read} \;\&\; \text{Probe}) \to \text{ModeDetect} \to \text{Apply} \to \text{Touch} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{Move／Rename 成對搬原檔與 md 並改寫全部反向連結；∵ 斷鏈即資料遺失；執行者＝自律（grep 後逐檔用 entity\_fm.py replace）}$$
$$R_2:\;\text{Transcript 覆寫前顯示既有字數一次確認，寫入前遮罩機敏值；∵ 逐字稿不可逆且可能含祕密；執行者＝audio-contract SafetyLaw}$$
$$R_3:\;\text{Status refetch 需 source_url、backup-only 需 backup，缺則 STOP；∵ 否則資源不可回復；執行者＝自律}$$
## 架構
`audio-contract/scripts/audio_entity.py probe`；Transcript 呼叫 voice-transcribe；references＝audio-contract；起點 audio-create／audio-read。
## Step 1: TargetResolve
$$\text{Target} = \text{args（md 路徑）} \mid \text{audio-read}(\text{keyword}) \mid \text{Ask}；\;\text{只給原檔路徑} \to \text{推得同 stem md}$$
## Step 2: Read & Probe（並行）
Read md；`python3 ${CLAUDE_SKILL_DIR}/../audio-contract/scripts/audio_entity.py probe <resource>`（原檔在時補 duration／format）。
## Step 3: ModeDetect
$$\text{Mode} = \begin{cases}
\texttt{--fm}\;\vee\;\text{自然語言改欄位} & \to \text{Meta}：\text{frontmatter merge（type／domain 值域依 audio-contract）} \\
\texttt{--transcribe}\;\vee\;transcript \in \{none, pending\} \wedge \text{使用者要逐字} & \to \text{Transcript}：\text{voice-transcribe} \to \texttt{\#\# 逐字稿}（\text{覆寫前顯示既有字數，一次確認}） \\
\text{使用者校對逐字} & \to \text{Review}：\text{修改草稿正文} + transcript{:}\,reviewed \\
\texttt{--status} & \to \text{Status}：resource\_status\;\text{改值；}refetch\;\text{需 source\_url、}backup\text{-}only\;\text{需 backup，缺 → STOP} \\
\texttt{--move-domain}\;d & \to \text{Move}：md\text{＋原檔＋}\texttt{resources/\{stem\}/}\;\text{成對搬至新 domain} \\
\texttt{--rename}\;s & \to \text{Rename}：\text{兩側同步改 stem（L1）}
\end{cases}$$
## Step 4: Apply
先讀 `ai-core-contract/references/entity-write.formula.md`，只對實體主檔取快照，將本次欄位、正文與第 5 步的日期合入同一份草稿。原地更新用 `replace`，搬移或更名先核對整組目的地未撞名，主檔用 `move --input 完整草稿` 成功才搬資產，再驗配對。部分失敗時保留兩側資料並列出待修路徑。
- Move／Rename 後：`grep -rl "{舊路徑}" .ai-core/{notes,videos,images,audio,tasks,projects}` → 逐檔用 `entity_fm.py replace` 將 `related`／`references`／`derived_from` 改為新路徑（禁留斷鏈）。
- Transcript 寫入前遵 audio-contract SafetyLaw（遮罩機敏值）。
## Step 5: Touch
`modified` ← `note_now.py`（locator 同 audio-create Step 6；找不到 → WARN）。
## Step 6: Confirm
```
✅ Audio updated
File:    {md path}
Mode:    {Meta|Transcript|Review|Status|Move|Rename}
Changed: {欄位或路徑變更}
Links:   {改寫的反向連結數}
```

$$\delta(\text{audio-update}) = \text{TargetResolve} \to (\text{Read}\,\&\,\text{Probe}) \to \text{Mode}(\text{Meta}|\text{Transcript[voice-transcribe]}|\text{Review}|\text{Status}|\text{Move}|\text{Rename}) \to \text{Apply}(\text{成對搬}+\text{反向連結改寫}) \to \text{Touch}(modified) \to \text{Confirm}$$
