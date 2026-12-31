---
name: task-update
description: task-update
desc-omitted: grammar
argument-hint: "[-t T|task-name] [--doc|-d] [--item|-i [add|set|rm [n|id] \"C\" | \"自然語\"]] [--ref|-r] | all | advance"
user-invocable: true
context-cost: medium
disable-model-invocation: false
layer: 2
blocked-by: [tasks-contract]
blocks: []
references: []
related: [task-create, task-next]
type: crud
scope: core
---

# Task Update
## 定義
$$\text{TaskUpdate} = \text{Locate} \to \text{ModeSelect} \to \text{CheckOwner} \to \text{Apply}(\Delta) \to \text{Confirm}$$
## 規則
$$\text{RenameLaw}: \{\texttt{-T},\texttt{-l},\texttt{-R},\texttt{content},\texttt{task},\texttt{tasklist items},\texttt{tasklist},\texttt{items},\texttt{item},\texttt{references},\texttt{refs}\}\;\text{一次退場、不留別名}；\;T \leftarrow \texttt{-t T}\mid\text{首個非旗標 slug}\mid\text{context-inferred}$$
## 架構
腳本＝`scripts/tasklist_io.py`、`scripts/tasklist_reorder.py`、`scripts/item_claim.py`。認領鍵為主工作樹 TASKLIST 路徑與穩定 item id。持有人為工具名及完整對話編號，ACS 是來源。不同工作樹共用該帳，跨機複本不具互斥保證。
## 流程
以 `python3 "${CLAUDE_SKILL_DIR}/scripts/item_claim.py" {task} {id} show` 查現任，歷次交接查 item.claim_history。認領和釋放見 task-run。只在主工作樹執行其他實體的讀寫與 tasklist_io，施工樹只改程式。工作樹共用同一份任務帳。遇 ItemClaimGate 停下並查持有人。
PID 改變 或逾時不代表停工。以同指令換成 `probe` 查舊認領及行程。先確認原工作樹、派工及背景作業已停，僅在同一觀測範圍內取得 `exited` 或 `pid_reused` 時，執行 `python3 "${CLAUDE_SKILL_DIR}/scripts/item_claim.py" {task} {id} recover --expected {owner.id} --acs {acs} --evidence "停工證據及交接原因"`。鎖內複查成功才換手，完整保留歷史。其他狀態或舊資料缺證據時保留認領，等原窗釋放。
同一對話復工先重跑原 claim，保留認領編號及時間並刷新行程。Claude 只有行程編號、啟動時間、觀測範圍與設定目錄皆相符，才沿用先前查驗的登記目錄。僅當登記的行程編號與 procStart 都符合原認領、同編號現行行程啟動更晚，才略過該筆殘留登記，其他同對話登記逐筆檢查。換手另核對原對話離線，Claude 先前須在同一 sessions 目錄登記，複查整份清單，任一登記損壞即拒絕。Codex 同查原帳號互動視窗和無終端的對話檔。宿主剛啟動、還未登記或開檔的空窗無法觀測，確認未在喚醒中才換手。agy、非互動 Codex、觀測不足或缺舊紀錄時回 unknown，等原持有人釋放。

先讀 `ai-core-contract/references/entity-write.formula.md`，用 `create` 建參考檔，TASK.md 欄位、清單及正文一起用 `replace`，先預覽再套用。tasklist_io 在鎖內對實改項寫 writer_host、writer_session、writer_at。這是最後寫入者，現任開發者以 claim 為準。
## Step 1: Locate
$$\text{TaskDir} = \texttt{.ai-core/tasks/\{task-name\}/}；\;\sim\text{存在} \to \text{錯誤：找不到任務，建議 task-read 列出現有任務}$$

## Step 2: ModeSelect
$$\text{Mode} = \begin{cases}
\text{all} & \text{ContextScan}\to\Delta\text{-Set（無旗標無 mode 即此）} \\
\text{advance} & \text{current\_index++} \\
\texttt{--doc}\,|\,\texttt{-d} & \Delta\text{TASK.md（content）} \\
\texttt{--item}\,|\,\texttt{-i}\;[\text{verb}\;n\;C \mid \text{「自然語」}] & \text{CRUD on TASKLIST.json items[]}\to\text{Reorder；自然語由 AI 解析成 }\{add|set|rm\}^{+}\text{；裸 }\texttt{--item}\to\text{ContextScan 限 items（狀態同步＋Reorder）} \\
\texttt{--ref}\,|\,\texttt{-r} & \text{ContextCapture}\to\texttt{references/\{slug\}.formula.md}
\end{cases}$$

