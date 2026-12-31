---
title: "HubLaw：中心 ACS 職責 SSOT"
created: 2026-10-19T02:50:00+08:00
ssot: true（sessions-contract §二十五 HubLaw StrongRef 目標）
source: ["（本機 task references：hub 職責 MECE／SESE／Pareto 與 audit-chain 調研）"]
history: "（本機 notes：Hub ACS 定位原文，降為背景）"
---

# HubLaw：中心 ACS 職責 SSOT

## 不變式（φ₁..φ₉；各節細則其下，日期與使用者原話在 `resources/ledgers/cases.ndjson`）
$$\phi_1:\;hub(acs)\Rightarrow\text{永不封存},\;\text{task}=1{:}N,\;\text{只留脈絡與派送紀錄}\;\;\text{∵ 中心是使用者唯一入口｜執 session-archive 拒絕}$$
$$\phi_2:\;\text{廣播方向}\in\text{使用者原話}；\;\text{預設直接送＋響鈴，AI 判定暫緩才 }\texttt{--hold}；\;\text{送錯}\to\text{補更正（只增不刪）}\;\;\text{∵ 收件成本}<\text{漏送成本｜執 }\texttt{session-send}$$
$$\phi_3:\;\text{中心兩端引用子卡}\to\text{貼內容}，\neg\text{只寫指路行／摺疊略過}\;\;\text{∵ 使用者逐塊閱讀，不會去開子卡 turn｜執 }\texttt{plain-write}\text{（HollowGuard／PlainContentGate／HubRelayGate）}$$
$$\phi_4:\;\text{同一內容只出現一次}：\text{KeepNewest}\wedge\text{HideNotDelete}\wedge\text{DecisionOnce}\wedge\text{RepeatGate（相似}\ge0.30\text{ 須 }\texttt{--supersedes}\mid\texttt{--distinct}\text{）}\;\;\text{∵ 重複＝噪音｜執 }\texttt{scroll\_visible.show（R1／R5）}\text{、}\texttt{turn-write}$$
$$\phi_5:\;\text{中心 SCROLL.md 只在 reply｜report｜user 時機各恰一次原子寫；state 唯一真相；使用者改過未送的字不覆寫}\;\;\text{∵ 抖動與覆寫｜執 }\texttt{scroll\_moment.py}\text{、}\texttt{scroll\_state.py}$$
$$\phi_6:\;\text{LineCap}\le5000\text{ 行；焦點名單只濾單位區塊、不濾版首卡片表；Priority／Replies 唯一來源＝排卡卡}\;\;\text{∵ 總覽恆在、單位區可讀｜執 }\texttt{scroll.compose／flush／tail}$$

$$\phi_7:\;\text{HubDigestLaw（sessions-contract §二十二）}:\; \{\text{兩端無可動作項、無結果且未強制落輪的草稿（討論端另須無待答提問）},\;\text{可摘要的回報}\}\to\texttt{\{acs\}/HUB-DIGEST.ndjson}\wedge\neg\text{為該筆寫 turn／響鈴；筆數不觸發回報}；\;\text{開發 T1 或討論直答成功落輪}\to\text{搬本次讀到的摘要至 }\texttt{HUB-DIGEST-archive.ndjson}\wedge\neg\text{將摘要寫入正文或卷軸}$$
$$\phi_8:\;\text{GoalLedgerLaw（goal-ledger.formula.md）}:\;\text{每中心一份 }\texttt{hub-monitor-\{hub\}.json}\text{，中心卡檔旁優先、只有舊址 sessions/ 有檔才退回}；\;entries[\{repo\}{:}\{acs\}]=\text{執行目標狀態正本}；\;\text{卡檔 Goal 欄}=\text{顯示文字}；\;monitors[]=\text{每窗監看登記的鏡像}；\;\text{結束的目標}\to archived[]$$
$$\phi_9:\;\text{SuperviseStopLaw（monitor-contract）}:\;\text{正式中心最新討論端每 30 分巡檢有效目標}；\;\text{回合受保護}\to\text{只記原因、不計次}；\;stop\_streak\ge N\;(\text{預設 }3\text{ 次連續可停警告})\to\text{候選}；\;\text{中心開發端按候選審核（停窗開關預設開）}\to\begin{cases}\text{開關關閉、無有效目標或保護命中}&\text{維持提示／警告}\\\text{檢查通過}&\text{先存快照並產生計畫，再發最後警告並請原窗交棒，接手窗續做同卡}\end{cases}；\;15\,m\text{ 未交棒}\to\text{交使用者裁決}$$

