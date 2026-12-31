---
name: video-slate-ledger
description: "發片系列帳（ray:video-slate）入口：筆記知識池→原子主題 DAG→系列→出片序；sweep 段記全庫掃到哪（階段制＋過濾＋逐篇 result），SweepLaw 分批補掃。"
argument-hint: "status | research [--rank] | cover 片… --by 誰 | coverage [--domain D] [--limit N] | sweep plan|next|mark|exclude|status|reset | gaps | dups | series T-x | check"
persona: fos
layer: 1
ledger_type: [video-slate]
user-invocable: true
blocked-by: [ledgers-contract, videos-contract]
blocks: []
references: [ledgers-contract, videos-contract, note-prereq]
related: [note-prereq, note-complete, video-plan, video-sort, video-create]
type: tool
context-cost: light
iteration: converge
scope: core
---

# video-slate-ledger（發片系列帳）

## 定義

> 筆記知識池（`.ai-core/notes/**/references/*.md`）→ 影片池的**唯一帳本**：原子主題 DAG（topics）＋系列（series）＋一片一條（slate）。收集箱 → 筆記這段不設帳，靠 note-complete 產出的 `derived_from`／`level` frontmatter 與其 `nc_ledger` 續跑。
>
> 型別＝`personas/ledgers/video-slate.yaml`、實例＝`ray:video-slate`（本檔不抄）；唯一寫手＝`videos-contract/scripts/video_slate.py`（本 skill 的 `scripts/video_slate.py` 只是轉呼叫 shim，舊稱路徑也能跑；新文件寫正本路徑）；律文 SSOT＝`videos-contract` §十之二 SlateLaw（階段、水位、系列、IdNamespace、ConceptMerge、ChannelRoute 皆在該處，本檔只指路）。

## 架構

```bash
VS="python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_slate.py"
```

