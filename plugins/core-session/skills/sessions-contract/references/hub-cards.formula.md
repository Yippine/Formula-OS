# hub-cards 卡片格式定義（CardLaw 解析與寫入細則）

> 本檔為**解析與寫入定義**：AI 讀寫 `.ai-core/sessions/hub-cards-{中心名}.yaml`（每中心一份，卡片內部結構不變；舊單檔已廢棄移除；SSOT；md 已廢止）時據此；寫入限 §九 WriteTriggers，且受共編律與 SecretGate 約束；使用者可隨時手改。主律見 `SKILL.md` §十八 CardLaw。

## 一、三層結構

$$\text{Card} = \underbrace{L_1}_{\text{repo 名（頂格）}} \supset \underbrace{L_2}_{X\;|\;\text{session\_name}\;[\,|\;\text{status}\,]} \supset \underbrace{L_3}_{\text{Key: Value}}$$

## 二、X（處理該 session 的模型）

$$X \in \{S,\;O,\;F\} = \{\text{Sonnet},\;\text{Opus},\;\text{Fable}\}\;；\;\text{集合開放，可增生}$$

## 三、status（選填，開放列舉）

$$\text{status} = \begin{cases}
\text{Plain} & \to \text{/text-to-template plain 進行中} \\
\text{Archive} & \to \text{卡片封存（見 §六 CardArchive）} \\
\text{Commit} & \to \text{收尾：/git-commit + /task-next} \\
\text{Send} & \to \text{/session-send} \\
Q & \to \text{使用者有追問待答} \\
\text{其他} & \to \text{視為自由文字，}\neg\text{猜測動作}
\end{cases}$$

## 四、session_name 與 `A | B`

$$\text{session\_name} \approx \text{CC session 名稱}\;；\;\text{可寫 } A\,|\,B\;：\;A = \text{本卡名},\;B = \text{阻塞它的卡片名}$$

$$A\,|\,B \equiv \text{blocked-by}(B)：\;B\;\text{卡完成（其 ACS 結束）前，A 不得啟動}\quad（\text{取代舊「B} \notin \text{他卡} \to \text{current focus」雙義解讀}）$$

$$B \notin \{\text{他卡名}\} \to \text{視為卡名錯字／該卡已移除} \to \text{回報使用者，}\neg\text{猜測為 focus}$$


## 五、L3 鍵

$$\text{Keys} = \{\text{Task},\;\text{Skill},\;\text{References},\;\text{Project},\;\text{ACS},\;\ldots\}_{\text{開放}}\;；\;\text{不變式}：\text{Task}\vee\text{ACS}\ge 1\;（值可單值或列表；\textbf{ACS／Scroll 恆單值}＝\text{OneCardOneACS：}\texttt{session\_views.py}\;\text{寫卡與 h18 機械拒絕多值；兩 ACS 同主題}\to\texttt{scripts/acs\_merge.py --into 主 --from 被併}\;\text{（turns 接續編號拷入主 ACS＋卷軸／INBOX／回報轉入＋被併整包封存，可 --revert）}）$$

$$\text{StatusTagLaw}: \text{值}=\texttt{name}\;[\,\texttt{ [status]}\,]；\;status \in \text{該實體 schema 狀態原字}（\text{Task: completed｜archived；ACS: concluded｜archived；Project: completed｜archived}）；\;\text{一切解析}\;\texttt{split\_status}\;\text{先剝尾綴再比對}；\;\texttt{[archive]/[done]}\to\text{建議改原字}；\;\text{非狀態字之手標}=\text{自由註記，不覆蓋}$$

> 為何用 `archived` 不用 `archive`：狀態欄標的是「現在是什麼狀態」（形容詞／過去分詞：GitHub「Archived」、Jira「Done」、Kubernetes「Succeeded」），`archive` 是動作（指令名，如 `task-archive`）；且與 TASK.md／SESSION.md／PROJECT.md 的 status 值同字，程式可直接比對不需對照表。