## 一、身分

$$\text{Hub}(acs) \Leftrightarrow SESSION.md.hub \in \{true,\{名\}\}；\;|\{hub\}|\;\text{不限，系統預設 hub 恆在}；\;\text{同一中心名每位使用者}\le1；\;\text{位置}=\text{中心 ACS 所在之 .ai-core}（\text{不綁 KC}）$$

HubIdLaw：`hub:` 欄統一寫 hub id 字串（`personal`、`work`、系統 hub 開接管時 `hub`）；讀取相容舊值 `hub: true`（＝hub 帳本中以本 ACS 為中心的那筆，查無 → personal），遷移＝`hub_ledger.py migrate-flags --apply`。被接管的子 ACS 另寫 `hub_managed: true`（反正規化旗標，真相在 hub cards）。

- 建議放使用者層 `~/.ai-core`：KC 的 `.ai-core` 即 symlink 至此，所以 KC 中心＝全使用者中心。中心 ACS 若放某專案內的 `.ai-core` 也能運作（卡片仍讀使用者層那份；跨 repo 對象以 `{repo}:{acs}` 定位），只是該 repo 移走時中心跟著走，故不建議。
- hub ⊥ prod：同一 ACS 不兼任；中心所在 repo 切到 prod 分支 → 中心職責暫停（不派送、不廣播）。

- `hub:` 欄（值＝hub id）是唯一判定依據；slug 含 `acs-center`、tags 含 `hub` 都只是可讀性，不拿來判定。
- 現任：見 hub-cards 中心卡（本機設定）。

## 二、不變式

$$\text{Hub} \Rightarrow \{\text{永不封存},\;\text{task}=1{:}N,\;\text{只留脈絡與派送紀錄}\}；\;\text{派送紀錄載體}=SESSION.md.children \cup \text{目標 ACS 的}\;\texttt{*-writer-\{hub\}.md} \cup \text{中心 task 的 TASKLIST item（標題帶目標 ACS id）}$$

$$\text{NeverArchive}: \texttt{session-archive}(acs) \wedge hub(acs)\neq\varnothing \to \textbf{拒絕}（\text{不移目錄、不跑 task／卡鏈}）；\;\text{唯一出口}=\text{使用者親手先改}\;hub\;\text{欄位（換中心），非封存}$$

## 三、職責表（MECE：OTA × ACS 組合層）