| 指令 | 用途 | 寫帳 |
|---|---|---|
| `$VS serial SLUG [--set N]` | SerialLaw：補／指定成片序號（頻道×片種各自計數；進 production 自動補）並印成片檔名 stem | 是 |
| `$VS version SLUG [--set N｜--bump] [--drive-path P --file-id ID --md5 M --size B --verified TS]` | VersionNameLaw：記成片版號（`--bump`＝重出新版，教學片 CFG 要新版 formula 過審）；`--drive-*` 由 drive-upload 上傳核對全過後回寫，不手填 | 是 |
| `$VS fdef SLUG｜V-id [--data JSON] [--ok｜--redo --quote 原話]` | MiniDefLaw（i140）：一部片一塊極簡 formula def 存 `slate.fdef`（模板＝`videos-contract/references/fdef.template.md`；改內容回 pending；無參數＝印出） | 有參數才寫 |
| `$VS review [id…] [--state pending] [--out 檔]` | 帳本 → 使用者審片總表（LaTeX 中文、每部 aligned ≤ 5 列、依頻道分組、檔頭 map＝編號→slate id）；總表是視圖，正本在帳本 | 否 |
| `$VS review --paths [-n 5] [--all] [--json]` | 待審稿清單：未公開、最新審稿包未勾且已過交審閘的片（`--all` 含未過閘），依緊急×重要（同 `research --rank` 的 score，同分看 release_seq）排序附理由；每部逐字稿→formula def→審查完整路徑，圖表一張一組「中一行、英一行」，無圖寫原因 | 否 |
| `$VS board [--out 檔｜--stdout]` | VideoBoardLaw：給使用者看的一頁 `~/.ai-core/videos/VIDEO-LEDGER.md`（待審影片稿／樣片／正片＋可發布、已排程、最近已公開）；平常自動更新，這個指令只用來手動重產或預覽 | 否 |
| `$VS add --channel CH --video SLUG [--genre lesson｜lecture｜story｜micro｜image] [--format long｜short｜micro] [--topic-title 名]` | 直接入帳；GenreLaw：lesson＝原子主題教學（日更水道）、lecture＝講解型長片（介紹 FOS、概念、部落格文章片）、micro＝短片（`--format micro` 未給片種即 micro）；lecture／micro 各自連號、不佔日更、不自動排程 | 是 |
| `$VS lifecycle [--status 狀態]… [--drive-map] [--sync-wip [--apply]]` | LifecycleLaw（i235）看板：每條 slate 的影片池狀態（待規劃／待定稿／待製作／處理中／待審核／待修改／可發布／已發布／暫緩中／已捨棄）＋第幾輪；`--drive-map`＝Drive file_id→狀態（drive_layout relocate 用）；`--sync-wip --apply`＝活鏈的片改處理中；渲染失敗／補做佇列（`fix/queue*.txt`）片依 WipLaw 改狀態（reconcile 每輪先跑） | `--apply` 才寫 |
| `$VS publish-due [--apply]` | AirStateLaw（PublishedFreezeLaw）：publishAt 未到＝可發布（stage scheduled）、到點＝已發布；sync-wip 每輪自動跑；預設乾跑 | 是 |
| `$VS mark SLUG｜V-x…｜--all-unpublished [--keep K]… --to 狀態 [--quote 原話] [--why] [--force] [--no-drive]` | 改審片迴圈狀態，可一次多部（給意見＝待修改、驗收＝可發布〔實驗片→暫緩中〕、開修＝處理中且 round+1）；`--all-unpublished`＝新架構／流程／規則／定義發布時把待審核＋可發布全改（處理中、暫緩中不動）；寫帳後自動背景 Drive reconcile；中文舊名也認；已發布走 `publish` | 是 |
| `$VS accept｜hold｜drop SLUG｜V-x｜檔名… --quote 原話 --source 來源` | ReviewVerdictLaw：審片通過／暫緩／捨棄落帳（Drive 移垃圾桶限捨棄）；h40 自動呼叫（ReviewAutoLedgerLaw） | 是 |
| `$VS backfill [--apply]` | 缺 `status` 的 slate 依 stage／fdef／Drive 推導回填（冪等） | `--apply` 才寫 |
| `$VS status` | 三段筆數＋各階段＋發片水位一行摘要 | 否 |
| `$VS coverage [--domain D] [--limit N] [--json]` | 全庫覆蓋：語料＝`notes/**/references/*.md`（排除 `_inbox`、`archived`、plain 視圖、`*-prereq-*`）；已覆蓋＝出現在任一 topic 的 `notes`／`from`（含前備樹 frontmatter `source`）或 sweep 記 ingested；另計不值得拍、排除（sweep 紀錄＋過濾命中）；未覆蓋清單依修改時間新→舊 | 否 |
| `python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_slate_atom.py [--only big\|small\|warn] [--json]` | AtomLaw（i146）：主題原子性——池要點 P（note 小節 ÷ 共用主題數）4–12 合格、> 16 過大（拆）、< 3 且池字 < 600 過小（併）；只列不刪，裁決走 split／chapter（SSOT＝`video-audit/references/pool-gate.formula.md`） | 否 |
| `$VS sweep plan [--apply]` | 依語料提掃描階段（見 SweepLaw），`--apply` 才寫；已有階段且提案不同 → 拒寫，先 reset | `--apply` 才寫 |
| `$VS sweep next [--stage W-x] [--limit 5]` | 下一批待掃（依階段序；排除已入帳／已有紀錄／過濾命中） | 否 |
| `$VS sweep mark NOTE --result ingested\|no-value\|excluded --why 一句 [--stage W-x] --apply` | 逐篇記掃描結果（冪等；同篇改判覆寫） | `--apply` 才寫 |
| `$VS sweep exclude [--stage W-x] [--apply]` | 過濾命中者批次記 excluded（已有紀錄者不覆寫） | `--apply` 才寫 |
| `$VS sweep status` | 每階段 總數／已入帳／不值得拍／排除／待排除／未掃＋整體 | 否 |
| `$VS sweep reset --apply [--force]` | 一輪全掃完清空 sweep 段（臨時段；未完成需 `--force`） | 是 |
| `$VS gaps` | 帳本內未裁定知識缺口審補表 | 否 |
| `$VS dups` | 疑似同一概念的主題對（候選，不自動併） | 否 |
| `$VS series T-x [--save]` | 由 DAG 推長／短／無系列（`--save` 才入帳） | `--save` 才寫 |
| `$VS chapter --video SLUG --topic T-主 [--absorb T-x …] [--release T-x …] --why 一句 [--force]` | ChapterMergeLaw（`--release` 撤銷誤併：清 covers 與 merged_into）：併章 AutoChain（teach-style 決策後必跑）；片掛主原子＋covers、被併原子 merged_into、清空 idea 位 | 是 |
| `$VS title SLUG [--zh 中 --en En]` | TitleNameLaw 鏡像：無參數＝主檔 `title_zh／title_en` → 帳本；有參數＝lint（TitleGate 機械項）→ 寫主檔＋帳本；video-create AutoChain。帳本不審標題 | 是 |
| `$VS publish SLUG --platform P --url U [--at ISO8601]` | PublishSyncLaw＋PublishStampLaw：一指令同改帳本（stage published＋published.links，每筆 `{platform,at,url}` 時間戳含時區，同片多平台各一筆，舊 date 相容）與主檔（`published`／`publish_urls`／`status`）；缺標題 exit 4；video-update `--link` 呼叫 | 是 |
| `$VS check` | 參照完整、無環、depth、slate↔videos 主檔狀態（片已上傳而主檔缺：post_render.py／drive-upload sync 會警告，建檔用 video-create `new.py`）、成片未掛主題／idea 空位重複；帳本↔`out/`↔Drive 版號落差（i129）；**PrereqOrderLaw**（i143：前備片未發布且發片序／序號不在前＝error）；講稿 callback 掃描與未跑 note-prereq 的已製作主題（warn） | 否 |
| `$VS next [--lane channel/genre] [-n 3] [--after SLUG]` | **下一部唯一查法**（ReleaseNextLaw：依 `release_seq` 第一部未公開、未暫緩者，不因 stage=hold／待審／處理中跳過；列狀態、卡在哪關、雲端連結、stage／status 不一致） | 否 |
| `$VS order [--lane channel/genre]…` | 唯讀：依前備拓撲排出各頻道×片種建議發片序（對照現行發片序與序號；排序建議，不是下一部） | 否 |
| `$VS seq SLUG｜V-id [--set N] [--after V-x…] [--clear-after] --why 理由` | 發片序 `release_seq`（頻道×片種各自一條；**非日期**，何時發由使用者自定）＋片對片依賴 `after`（故事片「上一集」等無主題的依賴） | 是 |
| `$VS lit [T-x｜V-x｜slug｜list｜queue] [--state fail｜ai-fill｜pass] [--why] [--gap 缺口…] [--quote 原話]` | LitGateLaw（i255）：主題文獻完整度三態；無 --state＝查詢（含各片能否排日／發片）；`list [--state S]`＝清單；`queue`＝AI 自補待辦＋建議補文獻指令；升 pass 須 `--why`（AI 補完）或 `--quote`（使用者過目） | 有 --state 才寫 |
| `$VS intro [SLUG｜V-x --pct N [--median M] [--type T]]` | 發布後 Intro 值回寫（`published.intro`）；無 --pct＝列已回寫清單與「需檢討開頭」旗標（開頭鉤子調研 C4） | `--pct` 才寫 |
| `$VS cover SLUG｜V-x… [--cover] [--title] [--desc] [--all] [--by 誰] [--at ISO8601] [--undo]` | CoverCheckLaw（i489）：記封面掛了沒、標題看過沒、說明欄看過沒（各記誰、何時）；可分項、多部；`--undo`＝改回未確認；只給片名＝查詢 | 帶項目才寫 |
| `$VS prereq T-x [--add T-y…] [--remove T-z…] --why 理由` | 補／改前備邊（note-prereq 漏記、記反；重算 depth，有環即擋） | 是 |
| `$VS evolve T-x [--to T-y…] [--remove T-z…] --why 理由` | CrossLaneEvolutionLaw（i156 B8）：跨頻道系列演進邊（雙向 evolves_to／evolves_from；同頻道、反向互指擋；不當前備、不擋發片序）；無 --to＝唯讀列出；`order` 尾段列跨頻道提示 | 是 |