$$\text{GoalKey}: \texttt{Goal}=\text{該卡執行目標文字（顯示用；狀態正本}=\texttt{hub-monitor-\{hub\}.json}\text{，見 goal-ledger.formula.md）}；\;\text{寫入者}=\texttt{goal\_ledger.py}（\texttt{+ goal:}\;\text{設定／追加時寫、}\texttt{confirm}\;\text{時清）}，\neg\text{手寫狀態字}$$

$$\text{References} \approx \text{該實體之關鍵技術文件／方案／SSOT}\;（可巢狀 label: path）$$

$$\text{CardRelLaw}: \text{卡際關係只用}\;\{\text{Parent},\;\text{Related}\}\;（\text{沿用 TASK.md／SESSION.md 既有}\;parent／related\;\text{命名，禁 Link／Child／Extends 等同義新鍵}）；\;\text{值}=\text{卡名}（\text{跨 repo 寫}\;\texttt{\{repo\}/\{卡名\}}）$$

$$\text{Parent}(c)=p \Rightarrow \text{開卡時}\;\texttt{task-create --parent}\;p.\text{Task}\;\wedge\;\texttt{session-create --parent}\;p.\text{ACS}\;（\text{實體層既有回寫機制，卡只是入口}）；\;\text{子卡讀父卡 References 為「繼承」，指路不複製}；\;\text{Child 不標，由反查 Parent 得}$$

$$\text{Related}(c)\ni r \Rightarrow \text{對等參照，不建層級}；\;\text{實體層對應 TASK.md／SESSION.md}\;related\;（\text{由既有 *-link 寫入}）；\;\text{KeyOrder：Parent／Related 置 Task 之前}$$

## 六、CardArchive

$$\text{指示「卡片可 archive」} \Rightarrow \text{/task-archive}(\text{Task}) + \text{/session-archive}(\text{ACS})\;；\;\text{Project} \notin \text{封存範圍（除非使用者明說）}$$

$$\text{封存後}：\text{依 §九 WriteTriggers 把該卡移封存區（archive 移卡）；回報結果}$$

## 七、yaml 寫法（`.ai-core/sessions/hub-cards-{中心名}.yaml`；261012 使用者裁定，turn 046／048）

> yaml 為 SSOT（取代 md；md 比對後刪除）。

$$\text{Layout} = \text{repo} \supset \text{card}（A\,[|\,B]）\supset \text{Key}；\;\text{repo／card 由上而下}=\text{優先序}；\;\text{縮排 4 格（清單「-」亦縮排）}$$

$$\text{KeyOrder} = \text{Task} \to \text{Project／Schedule／Event／Skill} \to \text{References} \to \text{ACS}$$

$$\text{ValueShape}(v) = \begin{cases}
n=1 \wedge \sim\text{標籤} & \to \texttt{Key: value} \\
n>1 \wedge \forall\sim\text{標籤} & \to \text{「-」清單} \\
\exists\;\text{標籤} & \to \texttt{標籤: 值}\;\text{映射（無「-」）；缺標籤者補短中文標籤}
\end{cases}；\;\text{冒號恆半形}$$

$$\text{\_鍵}（\texttt{\_notes}、\texttt{\_帳密}）= \text{非正式卡：不排序、不路由}；\;\texttt{\_帳密}\;\text{只放本機密庫檔案指標，值不入檔}$$

$$\text{CardRank} = \text{卡片在所屬 repo 內的名次（01 起，各 repo 獨立；}\_\text{鍵非正式卡不計）} \to \text{CC session 名稱 }\texttt{\{No\} | \{M\} | \{Card\} | \{Status\}}\;\text{的 No}$$

## 八、CardRank 補充

$$No = \text{CardRank}(card)；\;\text{同卡 discuss／develop 視窗同號}；\;\text{程式 SSOT}=\texttt{sessions-contract/scripts/session\_views.py}$$

