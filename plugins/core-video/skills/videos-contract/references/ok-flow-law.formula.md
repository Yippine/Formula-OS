---
persona: fos
---

# OkFlowLaw（審片一句 OK 就往下走）

> 程式正本：關卡與下一步＝`scripts/ok_flow.py`；YouTube 關唯一判定＝`scripts/yt_gate.py` 的 `check`；語言規則＝`scripts/yt_words.py`；紀錄與鎖＝`scripts/yt_store.py`；話是誰說的＝`scripts/yt_said.py`；接線＝hook h40；排程執行＝video-publish `yt_publish.py yt-ok`。

$$\text{OkFlowLaw}:\;\text{影片稿}\xrightarrow{OK}\text{樣片}\xrightarrow{OK}\text{全片}\xrightarrow{OK}\text{不公開上傳＋通知}\xrightarrow{開發端}\text{排程（}\texttt{release --publish-at}\text{）}；\;\text{短片無樣片關}；\;\text{關卡由帳本、審稿包、樣片核可、YouTube 紀錄推出，}\neg\text{另存狀態}；\;\text{一句原話對一部片只算一關}$$

$$\text{DevRelease}:\;\text{全片已過審}\Rightarrow\text{開發端讀使用者原話（喊停、指定時間）後挑時段}\;\texttt{release}，\neg\text{請使用者回 OK}；\;\text{放行條件}=\texttt{yt\_gate.air\_refusal}（\text{帳本 approved、未暫緩、同一版成片}）；\;\text{下列 ScheduleGate 只管使用者自己回 \texttt{YouTube OK}時的自動排程}$$

$$\text{ScheduleGate}:\;\text{自動排程}\iff Seen\wedge Mine\wedge Clean\wedge\neg Revoked\wedge SameFilm；\;\text{任一判不出}\Rightarrow\textbf{不排程}，\text{只提醒}$$

$$\begin{aligned}
Seen&=\exists\,t>offered:\;\texttt{youtu.be/\{id\}}\in(\texttt{Stop.last\_assistant\_message}\cup\text{其後寫的 AI turn})\wedge\text{互動執行}\\
Mine&=at>seen\wedge\text{transcript 有同一則}\wedge\texttt{origin.kind}{=}human\wedge\texttt{promptSource}\in\{typed,queued\}\\
Clean&=\text{點名本片}\wedge\text{同意詞組}\wedge(\text{講本片的字由認得的詞組從頭接到尾})\wedge\forall\,\text{提到別片的行}:OnlyOther\\
Revoked&=\exists\,\text{其後（卷軸含同批）原話}:\neg(Clean\vee Unrelated)\\
SameFilm&=(id,md5)_{\text{通知}}=(id,md5)_{\text{上傳紀錄}}=(id,md5)_{\text{現行成片}}
\end{aligned}$$

$$\text{CleanWords}:\;\{\text{就、等、如果、再}\}\,(\text{條件／未來})\cup\{\text{吧、嗎、？、……}\}\,(\text{反問／遲疑})\cup\text{否定}\notin\text{詞組}\;（\text{只留「發吧」「排吧」}）；\;\text{封面、看過須有完成標記（了、已）且後面斷開}；\;\text{「我確認」}\neq\text{同意}；\;\text{對不到片子的參照（舊名、舊網址）}\Rightarrow\text{拒}$$

$$\text{RevokeByDefault}:\;\text{看過通知後本人每一句都存}，\neg\text{列反悔字清單}；\;Unrelated=\{\text{列出的查詢／開工／換窗指令（參數全是代號；/stop、/cancel 等未列者不算）},\text{道謝},\text{「還有別的事嗎」},\forall\,\text{行}:OnlyOther\}；\;\text{其餘（含單獨的「OK」、一般工作對話）}\Rightarrow\textbf{不排}，\text{提醒寫明是哪一句＋可複製的重說寫法}$$

$$\text{OnlyOther（白名單）}:\;\text{別片片名在行首}\wedge\text{片名查得到是另一部}\wedge\text{後面整段接滿}\in\{\text{乾淨同意（不含「這部」）},\text{單純停止（先別排）},\text{具體意見（時間碼／標題、封面、字幕……＋錯了、太小……）}\}；\;\{\text{片名前有字},\text{只有片名},\text{條件、先後、更正、多出的尾巴},\text{同一行混講兩部}\}\Rightarrow\textbf{不排}；\;\text{有一行講別片}\Rightarrow\text{沒點名的字要接在本片後面才算講本片}$$

$$\text{YouTubeWords}:\;\text{YouTube 關的同意只由 }\texttt{yt\_gate}\text{ 判，}\neg\texttt{verdict\_of}（\text{後者在這關只認意見、暫緩、捨棄；其他關不變}）；\;\text{只說標題或封面可以}=\text{部分同意，另外明講「排吧／可以排」才算整部}；\;\text{卷軸的「YouTube」要寫在講本片的字裡（片名、別片那行不算）}；\;\text{不排程的提醒}=\text{原因}+\text{可複製的 }\texttt{`片名` YouTube OK}$$

$$\text{LockLaw}:\;\{\texttt{yt.said},\texttt{yt.review},\texttt{.yt-replies}\}\text{ 的讀改寫}\subset\text{同一把鎖}（\texttt{yt\_store.locked}，\text{取鎖後重讀、原子改名；查 transcript 與算指紋在鎖外}）；\;\text{最後 check＋送出＋記 }sent\text{ 同鎖，背景 yt-ok 呼叫 YouTube 那一刻同鎖再驗}；\;\text{等鎖逾時}\Rightarrow\text{不排程，原話另存獨立檔、併入前一律不放行、併入後只能擋不能當同意}$$

$$\text{ScrollReply}:\;\texttt{/session-reply}\;\text{的輸入只有指令}\Rightarrow at=\text{本人按送出的時刻}，\;\text{原話}=\{\texttt{>}\,\text{行}\}\setminus\{\texttt{> >}\,\text{引述}\}\;\text{取自其後 30 分鐘內卷軸腳本寫的}\;\texttt{*-writer-main.md}；\;\text{須寫明 YouTube}\;（\because\text{字可能打在看通知之前，那時的 OK 指全片}）；\;\text{OK 之後又送卷軸}\Rightarrow\text{等該視窗收工、內容收齊才判}$$

$$\text{Notice}:\;\text{待排程}\to\text{每日一次};\;\text{附開發端排程指令};\;\text{原話與看過紀錄只由 h40 寫}$$

$$\text{Stop 補判}：\text{YouTube 關只在 Stop 判；未查證／排程指令沒起來}\Rightarrow\text{之後每次 Stop 重判（上限 24h）}；\text{成片換版}\vee\text{舊紀錄無指紋}\Rightarrow\text{不重試}；\text{未查證逾 120s 才擋一次}$$

$$\text{一句一次}：\text{送出後原話列記 }sent\text{，卷軸轉回的複本不重排；本人重打 OK＝新的一句}；\text{背景 yt-ok 被拒}\Rightarrow\text{通知寫明原因}$$

$$\text{影片稿／樣片}：\text{同意字＋允許字以外有剩字}\Rightarrow\text{只提醒}；\text{youtu.be 網址與 }\texttt{resources/\{slug\}/}\text{ 路徑引用只看自己片段、只收通過}$$

$$\text{樣片檔名}（\texttt{…（樣片）.mp4}）：\text{同日期＋片名全等的唯一一部才算，只落樣片關，}\neg\text{過全片}；\;\text{雲端資料夾網址}：\neg\text{猜片}，\text{帶同意字時只提醒改點名}$$