> **FileFlag（三檔旗標）**：task 目錄常改者恰三檔，旗標直指；`--doc`（TASK.md）／`--item`／`--ref` 可併寫（`-ir`），任一旗標出現即只動所點之檔（`-t T` 指 task 名）。

$$\text{HubItemLaw（BindLaw）}: \texttt{--item}\;\text{也收中心卷軸 item block 綁定，以 }\texttt{src}=acs/turn/item\text{ 為鍵 upsert}；\;\texttt{/session-reply}\;\text{AutoChain 自動呼叫，只收優化與通過的裁決}$$

- HubItemLaw 寫入欄：`seen`、`kind`、`work_mode`、`urgency`、`importance`、`repeat`、`effort`；實作 `sessions-contract/scripts/hub_ledgers.py bind_item`（經 tasklist_io 持鎖）。

## Step 3: Apply
**all**（Context-First Auto-Dispatch）：

$$\text{CallerLaw}: caller \in \{task\text{-}next\;(\text{一輪結束後，標準觸發}),\;\text{AI-direct}\;(\text{context\%}\geq 60\%\;[\Theta_2]\text{，AI MUST 主動執行，不等 task-next／使用者})\}$$

$$\text{ContextScan}(\text{conversation}) \to \Delta\text{-Set} = \begin{cases}
\text{references} & \text{恆觸發（completed item 脈絡＋決策＋輸出摘要，不判斷「是否有洞察」）} \\
\text{item set}   & \exists\,\text{item 狀態變更} \to \text{更新 TASKLIST.json items[].status} \\
\text{content}    & \exists\,\text{TASK.md 欄位異動} \to \text{更新 TASK.md} \\
\text{advance}    & \exists\,\text{phase 明確完成} \to \textbf{Gate（顯示確認後執行）}
\end{cases}$$

$$\text{ExecutionOrder}: \text{references} \to \text{item} \to \text{Reorder} \to \text{content} \to \text{advance（Gate）}$$

**advance**：

$$\text{current\_index} \mathrel{+}= 1 \to \begin{cases} < \text{total} & \texttt{in\_progress} \\ \geq \text{total} & \texttt{completed},\;\text{提示 task-archive} \end{cases}$$

**content**：$\Delta$TASK.md，`modified` = today ISO 8601 +08:00

**item**：

$$\text{ItemOp} = \{add \mid set \mid rm\} \times n \times C；\;\text{Parse}: \text{verb 後首 token 可 parseInt}\Rightarrow n,\,\text{rest}=C；\;\text{否則}\;n\;\text{omitted},\,C=\text{整個 token}$$

$$n = \begin{cases}
\text{omitted} & \text{first\_pending\_index(items[])} \\
n < 0          & \text{items}[\text{len(items)} + n]\;\text{（Python-style：-1=last）} \\
n \geq 0       & \text{items}[n] \\
n \in \text{ids}  & \text{items}[\text{indexOf}(id{=}n)]\;\text{（推薦：Reorder 後位置會變，id 恆穩定）}
\end{cases}$$

$$\text{BoundsCheck}: |n| > \text{len(items)} \vee n \geq \text{len(items)} \to \text{錯誤：index 超出範圍}$$

$$add(n,C):\;\text{Require}(C \neq \emptyset) \to \text{AutoID}() \to \text{Insert(items, n, \{id, title:}C\text{, status:pending\})}$$

$$set(n,C):\;\text{Require}(C \neq \emptyset) \to \text{Patch(items[n],}\;\Delta C)$$

$$rm(n):\;\text{Preview(items[n])} \to \text{Confirm} \to \begin{cases} \text{default} & \text{items[n].status} = \texttt{archived} \\ \texttt{--hard} & \text{items.splice}(n,1) \end{cases}$$

各操作之後一律 Write：TASKLIST.json.modified = today ISO 8601 +08:00 → Reorder。