$$\text{CardSort}: \texttt{hub-cards-ledger sort}\;=\;\texttt{scripts/card\_rank.py}\;（\equiv\texttt{session\_views.py rank}）；\;\text{預設預覽（異動表＋總表）}\to\text{UserGate}\to\texttt{--apply}；\;\text{Key}=(\text{已結束},\,\text{主線層級},\,-\text{Priority},\,\text{現名次})，\text{Priority}=\text{Quadrant}(\text{緊急},\text{重要})\succ\text{擋住張數}\succ\text{回覆熱度（式＝}\texttt{hub-cards-ledger}\text{ Key／PriorityScore）}；\;\text{重要}=P\le1，\text{緊急}=\text{overview 🔴}\vee\text{期限}\le3d（\le14d\text{ 升一級；過期}>7d\text{ 不計緊急、期限保留}）；\;P\text{ 只取進行中 task}；\;A\,|\,B\text{ 恆在 }B\text{ 下}；\;\text{釘選卡}（\texttt{hubs/\{中心\}.json pinned}\cup\text{pins.json}）\text{與 \_ 卡原位}；\;\text{快照}=\texttt{\textasciitilde/.claude/state/card-rank/}；\;\text{已結束值未標}\to\text{報告「建議補標」}，\texttt{--apply}\text{ 一併寫}；\;\text{正式中心}\to\texttt{--auto}\;\text{自動套用＋留痕}\;\texttt{\{ACS\}/card-rank.log.ndjson}＋\texttt{--revert}\;\text{逐次回退卡序（AutoSortLaw；OrderOnlyRevert：欄位異動不回退）}$$

$$\text{ReRankSignal}: \text{心跳 pulse}\to\texttt{card\_rank.py --check}\to\texttt{dirty.json}\{moves,tags,hints,fp\}；\;dirty \Leftarrow (moves\ge2 \vee tags>0 \vee hints>0) \wedge fp\ne seen\_fp；\;\text{露出}=\texttt{h7}：\text{中心 ACS}\wedge\text{本窗第 2 句起}\wedge fp\ne nudged\_fp\to\text{一行提示（同一份差只提醒一次）}；\;\text{訊號}>30\text{ 分}\to\text{背景重算不擋本輪}；\;\text{看過預覽}\to seen\_fp\leftarrow fp；\;\neg\text{進場即提示}；\;\text{訊號本身}\neg\text{寫卡（寫卡只走 AutoApplyLaw／SyncSortLaw，SSOT＝}\texttt{hub-cards-ledger}\text{）}$$

回覆次數與熱度的算法（怎麼計次、7 天半衰、分桶）＝`hub-cards-ledger` 的 ReplyFreqLaw；熱度只進 Priority 末位，不另占 CardSort Key。

$$\text{EnergyBudgetLaw}: \text{卡欄}\;\texttt{Energy: 深 6h}\;（\text{類型}\in\{深,淺\}\times\text{粗估時數；做完回填}\;\texttt{深 6h → 8h}）；\;\text{檔頂}\;\texttt{\_energy: \{深: 10h, 淺: 6h\}}=\text{每週容量（使用者自填，}\neg\text{預設；未填 → 中心槽 measured-capacity.json 帳本實測（預留）；一份 cards 檔一份容量＝一個中心一份）}；\;\text{Fill}：\text{全檔依}(\text{Quadrant},\,\text{repo 序},\,\text{新卡序})\text{往下填，同類型累計}>\text{容量}\to\text{「本週不排」}（\text{只顯示不寫卡}）；\;\text{已結束}\vee A\,|\,B\,(B\text{ 未完成})\to\text{不佔精力}；\;\text{容量未設}\to\text{只標「待精力帳本實測」，}\neg\text{向使用者要時數；使用者主動給數字才以 }\texttt{--capacity 深=N,淺=M}\text{ 寫入}；\;\text{缺 Energy}\to\text{待估：AI 依 task 估、逕以}\;\texttt{--energy}\;\text{寫（}\neg\text{使用者確認，帳本實測後校正）}；\;\text{卷軸無精力欄，序跟卡走}；\;\because\text{卡數不等於工作量，深淺工時對照每週容量才看得出排得下多少}$$

