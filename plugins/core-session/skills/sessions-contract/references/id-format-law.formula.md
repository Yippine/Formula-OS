---
title: "IdFormatLaw：task 目錄名與 ACS id 命名律（唯一 SSOT）"
created: 2026-11-15
source: "hub-system-unify truth-design-v1 第 1 點＋audit-naming-format（W1）"
consumers: ["sessions-contract SKILL.md §一", "task-create／session-create／session-from-md／session-from-current／session-from-id IDGen", "scripts/id_format.py", "scripts/acs_create.py", "hooks/h28_acs_id_guard.py"]
---

# IdFormatLaw

$$\text{IdFormatLaw}（\text{task 目錄名與 ACS id 共用唯一 SSOT}）: \begin{cases}
\text{格式} & \to \texttt{\{yyMMdd\}-\{slug\}}，\;yyMMdd = \text{建立當下本機日期（Asia/Taipei）}，\;\text{不含 hhmmss（時間一律讀 frontmatter}\;created\text{）} \\
slug & \to \texttt{[a-z0-9]+(-[a-z0-9]+)*}，\;\leq 40\;\text{字元，不得以 6 位數字＋連字號開頭；中文主題意譯成英文，中文只進}\;title\;\text{與卡名} \\
\text{撞名} & \to \text{同日同 slug（active}\cup\text{archived）依序加}\;\texttt{-2}、\texttt{-3}\;\text{（序號不計入 slug 長度）} \\
\text{同卡同 slug} & \to \text{session-create 帶 task 時預設沿用 task 的 slug；task-create 綁既有 ACS 時預設沿用 ACS 的 slug} \\
\text{解析雙認} & \to \text{讀取端正則一律}\;\texttt{\textbackslash d\{6\}-(?:\textbackslash d\{6\}-)?}\;\text{新舊並認（舊}\;\texttt{\{yyMMdd\}-\{hhmmss\}-\{slug\}}\;\text{既有目錄照讀，回溯改名前後皆可運作）；取 slug 用正則去前綴，禁固定位數切片} \\
\text{機械} & \to \texttt{scripts/id\_format.py}（slug\_problem／id\_problem／free\_id／slug\_of）；\;\texttt{acs\_create.py}\;\text{產號}；\;\text{h28 擋新建 task／ACS 目錄名不合格（既有舊名讀寫不擋）}
\end{cases}$$

- 舊格式 `{yyMMdd}-{hhmmss}-{slug}` 的既有 ACS 與無日期前綴的既有 task 照常讀寫；回溯改名另由 W4（`id_migrate.py`；守門入口 `id_migrate_guard.py run`）處理。
- **活卡逐卡跳過**：不再等全部視窗靜止；apply 逐卡跳過活卡——執行中視窗綁定的 ACS、10 分鐘內有寫入的 ACS／task、與活 ACS 同卡的 task——本輪不改其目錄（目錄內嵌他卡 id 的檔名照改，免斷 INBOX 指標；目錄內卷軸帳本 SCROLL*／hub-scroll*／.hub-* 整個不做內容替換），其餘照改；apply／rollback 寫檔一律保留原修改時間；活卡的 id 不在對照內，引用自然保留舊名。活卡結束後重跑 `plan`＋`guard run` 即補改，歷次 applied 對照進 carry 一併清殘留引用。`id_migrate.py live` 可先看本輪會延後哪些。
- memory／calendar 的 `{yyMMdd}/{hhmmss}-{topic}.md` 是另一類實體，不適用本律。