| # | 職責 | OTA | 主責端 | 觸發 | 動作 → 產物 | 機制 |
|---|---|---|---|---|---|---|
| H1 | 承接與回應個人脈絡 | O | 討論端 | 使用者聊近況、心情、新想法、長文 | 對話回應（含陪伴）＋落檔 notes／memory／日記 | note-from-monologue、memory-create |
| H2 | 收回報＋待裁帳 | O | 開發端 | 他 ACS 回報中心 | 可摘要者依 φ₇ 留存；其餘白話彙整，跨 ACS 未決事項集中列給使用者，回覆轉回原 ACS | HubDigestLaw、session-check、text-to-template plain、session-send |
| H3 | 排序（緊急×重要矩陣變動）| T | 語意訊號＝討論端；機械訊號＝開發端 | 見 §四 | 正式中心自動排卡並留痕，P 級／期限依 TaskEdit 預覽確認 | task-update、hub-cards-ledger sort |
| H4 | 組合衛生 | T | 開發端 | 排卡報告「提示」類；回報顯示 task 已結束 | 指出卡／task／ACS 綁定失效，提議收卡或封存（使用者裁）| hub-cards-ledger sort 提示清單 |
| H5 | 路由派送＋方向變更廣播（**PushDefaultLaw：預設直接送＋響鈴，不先確認；AI 判定暫緩才只投遞並提示**，見 §七）| A | 討論端＝自動廣播；開發端＝自動調研＋委派 | 新需求、回饋、方向改變 | 交辦 → 中心開發端先 `card_open.py find` 找卡，再 `delegate.py`（新舊卡同入口）；方向變更 → 一次 `send t1,t2,..` 全部受影響 ACS（逐一響鈴、陣列回報）→ 清單與衝突標註落中心 turn | session-send、session-create、session-notify |
| H6 | 跟進提醒 | A | 開發端 | 交辦附時間點、驗收期 | event-create；到期提醒使用者並轉該 ACS 討論端 | event-create、h13 啟動摘要 |
| H6b | 接續停滯看守（L21 機械化）| A | 機械（任一窗 Stop／啟動、pulse 兜底）| 子卡最新開發輪含「⊢ 接續／⊢ 交棒」後 30 分鐘無新開發輪，開發窗逐字稿（含子代理）與該卡背景鏈也沒動，且通過 sessions-contract 回合保護 | 以擁有中心名義投急件到子卡開發端（離線 spawn／resume；在線待送鈴）＋中心 `relay-stall-pending.json`；中心窗 Stop 擋一次（H3-RELAY-STALL）：送鈴＋回覆留一行「⏰ 接續停滯，已派急件」；同一接續輪只派一次，急件後再 30 分仍無開發輪且再次通過回合保護 → 升級 alarm | `claim_watch.py --stall --apply --throttle 300`（h3／h13）、`claim_watch.py --apply`（pulse） |
| H6c | 監督各卡完成 | A | **正式中心最新討論端**（SuperviseSeat；停窗候選交中心開發端審核） | φ₈ 帳本有待監督的 running／budget-exhausted 條目 | `discuss-enter` 回 `supervise.register` → 同輪掛 `hub-supervise` 每 30 分巡檢該中心全部有效目標卡；平常靜默，依事件行處置，停窗照 φ₉；到期／失效／目標結束自行收工；停滯急件仍由 H6b 機械看守；換窗由 inherit takeover | monitor-contract SuperviseLaw、SuperviseStopLaw、climb-law |

## 四、H3 矩陣變動偵測

$$\text{H3（使用者裁決①）} = \text{Detect} \to \text{Apply}(\texttt{hub-cards-ledger sort --auto --acs \{中心\} --turn \{n\}}) \to \text{Log}(\texttt{\{中心 ACS\}/card-rank.log.ndjson}) \to \text{T1 附一行「已自動排序 n 張，撤銷：/hub-cards-ledger sort --revert」} \to [\text{使用者}\;\texttt{--revert}\;\text{逐次回退卡序，欄位異動保留}]$$

$$\text{中心釘選權限} = \text{正式中心可自主增減}\;\texttt{hubs/\{中心\}.json pinned}（D332.2 各中心一份，只動本中心檔）\;(\texttt{session_views.py pin --add|--remove CARD --acs \{中心\} --apply})\;\cup\;\text{合併釘選卡（免}\;\texttt{--confirm)}；\;\text{留痕}\to\text{📣 通知草稿（中心開發端寫進 hub-turn）}\to\texttt{--revert}\;\text{可撤}；\;\texttt{order.pinned\_special}=\text{使用者特例，中心不動}；\;\because\text{中心最懂自身卡的輕重，釘選可撤可回，免逐次問使用者}$$

