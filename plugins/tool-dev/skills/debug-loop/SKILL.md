---
name: debug-loop
description: 偵錯自動化閉環：重現→假設→最小修改→再驗證，3-Strike 升級回報。Trigger：偵錯/debug/修 bug/重現錯誤。
layer: 3
blocked-by: []
blocks: []
references: []
related: [browser-verify, code-review]
type: tool
context-cost: light
user-invocable: true
scope: tool
---

# debug-loop
## 定義
$$\text{DebugLoop}(E) = \text{Capture}(E) \to \text{Reproduce} \xrightarrow{\text{Gate}} \text{Isolate} \to \big[\text{Hypothesize} \to \text{VerifyH} \to \text{Fix} \to \text{Verify} \to \text{Regress}\big]^{\leq 5} \to \text{Report}$$

$$\text{Law}_{\text{Reproduce}} = \neg\text{Reproduce}(E) \Rightarrow \text{ABORT}(\text{blind-fix 禁止})$$

$$\text{Law}_{\text{Evidence}} = \forall\, \text{round} \in \text{Loop}: \exists\, \text{證據}(\text{log} \mid \text{test-output} \mid \text{screenshot})$$

$$\text{Law}_{\text{3-Strike}} = \big(\text{同一假設連敗} \geq 3\big) \vee \big(\text{總輪次} \geq 5\big) \Rightarrow \text{STOP} \to \text{Escalate}(user)$$
## 規則
$$R_1:\;\text{不能重現則 ABORT，不盲修}；\;∵\;\text{無重現則無法驗證修復}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{每輪皆有證據（log／test-output／}\text{screenshot）}；\;∵\;\text{證據才能證偽假設}；\;\text{執行者}=\text{自律}$$
$$R_3:\;\text{同假設連敗≥3 或總輪次≥5 即停並升級回報 }\text{user}；\;∵\;\text{防無限迴圈}；\;\text{執行者}=\text{自律}$$
## 架構
無腳本／hook；純流程 skill；3-Strike 升級回報 user
## Step 1: CaptureError
$$\text{RawError} = \text{原始錯誤訊息全文} \,\|\, \text{重現指令/操作步驟全文}\quad(\text{禁轉述/摘要})$$
## Step 2: ReproduceGate
$$\text{Reproduce} = \text{Run}(\text{重現指令}) \to \begin{cases}
\text{錯誤重現} & \to \text{繼續} \\
\text{無法重現} & \to \text{ABORT} \to \text{蒐集}(\text{環境/版本/時序}) \to \text{不得盲修}
\end{cases}$$
## Step 3: Isolate
$$\text{MinimalRepro} = \text{縮小}(E) \to \{\text{檔案}, \text{函式}, \text{輸入}\}_{\text{最小層級}}$$
## Step 4: Hypothesize
$$H = \langle h_1, \ldots, h_n \rangle,\quad \text{排序}(H) = \text{證據強度}_{\downarrow}\quad(\neg\text{直覺排序})$$
## Step 5: VerifyHypothesis
$$\text{VerifyH}(h_i) = \text{Read}(\text{相關碼}) \,\oplus\, \text{TempLog} \to \begin{cases}
\text{成立} & \to \text{Step 6} \\
\text{不成立} & \to h_{i+1} \to \text{Step 4}
\end{cases}\quad;\quad \text{TempLog} \to \text{移除}(\text{修完後})$$

$$\text{EnvPitfalls}（R7-42／R7-43）: \begin{cases} \text{程序存活} & \texttt{pgrep -f}\;\text{會匹配到自己的指令列} \to \text{不可當完成／卡死依據，以產物尺寸與 mtime 靜止為準} \\ \text{sqlite 查詢} & \text{本機可能無}\;\texttt{sqlite3}\;\text{CLI} \to \text{走}\;\texttt{python3 -c 'import sqlite3'} \\ \text{WSL2 Docker} & \text{單檔 bind mount 會因 inode 更換（編輯器原子寫入）失效，restart 崩潰} \to \text{設定檔一律掛目錄} \end{cases}$$
## Step 6: MinimalFix
$$\text{Fix}(h_i) = \text{最小改動}\quad\text{s.t.}\quad |\Delta| = \min,\quad \text{一次一假設}$$
## Step 7: Verify
$$\text{Verify} = \text{Rerun}(\text{重現指令}) + \text{相關測試} \xrightarrow{\text{web 場景}} \text{invoke}(\texttt{browser-verify})$$
## Step 8: Regress
$$\text{Regress} = \text{Run}(\text{周邊測試}) \to \text{Confirm}(\neg\exists\, \text{新破壞})$$
## Step 9: LoopControl
$$\text{LoopControl} = \begin{cases}
\text{Step 7-8 pass} & \to \text{Step 10} \\
\text{fail} \wedge \neg\text{3-Strike} & \to \text{記錄證據} \to \text{Step 4}(h_{i+1}) \\
\text{3-Strike} & \to \text{STOP} \to \text{Escalate}(\text{已排除假設清單} + \text{證據})
\end{cases}$$
## Step 10: Report
$$\text{Report} = \text{根因} + \text{修法} + \text{驗證證據}(\text{測試輸出}/\text{截圖})\quad;\quad \neg\text{Verify}_{pass} \Rightarrow \text{禁止報 completed}$$

---

$$\delta(\text{debug-loop}) = \text{Capture}(E_{\text{全文}}) \to \text{Reproduce} \xrightarrow{\text{Gate:} \neg\text{repro}\Rightarrow ABORT} \text{Isolate} \to \big[\text{Hypothesize}_{\text{證據排序}} \to \text{VerifyH}(\text{先讀後改}) \to \text{Fix}_{\min} \to \text{Verify}(\oplus\,\texttt{browser-verify}) \to \text{Regress}\big]^{\text{3-Strike} \vee \leq 5} \to \text{Report}(\text{根因+修法+證據},\; \text{HonestReport})$$
