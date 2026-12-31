---
name: sessions-contract
description: "Entity Contract Layer 0：session 實體憲法（schema/SESSIONLIST T1/TurnLaw）。Auto-loaded by session-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [session-create, session-update]
references: [ai-core-contract, "references/hub-acs.formula.md", "references/seat-law.formula.md", "references/host-notes.formula.md", "references/role-tools.formula.md"]
related: [session-archive, session-current, session-link, session-read, session-sort]
type: contract
context-cost: heavy
scope: core
---

# Sessions Contract（session 實體憲法）

## 定義

Layer 0 契約：session 實體（`.ai-core/sessions/{id}/`）的路徑、schema、SESSIONLIST T1、turn、通知與卷軸之唯一憲法；輸入＝各 session-* skill 與 hook 的查詢，輸出＝§一–§二十六律文。

## 規則

$$R_1:\;\text{單一真相}:\;\text{session 結構僅由本檔§與}\;\texttt{aicore\_paths.py}\;\text{定義}；\;\text{∵ 多處各寫即分歧｜執}\;\texttt{aicore\_paths.py}$$
$$R_2:\;\text{錨點不動}:\;\S\text{一–}\S\text{二十六為外部引用錨點，編號不重排，合併舊名見文末對照}；\;\text{∵ 他檔以 §編號引用｜執 自律}$$
$$R_3:\;\text{律文格式}=\text{不變量}+\text{∵}+\text{範圍}+\text{執}；\;\text{案例入}\;\texttt{cases.ndjson}；\;\text{∵ 正文只留可執行律｜執 自律}$$

## 架構

`scripts/`（acs_create／card_merge／chain_guard／hub_*…）、`scripts/hooks`、`references/*.formula.md`（hub-acs／seat-law 等）、`resources/ledgers/cases.ndjson`；hook 讀本檔§、腳本落實律。

## 流程

依 session 生命週期套用：一 PathLaw → 四 TurnLaw → 六 LifecycleLaw → 十一 WriterLaw → 二十二 NotifyLaw → 二十六 ScrollLaw；各步細節見該§。

> 律文格式＝不變量 ＋ ∵（為什麼）＋ 範圍 ＋ 執（hook／腳本 id 或「自律」＝模型自律）。日期、使用者原話、事故、出處編號一律在 `resources/ledgers/cases.ndjson`（一行一事 {law,date,src,quote,why}）。實裝與草案分歧以實裝＋實測為準；被推翻的舊文直接刪，推翻史只記 cases。
> 章節號（§一–§二十六）為外部引用錨點，不重排。合併後的舊律名見文末〈舊名 → 新名〉。

## 一、PathLaw（路徑）

$$\text{SessionDir}=\texttt{.ai-core/sessions/\{session-id\}/}；\;\text{session-id}=\texttt{\{yyMMdd\}-\{slug\}}\;（\text{IdFormatLaw：與 task 目錄名、ACS id 共用；slug 英文 kebab}\le 40，\text{同日撞名加 -2；SSOT＝}\texttt{references/id-format-law.formula.md}）；\;\text{Archive}=\texttt{.ai-core/sessions/archived/\{session-id\}/}\;(archive\neq delete)；\;\text{目錄}=\{SESSION.md\;\text{實體 schema（frontmatter＋摘要）},\;SESSIONLIST.json\;T_1,\;\texttt{turns/}\;\text{turn 內容（依 TurnsDir）}\}$$

$$\text{RuntimeStateLaw}:\ \text{hook、skill、statusline、背景服務}\xrightarrow{\texttt{state\_paths.py}}\{\text{專案},\,\text{帳號},\,\text{共用家目錄}\}；\;\text{現行覆寫及相容讀取順序由入口的解析函式維持，Codex 以工作樹為界}$$

$$\text{StateCleanup}:\ \texttt{state\_cleanup.py [--project <root>]}\to\text{乾跑列來源、目的、保留理由}；\;\text{停寫、存活、座位與宿主可見性未確認}\Rightarrow\text{原址保留}；\;\text{活鎖、活鏈、活監看、首跑、通知去重及歷史帳}\Rightarrow\text{保留}$$

$$\textbf{TurnsDir 雙相容}: split(acs)\Leftrightarrow\exists\;\texttt{turns/develop/}；\;\begin{cases}develop\text{ 側}&=split\;?\;\texttt{turns/develop/}:\texttt{turns/}\\discuss\text{ 側}&=\texttt{turns/discuss[-\{topic\}]/}\;（\text{恆；舊 ACS 亦可新增此子目錄，非遞迴列舉不撞號}）\\\text{信箱來件 }\texttt{*-writer-*}&=split\;?\;\texttt{turns/discuss/}:\texttt{turns/}\\\texttt{*.plain.md}&=\text{與被翻譯檔同級同名（develop 側；視為 discuss 產出）}\end{cases}$$
∵ 舊 ACS 免遷移即可與新佈局共存｜執 `aicore_paths.py`

$$\text{程式 SSOT}=\texttt{.claude/hooks/aicore\_paths.py}\{\texttt{is\_split\_layout()},\,\texttt{turns\_dir(acs\_dir, role, topic)},\,\texttt{inbox\_dir()},\,\texttt{all\_turn\_dirs()}\}；\;\text{新 ACS 由 session-create 建 }\texttt{turns/develop/}\text{、}\texttt{turns/discuss/}$$

$$\text{PurityRule}: develop\;\text{只讀 develop 側}+\text{INBOX.marker 指名的 writer 檔}；\;\neg\,\text{遞迴 Grep }\texttt{turns/}$$
∵ 開發端上下文不被討論端草稿汙染｜執 自律

## 二、FileFrontmatterLaw

> **StrongRef**：What＝SESSION.md frontmatter 必填／選填欄位表／When＝建立或修改 SESSION.md 欄位、判定欄位語意時／**MUST** 讀取 `references/session-schemas.md` §二 套用。

> **related 統一律**：session 的所有跨實體關聯均透過 `related: [[target]]` 管理（雙向），不設 `project`/`task` 等專屬欄位。目標實體類型由路徑辨別（`projects/` / `tasks/` / 等）。session-link 負責寫入雙向連結，前提是目標實體已存在。

> **AI 生成欄位律**：`title`、`tags` 為 AI 在 session-create 時一次性生成，SSOT 在 SESSION.md frontmatter。session-update MetadataUpdate 模式可更新（類比 memory-update ImportanceUpdate）。

## 三、SESSIONLIST.json（T1）

$$\text{SESSIONLIST.json}=T_1\;\text{（per-session turn list）}；\;\text{session-create 初始化、session-update 維護}；\;\text{entry 兩型}=\{index,user,ai\}\;\text{（本地輪）}\mid\{index,writer\_id,path\}\;\text{（跨寫／單邊 turn）}；\;\text{可選鍵}\{ccs,role,model\}\;（model\;\text{由 h3 Stop 取 transcript 末則 assistant 寫入）}；\;user／ai\;\text{路徑依 TurnsDir（新 ACS 為 turns/develop/001-user.md）}$$

> **StrongRef**：What＝SESSIONLIST.json（T1）JSON schema／When＝初始化或寫入 SESSIONLIST.json turn entry 時／**MUST** 讀取 `references/session-schemas.md` §三 套用。

## 四、TurnLaw

$$\text{TurnLaw}: \text{每輪}=\texttt{TurnsDir(role)/\{index:003d\}-user.md}+\texttt{TurnsDir(role)/\{index:003d\}-ai.md}\;（O=\text{user},\,A=\text{ai}，\text{session-read 可 user-only／ai-only／range 過濾}）；\;parent/children=\textbf{純血緣指標}\;（\text{session-create --parent 建空白子 session＋回寫，不複製不截斷；複製式 fork 不實作}）$$
∵ 對應 OTA 且可選擇性載入｜執 `turn-write`

$$\text{NotificationLaw}: \text{非 user prompt}\;(\texttt{origin.kind}\ne human\vee\texttt{promptSource}=system\vee\texttt{<task-notification>}\text{ 前綴：任務通知／排程喚醒／loop tick})\Rightarrow\neg\{n\}\text{-user.md}\wedge\neg\text{占 index}\wedge\neg\text{登 SESSIONLIST}，\text{僅 append }\texttt{notifications.ndjson}\{ts,kind,summary{\le}200,cc\_session\_id\}；\;\text{有實質產出}\to\text{獨立 }\{n\}\text{-ai.md}\;(\{index,ai,created\}\text{ 無 user 鍵，合法})＋\text{INBOX.marker}；\;\text{h3 孤兒閘只檢含 user 鍵且 }kind\notin\{notification,scheduled,system\}\text{ 之 entry}；\;\text{歷史 }\texttt{kind:notification}\text{ -user.md 保留（append-only），讀者一律視為非對話（}\ne\text{ user 意見）}$$
∵ 系統訊息冒充使用者發言會汙染裁決帳｜執 h7／h3

## 五、DomainIndexLaw