$$\text{TaskEdit（仍走預覽）}: \text{Detect 需改 task 的 priority｜deadline} \to \text{Propose}(\text{task-update}) \to \text{UserGate}(\text{一次確認}) \to \text{task-update} \to \text{Apply}；\;\text{理由：改的是 task 正本，排卡快照撤不回}；\;\text{status｜blocked\_by 依使用者原話／他卡回報之事實更新，不另確認}$$

$$\text{Detect}=\{\text{語意（使用者近況：新期限／改期、變急／不急、放棄／暫停、阻塞解除）}\;\cup\;\text{回報（他 ACS 回報 task 完成、卡住、改期）}\;\cup\;\text{機械（中心本輪 task-create／archive 或 task-update 動到上列四欄）}\}；\;\text{時間觸發已交排卡卡定案，本檔不另定}$$

- 排卡程式只讀 task 的 P 級、期限與 overview 緊急標記 → 語意／回報訊號**必先**轉成 task-update 提案，否則預覽必然「無異動」。
- 中心排卡**自動套用**（只限中心；一般 ACS 仍預覽＋`--apply`，穩定後再擴）；每週精力容量只用使用者給的數字。中心不得自行 task-update 改 P 級／期限（走 TaskEdit 預覽）。
- 節流：同輪多訊號只跑一次；無異動 → 不寫不留痕不提；心跳／cron 只准 `--check`，背景寫卡限正式中心 `hub-refresh`（SyncSortLaw）；開新 ACS 本身不是訊號（派送頻繁，防過度觸發）。
- 討論端可跑預覽：唯讀零副作用，且為使用者親點之動作（093）。

## 五、邊界（不屬中心）

$$\neg\text{Hub} \ni \{\text{技術實作／機制開發}\to\text{交子卡 ACS},\;\text{單一 ACS 內 item 排序}\to\text{該 ACS task-next},\;\text{系統機制本體（心跳、release…）}\to\text{各自 ACS}\}；\;\text{調研可留中心開發端（084 Q13）}$$

## 六、Pareto（機制投資優先序）

以「補缺口的效益」排序，非職責本身打分：①進場提示（讓中心每次都知道自己是中心）＞②`hub:` 欄標記＋同名唯一性＞③ACS 開著但 task 已封存的偵測（併入排卡提示）＞④封存守門（已落地：session-archive Step 2）。H3 列重點的理由＝ 指名，非頻次數據。①進場提示已落地（=y 取代 D109.1）：`/session-hub-{develop,discuss}` 進場＋h7 每輪 ⟪hub⟫ 一行職責＋自動重開帶 hub 版指令；臨時中心 `hub_temp` 見 sessions-contract §二十五 HubEntry。

## 七、H5 廣播與委派（PushDefaultLaw：預設直接廣播＋響鈴，不再先列清單確認）

$$HubDirectOutLaw：討論端工作模式依 h7 主提示：temp 直出，formal 依中心設定 `discuss.direct_out`（缺鍵=true）。直出時結果與回覆恆在對話白話直出（答案、進度、送了哪張卡做什麼、待裁附 rec＋理由），¬scroll 指標、¬叫使用者看 hub plain／卷軸；底層 T4 指標組、⟪直出⟫ 判定、被問在哪回指標、直出內容的 NamedWaitGate 皆不適用；背景記帳照常（h3 ChatRecordLaw 入 ai turn，send／plain-write／卷軸帳本照跑）；formal 關閉直出⇒被問在哪回 scroll 指標 `{acs} | {turn} | {item}`、直出只認 h7 ⟪直出⟫（DirectStickyLaw，見 sessions-contract §十三）；∵使用者直接在對話讀結果；執 h7 主提示（h7_direct_ask.hub_direct_out）＋h3 免 H3-SRCPTR$$

