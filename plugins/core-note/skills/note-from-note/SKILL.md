---
name: note-from-note
description: "文字類來源轉筆記總入口：判型（本機檔／網址／KC 實體）→ 依子 skill frontmatter 自宣告清單轉交 note-from-{來源}；查無則提示孵化。"
argument-hint: "<檔案 | 網址 | ACS／task／project／卡名／中心> [子 skill 旗標…] [-t/--task {slug} | -p/--project {slug} | -n/--domain {d}]"
user-invocable: true
disable-model-invocation: false
layer: 5
type: entry
iteration: eternal
context-cost: light
blocked-by: []
blocks: []
references: [notes-contract, skills-contract, note-import]
related: [note-from-video, note-from-audio, note-from-image, note-to-note]
scope: tool
---

# note-from-note

## 定義
$$\text{NoteFromNote} = \text{Classify}(x) \to \text{List}(\texttt{note\_entry.py}) \to \text{Delegate}(\texttt{/note-from-\{來源\}}\;x\;\text{旗標原樣透傳}) \mid \text{Incubate}$$
## 規則
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

$$\text{EntryLaw（skills-contract }G_{5}\text{）}: \text{入口只「列」不「分」}；\;\text{子清單}=\text{子 skill frontmatter }\texttt{entry}\text{ 自宣告、執行時掃描}；\;\textbf{禁}\;\text{本檔手寫子 skill 表}$$
## 架構
無自有腳本；純流程 skill，契約／依賴＝notes-contract、skills-contract、note-import
## 流程
## Step 1: List（每次執行重掃，不快取）
```bash
python3 "${CLAUDE_SKILL_DIR}/../notes-contract/scripts/note_entry.py" list note-from-note
```

## Step 2: Classify → Delegate
$$\text{Classify}(x) = \begin{cases}
\text{本機檔，ext}\in\{md, txt\}\vee\text{資料夾} & \to \texttt{/note-import}\;x\;(\text{note-import 自管 copy；混合資料夾逐檔判型}) \\
\text{本機檔，其他 ext} & \to \texttt{note\_entry.py resolve --ext \{ext\} --entry note-from-note} \to \texttt{/\{owner.skill\}}\;x \\
\text{網址} & \to \text{trigger-map「Note Conversion」網址特徵}\;\cap\;\text{Step 1 清單} \to \texttt{/note-from-\{來源\}}\;x \\
\text{KC 實體名}(\text{ACS id／task／project／卡名／中心}) & \to \text{實存檢查定實體}\;e \to \texttt{/note-from-\{e\}}\;x\;(e\in\text{Step 1 清單}) \\
\text{實體}\neq note\;(\text{圖／音／影}) & \to \text{改走 }\texttt{/note-from-\{image,audio,video\}}\;(\text{note\_entry 回的 entities 判定})
\end{cases}$$

- 子 skill 同掛多入口（如 note-from-bilibili 文章／影片）：照轉，內容分流由子 skill 自己做（MultiEntryLaw）。
- 旗標（`-t／-p／-n`、`--pdf` 等）原樣透傳；歸檔與 Gate 由子 skill 經 note-import 處理，入口不另確認。

## Step 3: Incubate（查無擁有者）
$$\varnothing \to \text{一行提示}：\text{「無對應子 skill：建議 }\texttt{/skill-create note-from-\{來源\}}\text{，frontmatter 宣告 }\texttt{entry: note-from-note}\text{（檔案型再加 }\texttt{accepts／extract}\text{）」}；\;\textbf{禁}\;\text{入口內手刻轉換}$$