其餘寫入子指令（`ingest`／`stage`／`merge`／`split`／`chapter`／`channel`／`cadence`）由各寫入點 skill 呼叫，見 SlateLaw「寫入點」。

## 規則

$$R_1\;\text{PrereqOrderLaw}（i143）:\;\forall v\in slate_{ready|scheduled},\;\forall p\in\text{Dep}(v)=slate(\text{Anc}(topic(v)\cup covers(v)))\cup after(v):\;published(p)\vee rank(p)<rank(v)；\;rank=release\_seq\succ serial；\;\text{跨 lane 不比}$$

$$\text{ResearchQueueLaw}（\;使用者\;1551）:\;research(t)\in\{pending,done,dropped\};\;\text{rank}=U\times I；\;U\leftarrow\{timely,\text{原話急迫字眼},\text{關聯片}\le14d\text{剛發布},\neg depth\ge5\}；\;I\leftarrow\{\text{前備關聯已發布片},\text{下游數},\text{lit gaps}\ge2\}；\;\text{外部熱度}\notin\text{自查}\to\texttt{--timely}\text{手標}$$

- 問法：`/video-slate-ledger research --rank`（依緊急×重要排待研究議題＋理由）；時事熱了 `research --timely T-x` 再排。

$$\text{LitGateLaw}（\;i255）:\;lit(v)=\min_{t\in topic(v)\cup covers(v)} lit(t)\;(fail\prec ai\text{-}fill\prec pass)；\;lit(v)\in\{fail,ai\text{-}fill\}\Rightarrow\neg\{\texttt{stage scheduled|published},\;\texttt{publish},\;\text{YT 排程}\}；\;\varnothing\;(\text{未評})\to\text{不擋，check 提醒}$$