$$\text{H5}_{auto} = \text{Detect}(\text{方向變更}) \to \text{Targets}(\text{受影響 ACS}) \to \texttt{session-send}\;t_1,t_2,..\;(\text{一次多 ACS；§十九 送件形狀：原話}\oplus\text{參考段}) \to \text{Ring}(\forall t，\text{腳本逐一}) \to \text{Log}(\text{中心 turn 列 targets＋陣列結果})$$

$$\text{Send}=\texttt{session\_views.py send \{t_1,t_2,..\} --writer \{中心 ACS\} --from-file .. --apply}\to\text{JSON 陣列（每 ACS：paths／status／notify）}；\;\text{待送鈴者模型逐筆 SendMessage}；\;\texttt{broadcast-plan}\;\text{降為選用預覽（純讀；Hold 時列給使用者看）}$$

$$\text{Gate（取代 D004.2「清單一次確認」）}=\begin{cases}\text{預設} & \to \text{skip：直接送＋響鈴，清單只落中心 turn 檔（免確認}\neq\text{免紀錄）；對話怎麼寫：討論端照 HubDirectOutLaw（本節），開發端照 PathOnlyChatLaw（列「已推播：」指標）} \\ \text{AI 判定暫緩（使用者話未說完、說先別動、對象拿不準且送錯代價高）} & \to \texttt{--hold "\{理由\}"}\;\text{只投遞；turn 列清單＋理由，對話同上列（開發端標頭改「已投遞：」）；使用者說送即}\;\texttt{notify-run t_1,t_2,..}\end{cases}$$

$$\text{方向變更} \Leftrightarrow \text{使用者原話改了某既有 ACS 的目標／範圍／取捨／停做}；\;\text{純聊天、情緒、新想法}\to H_1\;\text{非廣播}；\;\text{拿不準}\to\text{照送並標「中心判讀：可能影響」，由收件端評估}（\text{收件成本}<\text{漏送成本}）$$

$$\text{Targets} = \{acs \mid acs\;\text{綁定之 task／卡}\cap\text{變更涉及之 task／主題}\neq\emptyset\} \cup \{\text{使用者原話點名者}\}；\;\text{來源}=\texttt{hub-cards-\{中心名\}.yaml}\cup SESSION.md.\{task,related\}\cup\text{中心 children}$$

$$\text{Ring}(t) = \begin{cases}t\;\text{有在線端} & \to \text{門鈴（10 分鐘去重＋notify.lock 已防連響）} \\ t\;\text{離線但舊端可接續} & \to \text{resume（同 ID 喚回，不算新開窗）} \\ t\;\text{離線且不可接續} & \to \text{開新視窗（SpawnLaw），單次 send}\le spawn.max\_parallel，\text{超出者只投遞（INBOX.marker，下次進場自動列 unread）並於陣列註明}\end{cases}$$

$$spawn.max\_parallel\in\texttt{\textasciitilde/.ai-core/personas/fos/ledgers/session.json}（\text{每台機器自訂；預設 2，0／null＝不設限；KC 機＝8}）$$

$$\text{開發端}_{auto} = \text{自動調研（中心開發端可做，§五）} \oplus \text{自動委派}（\text{原話}\to\text{歸屬（先}\;\texttt{card\_open.py find}\text{）＋CardTaskLaw＋拆項}\to\texttt{delegate.py}\to\text{讀回卡、ACS、應建 task 與 items}\to\text{派送}）；\;\neg\text{先問}$$

