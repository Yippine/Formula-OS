---
name: note-distill
description: "精煉 notes：compress(單篇五層壓縮)/merge(同源或高相似合併)/dedup(全域去重)。Preview Gate + archive≠delete + 來源錨點保全。"
argument-hint: |
  compress <note> [--level L0|L1|L2|L3|L4]
  merge <note-a> <note-b> [...] | --cluster <slug>
  dedup [--domain {d}]  # d ∈ notes.json domains（DomainResolve，見 notes-contract/references/domain-resolve.formula.md）
user-invocable: true
layer: 1
blocked-by: []
blocks: []
references: [notes-audit, note-link, note-archive, ai-core-contract]
related: [note-update, note-sort]
type: crud
context-cost: medium
destructive: true
scope: core
---
# Note Distill
## 定義
$$D=\text{精煉 note：}\texttt{compress｜merge｜dedup}\to\text{proposal}\to\textbf{PreviewGate}\to\text{Apply}\to\text{ArchiveOld}$$
## 規則
$$R_1:\;\textbf{SafetyLaw}=archive\ne delete(30\text{d 冷卻})\wedge\text{ContextPreserve}\wedge\text{NonLossy}\wedge\text{PreviewGate}(y\ \text{才寫})；\;∵\;\text{精煉不可失原文與出處}；\;\text{執行者＝自律}$$
$$R_2:\;\texttt{sensitivity: no-ai}\Rightarrow\text{只回 frontmatter 與路徑，不載入內文}；\;∵\;\text{notes-contract L9 NoAiRead}；\;\text{執行者＝自律}$$
$$R_3:\;\text{ContentProfile}=\texttt{nl-preserve}\Rightarrow\neg\text{formula 化，僅降冗餘}；\;∵\;\text{小說／心境強轉 formula 失語意情感}；\;\text{執行者＝自律}$$
$$R_4:\;\text{同 source slug 第二次萃取／合併}\Rightarrow\text{merge 進既有主檔，禁新建}；\;∵\;\text{IdempotentGate 防重複主檔（規律 15）}；\;\text{執行者＝自律}$$
## 架構
$$A=\{\texttt{notes-audit}\ (\texttt{report｜score}),\ \texttt{note-link}\ (\text{0.70–0.85 改連結}),\ \texttt{merge-proposal.md},\ \texttt{notes/archived/\{yyMMdd\}/},\ \texttt{notes-contract}\}；\;\text{無自帶 scripts}$$
## 流程
> **NoAiRead（notes-contract L9）**：讀到 frontmatter `sensitivity: no-ai` 的 note ⇒ 只回 frontmatter 與路徑，不載入內文、不摘要、不派 [sub] 讀；除非使用者當輪原話明確要求讀該檔。

$$\text{Distill} = \text{ModeResolve} \to \text{Analyze} \to \text{ProposalGen} \to \textbf{PreviewGate(user)} \to \text{Apply} \to \text{ArchiveOld} \to \text{Done}$$

$$\text{Mode} = \begin{cases} \texttt{compress} & \to \text{單篇五層漸進壓縮} \\ \texttt{merge} & \to \text{多篇 → 單一主檔} \\ \texttt{dedup} & \to \text{全域掃描（消費 notes-audit）→ 批次 merge/compress} \end{cases}$$
### 共通安全律（不可違反，R_1）
$$\textbf{SafetyLaw}: \begin{cases}
\text{archive} \neq \text{delete} & \text{被合併/取代的舊 note → }\texttt{notes/archived/\{yyMMdd\}/}\text{，30 天冷卻才可物理刪除} \\
\text{ContextPreserve} & \text{主檔 frontmatter 保留所有 source 路徑 + 原始引用錨點，可反向追溯} \\
\text{PreviewGate} & \text{任何寫操作前產生 proposal，使用者 } y \text{ 才執行；} N/skip \to \text{中止} \\
\text{NonLossy} & \text{壓縮只降層級不刪原文：原文以 } \texttt{<details>} \text{ 或 archived 副本保全}
\end{cases}$$
### ContentProfile（NL vs Formula 判定 — Analyze 階段必跑，R_3）
$$\textbf{背景}: \text{筆記生態正由 NL} \to \text{Formula 遷移；但小說/心境/主觀敘事「只能 NL」，強轉 formula 失語意情感。最新範式} = \textbf{NL+Formula 混合}$$

$$\text{ContentProfile}(n) = \begin{cases}
\texttt{formula-ready} & \text{結構化知識/流程/規律/數學推導；信號: domain}\in\{work\} \wedge \text{大量列點/步驟/定義} \\
\texttt{nl-preserve} & \text{小說/心境/主觀敘事/情緒；信號: domain=life} \wedge \text{tags}\cap\{mood,diary,fiction,reflection\} \vee \text{大量第一人稱+情緒詞} \\
\texttt{hybrid} & \text{其餘（部分段落各屬一類）}
\end{cases}$$