- 欄位在 topics 條目 `lit`（`state／at／by／why／quote／gaps`），不另開帳本（一題多片共用一次評等）；單一寫手 `video_slate.py`。
- 掛點：`status` 末行顯示三態計數；`lit queue`（AI 自補入口）開發端每輪閒置或 reconcile 時跑；`check` 對 ready／scheduled 而被擋或未評的片 warn；硬擋在 `stage`（core）、`publish`、video-publish `yt_schedule.py`（佇列略過）。新主題入帳（note-prereq／`add`）同輪評 `lit`。

$$R_2\;\text{SerialUniqueLaw}（\;i266）:\;\forall\,lane:\;serial\;\text{唯一}（\texttt{check}\;error）；\;\texttt{channel}\;\text{改頻道}\to serial／release\_seq\;\text{於新 lane 排尾重給}；\;\text{進 production 定號優先沿用未占用的}\;release\_seq$$

- `channel` 改頻道重給時輸出 ↻ 提示，跑 `drive_rename.py titles` 改 Drive 前綴；`check` 另對發片序重複 warn。
- 序號 `serial`＝Drive 檔名（完工序，不重編）；發片順序看 `release_seq`（lane 已有發片序時，新片進 production 自動排尾）。發片前跑 `check` 0 錯誤＝順序合前備；`order` 給建議序，`seq` 寫入。純函式＝`videos-contract/scripts/video_slate_order.py`（`cfg_gate.py check` 共用：前備片未製作／未排前且講稿前 5 行無前情一句 → ⚠）。

跨片記憶（RecallLaw）：`python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_recall.py pick|check|mark`——`pick` 依 prereqs 列可回顧的已發布片與被口說次數、冷卻；`mark` 把本片口說回顧寫進自己 slate 條目的 `recalls`（被回顧次數由各片 `recalls` 加總推得，不另存計數）。律文＝`videos-contract/references/recall-law.formula.md`。

$$R_3$$ **LifecycleLaw（i235）**：`status`（審片迴圈，使用者看的軸）與 `stage`（製作管線，水位／序號在用）並存；stage 推進、fdef 裁定、Drive 交件（`version --drive-*` 新內容→待審核）自動帶動 status，人工審片結論用 `mark`。狀態表與業界比較＝`.ai-core/tasks/260101-demo-245d0a/references/i235-video-lifecycle-design.md`；Drive 對應目錄見 drive-upload StatusTreeLaw。