$$\text{HubCardLaw（可還原者中心預設執行，偏離軌道或收不回才問）}: \text{新建}=\text{依 CardTaskLaw }\phi_0\to\texttt{card\_open.py find}\to\text{要派送走}\;\texttt{delegate.py}\text{，只建不派走}\;\texttt{card\_open.py open}；\;\text{合併}=\texttt{scripts/card\_merge.py --into repo/主卡 --from repo/卡 [--from …] --acs \{中心\} --apply}：\text{同主題／同 task 之卡}\to\text{被併卡 Task／Project／References 等欄值聯集入主卡（同值不重複，同標籤加「（併入）」）；ACS／Scroll 主卡有則取主卡、無則取被併卡（恆單值）；Parent／Energy／Takeover 取主卡；他卡 Parent 指被併卡}\to\text{改指主卡（主卡自指則刪）}\to\text{刪被併卡區塊}\to\text{被併 ACS}\;\texttt{acs\_merge.py --into \{主卡 ACS\} --from \{acs\} --apply}\;\text{自動接續（ChainAcsLaw；turns／卷軸／回報／INBOX／SESSION.md merge\_from 併入主 ACS 後封存不刪；task 不封存，主卡 Task 欄＋主 ACS references 承接；}\texttt{--no-acs}\;\text{只合卡）}；\;\text{寫前存快照}\;\texttt{\textasciitilde/.claude/state/card-rank/\{中心\}/merge/\{id\}.json}（\text{合併前後全文}）\to\text{留痕}\;\texttt{\{中心 ACS\}/card-rank.log.ndjson}\;+\;\texttt{\{中心 ACS\}/default-adopted.ndjson}（\text{每筆附撤銷指令；執行時印 📣 通知草稿行，中心開發端寫進當輪 hub-turn——卷軸底區已撤}）；\;\text{撤銷}=\texttt{--revert [--id]}：\text{先逆序}\;\texttt{acs\_merge --revert}\;\text{拆回 ACS（衝突}\to\text{整筆中止）}\to\text{卡層還原（只動這次合併碰到的卡；被併卡插回原前一張後；合併後又改過的卡}\to\text{拒絕列出，}\texttt{--force}\;\text{才覆蓋）}；\;\text{Guard（需使用者同意}\to\texttt{--confirm}）=\{P0,\;\text{進行中 task 有期限},\;\text{釘選},\;\text{跨中心 personal}\leftrightarrow\text{work}\}；\;\text{恆拒}=\{\_\text{開頭卡},\;\text{被併 ACS 為中心},\;\text{他卡名「A | 被併卡」等它（先改名）}\}；\;\text{一般 ACS}\to\text{預覽}\to\text{使用者確認後}\;\texttt{--apply --confirm}（\text{穩定後再擴，同 AutoApplyLaw}）$$

## 九、寫入律（261012 turn 050 取代 user-only）

開卡與補漏依 `card-task-law.formula.md` φ₀，先 `scripts/card_open.py find`：要派送 → `scripts/delegate.py`（自己補建），只建不派 → `scripts/card_open.py open`。

$$\text{WriteTriggers（AI 唯一合法寫入時機）}=\begin{cases}\text{開卡}&\text{CardTaskLaw φ₀（含 waiver 例外）}\\\text{綁定補漏}&\text{卡缺 ACS／Task 鍵而實體已存在}\to\text{補鍵}\\\text{sort}&\texttt{hub-cards-ledger sort}（\texttt{card\_rank.py}\text{ 先預覽異動表＋總表}\to\text{UserGate 使用者確認}\to\texttt{--apply}\text{＋快照可 --revert；正式中心以 }\texttt{--auto}\text{ 取代確認；釘選卡與 \_ 卡原位；唯一允許整檔重排}）\\\text{archive 移卡}&\text{task-archive｜session-archive 後移封存區}\\\text{中心合併（HubCardLaw）}&\texttt{card\_merge.py}\text{，條件與撤銷見 §八}\end{cases}$$