$$\textbf{壓縮行為依 profile}: \begin{cases}
\texttt{formula-ready} & \to L_2\;\text{以上可建議符號化改寫} \\
\texttt{nl-preserve} & \to \text{僅降冗餘；}L_4\;\text{summary 用自然語言；}\textbf{禁止}\text{ formula 化 + 標 }⚠️\;\texttt{nl-preserve} \\
\texttt{hybrid} & \to \text{分段處理：formula-ready 段可符號化、nl-preserve 段保 NL，proposal 逐段標示}
\end{cases}$$
### Mode A: compress（單篇五層漸進壓縮）
$$\text{L0→L4}: \begin{cases}
L_0 & \text{原文（保全，不動）} \\
L_1 & \text{去除過程 log / 偵錯流水，保留結論與決策} \\
L_2 & \text{段落層級摘要 + 標題重構} \\
L_3 & \text{要點條列（bullet）} \\
L_4 & \textbf{executive summary 置頂}（\leq 5 行，含 source 錨點）
\end{cases}$$

$$\text{Apply}(\text{level}): \text{主檔頂部插入 L4 summary} + \text{保留 } L_0 \text{ 於 }\texttt{<details>原文</details>}\text{ 或 archived 副本；預設 level=L4}$$
### Mode B: merge（合併）
$$\text{MergeTrigger} = \begin{cases} \text{CitationKey 相同（同 source slug）} & \to \textbf{強制合併候選（最可靠）} \\ \text{CosineSim} > 0.85 & \to \text{合併候選} \\ 0.70 \leq \text{Sim} \leq 0.85 & \to \text{改建連結（轉 note-link，不合併）} \end{cases}$$

$$\text{MergePlan} = \text{選主檔（最完整/最新）} \to \text{彙整他篇獨有結論} \to \text{去重} \to \text{合併 tags/refs} \to \text{保留各 source 錨點}$$

$$\textbf{IdempotentGate}\;(R_4): \text{同 source slug 第二次萃取/合併} \to \text{merge 進既有主檔，}\textbf{禁止}\text{新建（規律 15）}$$
### Mode C: dedup（全域去重）
$$\text{dedup} = \text{Invoke}(notes\text{-}audit\;\texttt{report}) \to \text{取 NA 合併候選群 + ND 過長群} \to \forall\,\text{群}: \text{ProposalGen} \to \text{PreviewGate} \to \text{Apply}$$
### ProposalGen + PreviewGate
$$\text{Proposal} = \texttt{merge-proposal.md}（\text{暫存）} = \{保留主檔,\; 被併入清單,\; 去重摘要,\; 改名(NewStem 若涉三件套),\; 待封存清單\}$$

```
[精煉預覽] 模式：{compress|merge|dedup}
內容類型：{formula-ready | nl-preserve | hybrid}   ← nl-preserve 不轉 formula
主檔：   .ai-core/notes/{domain}/references/{stem}.md
併入：   {n} 篇 → 封存至 archived/{yyMMdd}/
壓縮：   {body_chars} → {new_chars}（L{level}）
三件套： {NewStem 一致改名，若涉 resources/}
來源錨點：已保全 {k} 條
確認執行？(y/N/skip)
```

$$\text{user} = y \to \text{Apply} + \text{ArchiveOld}；\quad N/skip \to \text{中止，proposal 留存供檢視}$$
### Done
$$\text{Done} = \text{回報}\{精煉/合併 M 篇,\; 封存 K 篇,\; 釋出字元數\} + \text{建議 } notes\text{-}audit\;\texttt{score}\;\text{複驗}$$

$$\delta(\text{note-distill}) = \text{ModeResolve}(\texttt{compress}|\texttt{merge}|\texttt{dedup}) \to \text{Analyze}(\textbf{ContentProfile}\{formula\text{-}ready|nl\text{-}preserve|hybrid\}+\text{CitationKey}+\text{CosineSim 分級}) \to \text{ProposalGen}(\texttt{merge-proposal.md}) \to \textbf{PreviewGate}(y/N/skip) \to \text{Apply}(\text{五層壓縮}|\text{合併去重}|\text{IdempotentGate}) \to \text{ArchiveOld}(archive\neq delete,\,30d 冷卻) \to \text{Done}(\to notes\text{-}audit\,\text{複驗});\;\textbf{SafetyLaw}(\text{ContextPreserve}+\text{NonLossy}+\text{PreviewGate})$$