$$\text{PublishedFreezeLaw}:\;\min(publishAt)\le now\Rightarrow\neg\{\texttt{version}\;bump/set/drive,\;\texttt{stage}\;倒退/hold/drop,\;\texttt{mark},\;\texttt{publish}\;新連結\}\;(exit\;78,\;\neg force)；\;\texttt{feedback}\to\text{只留紀錄}；\;\texttt{--all-unpublished}\cup\text{sync-wip}\;\text{排除}；\;\text{排程片重做類寫入另須}\;publishAt-now\ge est+margin$$
（SSOT＝`videos-contract/references/published-freeze-law.formula.md`）

$$\text{WipLaw}:\;\begin{cases}\text{開修}（\texttt{version --bump}\,|\,\text{版號上調}\,|\,\text{活鏈}）\to in\_progress\\\neg\text{活鏈}\wedge(\text{3h 內 CHAIN\_FAIL}\vee\text{在補做佇列 queue*.txt})\to changes\_requested（\text{BusyOnlyLaw：處理中只給正在渲的片；published／on\_hold 不動}）\\\text{成片交件}（\texttt{version --drive-*}）\to in\_review\\\text{審過仍要改}\,\vee\,\text{新架構／流程／規則／定義}（\texttt{mark --all-unpublished --to changes\_requested}）\to changes\_requested\\\text{驗收}\to approved\;(\text{實驗頻道}\to on\_hold)\\\text{審完但先不發布}\,\vee\,\text{不在近期迭代範圍}\to on\_hold\end{cases}\;\xrightarrow{\text{寫帳}}\text{DriveReconcileLaw}$$

- 手寫鏈腳本（`chain-*.sh`）首行寫 `CHAIN_START` 到 `work/chain.log` 即被活鏈偵測接住，或鏈頭 `mark SLUG --to in_progress`。

$$\text{ExperimentKindLaw}:\;slate=\{release\}\cup\{kind{=}experiment,\;channel{=}experiment\}；\;\text{同一 }status\text{ 狀態機}\wedge\text{同一 Drive reconcile}；\;serial=release\_seq=lane=cadence=\varnothing$$

- 實驗測試片（展示片、A/B、樣式實驗）＝本帳 `kind=experiment` 條目（單一事實來源，不另開第二本帳），`genre`＝Drive 片種（micro／lecture／story），序號在實驗頻道×片種獨立計數、一次定號不重編，檔名 `{yyMMdd}-{NNN}` 同正式片規則；不進發片排程、不佔正式頻道序號、不進水位；驗收＝暫緩中（ExperimentHoldLaw）。
- 入帳三路：`$VS experiment SLUG｜Drive 檔名 [--status S] [--genre G] [--file-id F]`（冪等）；Drive relocate 遇實驗頻道帳本查無、反查得到主檔的檔 → 依所在狀態目錄自動入帳（drive-upload）；`feedback` 對帳本查無的片先入帳為實驗再改待修改。

$$R_4\;\text{ReviewFeedbackLaw}:\;\text{審片意見到達}\;(\text{中心／討論端轉送的審片 turn}\,|\,\text{TASKLIST 審片項登記})\Rightarrow\text{同一輪}\;\texttt{\$VS feedback}\to changes\_requested\;+\;feedback[\{at,quote,source\}]\to\text{Drive reconcile}$$

- 指令：`$VS feedback SLUG｜V-x｜Drive 檔名… [--from-turn TURN.md]… --quote 原話片段 --source 來源 [--date yyMMdd] [--force]`；`--from-turn` 直接從審片 turn 抽出引用的成片檔名（`yyMMdd-NNN - 中 | En.mp4`）。處理中＝已在修，只留紀錄不改狀態（`--force` 才改）；已發布／已捨棄不動。
- 開發端收到審片意見（session-develop 消費交辦、`/task-update` 登記審片 W 項）**先跑 `feedback` 再登記／開修**，不靠事後掃描補。判「已重做過」＝意見日期早於該片現行 Drive 版上傳時間 → 維持現狀。

