---
name: note-from-audio
description: "音訊轉筆記總入口：清單由子 skill frontmatter 自宣告生成（逐字引擎、會議記錄）；本機錄音轉換由本入口自做（P3 實作，尚未提供）。"
argument-hint: "<本機錄音 | 音訊網址> [子 skill 旗標…] [-t/--task {slug} | -p/--project {slug} | -n/--domain {d}]"
user-invocable: true
disable-model-invocation: false
layer: 5
type: entry
iteration: eternal
context-cost: light
blocked-by: []
blocks: []
references: [notes-contract, skills-contract, note-import]
related: [note-from-video, note-from-note, audio-create]
scope: tool
---

# note-from-audio

## 定義
$$\text{NoteFromAudio} = \text{Classify}(x) \to \begin{cases}\text{本機錄音} & \to \text{LocalAudio（本入口自做，P3）} \\ \text{使用者明示要會議記錄／逐字引擎} & \to \text{List} \to \text{Delegate} \\ \text{網址} & \to \text{List} \to \text{Delegate} \mid \text{Incubate}\end{cases}$$
## 規則
$$\text{EntryLaw（skills-contract }G_{5}\text{）}: \text{子清單}=\text{子 skill frontmatter }\texttt{entry: note-from-audio}\text{ 自宣告、執行時掃描}；\;\textbf{禁}\;\text{本檔手寫子 skill 表}$$
## 架構
無自有腳本；純流程 skill，契約／依賴＝notes-contract、skills-contract、note-import
## 流程
## Step 1: List
```bash
python3 "${CLAUDE_SKILL_DIR}/../notes-contract/scripts/note_entry.py" list note-from-audio
```

## Step 2: Classify → Delegate
$$\text{Classify}(x) = \begin{cases}
\text{本機錄音}(\texttt{resolve --ext}\text{ 回 entities}\ni audio\text{、無擁有者}) & \to \text{Step 3 LocalAudio} \\
\text{明示「會議記錄」「只要逐字」} & \to \text{Step 1 清單中對應成員（依其 argument-hint）}\;x \\
\text{網址} & \to \text{trigger-map 網址特徵}\;\cap\;\text{Step 1 清單} \to \text{轉交}；\;\varnothing\to\text{Incubate：建議 }\texttt{/skill-create note-from-\{來源\}}\text{（}\texttt{entry: note-from-audio}\text{）}
\end{cases}$$

## Step 3: LocalAudio（尚未提供，P3 實作）
$$\text{LocalAudio} = \text{本機 faster-whisper 逐字（D8）} \to \text{audio 主檔逐字} \to \text{digest 筆記}$$

> 現況：此分支**尚未提供**。收到本機錄音時回一行「本機錄音轉筆記尚未提供（P3 實作中）；只要留存原檔可用 `/audio-create {檔}` 登記」，不手刻替代流程。
