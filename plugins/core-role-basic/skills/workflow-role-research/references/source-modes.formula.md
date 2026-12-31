# research 原料來源細則（--source）

> 由 `workflow-role-research/SKILL.md` 抽出；決定原料層前 Read 本檔。

$$\text{Src}(m) = \begin{cases}
\texttt{web} & \to \text{WebSearch}(D_{key}\text{-queries})\;\text{（外部世界：業界做法、文件、論文）} \\
\texttt{repo}\;arg & \to \text{RepoResolve}(arg) \to \text{repo-code-fetch}(\texttt{--research})\;\text{（外部開源 repo）} \\
\texttt{code} & \to \text{本窗所在 repo 原始碼}：\text{code-graph-query}\mid\text{Grep}\mid\text{Read}\;\text{（實作、呼叫鏈、設定、測試）} \\
\texttt{fos} & \to \text{FOS 包}：\texttt{fos-catalog.md} \to \texttt{.claude/skills/**}\cup\texttt{.claude/hooks/**}\cup\texttt{.ai-core/plugins/*/PLUGIN.md}\;\text{（skill／hook／律文／包歸屬；h26 注入之 FOS 能力目錄為入口）} \\
\texttt{aicore} & \to \text{AI Core 實體}：\text{entity-recall}\mid\text{graph-query}\mid\text{memory-read}\mid\text{session-read}\mid\text{ledger-read} \to \texttt{.ai-core/\{tasks,notes,sessions,memory,personas,ledgers\}}\;\text{（決策史、裁定、帳本、教訓）} \\
\texttt{all} & \to \text{web}\cup\text{code}\cup\text{fos}\cup\text{aicore}\;\cup\;(arg\;?\;\text{repo}) \\
\texttt{--scan-code}\;(\text{與 repo/all 並用}) & \to \text{RepoResolve 後改走 } \text{repo-create}(\texttt{--deep}) \mid \text{repo-update}(\texttt{--deep})\text{（EnsureCode→CodePresentGate→8 節重寫）}，\text{其 .q.json/REPO.md 作為 DefineX 原料；}\sim\texttt{--scan-code} \Rightarrow \text{僅 metadata（不掃原始碼）}
\end{cases}$$

$$\text{AutoMode}（\sim\!\texttt{--source}）: \text{依題目判原料}：\text{提到腳本／程式／bug}\to\texttt{code}；\text{skill／hook／律／FOS}\to\texttt{fos}；\text{之前說過／裁定／帳本／某卡}\to\texttt{aicore}；\text{業界／最佳實踐／外部工具}\to\texttt{web}；\text{皆不中}\to\varnothing\;\text{（純推理，Path A main）}；\;\text{報告首段列實際採用的 mode}$$

$$\text{五類邊界（MECE）}: \texttt{repo}\;\text{＝別人的程式（外部、需 clone）}\perp\texttt{code}\;\text{＝本窗 repo 的程式（已在手邊）}\perp\texttt{fos}\;\text{＝FOS 規則與能力（skill／hook 本身）}\perp\texttt{aicore}\;\text{＝使用者資料與歷史（實體）}\perp\texttt{web}\;\text{＝外部公開資訊}；\;\text{KC 內 }\texttt{.claude/}\text{ 歸 fos 不歸 code}$$

$$\text{RepoResolve}(arg) = \exists\;\texttt{.ai-core/repos/\{arg\}/} \to \text{讀既有 KC repo（slug）} \mid arg \sim owner/repo \vee \text{URL} \to \text{repo-create} \to \text{repo-code-fetch}(\texttt{--research})$$

> scope（相關格／16 格）、PriorityRank、Integrate 與 --source 正交；mode 只改變餵入 DefineX 的原料豐富度。`code`／`fos`／`aicore` 為本機唯讀原料，不經 quarantine（非外部內容）；`aicore` 讀到 `persona: ray` 或機敏檔照 SecretHygiene 遮罩後才進報告。
> **DeepLaw**：`--source repo/all` 預設只落 git metadata，**不掃原始碼**；要「clone + 深度掃描 + REPO.md 8 節重寫」必下 `--scan-code`。RepoIdentifyLaw：`--source all` 下若 DefineX 辨識出可借鑑開源專案但未給 arg，須列候選並建議 `--scan-code`，禁止在未掃碼下對該專案下結構性結論。
> **ScanTierLaw**：掃碼深度（L0 定位／L1 核心／L2 目標子系統／L3 全量）依使用者目標自動判級，SSOT＝`workflow-role-truth/references/truth-spiral.formula.md` §七；在求真螺旋內由其自動執行，不只建議 `--scan-code`。