$$\text{ReviewNotesLaw}:\;\texttt{feedback}\Rightarrow\text{同輪逐條登帳}\;\texttt{\{製作目錄\}/review-notes.json}\;(R_i:open\to fixed\to verified\,|\,wontfix)；\;\texttt{accept}\to\text{未關閉條目以驗收來源關閉並逐條 ⚠}；\;\text{audit\_all Feedback 閘}：\exists\,open\vee fixed\vee regress\;\text{失敗}\Rightarrow\text{擋上傳}$$

- 帳本 `feedback[]`＝審片事件紀錄（一則一列、原話截 300 字）；**逐條修補對帳**在 `videos-contract/scripts/review_notes.py`（`list --pending`／`fix --ref`／`verify --evidence [--present P::RE]`／`wontfix --quote`／`reopen`／`ingest` 從本帳回填）。律文＝`videos-contract/references/review-notes-law.formula.md`。

$$\text{ReviewVerdictLaw}（ReviewFeedbackLaw 雙向化）:\;\text{審片通過／驗收到達}\Rightarrow\text{同一輪}\;\texttt{\$VS accept}\to approved\;(\text{實驗片}\to on\_hold，\text{ExperimentHoldLaw})\;+\;feedback[\{at,quote,source,verdict{=}accept\}]\to\text{Drive reconcile}$$

- 指令：`$VS accept SLUG｜V-x｜Drive 檔名… [--from-turn TURN.md]… --quote 原話片段 --source 來源 [--date yyMMdd] [--force]`，介面同 `feedback`；冪等；處理中（尚未送審）只留紀錄（`--force` 才改）；已發布／已捨棄不動；帳本查無先入帳為實驗片。
- `$VS hold｜drop SLUG｜V-x｜Drive 檔名… --quote 原話 --source 來源`：審完先不發布→暫緩中｜不做了→已捨棄；留 feedback[verdict=hold｜drop]（處理中也可）。

$$\text{VideoBoardLaw}:\;Page=f(\underbrace{\text{發片帳本}}_{\text{審核／發布狀態唯一正本}},\;\text{審稿包勾記},\;\texttt{design/sample-verdict.json},\;\text{上傳帳本 file id},\;\text{部落格帳本 }articles[].video)；\;\text{每片一區}：film\succ sample\succ script；\;\text{頁面不記任何狀態、不手改}$$

$$\text{CoverCheckLaw}:\;ok(v)=\bigwedge_{k\in\{cover,title,desc\}}\texttt{cover\_check}[k]=\{by,at\}；\;\text{缺紀錄}=\text{未確認}；\;\texttt{thumb=ok}（\text{程式換上}）\nRightarrow\text{使用者已確認}；\;\text{追蹤}=\text{可發布}\cup\text{已排程}\cup\text{公開}\le14d$$

- 只有使用者（或使用者指定的代看者）明說看過才 `cover`；程式換封面成功、API 回 200 都不可代填。說「沒掛好」→ 同輪 `--undo`。
- 頁面「還沒掛好封面」列在可發布與已排程、最近已公開兩表之前；三處都並列「程式換封面」與三項確認欄。已公開片也可記（不改片、不受凍結）。
- 寫入需型別 `video-slate` 宣告 `cover_check`（object）；未宣告＝拒寫 exit 4。

- 使用者只看 `~/.ai-core/videos/VIDEO-LEDGER.md` 一頁，不翻卷軸；回報待審時給這頁的路徑，不另列清單。
- 叫審訊息附該片的**雲端資料夾**網址（內含影片與封面；頁面與 `review --paths` 都有）；寫「缺」就照實講缺，不可拿影片檔網址當資料夾。
- 自動更新點：帳本寫入（`mutate`）｜樣片裁定（`sample_verdict.py approve｜reject｜waive`）｜`lifecycle --sync-wip --apply`（對話期間約每 10 分鐘，接住新樣片、交審、排程到點）。內容沒變不改檔；失敗只警告。關閉＝env `VIDEO_SLATE_NO_BOARD=1`。
- 部落格文章片：部落格帳本該篇只寫 `video: V-…`（影片 id），審核與發布狀態不抄；本頁反查顯示「文章 {id}」，沒有審稿包且帳本為待定稿時用該篇 `script` 當影片稿連結。
- 樣片未登帳仍列待審並標「發片帳本還沒登記」：開發端看到就 `add`，登記後 drive-upload 才上傳樣片（SampleReviewLaw）。無口白公式短片（FormulaShortSampleFirst，判準見 `video-review-template` R1）：不掛 fdef、不進待定稿；`add` 後直接做樣片，樣片出來就列「待審樣片」。待審影片稿清單一律略過這類片。