$$\text{CardDocLaw}: \texttt{--cards-hub \{中心\} cards add-doc \{Repo\} \{卡\} \{path..\} [--label L] --apply}；\;\texttt{.md}\to\text{References}，\text{其他檔／目錄／URL}\to\text{Resources}；\;\text{路徑}\to\text{repo 根相對（含 .ai-core 段者取 .ai-core/...），repo 外保留絕對}；\;\text{去重}\wedge\text{只追加}（\neg\text{刪改手寫條目；既有無標籤清單照追加無標籤}）；\;\text{scripts 不進卡}；\;\text{RepoKeyLaw：add／set／archive／add-doc 第一參數恆為 Repo}$$

$$\text{共編律}：\text{最小 patch} \wedge \text{寫前比 mtime，已變→重讀再 patch} \wedge \text{保留註解與 4 格縮排} \wedge \text{禁整檔重排（sort 除外）}；\;\text{使用者可隨時手改}；\;\because\text{卡檔是使用者手編看板，AI 只做可回溯的最小寫入}；\;\text{執 }\texttt{hub\_card.py}、\texttt{card\_rank.py}、\text{h18}$$

$$\text{SecretGate}：\text{帳密類鍵值（password｜token｜api\_key｜secret…）}\to\text{拒寫，指向本機密庫檔案（SecretHygiene 單一存放律）}；\;\text{機械閘}=\texttt{h18}\;\text{SecretGate（無 }\texttt{CARDS\_ALLOW}\text{ 逃生口）}$$

> 歷史：舊「AI 唯讀」律（`h18_pre_cards_guard.py`＋`CARDS_ALLOW`）已廢止。

## 九之一、hub 歸屬與卡形（261115 hub-system-unify W2）

$$\text{HubCardsName}:\;\text{使用者 hub}=\texttt{hub-cards-\{hub\}.yaml}；\;\text{系統預設 hub}=\texttt{hub-cards.yaml}（\text{孤兒 task／ACS，}\texttt{hub-ledger sweep-orphans}）；\;\text{舊名}\;\texttt{session-cards-\{hub\}.yaml}\;\text{過渡期雙讀（新檔優先），遷移}=\texttt{hub\_ledger.py migrate-cards --apply}$$

$$\text{CardShapeLaw}:\;card=\{task:0..N,\;acs:0..1\}\wedge|task|+|acs|\ge1；\;\forall t:\;|\{c\mid t\in c\}|\le1\;（\text{跨全部 hub 卡檔，}\texttt{\_archived}\;\text{不計）}；\;\text{機械檢查}=\texttt{hub\_ledger.py lint}$$

有哪些 hub、各自卡檔、中心 ACS、收錄規則＝`hub-ledger`（`sessions/hub-ledger.yaml`）；task／ACS 歸屬＝`hub_ledger.py resolve`（先查使用者 hub 卡檔，查無即系統 hub）。

## 十、δ

$$\delta(\text{hub-cards}) = \text{Card}(L_1 \supset L_2[X\,|\,name\,|\,status] \supset L_3[\text{Key:Value}]) + A\,|\,B \equiv \text{blocked-by}(B) + \text{CardArchive}(\text{Task}+\text{ACS},\,\overline{\text{Project}}) + \text{WriteTriggers}(\text{開卡}|\text{補漏}|\text{sort}|\text{archive 移卡}|\text{中心合併}) + \text{共編律} + \text{SecretGate}(\text{h18}) + \text{yaml}(\text{ValueShape} + \text{4 格} + \text{CardRank 各 repo 01 起})$$