$$\textbf{TasklistWriteLaw}: \text{Write}\equiv\texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/tasklist\_io.py" \{T\}}\;\begin{cases}\texttt{add --title C [--json '\{..\}'] [--id X]} & \text{id 鎖內依檔內樣式取號（i05→i06）} \\ \texttt{set \{id\} k=v ...} & v\;\text{可為 JSON} \\ \texttt{plain \{id\} 背景=… 現況=… 建議=…} & \text{白話，整份覆寫（PlainLaw）} \\ \texttt{rm \{id\} [--hard]} & \text{預設 status=archived} \\ \texttt{exec <<'PY' … PY} & \text{多項合併／批改：程式碼改 }d\text{（鎖內最新內容）}\end{cases}\to\text{鎖內 Reorder＋modified＋原子替換}$$

$$\textbf{PlainLaw}: item.plain=\text{給使用者看的白話，一項一份、原地覆寫}；\;\text{鍵}=\begin{cases}\text{背景、現況、建議} & \text{未完成}\\ \text{背景、問題、結果} & \text{完成、待驗收}\end{cases}；\;\text{鍵不符或有空欄}\to\text{拒寫}；\;\text{完成時要改寫成完成那一組，否則首頁當作缺白話}$$

$$\textbf{ReplacesLaw}: item.replaces\subseteq\{\text{同一份 TASKLIST 既有 id}\}\setminus\{item.id\};\;status{=}\text{completed}\to\text{清單內舊項讓位（}\texttt{set\ I13\ status=completed\ 'replaces=["I12"]'}\text{）}$$

∵ 兩窗同時改同一份 TASKLIST 時，變更須套在最新內容上，才不蓋掉別窗剛新增的 item。各家都經 tasklist_io 寫入 TASKLIST.json，直接寫會漏記署名與認領檢查。

$$\textbf{ReorderLaw}（\text{緊急×重要，id 不變}）: \text{每次 TASKLIST 寫入後}\;\texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/tasklist\_reorder.py" \{T\} --apply}；\;\text{key}=(\text{tier},\,\text{quad},\,P,\,due,\,\text{原序})$$

$$\text{tier}: in\_progress \prec pending_{\neg blocked} \prec pending_{blocked} \prec deferred \prec completed \prec archived；\;\text{quad}: Q_1(\text{急}\wedge\text{重}) \prec Q_2(\text{重}) \prec Q_3(\text{急}) \prec Q_4；\;\text{重}=P\le1,\;\text{急}=due\le today{+}7,\;P_{null}\equiv P2$$

∵ 下一步永遠在頂端（task-next NextCommand 取首個 pending 即正確）；已結項沉底保原序＝log 可依 id 追溯；排序穩定，同級不亂跳。`current_index`＝完成計數（進度分子）**非陣列位置**，重排不碰；「目前 item」＝首個 in\_progress，否則首個 pending。

**references**：

$$\text{Extract}(\{重點,\;細節,\;脈絡,\;思路\}) \to \text{FileWrite}(\texttt{references/\{slug\}.formula.md}) \to \text{FrontmatterUpdate(TASK.md)}$$

## Step 4: Confirm
```
✅ Task updated: {task-name}

Mode:     {all | advance | --doc | --item [add|set|rm] | --ref}（可併）
Applied:  {references ✓ | item ✓ | content ✓ | advance ✓（Gate 確認後）}  （all 模式）
Op:       {id}: {title}                     （--item）
Order:    {before→after id 序 | 未變}          （--item／all，Reorder）
Result:   {inserted | patched | archived}    （item 模式）
Progress: {current_index+1}/{total}  [{status}]
File:     {references/{slug}.formula.md | "—"}
```

---

$$\delta(\text{task-update}) = \text{Locate} \to \text{ModeSelect}(\text{all（預設，CallerLaw: task-next | Θ2 AI-direct）} \mid \text{advance} \mid \texttt{--doc} \mid \texttt{--item}\{add|set|rm\}(n|id,C)\mid\text{自然語} \mid \texttt{--ref};\;\text{可併}) \to \text{Apply}(\Delta) \to \text{Reorder}(\text{緊急×重要，id 不變}) \to \text{Confirm}$$