$$R_5\;\text{ReviewAutoLedgerLaw}（\;交辦\;1001）:\;\text{turn}_{user\,|\,writer\text{-}main\,|\,writer\text{-}\{acs\}}\ni\text{片名}\vee\texttt{`V-x`}\xrightarrow{\texttt{h40}\;UserPromptSubmit／Stop}\text{判讀}\begin{cases}\text{捨棄字}\to\texttt{drop}\\\text{暫緩字}\to\texttt{hold}\\\text{時間碼}\vee\text{意見字}\to\texttt{feedback}\\\text{通過字（非條件句）}\to\texttt{accept}\\\text{衝突}\vee\text{無訊號}\to\text{只提醒}\end{cases}\to source{=}\{acs\}/\{turn\}\to\text{DriveReconcile}；\;\text{AuditGate}=\text{Stop：24h 內不確定／失敗且帳無該 source}\to\text{擋一次}；\;\text{通過字依該片目前哪一關分流（影片稿／樣片／全片／YouTube），SSOT}=\texttt{videos-contract/references/ok-flow-law.formula.md}$$

- 同 hook 順帶 WipLaw 保險：活鏈（chain.log 未收尾）的片帳本不是處理中 → `lifecycle --sync-wip --apply`＋Drive reconcile（不再只靠 reconcile 被別的寫帳觸發）。`stage`（帶動 status 的目標）與 `publish` 寫帳後也觸發 Drive reconcile（已發布→Drive 移垃圾桶）。
- 判讀核心＝`videos-contract/scripts/review_verdict.py`（`classify FILE` 唯讀試判；`scan [--apply]`；`audit`）；關閉＝env `VIDEO_SLATE_NO_REVIEW_HOOK=1`。

$$\text{DriveAutoSyncLaw}:\;\text{tool}_{Edit|Write|MultiEdit|Bash}\xrightarrow{\texttt{h41}\;PostToolUse}\begin{cases}\text{寫入檔}=\text{帳本}\to manual\text{-}edit\\mtime(\text{帳本})>mtime(\text{戳記})\to ledger\text{-}dirty\\now-mtime(\text{戳記})\ge 600s\to periodic\end{cases}\to\text{DriveReconcile}；\;\texttt{h40}\;\text{每輪同判（保底）}$$

- 涵蓋：手改帳本 YAML、Bash 直接改檔、`--no-drive` 批次、外部編輯器改帳 → 下一次工具呼叫（h41）或下一輪對話（h40）即排入 reconcile；Drive 漂移最晚 10 分鐘收斂（有對話活動時）。不用 cron、不改使用者層設定。戳記＝`~/.cache/fos-media/drive-reconcile.last`（`drive_reconcile` 排入、`lifecycle --sync-wip --apply` 收尾時蓋）。邏輯＝`videos-contract/scripts/video_slate_autosync.py`（`auto_reconcile`）；關閉＝env `VIDEO_SLATE_NO_DRIVE=1`。

$$R_6\;\text{RenderFailLaw}:\;\text{最新 chain.log 末標記}=\texttt{CHAIN\_FAIL \{階段\} \{時間\}}\xrightarrow{\texttt{lifecycle --sync-wip}}slate.render\_fail=\{stage,at,ver,requeued\}；\;status:\;\le3h\;\text{內新失敗且在待製作／待審核／可發布／處理中}\to changes\_requested（\text{其餘不動，WipLaw}）；\;\text{鏈重跑}\vee\text{完成}\to\text{清除}$$

