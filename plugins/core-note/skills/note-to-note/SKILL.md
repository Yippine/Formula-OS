---
name: note-to-note
description: "筆記轉文件總入口：依要的產出格式（PDF／Word／簡報／試算表／心智圖…）從子 skill 自宣告清單轉交；查無則提示孵化。"
argument-hint: "<md-path> <產出格式 | 自然語言需求> [子 skill 旗標…]"
user-invocable: true
disable-model-invocation: false
layer: 5
type: entry
iteration: eternal
context-cost: light
blocked-by: []
blocks: []
references: [notes-contract, skills-contract]
related: [note-from-note, image-create, audio-create, video-create]
scope: tool
---

# note-to-note

## 定義
$$\text{NoteToNote} = \text{List}(\texttt{note\_entry.py}) \to \text{Match}(\text{產出格式}) \to \text{Delegate}(\texttt{/\{子 skill\}}\;\text{md}\;\text{旗標原樣透傳}) \mid \text{Incubate}$$
## 規則
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

$$\text{EntryLaw（skills-contract }G_{5}\text{）}: \text{子清單}=\text{子 skill frontmatter }\texttt{entry: note-to-note}\text{ 自宣告、執行時掃描}；\;\textbf{禁}\;\text{本檔手寫子 skill 表}；\;\text{產出圖／聲音／影片}\to\texttt{/\{image,audio,video\}-create}\text{（自身即 note-to-\{圖,音,影\} 入口，D012.2）}$$
## 架構
無自有腳本；純流程 skill，契約／依賴＝notes-contract、skills-contract
## 流程
## Step 1: List
```bash
python3 "${CLAUDE_SKILL_DIR}/../notes-contract/scripts/note_entry.py" list note-to-note
```

## Step 2: Match → Delegate
$$\text{Match}(f) = \begin{cases}
\text{格式名命中子 skill 名}(\texttt{note-to-\{f\}}、\texttt{\{f\}-create}、\texttt{docx-*}) & \to \text{該子 skill} \\
\text{自然語言} & \to \text{依 Step 1 清單各成員 name／argument-hint 判斷；多候選一次列出請使用者選} \\
f\in\{\text{圖},\text{聲音},\text{影片}\} & \to \texttt{/image-create｜/audio-create｜/video-create}
\end{cases}$$

## Step 3: Incubate（查無）
$$\varnothing \to \text{一行提示：建議 }\texttt{/skill-create note-to-\{格式\}}\text{，frontmatter 宣告 }\texttt{entry: note-to-note}；\;\textbf{禁}\;\text{入口內手刻轉換}$$