$$\text{DomainIndexLaw}: T_1=SESSIONLIST.json；\;T_2=\varnothing\;（\text{全欄位含 parent/children DAG 皆在 frontmatter，腳本遞迴 glob 可重建}）；\;T_3=\texttt{.ai-core/sessions/index.json}\;（\text{derived dump，小寫命名＝非 SSOT 信號；session-sort 按需重建＝ACS ⋈ CCS join 視圖，★ 最新 fable/sonnet CCS 由其推導}）；\;\text{重建}=\text{Glob}(\texttt{sessions/*/SESSION.md},\,\overline{archived/})\to\text{讀 frontmatter}$$

> **StrongRef**：What＝index.json（T3）JSON schema／When＝重建 sessions/index.json 時／**MUST** 讀取 `references/session-schemas.md` §五 套用。

## 六、LifecycleLaw

$$\text{Lifecycle}: \text{session-create}\to active\;（\text{無 pending，建立即 active，類比 M4}）\xrightarrow{\text{session-archive}}archived；\;\underbrace{\texttt{session-mode off}}_{\text{運行態}}\perp\underbrace{concluded}_{\text{語意態}}\perp\underbrace{archived}_{\text{生命週期態}}\;（\text{off}\nRightarrow\text{concluded；concluded 不強制 archive；archive 前不要求 off，狀態檔由 TTL 自清}）$$

## 七、ChildrenWritebackLaw

$$\text{session-create}(parent=P)\to\text{FmUpdate}(P/SESSION.md,\;children\mathrel{+}=[new\text{-}id],\;modified)；\;\sim(parent)\to\text{無回寫}$$

## 八、session-update 模式

$$session\text{-}update=\begin{cases}\textbf{BackfillMissing（預設）}&\to\forall ccs\in claude\_session\_ids\;\text{委派 session-from-id 補缺漏 turn（至最新完整輪）}；\;\text{吃 acs-id 且本 CCS}\notin\text{陣列}\to\text{自動 append 綁定（斷線接回）}\\\text{MetadataUpdate（--meta）}&\to title/tags\;\text{重判}+modified\\\textbf{StatusUpdate}&\to\texttt{concluded}\mid\texttt{active}\;\text{positional（同 task-update）}；\;\texttt{concluded}\text{ 需使用者明確確認，}\texttt{active}\text{ 由 pending turn 存在自動推導}\end{cases}；\;\text{AddTurn}=\text{內部 op（session-mode hook 每輪寫入），非使用者參數}$$

## 九、BindingLaw

$$\text{SESSION.md}\supseteq\{session\_id\;（\text{唯一單值＝PathLaw 定址鍵}）,\;claude\_session\_ids:[\,]\;（\text{N:1 多 CC 續接}）\}；\;\text{寫入}=\begin{cases}\text{session-create／from-current}&\to\text{恆綁當前 CCS；偵測不到不阻斷，留 }[\,]\text{ 並提示}\\\text{update BackfillMissing／session-mode on／from-id}&\to\text{新 CC id}\notin\text{陣列}\to\text{append（去重）}\end{cases}；\;\text{舊 }claude\_session\_id\;(\text{單值})\to\text{讀時正規化 }[v_1]，\text{deprecated 唯讀；顯示}=\text{兩者聯集去重}$$

$$\text{CCS 定址}: \texttt{session-current}\;\text{以 }\texttt{\$CLAUDE\_CODE\_SESSION\_ID}\;\text{為確定源（附 }\exists\,\texttt{dir/\{id\}.jsonl}\text{ sanity check）}\succ\operatorname{argmax}_{mtime}\;（\text{僅 env 缺失之 fallback，恆附警語}）；\;\text{全鏈消費端（session-mode/check/update/create/from-current/find）皆委派 session-current}$$
∵ 多視窗並存時 mtime 會抓到他窗 id｜執 `session-current`

$$\text{Fork 拓樸}: \text{一 CCS 多 ACS（同 CCS 重跑 session-from-* 即建新 ACS，合法；偵測既有綁定只提示）}\oplus\text{一 ACS 多 CCS（session-update／session-mode on \{acs-id\} 自動 append）}\Rightarrow M{:}N；\;\text{「作用中」}=\text{session-mode state file（單值動態）}\perp\text{綁定層（M:N 靜態）}；\;fork\;\neg\text{自動填 parent（}\texttt{--parent}\text{ 恆手動註記）}；\;\text{各 ACS 投影各自獨立（TurnsDir／SESSIONLIST per-ACS，互不去重）}$$
∵ 鏡像語意允許內容重複，不存在跨 ACS 認領｜執 session-from-*、session-mode

## 十、投影（CC jsonl 唯讀）

$$\text{Session}_{AIC}=\text{Projection}(\text{Session}_{CC}^{1..N})\;\text{單向 read-model}；\;\text{SSOT}=\text{CC jsonl}；\;\forall\text{session-* skill}:\neg\text{write(CC jsonl)}\wedge\neg\text{解析內部格式}；\;\text{唯一合法讀者}=\{\text{session-from-md JsonlExtract},\text{session-current},\text{session-find}\}（\text{只讀}）$$
∵ AIC 層可隨時重建，回寫會毀原始層｜執 自律

$$\text{sub-agent}\;\neg\text{投影 ACS}\;（\text{產物走 agents-contract WriteObligation 之 }\texttt{agents/*.md}）；\;\text{唯一例外}=\text{main 顯式 WriteBackDirective 逐次指派（agents-contract §十），寫回限結論摘要＋產物指標}$$

## 十一、WriterLaw

$$\text{TurnFile}\in\{\texttt{\{n:03d\}-user.md}\;\text{人類輸入},\;\texttt{\{n:03d\}-ai.md}\;\text{本 main 回覆／WriteBack},\;\texttt{\{n:03d\}-writer-\{writer\_id\}.md}\;\text{跨 session 寫入（session-send）}\}；\;\text{writer 檔名尾綴＋frontmatter }writer\_id\;\text{雙編碼}；\;writer\_id\in\{\texttt{\{aic-session-id\}},\texttt{main-unbound},\texttt{assistant-\{name\}}\}\;（\text{kebab，可入檔名）}$$

$$\text{AppendOnlyLaw}: \text{寫入恆建新檔}；\neg\{\text{改寫},\text{刪除既有 turn}\}；\;\text{真實順序}=\text{frontmatter }created\text{ 序}$$

$$\text{SingleCounterLaw}: index=\max(\text{SESSIONLIST 全 index}\cup\texttt{all\_turn\_dirs}\text{ 實檔 }\texttt{\{nnn\}-*}\text{ 前綴})+1\;（\text{全 ACS 一條計數線；非 }turn\_count+1；\text{實檔已占用續遞增，絕不覆蓋}）；\;\text{取號＋寫檔＋登記全程持 }\texttt{\{acs\}/.turn-index.lock}\;(\text{flock，h7 user 半步與 turn-write 共用})＋\text{O\_EXCL}；\;turn\_count=\max index；\;\text{歷史撞號不回溯改號}$$
∵ 補位與既有檔撞號會產孤兒 ai 檔｜執 h7、`turn-write`
- **PairLaw**：ai ∧ 同目錄、同作者最新 entry 為未答 user → 沿用該號（一問一答同號），否則取新號。
- **RangeNameLaw**：檔名＝`{a}[-{b}][-{kind}][.plain].md`（b＝合併範圍終點），一律經 `TURN_NAME_RE` 解析、不得反向限制命名；plain＝附屬檔，不占號、不登回覆欄。
- **WriteEntryLaw**：turn 檔唯一寫入口＝`turn-write`；h7 通知輪／h3 孤兒閘提示不顯示下一個可用編號、禁手寫檔名。
- **ResendMergeLaw**：同目錄同作者最新 entry 為未答 user ∧ ≤ 120s ∧ 新訊息以舊文 80\% 開頭 → 沿用同號覆寫，舊文入 `entry.superseded[]`。

$$\text{AuthorLaw}: \text{判定單位}=\text{作者（}entry.ccs=\text{session id 前 8 碼），目錄只是視圖}；\;ccs\leftarrow\{\text{h7 user 半步},\;\text{turn-write：ai 繼承 user 半步（缺才補本窗）、writer 帶本窗},\;\text{缺 --ccs}\to\texttt{\$CLAUDE\_CODE\_SESSION\_ID}\}；\;\text{比對}=\text{相等}\vee\ge8\text{ 碼互為前綴}；\;\{\text{PairLaw},\text{h3 孤兒閘},\text{h3 model 記錄},\text{ResendMergeLaw}\}=\text{同目錄}\wedge\text{作者＝本窗}；\;\text{無 ccs 舊 entry}\to\text{僅同目錄 ccs 種類}\le1\text{ 時退回目錄語意}；\;\text{h3 model 記錄}\neg\text{找最大者蓋章，已有不覆寫}$$
∵ 多討論端交錯寫同目錄時目錄無法區分作者｜執 h3、h7、`turn-write`

$$\text{多討論端讀法}: \text{討論端預設共用 }\texttt{turns/discuss/}\;（\text{交錯寫合法，按 ccs 各歸各}）；\;\text{見編號缺口}\to\text{查 SESSIONLIST 該 index 之 path＋ccs 得所屬目錄／角色；查無＝作廢空號}；\;\text{缺口只是線索，「有無其他討論端」以進場在線列表為準}；\;\text{時間序以 }created\text{ 為準（PairLaw 令編號}\ne\text{嚴格時間序）}；\;\text{topic 目錄全讀＝該條討論全貌}；\;\neg\text{gaps 子命令}$$

## 十二、InboxMarkerLaw

$$\texttt{sessions/\{session\_id\}/INBOX.marker}=\text{append-only 日誌}，\text{一行}=\texttt{\{ISO8601+08:00\}\textbackslash t\{writer\_id\}\textbackslash t\{turn 相對路徑\}}；\;\text{Writer（session-send／跨寫 AddTurn）}\to\text{append 一行（不讀不掃，}\sim\exists\to\text{建檔）}；\;\text{Reader}：\text{offset 檔 }\texttt{.session-check-offset}\;（\text{舊名 }\texttt{.session-go-offset}\text{ 讀時相容}），\text{逐件認領}=\texttt{.inbox-claims.json}，\text{含換窗未完成件與基線後補登件}$$
SESSIONLIST.turns 記 `host`（claude／codex／agy），配對回覆另記 `ai_host`、`ai_ccs`，保留原署名。
∵ offset 制保留歷史且 at-most-once｜執 h3、`session-send`

$$\text{自觸發防護}: \texttt{-ai.md}\;\text{尾綴不觸發執行（WriteBack 只供感知）}\wedge\text{WriteBack 後 offset 推進至含自寫 turn}；\;\text{消費點}=\begin{cases}\text{Stop gate（已接線）}&\texttt{h3\_stop\_gate.py scan\_dirty\_inboxes()}：claude\_session\_ids\ni\text{本 CC 之 dirty}\to\text{exit 2 一次＋Law 5 必放行（交還 conscience 行動軸，非強制阻斷）}\\\text{UserPromptSubmit}&\text{比照 h7，dirty 摘要走 additionalContext（待接線）}\\\text{PostToolUse 節流輪詢}&\text{P2 緩議（9P 讀成本）}\end{cases}$$

$$\text{WriterObligation}: \text{標髒義務在 writer，系統不輪詢檔案系統}；\;\text{只落 turn 檔無 marker 行}=\text{by design 不被撿}；\;\text{手動檔＋手動 append marker}=\text{合規可撿，但屬 internal/debug only（不進教學與決策樹；使用者寫入一律 session-send）}$$

## 十三、PathOnlyChatLaw（T4 對話輸出，單一條）

$$\text{PathOnlyChatLaw}: \underbrace{\texttt{/session-check}\text{ 類}\;\cup\;(\text{session-mode on}\wedge role\in\{develop,discuss\}\wedge\neg\text{HubDirectOut})}_{\text{含 hub／prod 版與 check／send／notify／next 鏈}}\to\text{對話}=\text{動作標頭行＋每行一個指標（格式見 chat-template）}\;（\text{PointerChatLaw；獨佔一行、不縮排、零說明文字}）；\;\text{其餘一切（T1／T2、待裁、提示、錯誤、CwdGuard、決策點）}\to\texttt{turn-write}；\;\neg\text{工具間旁白}、\neg\text{AskUserQuestion（決策改 T1 待裁行）}$$
∵ 既寫 session 又對話輸出＝雙寫，自律必漏；結構性 Gate ≻ 語言 MUST｜執 h3（Stop 擋回）、h7（⟪直出⟫）、`turn-write`；版面 SSOT＝`chat-template`，流程細則＝`references/session-schemas.md` §二十 T4；HubDirectOutLaw → `references/hub-acs.formula.md` §七

標頭、分組與指標格式見 `chat-template` 總表。hook 擋回後依 §二十 T4，只列新增的結果。

例外（皆屬本條）：
- **HubChatMode**：正式中心討論端以 `/session-hub-chat` 進場＝聊天模式，整窗直接對話回覆、不寫 ai turn、不響鈴，h3 逐輪寫進聊天卡；`/session-hub-discuss` 重進即切回（SSOT＝session-hub-chat）。
- **DirectStickyLaw**：預設路徑式；直出只依 h7 注入的 ⟪直出⟫（指令點名／連續追問同議題／卷軸沒出現＝機械判定），討論端禁自行判急。**FollowUpStickyLaw**：起黏後相鄰兩輪 ≤ 20 分一律保持；明確換議題、閒置逾 20 分、說不用直出才清除。
- **ShortDirectLaw**：無 ⟪直出⟫ 但答案約 ≤ 300 字 ∧ 無待裁 ∧ 不送開發端 → 對話完整直答，不只回指標；聊天模式不適用。
- **ChatRecordLaw**：role ∈ {discuss, solo} 本輪直接回在對話的文字（去掉 T4 指標後仍有實質）∧ 本輪 user 半步未配 ai → h3 收工逐字 `turn-write` 成本輪 ai turn（不響鈴）→ scroll sync；develop 不收（T1 恆寫檔）。
- **WriteQueueLaw**：卷軸延後寫入的最終結果（`scroll drain --report` 的 line 或 h7 ⟪scroll-write⟫）對話照轉一行。

$$\text{RepoRelPathLaw}: \text{審核物路徑}\to\text{hub-scroll-ledger Feed}；\;\text{其餘路徑（對話、T1 Q 行、plain 內文與 source）}\to\text{repo 根相對路徑（一般為 }\texttt{.ai-core/...}）；\;\text{repo 外}\to\text{絕對（}\texttt{\textasciitilde}\text{ 可縮寫）}；\;\text{跨 repo}\to\texttt{\{repo\}:\{相對路徑\}}；\;\text{對話指標行依 PathOnlyChatLaw}$$

$$\text{投影邊界}: \text{AIC 投影}=\text{顯式行為（session-create/update/send/check 觸發）}\ne\text{自動全錄}；\;\text{一般對話不自動進 TurnsDir，「事後補齊」＝事後補記非後台錄製}$$

$$\text{ModeWindowLaw}: \texttt{session-mode on}\;\text{開「持續同步視窗」，窗內每輪自動一次 turn 寫入（內部 AddTurn op）；視窗本身仍是一次顯式觸發}；\;\text{必要條件}=\{\text{可查詢（}\texttt{/session-mode status}\mid\texttt{/session-current}\text{）},\;\text{可撤銷（}\texttt{/session-mode off}\text{）},\;\text{有界（TTL 保底）}\}；\;\text{移除其一（如預設開啟、無 TTL）}=\text{新裁決，不得援引本條為前例}$$
∵ 不存在無限期潛伏的隱藏錄製｜執 `session-mode`、h7

$$\text{ModeWindowLaw 例外}: \text{ZeroReplyGate 只管對話輸出通道}；\;\forall\text{實體寫入（note-create｜task-run 產物｜event-create…）照常落地}；\;\text{該輪 ai turn 依 §二十 T1／T2 模板，Q 行附實體路徑}$$

## 十四、EntryLaw

$$\text{入口}=\text{事後補齊（兜底，BackfillMissing 承接）}+\text{tmp 檔傳入（append as user turn）}+\text{檔案參數（}\texttt{/session-check \{file\_path\}}）；\;\text{手動直寫（直寫 session 末尾）}=\text{internal/debug only}\to\text{P2 緩議}；\;\text{解禁}\Leftarrow\text{WriterLaw 穩定}\wedge\text{writer 身分過濾驗證可靠（已驗 -ai.md 濾網＋offset 推進，多寫者交錯待 P2）}$$

## 十五、（空號：多層 turn formula 已廢止）

$$\text{多層 turn formula}\xrightarrow{\text{superseded}}\text{FOS 壓縮真理（對話隨時可丟：正本在檔＋換窗自動交接包）}；\;\neg\text{新產 turn formula／多層壓縮檔}；\;\text{原條文在 references/archived/}$$

## 十六、SendFidelityLaw

$$\text{session-send Message}=\text{args 原文轉寄（verbatim）}；\;\neg\text{寄件端先執行再寄結果}；\;\text{執行權在消費端（session-check）}$$
∵ 訊息語意保真＝匯流排可信度前提｜執 `session-send`

## 十七、ContentScopeLaw

$$\text{ACS turn}=\text{user 原文}+\text{AI 回覆 text（結論與依據，含說明）}；\;\neg\{\text{tool 參數},\text{工具原始輸出},\text{重試軌跡}\}；\;\text{判準}=\text{收結論與依據、不收執行軌跡（引用關鍵數據合法；貼原始 stdout／參數違規）}；\;\text{查軌跡}\to\text{CCS jsonl}$$
∵ ACS 是語意層，此界即其成立條件（JsonlExtract 現行過濾為實作先例）｜執 JsonlExtract、自律

## 十八、CardLaw

$$\text{SessionCards}=\texttt{\textasciitilde/.ai-core/sessions/}\oplus\{\text{使用者中心}:\texttt{hub-cards-\{中心名\}.yaml},\text{系統中心}:\texttt{hub-cards.yaml}\}；\;\text{舊 }\texttt{session-cards.yaml}\text{ 與 }\texttt{hub-cards.md}\text{ 已廢}；\;\texttt{hub: true}\to\text{依 HubIdLaw 查帳本，遷移時再查既有綁定，皆無取 personal}；\;\text{依 repo 分組；判不出中心}\to\text{聚合讀全部；非 ACS 實體，不進 T1/T3}$$

$$\text{CardSchema}: \text{卡}=\text{卡名}(A[|B])+\{\text{Task},\text{Project},\text{Skill},\text{References},\text{ACS},\ldots\}_{\text{開放}}；\;\text{不變式}=\text{Task}\vee\text{ACS}\ge1；\;A|B\equiv\text{blocked-by}(B)；\;\text{CardFields}^{+}=\{\texttt{Scroll: .ai-core/sessions/\{acs\}/SCROLL.md},\texttt{Takeover: true}\}；\;\text{檔頂 }\texttt{\_takeover: all}\Rightarrow\text{全接管（新卡自動）}，\text{接管永久直到撤管}；\;\text{欄序}=\ldots\prec Takeover\prec Scroll\prec ACS\;（Scroll\text{ 恆 repo 根相對，全路徑自動改相對；既有卡 }\texttt{cards normalize --apply}）；\;\text{寫卡定檔}=\texttt{--cards-hub}\succ\text{repo@中心}\succ\text{卡所在檔}\succ\text{新卡：repo 唯一所在檔，多檔須指定}$$

> **StrongRef**：What＝卡片三層格式／X 模型碼／status／`A | B` 阻塞／yaml 寫法／L3 鍵／CardArchive／WriteTriggers／共編律／SecretGate／CardRank／When＝解析、引用或寫入 hub-cards-{中心名}.yaml 或系統 hub-cards.yaml 時／**MUST** 讀取 `references/hub-cards.formula.md`。

## 十九、RoleLaw（接力角色）

$$\text{Relay}=develop\;(\text{唯一})\perp discuss\;(\ge1)\;|\;\text{同一 ACS}；\;\text{入口}=\texttt{/session-develop}\mid\texttt{/session-discuss}\mid\texttt{/session-next}\;；\;\text{SeatLaw（8 座＋SeatModelLaw 薄殼}\succ\text{單卡}\succ\text{人格}\succ\text{全域}\succ\text{程式預設）}\to\texttt{references/seat-law.formula.md}；\;\text{送件形狀}：W_{discuss}=\underbrace{Q}_{\texttt{>}\text{ 原話逐字}}\oplus\underbrace{R}_{\texttt{\#\# 我和使用者討論如下（參考）}}，R=\underbrace{R_{said}}_{\texttt{\#\#\# 原話明確要的}}\oplus\underbrace{R_{read}}_{\texttt{\#\#\# 我的解讀（未驗證）}，\text{必寫}}\prec Q，Q\ni\{\text{大範圍},\text{不可逆}\}\to R\ni\text{窄解}\wedge\text{寬解}，rec=\text{窄解}，\text{寬解}\Leftarrow Q\text{ 明說}，\text{hook 提示}\notin R，\{\text{做法},\text{根因},\text{調研},\text{派工}\}\subset develop；\;\texttt{relay\_role\_gate.py}\;（\text{本窗 }role{=}discuss\text{ 恆適用}）：\ell\notin Q\cup R\cup\text{框架}\vee(\ell\notin Q\wedge\text{祈使})\vee\text{缺兩欄／窄寬解}\vee\text{hook 提示入 R}\Rightarrow\text{拒寫}；\;\text{讀取端}：develop\;\text{收件}\to\text{交辦}=Q，R\ni\{\text{判讀},\text{做法},\text{事實宣稱}\}=\text{未驗證參考（用前自查）}，\neg Q\text{ 明說}\to\text{窄解}；\;\text{回報使用者：做大範圍}\vee\text{不可逆}\to\text{明寫「開發端把你的話做成 X」}，\neg\text{包裝成進展}；\;\text{轉送子卡}=Q\oplus\text{自查事實}，\neg R\text{ 原句}（\texttt{develop-enter}\;relay\_reader\;\text{提示}；\texttt{send}\;\text{含來源卡討論端 R 子句}\to\text{RelayEcho 警告不擋，只抓逐字}）$$

$$\text{易主}: develop\_ccs=\text{最後下 /session-develop 者（單值）}；\neg\text{鎖}\wedge\neg\texttt{--reset}\wedge\neg\texttt{--assign}；\;acs\text{ 後自由文字＝指派備註}；\;\text{DemoteCond}=state.role{=}develop\wedge develop\_ccs\ne self\;(\text{含 null})\to\text{h7 每輪（含通知輪）注入禁令，舊開發端降為讀者}$$

$$\text{討論端}: discuss\_ccs:[\,]，discuss\_ccs\cap claude\_session\_ids=\emptyset\;（\text{防 BackfillMissing 誤補}）；\;\text{進場}=\texttt{session\_views.py discuss-enter \{acs\} [topic] --apply}\;（\text{去重 append＋}discuss\_last\leftarrow self＋\text{mode persistent}）；\;\text{重進＝登記（}\neg\text{獨佔、}\neg\text{租約、}\neg\text{降級他窗，討論端無 DemoteCond）}；\;topic\in\texttt{\textasciicircum[a-z0-9][a-z0-9-]\{0,39\}\$}\;(\text{違反 ABORT})，\text{存在即入、不存在即建，落 }\texttt{discuss-\{topic\}}，\neg\texttt{--new}/\texttt{--name}；\;\text{回報在線 N 個（含自己），}N\ge2\to\text{提示}；\;discuss\_ccs\;\text{只增不減，例外}=\texttt{mode-off}\text{ 本窗退出}$$

$$\text{ModePersistLaw}: \text{經 /session-develop、/session-discuss 進場}\to state.persistent{=}true\;(\neg TTL)；\;\text{h7 每輪核對 }\{\text{本窗仍登記},\;\text{status=active},\;\text{SESSION.md 仍在 sessions/}\}，\text{任一不成立}\to\text{刪 state＋一次性提示}；\;\text{手動 /session-mode on}\to\text{滑動 2h}；\;\text{h3 Stop GC 他窗殘留（24h 節流）}$$
∵ 舊窗 resume／被接手／已收尾後不再誤寫｜執 h7、h3

$$\text{推翻他卡規則}: \text{改動}\in\{\text{刪除},\text{反向},\text{降級}\}\;\text{共用 skill／contract 的規則段 }r\wedge\text{最近落地者}(r)=\text{他卡（}\texttt{git log -L}\text{／未 commit diff 的日期·ACS·turn 標記可辨）}\to\text{①T1 列 }\texttt{⊢ 推翻 \{卡\} 的 \{規則\}：\{理由\}}\wedge\text{②}\texttt{session-send \{原卡 ACS\}}\text{ 一則（離線只落檔）}；\;\text{純擴充不在此限；異議以使用者裁定為準}$$
∵ 他卡規則被靜默拿掉時原卡無從得知｜執 自律

| skill | develop | discuss |
|---|---|---|
| session-check | ✓ | ✗ |
| session-next | ✓ | ✓（僅 commit 本端異動） |
| text-to-template plain | ✗ | ✓ |
| session-send | ✓ | ✓ |

$$\text{模型}: config\;develop{:}[opus]\;（\text{fable 停用，最高 opus}）,\;discuss{:}[sonnet]，list[0]=\text{預設}；\;\text{h7 偵測不符}\to\text{提示 }\texttt{/model}\;（\neg\text{自動切）}$$

$$\text{收尾}: session\text{-}next\supset\text{AutoChain}\{git\text{-}commit,task\text{-}next\}\to develop\_ccs\leftarrow null\to\text{mode off}\to\text{Status}=N；\;\text{本輪走完}\wedge ctx\ge\theta\to\text{自動 next}$$

$$\text{DevRefuseLaw}: \forall src\in\{hub,discuss,relay,sub\}:\;\text{要求改／重渲 }v\wedge\text{frozen}(v)\to\text{開發端拒絕＋T1 回報}；\;\text{跨片規則修正名單}\xrightarrow{\texttt{publish\_freeze.py filter}}\setminus\text{凍結}\;（\text{SSOT}=\texttt{videos-contract/references/published-freeze-law.formula.md}）$$
∵ 已公開片凍結，任何來源的要求都不能繞過｜執 `publish_freeze.py`、自律

## 二十、ReplyTemplateLaw

$$\text{Layer}(x)=\begin{cases}\text{內部（ai turn、send、agent log、.ai-core 資料）}&\to\text{formula}\\\text{面向使用者（plain、手冊）}&\to\text{NL，模板渲染}\end{cases}；\;\text{MECE}: T1=\text{事實＋裁決},T2=\text{只翻譯 T1＋背景},T3=\text{使用者原話逐字},T4=\text{動作標頭＋逐行 scroll 指標（§十三）}$$

$$\text{Pareto}: \text{留}\Leftrightarrow\text{改變讀者下一動作}\vee\text{定位證據}\vee\text{記錄裁決}；\;\text{刪}=\{\text{預告/旁白},\text{客套},\text{同事實二現},\text{空標題},\text{不需你做的步驟}\}；\;\text{重述提問只在 T1 刪，T2 必帶背景}；\;\text{守恆律}：T2\supseteq T1\text{ 全部事實＋必要背景}，\neg\{\text{只寫編號／條號代稱},\text{以名稱解釋名稱},\text{路徑集中文末}\}；\;\text{T2 渲染}=\text{md 友善（分節／清單／表格／粗體／限定標記），細則 SSOT}=\texttt{plain-flow.formula.md}\;\text{「T2 恆為 md 渲染友善」}$$

$$\text{AskedOnceLaw}: \text{NeverFree 優先（references/never-free.formula.md）}；\;\text{使用者已對該危險動作本身明確吩咐}\to\neg\text{再問}；\;\text{其餘已吩咐的事直接做完回報}；\;\text{同則回覆分列待問與已吩咐事項}，\neg\text{綁成「回 X 我就全做」}$$

$$\text{DecisionContextLaw}: \forall\{\text{面向使用者之引用（編號 C/D/Q/item/§/turn、代號、他檔術語）},\;\vdash\text{待裁},\;\text{討論端回覆／裁決表},\;\text{解釋題}\}\to\text{同處自帶白話}：\begin{cases}\text{讀者}&\text{不熟現況、沒讀他檔／前幾輪；附「是什麼＋為何與你有關」，編號只當索引置後}\\\text{待裁}&\text{MUST 帶背景（原本怎樣、為何現在要你決定）＋各選項後果；只列「是否同意」或只給編號＝違規}\\\text{解釋題}&\text{「為什麼／是什麼／誰在做」答 MUST 含 \{原本做什麼, 現在誰做, 差在哪\}，缺一＝未解釋}\end{cases}；\;\text{自檢}=\text{拿掉他檔只看這行能否讀懂／回答}；\;\text{範圍}=T1\text{ Q 行與}\vdash\text{待裁}/\vdash\text{你}\cup T2\text{ 全文（T1 漏附由 T2 回原檔補）}\cup\text{討論端自答}\cup T3\text{ 補充行}$$
∵ 使用者時間有限、不會去翻他檔｜執 自律

$$\text{DecisionLedgerLaw}: T1\vdash\text{待裁 帶 }D\{turn\}.\{k\}\;[\#routine|\#arch|\#value]\to T2\text{ 原樣保留}\to T3\;\texttt{+ verdict: D..=accept|silent|modify|reject|clarify|censored}\;（\text{討論端標}）；\;\text{帳}=\text{turn 衍生物 }\texttt{scripts/decision\_ledger.py build|stats|mine}\;（\text{每次現算、不落檔；已裁判定委派 session\_views.verdict\_pairs／decided\_ids，不另寫第四份}）；\;\text{未標註之未反對推定}=unverified\;\text{不計分}；\;\text{Hit}_{strict|lenient|explicit}\text{ 並列，SilentShare}>20\%\to\text{抽樣確認}；\;\text{三引擎拆分}\Leftarrow\text{計分項}\ge100；\;\text{ZeroPadLaw}：\text{D 編號比對一律 }\texttt{did\_canon}\;(D005.2\equiv D5.2)$$
- **PointerLaw**：待裁只寫在原 turn、沿用原編號；¬「⊢ 待裁延續」（t1_lint 拒）；**CarryoverGuard**：⊢ 待裁 D{n}.{k} 而 {n}-ai.md 已存在 → 拒寫；仍未回者只在 ⊢ 你列對照「D264.1 → 看 turn 264」，`turn-write` 自動補該 turn 所在 plain 路徑；T2 對照不產 D 塊、不新編號；ReaskGuard 不檢查對照行，silent／clarify 不算已裁；`SESSION_ALLOW_REASK=1` 強制。
- **AutoDecideLaw**：註冊表 `~/.ai-core/personas/{user}/ledgers/autodecide.ndjson`（{user}＝使用者人格，路徑由 `persona_paths.config_path` 解析；只追加 add／activate／revoke／promote／demote／nominate，每列記 source）；Tier 0＝memory 中使用者明說免問之律（source＝memory 路徑）；Tier 1＝類別鍵（動作×對象×可逆性，非提問者標籤）出現 ≥ 5 ∧ n ≥ 8 ∧ Wilson_{95} ≥ 0.75 ∧ 近 5 筆無 modify／reject ∧ 30 天無推翻 → `mine --nominate` 只記 nominate，promote 只認使用者顯式 verdict；兜底類（取捨／其他）永不提名；NeverFree＝`references/never-free.formula.md` 單一 SSOT（含價值／審美），恆排除。接線＝`turn_write` develop T1 於 ReaskGuard 後：⊢ 待裁 ∧ 命中 active Tier 0 ∧（¬NeverFree ∨ 所中 NF ⊆ nf_exempt）→ `⊢ 自決 {D} [類別] 題 → 採 rec：…（依 A0xx；不同意回「{D} 推翻」）`＋尾段「自決帳：n 筆」＋使用者層 `autodecide-log.ndjson`；writer「{D} 推翻」→ reject ∧ 該規則 demote ∧ 帳記 overturn（冪等）；讀取失敗 → 原樣問；`SESSION_NO_AUTODECIDE=1` 停用。∵ 免問必經帳本與統計門檻，寧問勿自決。
- **FosLedgerSync**：`develop-close` 落 T1 後（乾跑只列 planned）：⊢ 待裁 D{n}.{k} [#arch|#value] ∧ 同意（verdict 非否定 ∨ writer `> D… y`；clarify／silent 不算；略過 writer-callback）∧ 裁決在近 3 個 develop T1 內 ∧ 本輪 T1 引用路徑／commit 檔 ∈ FOS 包 includes／hook_includes → `fos_version.add_once(slug, minor, 理由, source={acs}/D)`（同 source 不重記）；輸出 `version_ledger`；只在 `FOS_SSOT_ROOT` 開發機生效，錯誤不擋收尾；腳本＝`scripts/fos_ledger_sync.py`。

$$\text{commit 不入待裁}: \text{commit 時機}\notin\vdash\text{待裁}；\;\text{commit 恆交 session-next AutoChain（}ctx\ge\theta\text{ 收尾}\to git\text{-}commit\text{ 分批自動 commit）}\mid\text{使用者主動要求才提前}；\;git\text{-}commit\text{ 任何時點皆安全（DedupFilter 只收本 session 異動、不在 main 提交）}$$

$$\text{SkillChangeConsentLaw}: \text{對象}\in\{\text{skill／contract／hooks／CLAUDE.md／settings}\}\wedge\text{級}\in\{L1,L2\}\;（\texttt{session-next/references/self-improve.formula.md}）\to\text{只認顯式 y／accept}；\;\text{Silence}\Rightarrow\text{Consent 於此不適用}；\;\text{未回}\to\text{維持 ⏸、下輪 T1 照列}；\;L0\text{ 自動套用不在此限（可 revert、只動措辭）}$$
∵ 改 skill 是重大事項，不回不能當同意｜執 自律

$$\text{T1LintLaw}: \texttt{turn-write}／\texttt{develop-close}\text{ 寫 develop ai turn 前跑 }\texttt{t1\_lint}：\{\text{首行 }⟨develop|\{model\}|\{ccs8\}⟩\text{（沒寫→腳本自動補，寫錯→退回）},\;\ge1\text{ 行 }Q\{i\}\mid\vdash,\;\neg\#\text{ 章節}\}\text{ 任一不符}\to\textbf{拒寫}（\neg\text{取號、}\neg\text{落檔，錯誤附格式}）；\;\text{只驗骨架不驗字數；長說明}\to\text{references 檔＋Q 行附路徑}；\;\because\text{骨架不合的 T1 下游（plain 轉譯、卷軸、裁決帳）解析不到，寫前拒比落檔後修便宜}$$

> **StrongRef**：What＝T1–T4 回覆的版面與流程細則／When＝產出開發端 ai turn／討論端 plain／session-send／對話輸出時／**MUST** 讀取對應模板（`turn-template`／`plain-template`／`send-template`／`chat-template`，中心用 `hub-` 版）套用；落檔閘與流程細則查 `references/session-schemas.md` §二十。

$$\text{IterationModeLaw}: \texttt{iteration: eternal|converge|static}\;（\text{frontmatter，缺}=static，\text{僅分類}）\to\neg\text{每輪主動徵詢（}\texttt{h21}\text{ 已封存）}\to\text{Apply}：\text{使用者提修改}\to\text{skills-contract IterateFirstLaw 當場 update→audit→套用→判效}；\;\text{AI 執行中發現該改}\to\text{T1 自然建議（M}_1\text{.Recommend）}；\;\text{泛訊號}\to\text{session-next SelfImprove 三級制}\vee\text{同鍵}\ge2；\;\text{通用範式}\to operator\text{-}rsi\;(\text{抄送})；\;\text{另一軸 }\texttt{work\_mode: iterate|review|observe}\;（\text{迭代式＝先斬後奏｜審核式＝先審後做｜觀察中＝第 3 次升級；WorkModeLaw，SSOT}=\texttt{ai-core-contract/references/work-mode.formula.md}）$$

$$\text{迭代}=\text{EternalSkill（調用→回饋→skill-update→skill-audit→再驗收）}\oplus\text{EternalTemplate（產出→格式回饋→改本節→audit）}\oplus\text{IterativeSkill（discuss 提議→develop skill-update→audit→執行→驗效）}；\;\text{收尾 Candidates（session-next Step 2.5）}=\text{Harvest}\to\{L0\text{ 自動},L1\text{ 一次 y},L2\text{ human gate}\}\to\text{T1 表（SSOT}=\texttt{session-next/references/self-improve.formula.md}）；\;S_1(T1\text{–}T4)\to S_2(\text{TemplateLaw 全產物})\to S_3(ai\;turn\;\text{formula-only})$$

## 二十一、BudgetLaw（門檻與 ctx 來源）

$$\theta=20\%\;（\text{存 }tokens{:}200000,\,pct{:}20；\neg normal/high，\texttt{--complexity}\text{ 相容無效}）；\;\text{豁免}=\texttt{develop-enter --budget off|N|clear}\to\texttt{\textasciitilde/.claude/state/budget-\{session\_id\}.json}\;(\text{只本窗；off}\to\theta{=}null)；\;\text{SSOT}=\texttt{.ai-core/personas/fos/ledgers/session.json}\prec\texttt{session.local.json}\prec\text{專案層同名兩檔}\;(\text{後者蓋前者、逐鍵深合併；ConfigLayerLaw})$$

$$\text{Schema}(\texttt{session.json})=\{roles.\{develop,discuss\}.\{models[\,],effort?\},\,ctx\_threshold.\{role\}.\{tokens,pct\},\,ctx\_stale\_seconds,\,model\_letter\{haiku{:}H,sonnet{:}S,opus{:}O,fable{:}F\},\,spawn.\{permission\_flag,color.\{role\}\},\,relay.max\_auto\}；\;\text{讀}=\texttt{aicore\_paths.load\_session\_config()}；\;\text{ctx}=\texttt{\textasciitilde/.claude/state/ctx-\{session\_id\}.json}\{session\_id,used\_percentage,model,ts\}\;（\text{statusline 寫，h3／task-next 讀}）；\;\text{缺檔}\vee now-ts>ctx\_stale\_seconds{=}600\to\text{不自動收尾、提示一行}；\;\text{statusline 寫失敗不影響顯示}$$

$$\text{RelayCapLaw}: gen=\text{同 ACS 自最近使用者 writer 起連續自動接續代數}；\;cap=\texttt{relay.max\_auto}\;(\text{L0}=5；0=\text{關})；\;\text{Reset}\Leftarrow\exists\text{更新的使用者 writer}\;(writer\notin\{relay\}\cup callback\text{-}*，\text{含 writer-main、中心轉辦、session-reply})；\;goal=\varnothing\wedge gen\ge cap\to\text{SelfExtendLaw}；\;\text{Stop}\Leftarrow own=\varnothing\wedge\text{TASKLIST 完成數未增}\;(\text{中心另認新收回報；皆無從比對}\to\neg\text{斷})\to\neg spawn\wedge T1\;\text{寫明卡在哪（}\neg\text{問使用者續不續）}；\;\text{狀態}=\texttt{\{acs\}/RELAY.json}\{anchor,gen,cap,history[\le20]\{gen,ts,turn,ccs,heads,done,items\}\}；\;\text{查}=\texttt{session\_views.py relay-plan \{acs\} [--repo D]}\to\{allow,reason\in\{ok,wait,cap,budget\text{-}exhausted,no\_progress,goal\text{-}state,off\},gen,next\_gen,cap\}$$
∵ 無人看管的自動接續必須有上限與無進展斷路｜執 `session_views.py relay-plan`
- **OwnCommitLaw**：own＝上一代 heads..HEAD 中被本代 T1 提到或 `--commit` 申報者（多窗共用 repo，他窗 commit ≠ 本鏈進展）；預設 repo＝本窗專案根 ∪ ACS 所在 repo（.ai-core symlink 取實體）。
- **SelfExtendLaw**：中心卡 ∨ goal＝∅ → 次數用完由開發端自決，不開待裁：有進展 → 自行加開 1 代，中心卡有目標時把理由記進中心帳本（每代重看）；額度已滿／管法為省著用且會提早用完／卡已停住／紅燈 → 登記停住到重置時刻，到期自動叫中心通知續做；連續 3 代自行加開而完成項沒動，或次數用完又判無進展 → 停，中心卡有目標時附原因回報。執 `sv_extend.py`（relay-plan 輸出 `extend{verdict,why,until?}`）。
- **GoalBudgetLaw**：`RELAY.json goal` ≠ ∅ → cap＝estimate＋granted，N 不受預設 5 次限制。一般卡由中心開發端核定 N，尚無估次的新目標可先用 T1 `+ goal-budget: N` 初估，缺＝relay.max_auto。追加、換題、新交辦均不重置額度。最後一窗未達標 → `budget-exhausted`，停止續開，通報中心一次（失敗可重送），由中心開發端決定 grant 並推播續做或 closed-incomplete，不必問使用者。**GoalFreshGate**：goal ≠ ∅ ⇒ goal_turn ≥ 最新使用者 writer turn，違反 → `develop-close` 寫 turn 前擋，T1 補 `+ goal: {新目標}｜追加 {子目標}｜維持｜清空（達成）`；`develop-enter` 輸出 goal{stale,hint,state,budget}；手動 `relay-goal {acs} [--set｜--keep｜--clear｜--grant N] [--budget N] --apply`。**GoalLedgerLaw／GoalMountLaw／GoalEndLaw／MonitorMirror**：中心帳本 `hub-monitor-{hub}.json`＝執行目標狀態正本，細則＝`references/goal-ledger.formula.md`；排除一條做法或換做法 → T1 `+ climb: 排除 …｜換做法 …`（monitor-contract climb-law）。
- **IntakeLaw**：接續正本＝TASKLIST items（`develop-enter` → `tasklist.open[]`）；本輪有交辦（單條也算；監督催問與「執行目標建議」行不算）∧ TASKLIST 缺本輪任一 `{來源ACS}/{輪號}/W{項序}`（見 `intake.files[].intake_src`）∧ 草稿無 `+ intake: 免（理由）` → `develop-close` 拒寫（IntakeGate，與 GoalFreshGate 同站；SSOT＝`sv_intake.py`）。交辦來源存 item 的 `intake_src` 清單，一項可登記多條；裁決／待辦單位綁定用 `src`，舊 `src` 的 W 鍵仍視為已登記。已在既有 item 或無需登記可附理由豁免。
- **RoleEntryLaw**：`develop-enter` 讀本次 unread 的 `>` 原話 → 明寫 `/task-run -w|-a|-r X` 列出該 role 的 SKILL.md 路徑、沒寫而是動詞指令則建議一支（小改動可不用）；一行前置於 `next`，不帶 role 內文，沒對到輸出不變（SSOT＝`sv_role_entry.py`）。∵ role 多半關閉自動載入，交辦走檔案不會展開成斜線指令。
- **RelayContinueLaw**：超門檻交棒 ∧ ∃ 免裁未完成項 ∧ allow → `relay-mark {acs} --items-file F [--ref 上一代 T1／交接包] --apply` → `{n}-writer-relay.md` 進 INBOX（gen+1）→ SelfSpawnLaw 自開下一代；免裁判準：不可逆 ∨ 對外可見 ∨ 與既有裁決衝突 ∨ 設計 A/B → 不列；清單空 ∨ 引用未裁 D → refused；relay ¬使用者介入、¬裁決來源（ReaskGuard／DecidedNoRelist）、¬卷軸使用者單位、¬notify「最近交辦者」、¬plain；T1 一行 `⊢ 接續 R{g}/{cap}：{摘要}`（plain 渲染成一行，非可回覆單位）；session-next Step 2.1 ContinueMark 先於 T1；H3-INBOX 不因 writer-relay 擋收工。

---

## 二十二、NotifyLaw（通知，單一條）

$$\text{NotifyLaw}: \text{內容恆走檔（session-send}\to\text{INBOX.marker）}；\;\text{SendMessage}=\text{門鈴，只送「請 /session-check \{acs\}」（往開發端）｜「請 /text-to-template plain \{acs\}」（往討論端）}；\;\text{響鈴唯一定義點}=\texttt{session-notify}；\;\text{session-discuss／develop(Step 9)／next(Step 7) 一律 chain，不得內嵌}$$
∵ 門鈴不載內容才不汙染對端上下文｜執 `session_views.py`{`send`,`notify-run`,`notify-flag`,`notify-plan`,`notify-record`,`notify-verify`}；SendMessage／ListAgents 由 session-notify 正文（模型）執行

$$\text{PushDefaultLaw}: send=\begin{cases}\emptyset\;\text{或}\;\texttt{--notify}&\to\text{響鈴（}\forall role,\forall\text{ACS，中心／一般同）}\\\texttt{--hold "\{理由\}"}&\to\text{AI 判定暫緩（話未說完、說先別動、同輪尚有下一段）只投遞＋回覆提示}\\\texttt{--no-notify}&\to\text{不響}\end{cases}；\;\texttt{--ring/--no-ring}=\text{deprecated 別名}；\;\text{RingLedger}：\texttt{send}／\texttt{turn-write --kind writer --apply}\to\texttt{.claude/state/ring-pending-\{ccs\}.json}\{acs,audit,ts,held\}\to\text{h3 H3-RINGDEFAULT 收工驗未 hold 者有入帳後 notify 紀錄，缺}\to\text{擋一次（Law 5 第二次放行）}$$
- **RingIntentLaw**（補強「使用者明說仍未響」）：使用者親手打字（引用 `…`／> 行不算；先剔除 ACS id（含 repo: 前綴）、路徑、檔名、kebab 識別字，英文詞前後不得緊鄰 - _ . / :）含 {廣播, 推播, 喚醒, 叫醒, 響鈴, 敲門, 叫他, 請他, 立刻／馬上執行, 通知開發／討論端, call, ping, wake} → h7 立旗 → h3 查 `{acs}/.notify-audit.ndjson` 有立旗後對端紀錄，無 → H3-RINGINTENT 擋一次（Law 5 放行）。
- **MultiAcsLaw**：t₁,t₂,..（逗號、可帶 `repo:`、去重保序）→ `send`（逐 ACS 寫檔＋callback 註冊＋響鈴）｜`notify-run`｜`turn-write --kind writer`；各自 Dedup／`.notify.lock`／稽核；stdout＝單一 JSON 陣列；本次新開窗 ≤ spawn.max_parallel（超出只投遞並註明，resume 不計）；result＝待送鈴者由模型逐筆 SendMessage。

$$\text{Target}_{ccs}=SESSION.md.\{develop\_ccs\mid discuss\_ccs\}；\;\text{DiscussTarget}=\text{①最近 writer entry.ccs（最近交辦者）}\succ\text{②}discuss\_last\succ\text{③}discuss\_ccs\text{ 新到舊，取首位在線，全離線才 spawn}；\;Live=ccs\in\text{ListAgents}；\;Full=ctx(ccs).used\ge\theta(r)\;(stale\to\neg Full)$$

$$\text{Action}=\begin{cases}\text{自動接續、退役或開發端換窗前未通過回合保護}&\to\text{保留原窗，記錄原因}\\\text{Dedup 命中（10 min，}\texttt{.claude/state/notify-\{acs\}-\{r\}.json}\{ts,inbox\_max,retried\}\text{，鍵含目標，上一鈴未消費）}&\to\text{略過}\\Live\wedge\neg Full&\to\text{SendMessage(門鈴句, notify\_when\_idle=true)}\\\neg Live\wedge\text{可接續（背景 job done／blocked、未標 N／O、最後 ctx}<\theta）&\to resume\;(\text{ResumeLaw})\\\neg Live\;\text{其餘}&\to\text{spawn}(r)\;(\texttt{/session-\{r\} \{acs\}})\text{＋退役同角色離線舊端（開發 N／討論 O）}\\Live\wedge Full\;\vee\;\text{目標}\ni\{N,O,A\}&\to\text{spawn}(r)\wedge\text{舊端 status-set }develop{\mapsto}N\mid discuss{\mapsto}O\;(\text{WakeLaw，Full 依對端特例門檻；同 ACS 雙向與跨 ACS 同})\end{cases}；\;\texttt{notify-run}\text{ 全程持 }\texttt{\{acs\}/.notify.lock}\text{ 非阻塞 flock，取不到}\to skip$$
∵ 防並行 notify 重複 spawn、滿額端不再接活｜細則 SSOT＝`session-notify`
- $$RoutineBell（開發端 → 本卡討論端，`notify-run --to discuss --routine`）: ring ⇔ ∃ r∈{續開, 對方要做事, 上卷軸, 回中心}∨¬可判；¬ring⇒只落檔（¬記已響，¬抵銷明示喚醒／送件／回報）$$ 收尾、h3、h7 同判＝`scripts/routine_bell.py` 的 `decide`（補鈴亦帶 `--routine`）；白話判準見 `references/plain-flow.formula.md`。
- **送鈴前即時重判**會重讀對端進度。原件在規劃後已消費且沒有新件，就略過並撤下送鈴與記鈴指令。開發端查收件偏移，討論端查白話涵蓋與未讀回報，例行鈴再驗本卡理由。強制喚醒與接手沿用原流程。仍須送鈴時，以 sessionId 查即時名單，改名就換最新名，已標 N／O／A 或離線就重新規劃。
- **SameIdResumeLaw**：∃ `~/.claude/jobs/{id}/state.json` → `claude --bg --resume <sid> <prompt>`，¬任何旗標；權限／模型沿用 state.json respawnFlags。∵ 帶旗標＝CC 另開新 ID 副本，原脈絡與窗名斷。
- **SameNameLaw**：result＝待送鈴 ∧ 同名在線窗 ≥ 2 → send_to ← `uds:{messagingSocketPath}`（以 send_to_ccs 對 pid 檔；原名留 send_to_name、撞號數 send_to_dup）；唯一 ∨ 查無 socket → 原名；h20 以 socket 對回 sessionId 自動記鈴。
- **Supervise**（手動，¬自動督導／排程／心跳）：`session-notify --verify` → {已消費 → 完成；¬Live → spawn；Live ∧ 未消費 → spawn＋舊端 O}；retry ≤ 1／鈴。
- **定址**：`{repo}:{acs}` 跨 repo（repo 根解析自 `AI_CORE_REPOS_DIR`），無前綴＝本 repo。

$$\text{CallbackLaw}: \text{session-send}(src\to T)\wedge(hub\_kind(src)\ne\emptyset\vee\texttt{--callback})\to\texttt{callbacks.py register}\;(\texttt{\{T\}/CALLBACKS.json}\text{ pending})；\;T\text{ 開 item}\to\texttt{link}；\;\text{Due}=\text{綁定 item completed}\vee\texttt{--all}\;(\text{封存、驗收通過})；\;\texttt{fire}\to\texttt{turn-write}\;src\;\texttt{--kind writer --writer callback-\{T\}}\wedge status{=}done\;(\text{記 report\_turn，冪等})\wedge\texttt{notify-run}(src,discuss)\;\text{照 Action 表（WakeAlways：不留特例，10 分鐘去重、cross\_host 照舊）}\to\text{討論端 CallbackPlainLaw 轉白話列 }\texttt{已回報：}$$
∵ 結案回報走檔不輪詢，降低高階模型消耗並防上下文汙染｜執 `scripts/callbacks.py`（預設 dry-run，`--apply` 原子寫）、`develop-close`
- 中心送出恆回報（無關閉旗標）；收尾（develop-close 前）跑 `due` → fire；`pending` → 收尾列未回報，交接包（state_pack）§4b 自動列、空則省略；送件方不輪詢。
- **卷軸轉送回報**：卷軸轉送寫 writer turn（`scroll_hub.route` 中心卷軸回覆轉子卡；`scroll consume --to-develop` ∧ `forward` 被接管子卡）→ `callbacks.register`（來源＝中心，依 writer_turn 去重）；fire 時來源為中心 ∧ 子卡 taken_by＝另一中心 ∧ 登記早於 taken_at（`scroll target --set` 記）→ 改回報 taken_by 中心（輸出 redirected_from）。
- **AutoReportLaw**：`develop-close` 落 T1 後 `callbacks.auto_report`：pending 未綁 item 且交辦 writer 編號 < T1 ∨ 綁定 item completed → fire；本 ACS 被中心接管而未報到該中心 → 補登＋fire；`send --writer main` → 來源＝本窗 session-mode 綁定 ACS。
- **HubIntakeRoute＋CoverLaw**：回報來源為中心 ACS → 喚醒中心開發端（`hub_intake.py` 分類＋缺欄→hub-turn）、中心討論端以 `hub_render.py` 建 hub plain；一般 ACS 照舊喚醒討論端；plain 取材／認領缺口／callback／落檔／回報句＝`references/plain-flow.formula.md`；格式＝`plain-template`｜`hub-plain-template`，入口＝`/text-to-template plain {acs}`（中心自動轉 hub-plain）。

$$\text{中心歸卡與轉送}\;(\text{SSOT}=\texttt{references/hub-ownership.formula.md}): \text{AutoFile（未歸卡 ACS／新卡 hub\_route 判 high｜medium 才寫入，判不出列清單；歸類}\ne\text{接管）}\wedge\text{HandoffMark（送他中心或其卡}\to\text{回報只回擁有中心）}\wedge\text{XCardLaw（兩卡互傳放行，第三張起／分岔提示中心接管）}\wedge\text{窗名依實際綁定 ACS 重算}\wedge\text{RebindPrune＋SupersededSkip（改綁剔除；標 O 端之前進場的舊端不送鈴，無接替則開新端）}\wedge\text{OriginShowLaw（起因卡屬另一中心}\to\text{在該中心卷軸呈現、本卷軸只藏，裁決回流處理中心）}$$

$$\text{HubDigestLaw（中心節流，單一條）}: hub\_kind(acs)\ne\emptyset\wedge\neg\text{Actionable}(T1)\wedge\neg\texttt{has\_result}\wedge\neg\texttt{--flush}\to\texttt{develop-close}\;\neg\text{寫 turn}\wedge\neg\text{響鈴}\wedge\neg\text{plain}，\text{草稿入 }\texttt{\{acs\}/HUB-DIGEST.ndjson}\;(result{=}digested,turn{=}notify{=}null，budget／status-set\text{ 照跑})；\;\text{入帳不看筆數}；\;\text{有結果（完成了什麼、調研／分析結論）照常寫 turn 上卷軸}$$
∵ 中心只在有動作或有結果時打擾使用者；沒結果的回報沒有閱讀價值｜執 `develop-close`、`reply_actionable`、`turn_write`
- **Actionable**＝∃ ⊢{待裁, 待批, 推翻, 接續} ∨ ⊢ 你 去掉「不用動作」與對照行（「D{n}.{k} → 看 turn」｜「D{n}.{k} 在某中心回」，兩位數亦認）後仍有字 ∨ **DissentRule**（答覆＝不對／有保留）；has_result＝不只剩派工／轉交／重述需求／開發細節。
$$\text{HubReplyGate}: \text{兩端共用 Actionable 與結果判準；討論直答另保留待答提問與反問}；\;\text{入帳時將未答的本輪 user 半步標為 }ai\_skipped{=}digested；\;\texttt{--flush}\Rightarrow\texttt{--flush-reason}\in\{user\text{-}asked,apology,session\text{-}next\}$$
$$\text{Flush／NoDigestLine}: \text{開發 T1（含終輪）或中心討論直答成功落檔}\to\text{本次讀到的摘要移入 }\texttt{HUB-DIGEST-archive.ndjson}\wedge\neg\text{在正文附摘要}；\;\text{佇列保留後續新增筆，空佇列移除}；\;\text{卷軸剔除舊輪摘要段與摘要計數行}$$
- **CallbackLaw 摘要與未讀合併**：原可入摘要帳的中心回報（含例行接管補報）照舊只寫摘要帳，不寫 turn、不響鈴。原須通知的例行子卡回報逐筆寫入中心收件匣，保留 writer 與來源路徑。上一筆已確認由本機制響鈴、仍未讀且未滿十分鐘時共用該鈴。已消費、逾時或無法確認時照常響鈴，收工無須等待。收件依同 repo 的 task ID 合併（未綁 task 時依子卡），`--no-digest` 可指定逐筆。**CallbackWakeLaw**：待裁、阻塞、失敗照常即時寫回＋喚醒。回報內文任一 D{n}.{k}（含對照行「D389.1 → 看 turn 389」）未見裁決（verdict 行或 writer「> D… y」，同 ReaskGuard；silent／clarify 不算）亦即時通知，輸出 wake_refs。
- h3 RingGate 查已寫且仍需響鈴的 T1，純入摘要帳免補本卡鈴；RINGDEFAULT 照查送件與回報帳。查帳 `session_views.py hub-digest {acs}`。
- **HubPrefLedger**：`session_views.py hub-pref list｜add｜activate｜revoke｜promote`，帳 `config/hubs/ledger.ndjson` 每條記來源 turn、撤銷只加列；≥ 2 中心 active 同值或使用者明說所有中心 → 只列升格候選，升格須使用者 y（--verdict）。**HubCardView**：`session_views.py hub-card [中心] [--json]` 唯讀列中心卡 ACS／置頂數／座位 → 人格（type／base）→ 人格擁有帳本 → 人格自建模板；人格檔缺標警示。

$$\text{DiscussFlowOnlyLaw}: \texttt{turn-write --role discuss --kind ai}\text{ 草稿只有流程用語＋轉述原話＋writer 路徑（}\texttt{discuss\_flow\_only}\text{，保守判準）}\to\neg\text{落檔}\wedge\neg\text{占號}，result{=}skipped，\text{user 半步標 }ai\_skipped\;(\text{PairLaw 視同已答})；\;\texttt{--keep}\text{ 強制落檔}；\;\text{h3 孤兒閘 }role{=}discuss\text{ 一律放行（中心同），開發端／solo 照舊}$$
∵ 純流程直答不產檔，卷軸只收有內容者｜執 `turn-write`、h3

---

## 二十三、SpawnLaw（開窗／命名／排序／退場）

$$\text{SpawnCmd}: \texttt{claude --bg \{perm\} -n "\{No\} | \{M\} | \{Card\} | \{Status\}" --model \{m\} "\{初始 prompt\}"}；\;\text{初始 prompt 可直接 skill 斜線}；\;\text{color 由 ColorAdapter 補寫}；\;perm=\texttt{spawn.permission\_flag}\;(\text{外掛預設空＝照安裝者權限設定確認；只認使用者層，專案層不採})$$

$$\text{NameColor（命名與顏色）}: \text{Name}=\texttt{\{No\} | \{M\} | \{Card\} | \{Status\} | \{NN\%\}}\;|\;\text{無卡 }\texttt{\{M\} | \{主題\} | \{Status\} | \{NN\%\}}；\;M\in\{H,S,O,F\}；\;\text{CardRank}: No=\text{卡在 cards.yaml 該 repo 下名次，各 repo 01 起（\_ 鍵不計），同卡 discuss/develop 同號}；\;color=\begin{cases}yellow&status\ni\{A,O,C,N\}\;(\neg Ck)\;\text{（StatusColorLaw）}\\spawn.color.\{role\}&\text{否則（RoleColor 預設 }develop{=}pink,\,discuss{=}cyan）\end{cases}$$
∵ 使用者靠窗名與顏色在 agent view 辨識角色與狀態｜執 `session_views.py`（status-set／heal／recolor／spawn → `sync_color` → `color_adapter`）
- **IdentityHeal**：任何進場 job（spawn／resume 副本／手動 claude --bg）→ 名稱＝NN | M | 卡（intent＋卡檔推算）∧ color＝spawn.color.{role}；觸點＝進場自癒 ∪ notify-run 掃尾 ∪ `heal`（heal 只補 M 前綴，主題名不代擬）；EntryColor：`/session-{discuss,develop}` ∨ NL 要求進場 → 上色 {cyan, pink}。
- **NameHeal**：無卡窗口＝`{M} | {主題}`；CC 冗長標題（> 14 字或像英文句）→ `short-title`（haiku 單發、停 hooks、每窗快取一次）；時機＝本窗首次 h3 收工（working 中 CC 會覆寫名稱）；`session-create` 卡名＝本窗名稱 Card 欄（可解析時），否則依 CardLaw。
- **RenameAdapter**：寫 `~/.claude/jobs/{id}/state.json.name` → `claude agents --json --all` 讀回，不符降級為一行建議；**DriftDiag**：`list` 對卡名不在 cards 者標「卡名不在 cards」計入 drift，可由 claude_session_ids 反查正確卡時附建議名。
- **RoleColor**：改色＝`~/.ai-core/personas/fos/ledgers/session.json` spawn.color.{role} ∈ {red, orange, yellow, green, blue, purple, pink, cyan}，否則擋下回報；換色後 `session_views.py recolor --apply`（`--all` 連未上色）。**ColorAdapter**：spawn 後寫 state.json `"color"` ∧ 對方 ≠ working → jsonl 追加 {type: `agent-color`, agentColor, sessionId}；agents JSON 無 color 欄 → 印「已寫 color（需 UI 目視驗收）」；失敗降級「請手動 /color」。

$$\text{Order（排序與釘選）}: \text{期望序}=(\text{釘選序 }\texttt{hubs/\{中心\}.json pinned},\;\text{CardRank},\;\text{RoleSideLaw},\;\text{同角色 createdAt 新者在上})\to\texttt{\textasciitilde/.claude/jobs/\{id\}/order}\;(\text{agent view 拖曳即寫此檔，升冪＝由上而下；缺檔}\equiv createdAt)+\text{讀回}；\;\text{spawn --run 後自動 pin}\to\text{order}\;(\texttt{--no-order}\text{ 關})；\;\text{失敗靜默降級}；\;\text{StateOrderLaw}:\text{區}\mapsto\text{序檔}=\begin{cases}\text{Pinned}&\texttt{order}\uparrow\;(\text{使用者手調，PinGroupLaw})\\\text{Needs input}\cup\text{Working}&\texttt{stateOrder}\downarrow\;(\text{缺檔}\equiv\text{最近更新時間}),\;key=(\text{有卡}\prec\text{Solo},\;\text{卡號數字},\;\text{中心字首 P}\prec W,\;repo,\;\text{卡},\;\text{RoleSideLaw},\;\text{新者在上})\;(\text{非釘選窗共一條總序；}\neg\text{手排保護})\end{cases}$$
∵ 尊重使用者手排，只定位新窗｜執 `session_views.py order／pin`
- **RoleSideLaw**：同卡組內 discuss 在上、develop 在下（`order.role_order` 可改），同角色新者在上；適用 plan_order／plan_insert（全 repo、釘選與非釘選）與 Pinned 區；只決定卡內。
- **PinRoleLaw**（FOS issue 4）：`config.order.pin_roles`（例 `["discuss"]`；未設＝兩端都釘）→ 只自動釘選名單內角色，`pin --apply` 並取消名單外角色的釘選；含 discuss 時 session-views-clean 不退任何討論端；solo 窗的角色是 `solo`，要保留就一併列入；角色以 session-mode 檔記錄為準。
- **ResumeCwdLaw**（FOS issue 5）：離線端 cwd 不在本卡 repo（或中心端）→ 不接續，改在正確 repo 開新窗；`--here` 開的窗照常接續；`config.cwd_guard.strict_repo`（預設 false）＝true 時中心端與家目錄都不算數；進場輸出 `cwd_warn` 提醒 AI_CORE_REPOS_DIR 未設或本窗不在任何 repo。
- **手排保護**：`config.order.respect_manual`（預設 true）⇒ spawn --run 只定位新 job（同卡既有者之上；無同卡 → 依現況序插在首個期望鍵較大者前，取鄰居中點，無空隙降級提示），既有 job 不動；整組重排僅使用者明示 `order --apply` 或 SortOnRename（∀ `status-set` → heal（FormatCheck）→ renumber（略過 `status=busy` 視窗，防互蓋 `state.json`；本窗由 status-set 改名時順帶對齊）→ pin → order）；false ⇒ spawn 後整組 order。一般區＝cards.yaml 卡序 × RoleSide。
- **PinAdapter**：`hubs/{中心}.json pinned` 卡之已登記 job → 加入 `~/.claude/jobs/pins.json`（agent view Pinned 區，ctrl+T 同檔；鎖＝`pins.json.lock` 目錄，stale 5s）＋讀回；只增不減（PinRoleLaw 名單外角色除外；CC unpin 連帶刪 order，禁代做）；既有 job＝`session_views.py pin --apply`；失敗降級「請 ctrl+T 手動」。
- **PinGroupLaw**（含 PinFollow）：應釘＝`hubs/{中心}.json pinned` ∪ {同卡任一 job ∈ pins.json} → spawn 新端同釘；Pinned 區序不依編號／更新時間、不偵測手排；各卡組落在組內最上者現位，同組必相鄰（discuss 上、develop 下、同角色新者在上）；新端併入同卡組，無則留 CC 落點（最下）；只置換釘選 job 既有 order 值；觸發＝spawn ∪ notify-run（非 skip）∪ `pin --apply`；非釘選卡間名次＝card_rank（不碰釘選）。
- **UnpinLaw**：ledger（`~/.claude/state/pin-order.json`.pos）∋ id ∧ id ∉ pins.json ∧ job 仍在 ⇒ 使用者手動取消 → id ∈ ledger.unpinned（永不重釘，使用者再手動釘回即解除）；同卡已無釘選 job ∧ card ∈ `hubs/{中心}.json pinned` → 自動移出（SSOT 同步）；「只增不減」僅指腳本不代做 unpin。∵ 手動取消＝明確意志。

$$\text{Status 文法（AgentViewsLaw）}: \text{Status}=atom(\texttt{" | "}atom)^*；\;\text{StatusVocab}=\{O\text{ 討論端超門檻},N\text{ 開發端已 next},P\text{ plain},Q\text{ 提問中},A\text{ ACS 封存（雙端）},Ck\text{ 驗收／人工操作},C\text{ 單獨 git-commit},S\text{ send／notify（討論端）}\}；\;\text{開發端}\neg O\wedge\neg S；\;\text{其餘}=\text{英文全稱｜中文（縮寫}\notin\text{字彙}\to\text{heal 報「格式」不改）}；\;\text{並列}=\text{同時},\texttt{|}=\text{時序},\texttt{NN\%}\text{ 恆末}；\;\text{AI 於 T4 經 RenameAdapter 更新，使用者可手改覆寫}$$
- **MarkOrder**：機械標記新碼取代舊碼串、置末（NN% 前），文字 atom 保留（`… | S` →O→ `… | O`）；保留舊碼＝`S | O`（時序）；合寫 `SO` 僅限同時成立；狀態切分恆依卡檔（A | B 卡名含「 | 」）；`A | B`＝A 等 B／B 為 A 子題。
- **Display**：discuss → Status 常駐；develop → 僅 {N, A, C} ∪ 特例；CtxTag＝`NN%` ⇐ used ≥ 0.8 θ_預設 ∧ ¬{N,A,C}（特例同）；只在本窗 h3 收工 `tail-sync` 更新，不隨他窗批次刷新（`ctx_tag_near` 可調）。

**回合保護（TurnGuard）** 由 `scripts/sv_turn_guard.py` 統一判定。開發端已交棒清空時直接放行。完整 session ID 對應的有效 job 有 `state=working` 或 `status=busy`，即使逐字稿和開發輪都未寫入，也暫停催辦、停滯判定及自動換主。working 缺 PID 或本機登記已離線不延長保護。以本機同 PID、同完整 ID 的 `statusUpdatedAt` 計時，時間更新即重算。互動窗閒置放行，確認在線但無時間資料的窗（含 Codex）從首次觀測起限時保護，跨程序共用 `$CLAUDE_CONFIG_DIR/turn-guard/`，觀測到閒置或新回合即重算。`SESSION_TURN_MAX_MIN` 可調期限（預設 90 分），到期可催辦、判停滯、換主並標 N。$$stop∨rm（清窗／退場／接續前，各自重查完整 ID＋job）⇒¬(清單 working∨busy)∧¬(存活登記 busy∨shell)；與回合期限無關$$狀態未知只記錄，不能用逾時推定閒置。`retire --user-stop` 只可略過無 PID 且無存活登記的忙碌殘留。使用者明示換窗（有效薄殼票據、`develop-enter --force`、`notify-run --force`／`--takeover`）、資源紅燈停止子工作不受回合期限限制。

$$\text{RetireLaw（退場，單一條）}: \text{自動收窗}\Leftarrow develop\wedge\text{stop、rm 前各重查 job 與完整 session ID 一致且通過回合保護}\wedge Status\ni\{N,A,C\}\wedge\text{ExitProvenance}\wedge\text{同卡}\wedge\neg(\text{獨立 worktree}\wedge\text{有未 commit 內容})\to\text{h3 放行時 tail-sync}\to\text{延遲 stop＋rm}\;（\text{只看 commit 不要求 push；rm 只連帶刪獨立 worktree，主工作目錄恆可收}）；\;discuss\Leftarrow(\text{在線}\vee\text{離線但仍列在背景清單})\wedge\bigl(O\vee(\text{現任在線}\wedge(\text{非現任}\vee\text{依 GoalEndLaw 可收：目標結束前就開著，且不是等本人確認或已確認}))\bigr)\to\text{本人最後直接輸入}\ge10\text{ 分}\wedge\neg\text{正在寫}\wedge\neg\text{工具待跑／待核可}\wedge\neg\text{未 commit}\wedge\bigl(O\vee(\neg\text{停在等本人而未帶走}\wedge\text{其後輸出已帶到新窗或已核對})\bigr)\to\text{先備份對話檔並記還原索引}\to\texttt{stop}（\text{在線背景窗}）{+}\texttt{rm}（O\vee blocked\vee\text{離線}）\to\text{成功才停監看、退 discuss\_ccs 登記}（\text{任一條件不明整扇不動；現任或無現任時仍有監看不收；O 窗免等本人審閱，收走時待答行記進 discuss-retire.ndjson}）；\;\text{WatchedKeepLaw}: \text{本人正開著看}\vee\text{名稱任何位置有獨立的 User（卡名叫 User 也算；程式改名不得弄丟）}\vee\text{剛打開}<15\text{ 分（開發端交棒不看這項）}\Rightarrow\text{程式不收該窗}（\text{動手前再查一次；門鈴叫回同一窗要先停，只擋正開著看；判斷只有一份＝}\texttt{sv\_watch.py}）$$
∵ 開發端收尾後即可回收；滿額或被接手的討論端續掛監看只會堆垃圾上下文｜執 h3、`session_views.py retire`、`session_views.py discuss-retire`（discuss-enter／discuss-successor 背景觸發；`--all` 掃全部；結果與沒關的原因記 `{acs}/discuss-retire.ndjson`；舊窗在使用者最後打字後的輸出由新窗進場 JSON `old_windows` 接手並回過話才關，已有人核對過則 `--reviewed {來源} --ccs {窗} --upto {乾跑列的 upto}`）
- **ExitProvenanceLaw**：自動退出僅限機械標記（`mark-code` 經 session-next／git-commit／session-archive，留 `state/exit-mark-{ccs}.json`）；使用者手標 N（尚未真正 /session-next）→ 不退、不代跑（閒置窗無 hook 可觸發，代跑需另起輪詢器＝過度設計）。
- **SelfMark**：develop 廣播後 used ≥ θ ∧ ¬特例 → H3-NEXT 擋收工（工作途中由 h35 先提醒）→ `/session-next`(N) → Exit；`git-commit`（非 next 鏈）→ `mark-code {self} C`；`session-archive` → `acs-mark {acs} A`（雙端標 A、開發端退出）；discuss → BudgetRetire 自標 O。
- **DiscussSuccessorLaw**：h3 BudgetRetire 自標 O 成功 → 背景 `session_views.py discuss-successor {acs} --ccs {self} --apply`（不阻塞 Stop）：自己不算在線 → notify_plan(--to discuss, force) → {已有在線現任 → 共存不開不響；離線可接續 → resume；其餘 → spawn＋退役離線舊端 O}；O 舊窗由每日 07:52 session-views-clean 收（RetiredFirstLaw：N／O／A 不享中心窗／pinned 保留）。
- **FullDiscussGate**：h7 UserPromptSubmit：門鈴 ∧ role=discuss ∧ 最後已知 used（不論新舊，ctx 只增不減）≥ θ ∧ ¬O → 當下 `mark-retired`(O) → 背景 `discuss-successor` → 本窗不執行門鈴、不寫 turn、不回覆；補 BudgetRetire 只在收工尾段才標（常被前段閘擋掉）的漏洞；使用者直接輸入不擋。
- **RetiredReplyLaw**：本窗已標 O ∧ 使用者直接輸入 → 照常回應（需開發即 session-send）；T4 依 `chat-template` 滿額窗規則；¬plain、¬callback 回報、¬待裁 → 皆歸新討論端；⟪直出⟫ ∨ ShortDirectLaw → 同樣完整直答（ChatRecordLaw 入檔，不算越界）；機械＝h7 注入 retired-O 旗。
- **WakeRefuse**：退場端（N/O/A）收到門鈴 → h7 `wake-guard`：首次 SendMessage 回 from 一句不再受理，其後不回不做；使用者親手輸入不攔。

> 程式 SSOT＝`.claude/skills/sessions-contract/scripts/session_views.py`（PackageLocalLaw，core-session 包內；`.claude/scripts/session_views.py` 為相容 shim）。子命令：list/NameParse、rename、rank、order、pin、recolor、spawn、retire、status-set、cards 讀寫、notify-flag／plan／record／verify、budget（locate session_budget.py：KC `.claude/hooks` ≻ plugin cache `core-foundation/*/hooks`）。skill 內執行型引用＝`${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py`。

---

## 二十四、其餘落點（索引）

$$\#23\text{–}\#25\to\S十八；\;\#26\;\text{挖寶（task-archive 逐檔 EvidenceTable＋SensitivityGate；session-archive AutoChain task-archive＋卡移封存區）}；\;\#28\;\text{session-mode on 無 }\$CLAUDE\_CODE\_SESSION\_ID\to ABORT\;(\S九)；\;\#29\;\text{h3 agent frontmatter }cc\_session\_id\text{ 只擋本視窗}；\;\#30\;\text{舊 ACS 遷移：一次遷齊、LostZero（tar 備份→mapping.tsv→外部改寫單獨 commit→Verify→TurnsDir fallback），時機＝TurnsDir 穩定一輪後、單一視窗、全部 session-mode off（只交腳本＋dry-run）}$$

$$\text{ChainOwnerLaw}: \forall\text{背景鏈}\Rightarrow\texttt{chain\_guard.py}\text{ 登記擁有者開發端}；\;\text{擁有者消失}\to\text{移交在線開發端}\vee\text{喚起（notify-run）}+\text{告警}；\;\text{等待須條件＋期限（WaitDeadlineLaw）}；\;\text{監看終點（UntilLaw）}=\text{鏈 ended｜佇列跑完｜閒置}\to\text{自收、}\neg\text{重掛、H3 不要求}\to\text{StrongRef}(\texttt{references/chain-owner.formula.md})$$
∵ 無人看管的背景鏈會靜默失敗｜執 `chain_guard.py`

---

## 二十五、HubLaw（中心 ACS）

$$\text{Hub}(acs)\Leftrightarrow SESSION.md.hub\in\{true,\{名\}\}\;(\text{唯一判定；slug／tags 不算})；\;|\text{Hub}|\text{ 不限（每中心名每位使用者}\le1），\text{系統預設 hub 恆在，位置隨中心 ACS 所在 .ai-core（不綁 KC）}；\;\text{不變式}=\{\text{永不封存（session-archive 遇 hub 拒絕）},\;1{:}N\;task,\;\text{只留脈絡與派送紀錄}\}$$

$$\text{別稱}: hub\equiv\text{中心端}\equiv\text{中心}；\;acs\equiv\text{一般 ACS}；\;\text{各中心正式名}=\text{hub id（HubIdLaw，}\texttt{references/hub-acs.formula.md}\text{ §一）}=\texttt{hub-cards-\{名\}.yaml}\text{ 後綴}；\;\text{中心自己那張卡的卡名}=\text{別稱（}\texttt{canon\_hub}\text{ 執行時讀卡檔，改卡名免改設定）}；\;\text{任一稱呼指同一物，輸出沿用原用語}$$

$$\text{Duties}=\underbrace{H_1\text{ 承接個人脈絡}\oplus H_2\text{ 收回報＋待裁帳}}_{O}\oplus\underbrace{H_3\text{ 緊急×重要矩陣變動}\to\text{正式中心自動排卡（H3）；P 級／期限走 TaskEdit 預覽確認}\oplus H_4\text{ 組合衛生}}_{T}\oplus\underbrace{H_5\text{ 路由派送＋方向變更廣播（PushDefaultLaw：多 ACS 一次 send 直接響鈴、不先確認，喚醒依 §二十二 Action；暫緩才只投遞；送錯補更正）}\oplus H_6\text{ 跟進提醒}}_{A}$$

$$\neg\text{Hub}\ni\{\text{技術實作／機制開發}\to\text{開新 ACS},\;\text{單 ACS 內 item 排序},\;\text{系統機制本體}\}；\;\text{調研可留中心開發端}；\;\text{正式中心排卡用 }\texttt{--auto}，\neg\text{自行改 P 級與期限}；\;\text{HubEntry}：\texttt{/session-hub-\{develop,discuss\}}=\text{底層全文}\oplus\Delta_{hub}；\;h7\text{ 每輪 }⟪hub\;formal|temp⟫；\;\texttt{role\_entry}\text{ 自動重開}\to\text{hub 版}；\;\neg hub\wedge\text{hub 版進場}\to hub\_temp{\leftarrow}true\;(\text{臨時中心：只派 children}^{*}，\neg\text{自行排卡，}\texttt{--off}\text{ 退出，}mode{=}prod\text{ 拒設})$$
∵ 中心只做脈絡與路由，實作下放子 ACS 以保中心上下文乾淨｜執 h7、session-archive、自律

> **StrongRef**：What＝中心職責表（主責端／觸發／產物／機制）、H3 四類訊號與節流、邊界、機制投資序、H5 自動廣播安全界線與仍須使用者把關項／When＝進入 hub ACS（討論端或開發端）、判定是否中心職責、調用 hub-cards-ledger sort 前／**MUST** 讀取 `references/hub-acs.formula.md`。

---

## 二十六、ScrollLaw／SoloLaw（卷軸＋solo 端；一般型 ACS 黃金標準）

$$\text{ScrollLaw}: \texttt{SCROLL.json}\;(\text{正本，機器專用})\to\texttt{SCROLL.md}\;(\text{ACS 根，唯一使用者閱讀＋回覆面})；\;\text{收}=T4(\text{已回覆}\cup\text{已回報}\cup\text{本輪 plain})\setminus(\text{已推播}\cup\text{已投遞})，\text{寫入者}\in\{discuss,solo\}\;(\text{h3 Stop 自動 }\texttt{session\_views.py scroll sync}，\text{零模型成本})；\;\text{一般卷軸 AppendLaw（只接尾、既有位元組零改動、編輯中由 Cursor 擴充於 buffer 接尾）；中心卷軸依 scroll-state-precedence.md 保護草稿}；\;\text{送出}=\texttt{/session-reply \{acs\} [389Q1｜389-401…]}\;(\text{ReplyEdge}\to\text{逐字 writer turn、}\neg\text{卷軸路徑；送出單位清空，未讀}\cup\text{未點名}\cup\text{未 y 待批留卷軸})；\;\text{壞了}\to\texttt{/session-scroll-update \{acs\} rebuild [--only \{id\}] [--discard \{id\}]}；\;\text{版面}=\texttt{scroll-template}\mid\texttt{hub-scroll-template}，\text{帳}=\texttt{scroll-ledger}，\text{排版}=\texttt{templates-contract/scripts/reflow.py}；\;\texttt{tmp/READABLE.md}\text{ 與 session 解耦}$$
∵ 使用者只在一個面讀與回｜執 h3、`session_views.py scroll`

$$\text{UnitLaw}: uid=\texttt{\{acs\}/\{turn\}/\{item\}}，item\in\{S,D_k,T_k,Q_i\}\;(\text{無編號舊 plain＝整檔 }\texttt{\{acs\}/\{turn\}})；\;\text{同檔序 }S\to D\to T\to Q；\;\text{Accumulate}=\text{只消費有改＋已閱單位，送出即清空（不留內容、不記流水，只推進 consumed\_seq）}；\;\text{Preserve}=\text{逐單位 body\_sha，改了未送者遇接尾／rebuild／consume 原文原位保留＋記 }\texttt{SCROLL-edits.ndjson}（\text{送出即刪已送單位紀錄}）；\;\text{TakenBy}=\texttt{SCROLL.json.taken\_by}\;(\text{中心名，永久直到撤管；子 ACS 照寫，中心聚合讀})；\;\text{ScrollName}=\texttt{--name}\mid\texttt{AICORE\_SCROLL\_NAME}\;(\text{預設 SCROLL})$$

$$\text{SoloLaw}: \texttt{/session-solo}\to solo\_ccs\;(\text{單值})＋role{=}solo\text{ mode}；\;\text{turn 落 }\texttt{turns/solo/}，\text{回給使用者者直寫 T2 白話（}\neg\text{formula＋plain 雙寫），內部 task-run 照用 formula／DSL}；\;T4=\texttt{chat-template}；\;\text{ExclusiveGate}：\text{接力}\perp solo\text{ 同時只一種，對方在線}\wedge\neg\texttt{--force}\to\text{問一次，}y\to\text{清對方登記、對方做完當輪才停（h7 易主自關）}；\;\text{NoSoloVariant}\to\texttt{references/seat-law.formula.md}$$

**NoDualCloseLaw**（ScrollLaw 附則）：替換機制以「舊路徑刪除」才算完成；並存開關須登記 retire_by＋owner、讀取失敗 fail-closed、影子只准離線、封存只適用資料——條文與 L1–L6 lint 見 `references/no-dual-close.formula.md`；單位狀態衝突（延後／提問／置頂／展開／隱藏／已閱／改過未送）誰贏見 `references/scroll-state-precedence.md`（較晚的你的動作贏）。
> **StrongRef**：What＝SCROLL.json 欄位、SCROLL.md 節格式、子命令、ReplyEdge 例外表、PendingY、ScrollTarget（§4 中心接管預留）、solo_ccs 欄（T4 solo 版面見 `chat-template`）／When＝寫或收卷軸、solo 進場、改 scroll／solo 腳本時／**MUST** 讀取 `references/session-schemas.md` §二十六。

---

## 舊名 → 新名（合併或推翻後的錨點，供外部引用 grep）

| 舊名 | 現落點 |
|---|---|
| IndexAllocLaw | §十一 SingleCounterLaw |
| UrgentDirectLaw、PointerChatLaw、ZeroReplyGate | §十三 PathOnlyChatLaw（UrgentDirectLaw 已推翻） |
| DoorbellLaw、ResumeLaw、WakeLaw、RoleDefault | §二十二 NotifyLaw／PushDefaultLaw（Action 表） |
| ResultLaw、NoDigestLine、HubReplyGate、CallbackWakeLaw | §二十二 HubDigestLaw（門檻自動回報與「尾段附一行」已推翻） |
| AutoReportLaw、CoverLaw、HubIntakeRoute | §二十二 CallbackLaw |
| AutoDecideLaw、ZeroPadLaw、FosLedgerSync、PointerLaw、CarryoverGuard | §二十 DecisionLedgerLaw |
| OwnCommitLaw、GoalBudgetLaw、GoalFreshGate、GoalLedgerLaw、GoalMountLaw、RelayContinueLaw、IntakeLaw | §二十一 RelayCapLaw（RelayGoalLaw 已推翻） |
| StatusColorLaw、RoleColor、ColorAdapter、IdentityHeal、NameHeal、RenameAdapter、DriftDiag、EntryColor | §二十三 NameColor |
| OrderAdapter、PinAdapter、PinFollow、PinGroupLaw、UnpinLaw、RoleSideLaw、StateOrderLaw、Sort | §二十三 Order（舊依更新時間排 Pinned 區的做法已推翻） |
| ExitLaw、ExitProvenanceLaw、SelfMark、DiscussSuccessorLaw、FullDiscussGate、RetiredReplyLaw、WakeRefuse | §二十三 RetireLaw |
| resume_next | §二十二 Action 表 WakeLaw 列（已推翻） |
| ModePersistLaw | §十九 RoleLaw；ModeWindowLaw 在 §十三 |

---

$$\begin{aligned}\delta(\text{sessions-contract})=\;&\text{PathLaw}(\texttt{\{yyMMdd\}-\{slug\}}+\text{TurnsDir})+\text{FrontmatterLaw}+T_1+T_3+\text{TurnLaw}+\text{ChildrenWriteback}+\text{UpdateMode}(\text{BackfillMissing}\mid\text{Metadata}\mid\text{Status})\\+\;&\text{BindingLaw}(M{:}N)+\text{投影唯讀}+\text{WriterLaw}(\text{SingleCounter})+\text{InboxMarkerLaw}+\text{PathOnlyChatLaw}(T4)+\text{EntryLaw}+\text{SendFidelityLaw}+\text{ContentScopeLaw}+\text{CardLaw}\\+\;&\text{RoleLaw}+\text{ReplyTemplateLaw}(\text{DecisionContext}\cdot\text{DecisionLedger})+\text{BudgetLaw}(\theta{=}20\%\cdot\text{RelayCap})+\text{NotifyLaw}(\text{PushDefault}\cdot\text{Action}\cdot\text{Callback}\cdot\text{HubDigest})\\+\;&\text{SpawnLaw}(\text{NameColor}\cdot\text{Order}\cdot\text{RetireLaw})+\text{HubLaw}+\text{ScrollLaw}+\text{SoloLaw}\end{aligned}$$