- 每片只看最新（mtime）chain.log 的最後一個 `CHAIN_START｜DONE｜FAIL` 標記（其後 hwguard 等雜行不影響）。`requeued`＝`tasks/*/work/*/fix/queue.txt` 有該 slug（env `VIDEO_SLATE_FIX_QUEUE` 可覆寫）。同一失敗冪等不重記；`lifecycle`／`status` 首行顯示「⚠ 渲染失敗 N」，`lifecycle` 另列該段（階段＋時間＋版＋已／未排補做）；乾跑 `lifecycle --sync-wip` 的 JSON 含 `render_fail`。

$$R_7\;\text{SweepLaw}:\;\text{stage}_{1..k}\;(\text{依 order})\to\texttt{sweep exclude}\to\forall\,n\in\texttt{sweep next}:\;\begin{cases}\texttt{/note-prereq }n\;(\text{Step 3.5 入帳})\to\texttt{mark ingested}\\\text{判定不值得拍}\to\texttt{mark no-value --why}\end{cases}；\;|batch|\le5,\;[sub,\,sonnet]；\;\text{審查表}\xrightarrow{\text{ConceptMergeLaw}}\text{等使用者回覆才 merge／split}$$

- **掃到哪裡記在哪**：掃描進度記在本帳 `sweep` 段——階段 `W-*`（scope＝domains＋檔名 globs＋`[from,to)` 檔名區間，先符合者得；state planned→active→done 由紀錄自動推）＋逐篇 records（note／result ∈ ingested｜no-value｜excluded／why／ts）。未掃處見 `sweep status`「未掃」與 `sweep next`。一輪全範圍掃完 `sweep reset --apply` 清空（臨時段）。
- **階段劃分**（`sweep plan`）：learning → life＋spirit → work（思想球 → 2026 日期檔 → 2018–2025 日期檔 → 無日期檔）；組內依檔名排序切塊，每階段可掃（扣過濾）≤150 篇；一次只掃一階段，掃完才進下一個。
- **過濾規則**（零 LLM，常數 `video_slate_sweep.FILTERS`；保守：拿不準的不排除，留給逐篇判 no-value）：

| 規則 | 命中（檔名，除註明外） |
|---|---|
| log | changelog、development log、日誌、日記 |
| meeting | 會議紀錄／記錄／重點、例行會議、週會、月會、meeting minutes／notes、weekly meeting |
| progress | 工時、週報、月報、進度、待辦事項、timesheet、progress |
| date-only | 純日期檔名（`yyMMdd.md`、`yyyy-mm-dd.md`） |
| mail | 交接、email、handover |
| secret-file | 密庫檔名（`* API Key／Token／Password／Account.md`、`*recoverycode.md`、帳密、`*密碼.md`） |
| client-doc | 限 work：提案、計畫書、報價、合約書、契約書、quotation |
| fm-confidential | frontmatter `confidential／secret: true`，或 `share_scope／sensitivity／visibility／classification` ∈ confidential／secret／internal／restricted（`visibility: private` 是個人故事，不排除） |

- 每批跑完 `sweep status` 確認未掃數下降；`ingest`／`mark` 冪等。
- 概念聚攏審查表與缺口審補表彙整一次列給使用者，未回覆前不 merge／split、不補缺口。

## 流程

（六原子）

| 原子 | 做法 |
|---|---|
| create | 首次 `ingest`／`add` 時由 ledger_store 建實例 |
| read | `status`／`coverage`／`gaps`／`dups`／`series`／`check`；video-sort 開頭、note-prereq 報告尾顯示水位 |
| archive | slate 走 `dropped`／`published`；整本封存經 ledgers-contract |
| link | topic `notes`／`from` → 筆記與前備樹；slate `video` → videos 主檔；`distinct` 雙向互連 |
| sort | 系列內 topo 序（由淺入深）；coverage 未覆蓋新→舊 |

$$\delta(\text{video-slate-ledger})=\texttt{coverage}(\text{notes 池})\to\text{SweepLaw}(\texttt{/note-prereq}\times\le5)\to\texttt{ingest}\to\text{AtomLaw}(\approx3\,min\text{；過大拆、過小併})\to\text{審查表（ConceptMerge）}\to series\oplus slate\to\text{SlateLaw 寫入點推進}$$