**安全性與補救**：內容恆走檔、門鈴只喚醒（SendFidelityLaw：執行權在消費端，送錯最壞只是多讀一份）；檔案只增不刪（WriterLaw AppendOnly，可追查）；連響由 session-notify 10 分鐘去重與 `.notify.lock` 擋、同輪多變更合併一則。
$$\text{Misroute}(t) \to \text{補送一則更正訊息（前則與本 ACS 無關或改為…）}（\text{只增不刪}）\to \text{收件端以最新一則 writer 為準}；\;\text{漏送}\to\text{發現即補送並在中心 turn 記一行}$$
$$\text{UserGate} \ni \{\text{改 P 級／期限（TaskEdit 一次確認）},\;\text{封存／刪除任何實體},\;\text{對外動作（推 git、寄信、發布）},\;\text{中心自己推論出、使用者沒說過的方向}\}$$
廣播的方向必須來自使用者原話：中心可判斷影響誰，不可自創方向再廣播。穩定性：送件、門鈴、去重、離線落檔都走既有腳本（session-send／session-notify／develop-enter），多 ACS 單一入口 `send` 一次完成寫檔＋註冊＋響鈴；風險集中在判斷受影響對象，靠拿不準照送加補更正吸收。

## 八、RelayContentLaw（D201.1；r10）
$$\text{RelayContentLaw（φ₃）}: \text{中心兩端引用子卡一律貼內容（原文或逐字要點）}，\neg\text{只寫指路行}，\neg\text{摺疊略過}；\;\text{送件角色見 sessions-contract §十九 送件形狀（relay\_role\_gate.py）}；\;\text{擋點}=\texttt{plain-write}\{\text{HollowGuard},\text{PlainContentGate},\text{HubRelayGate}\}\to\text{拒寫}，\texttt{scroll\_hub}\;\text{relay\_only}\to\text{純指路單位不進大卷軸}$$
$$\text{HubOnce（大卷軸）}: \text{已看與等答中依 R1 隱藏，重複與同來源版本依 R5 判定（scroll-query-invariants.md）}；\;\text{標頭}=\text{一行連結（LinkHead，session-schemas），彙整端不加短名／前綴}$$
$$\text{RepeatGate}: \text{討論端／solo ai 草稿}\;\cap\;\text{同目錄近 6 輪（對話直出除外）字元 3-gram 重疊}\geq 0.30 \to \texttt{turn-write}\;\text{拒寫}；\;\text{同一件事的更新版}\to\texttt{--supersedes N}（\text{SESSIONLIST 記 supersedes，scroll prune／HubOnce 移出舊輪＝只留新的一份；舊輪說過的不重寫}）；\;\text{確屬不同}\to\texttt{--distinct}；\;\text{字面相似分不出換句話與相關不同（實測 739↔745 0.35 vs 755↔767 0.39）}\to\text{不自動吞，強制宣告}$$
$$\text{ParaphraseSeen}: \text{單位 item 字元 3-gram（連結留字、去 ASCII 路徑）}\;\cap\;\text{近 7 天送出過的單位}\geq floor \to \text{只提示不隱藏（標題下一行「與 \{uid\} 相似 NN\%」，本文全留；ParaHintOnly）}；\;\text{待批／D／你改過未送／等答／你指定不適用}$$
$$\text{卷軸怎麼顯示與寫盤（DeleteSticks、LandGuard、ThreeTier、DecisionOnce）}\to\text{正本}=\texttt{scroll-query-invariants.md}\text{〈顯示與寫盤細則〉}$$
$$\text{StaleOut}: \text{來源了結依 R2，版本取代依 R5；Budget 的一小時寬限只影響本次顯示，不寫了結事實（scroll-query-invariants.md）}$$
$$\text{ChatOut（推翻 ChatOnly「有待裁照顯示」）}: \text{來源輪檔首帶「對話直出（ChatRecordLaw」}\to\text{兩中心、中心自己與子卡單位一律藏（hub\_dup＝對話直出，只藏不刪）}；\;\text{ReplyLand 不插；已在卷軸上的下次重排清掉}$$
$$\text{MissingOut}: \text{單位來源檔依卡檔 repo＋archived 正本解析}；\text{仍找不到}\to\texttt{omit=missing}，\text{不畫「（檔案已不存在）」佔位塊}；\text{發布閘 hub\_stale\_gate 佔位塊數}=0$$
$$\text{CardRowOnce}: \text{「各卡最新進度」依（類別, 卡名）併組}\to\text{同卡只一列}（\text{子卡單位 per-uid 序與中心回報副本卡序不同曾拆兩列}）；\;\text{h3 ChatRecord}：\text{「卷軸：仍在等／已延後」工具狀態行不入檔（含「未寫入」失敗照入）}$$

## 九、HubScrollLaw（所有中心通用：personal、work 與日後新增的中心）
$$\text{Dashboard}: \text{大卷軸版首「各卡最新進度」}=\text{表格}\;\texttt{| Priority | Card | ACS | Turn | 待裁 | 待裁／待批（未顯示） | 進度 | 未顯示 |}（\text{欄位 SSOT}=\texttt{hub\_layout.toc\_cols}）；\;\text{欄值}\neg\text{emoji}；\;\text{進度}=\sum done/\sum total\;(\text{卡 Task 欄}\cup\text{各 ACS task 之 TASKLIST}，\neg\text{平均、}\neg\text{另建帳})；\;\text{主線層級}\succ\text{Priority 高}\to\text{低排，各卡區同序}；\;\neg\text{一句話／摘要欄（使用者：看卡名＋ACS 就知道內容）}$$
$$\text{Card}=\text{HubCardsName 對應卡檔的卡名（中心自己一列＝中心卡名＋「（中心端）」）}；\;\text{ACS}=\text{該列來源 ACS}；\;\text{Turn}=\text{該卡最新 turn 編號純文字}（\neg\text{連結、}\neg\text{ACS 前綴}）；\;\text{待裁}=\text{待你 y 數}；\;\text{待裁／待批（未顯示）}=\text{沒畫成卷軸塊的編號（例 }\texttt{086/D1–D9、993/D1 待批}）；\;\text{未顯示}=\text{省略的輪數與項數，帳本有卡但沒有單位者寫「名單外」等原因}$$
$$\text{PriorityPort}: \text{Priority（0–99）}\cup\text{Replies（全時間 item reply 次數）}\cup\text{Replies \{N\}d（固定時間窗）}\;\text{唯一來源}=\text{排卡卡（hub-cards-ledger sort／card\_rank）}；\;\texttt{scroll\_hub.priority\_of}\;\text{只接值，}\neg\text{自造公式}；\;\text{排卡接口缺}\to\text{暫行卡序線性正規化並標「待排卡卡定公式」}$$
- Replies 只是 Priority 的輸入，不在版首表顯示；公式、時間窗、參考物與重排時機歸排卡卡 SSOT（hub-cards-ledger sort），本節只定接口。
$$\text{SrcUid}: \text{單位標頭 acs}=\text{來源／被委派 ACS（子卡 plain 直收，或中心轉寫者）}；\;\text{只有中心自建 plain 用中心 ACS}；\;\text{規格見 session-schemas SrcUid，機制 }\texttt{scroll.alias\_of}$$
$$\text{FocusLaw（R4）}: \text{有 topics}\to\text{依 on-track 主線判主題}；\;\text{無 topics 且 focus 非空}\to\text{名單外子卡標 R4:focus（只藏不刪）}；\;\text{中心自己的單位不受限，子卷軸不動；優先序見 scroll-query-invariants.md}；\;\texttt{scroll focus \{中心\} [acs…] [--clear] --apply}\;（\text{hub-pref 帳 by=user，立即重排一次，守 EditGate}）$$
$$\text{FocusOverview}: \text{名單只濾單位區塊}；\;\text{版首卡片表照列帳本全部卡（推翻 813「名單外卡不列」；未顯示欄＝名單外／未選入／無單位）；focus／stale／other\_hub／dismiss 只影響單位區塊}；\;\text{OwnLastKeep：中心開發端最新一輪 T1（寫給你的回覆）不受名單隱藏}；\;\text{LeadOnShown：目錄恆掛在第一個實際畫出的單位（第一個被省略時總覽不再跟著消失）}$$
$$\text{HubDedupR16（使用者裁 D224.1–3／F1／F2；取代 OnceVisible「只認上一輪顯示者」）}: \underbrace{\text{KeepNewest}}_{\text{重複留最新：中心版}\succ\text{新}\succ\text{大，dup\_of 記留下者}}\wedge\underbrace{\text{HideNotDelete}}_{\text{中心單位被判重複／純對照／純派工}\to omit{=}dup\text{，正本照留、目錄不顯示塊數、展開即現身}}\wedge\underbrace{\text{CenterSent}}_{\text{副本送出後該子卡輪次仍由中心版代表（副本修剪掉的 item 不冒回）}}$$
$$\text{真正移出正本}\iff\text{你處理過}：\text{身分送出過}\vee\text{它代表的那份已送出／已離開正本}（\text{dup\_of 黏著，不因留下者離開而冒回}）$$
$$\text{OmitDList（D224.2）}: \text{被省略的待裁編號寫在該卡「待裁／待批（未顯示）」欄}\;\texttt{086/D1–D9、090/D2}，\neg\text{另起一行}；\;\text{NoRepeat（D224.3）}: \text{整輪／範圍展開略過已裁 D 與你已送出（靜默同意）的單位，點到單題才列回}；\;\text{NeedPlainLaw}: \text{子卡該輪無白話檔}\to\text{只列整輪「⏳ 待補 plain」指標並請子卡討論端補件}；\;\text{SrcHead（F9）}: \text{補到來源 uid}\to\text{原位重產標頭}；\;\text{GapRepeat}: \text{同類展開失敗第 2 次起 line 附「要不要優化？」}$$
$$\text{OneLayout}: \text{中心卷軸有未送草稿而凍結}\to\text{新單位只入正本，背景排隊，不寫閱讀面}；\;\text{未凍結}\to\text{全量重排（scroll-state-precedence.md）}$$
$$\text{QuietOwn（交辦 234／236／238）}: \underbrace{\text{DispatchOnly}}_{\text{中心輪只寫已派／已轉交、無可動作項}\to\text{不論 --flush 都只藏不畫}}\wedge\underbrace{\text{NoDigestLine}}_{\text{渲染剔除「累積資訊」段與「另有 N 件」行}}\wedge\underbrace{\text{MachineLeadGuard}}_{\text{總回覆區逐字等於正本 hub\_lead 的行}\neq\text{你的字}}\wedge\underbrace{\text{OpenFrontmatter}}_{\text{原檔缺收尾 ---}\to\text{渲染補收尾；SourceDrift：多出行皆出自原檔}\to\text{未改；CopiedAnswer：拿掉多出行後剛好等於寫入當時原版（body\_sha）}\to\text{照抄的行＝你的字，照送；只換行序時逐段抵掉原文，抵完多出的行才算}}$$
$$\text{HubOnly（R5）}: \text{帳內已有同來源 key（acs, turn, item）的中心 plain}\to\text{取代子卡原文，無須先顯示或已讀}；\;\text{未轉寫者依 RawTypeLaw 選取；點名與保護優先序見 scroll-query-invariants.md}$$
$$\text{ReadThenRewrite}: \texttt{hub\_render.py}\to\text{搬「＝原文」欄，討論端處理 needs\_plain 與 own\_lines（plain-flow.formula.md、hub-plain-template）}\to\texttt{plain-write}；\;\text{T1SourceLaw：plain\_by: hub 優先取可用 T1，否則讀子卡 plain，兩者皆無才退回補件}；\;\text{保留 hub\_plain\_gate、HubCopyGate（D／T 編號全保留）、HubRelayGate／PlainContentGate／HollowGuard（拒寫指路與摺疊）；卷軸取代見 HubOnly}$$
