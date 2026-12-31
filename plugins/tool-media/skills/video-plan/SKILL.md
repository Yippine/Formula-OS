---
name: video-plan
description: "note/task/formula/主題 → video entity（主檔 md + Storyboard 分鏡腳本：四段型別 + 參考逐字稿 + 雙語簡報大綱）"
argument-hint: "[source | --next [--refresh]] [--track long|short|micro] [--slug <slug>] [--series <name>]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [videos-contract, ai-core-contract]
related: [note-to-topics, note-prereq, video-create, video-update, video-subtitle, video-rough-cut, video-sort, video-audit, note-read, task-read]
type: crud
context-cost: medium
scope: tool
---

# Video Plan（原 video-create；生成線＝video-clip，影片總入口＝video-create）
## 定義
$$\text{VideoPlan} = \text{NextMode}? \to \text{SourceResolve} \to \text{PrereqLoad} \to \text{SensitivityGate} \to \text{ProfileLoad} \to \text{TrackResolve} \to \text{StoryboardGen} \to \text{FileInit} \to \text{Confirm}$$
## 規則
> 職責邊界：**教你怎麼寫的歸本 skill，判你能不能發的歸 `video-audit`**。發布前檢查（1s/3s 實效、留存基準、字幕/視覺/metadata 閘）勿寫進本 skill。
## 架構
無腳本／hook；純流程 skill，呼叫 `videos-contract` 腳本與 `video-clip`／`video-script-template`
## 流程
## Step 0: NextMode（`--next`）
$$\texttt{--next} \Rightarrow \text{Source} = \texttt{nt\_topics.py next}(\texttt{.ai-core/notes/\_topics/topics.md})\text{.next}；\;\text{SSOT}=\texttt{notes-contract/references/note-topics.formula.md §6 NextLaw}$$

```bash
# 同一 Bash 呼叫先定義 xpkg＝XpkgSh v1（ai-core-contract/references/plugin-layout-law.formula.md §一）
NT=$(xpkg note-to-topics scripts/nt_topics.py) || exit 3   # 跨包 core-note；缺包依 FosGapLaw 推薦安裝
python3 "$NT" next --limit 3        # stale 先查：python3 "$NT" stale
```

- 取「提案序」第一個可排題：已講與已立項（先看發片帳，判準＝formula §6）跳過；**前備未發布 → 改取其根原子主題**（note-prereq OrderLaw），報告註明「由 X 改取」。
- topics.md stale → 一行提示（`--refresh` 才 AutoChain `/note-to-topics`）；`next=null` → 回報 skipped／gaps（缺口建議 `/note-create`）並結束，不臆造題目；exit 6（發片帳讀不出來）→ 停下回報，不改用別的方式挑題。
- 取到後：Source＝該題來源 note 清單（第一篇為主）、slug 由集名推、主檔寫 `topic_id`＋`sources`；接 Step 1。
- 晉升條件（PromotionGate，formula §6）：已發布且有觀看數據的影片 ≥ 20 支才評估拆出 `video-recommend`；未達前一律走本模式，**禁**另建推薦 skill。

## Step 1: SourceResolve
$$\text{Source} = \text{args}[0] \to \begin{cases}
\text{note/task/formula 路徑} & \to \text{Read}(\text{file}) \\
\text{entity 名稱} & \to \text{note-read} \mid \text{task-read}(\text{name}) \\
\text{純主題文字} & \to \text{直接使用（AI 以現有知識展開）}
\end{cases}$$

$$\text{DirName} = \texttt{\{yyMMdd\}-\{track\}-\{topic-slug\}}\quad(\text{yyMMdd}=\text{立項日；topic-slug}=\text{args}[\texttt{--slug}] \mid \text{ContentInfer 英文 kebab} \leq 40c)$$

$$\text{PathResolve}: \texttt{python3 "\$VP" resolve \{DirName\}}（\texttt{VP=\$(xpkg videos-contract scripts/video\_paths.py) \textbar\textbar exit 3}，XpkgSh v1 同一 Bash 呼叫先定義，見 ai-core-contract/references/plugin-layout-law.formula.md §一）\;（\text{exit 0}=\text{已存在}）\mid \texttt{new \{DirName\} --domain \{domain\}}\;（\text{新片落點；非白名單 domain 拒絕}）；\;\neg\text{自行拼}\;\texttt{.ai-core/videos/...}$$

$$(\text{DirName 已存在}) \to \text{警告} + \text{詢問：繼續（新 round）或取消}$$

## Step 1.5: PrereqLoad
$$\exists\,\texttt{\{yyMMdd\}-prereq-\{slug\}.md}\;(\text{來源 note 同容器}) \Rightarrow \text{主檔加}\;\texttt{prereq\_depth}\text{＋}\texttt{prereqs: [...]}；\;\text{depth}>0 \Rightarrow \text{StoryboardGen 開頭補一段 [talk]「前情一句」（白話帶過最近一層前備或導流該前備片）}；\;\nexists \wedge ch\in\{ai\text{-}brain,mind\text{-}science\} \Rightarrow \text{提示先跑}\;\texttt{/note-prereq}\;(\neg\text{擋})；\;\text{SSOT}=\texttt{notes-contract/references/note-prereq.formula.md §6}$$

## Step 2: SensitivityGate（結構性，非 Advisory）
$$\text{Scan}(\text{source}) \ni \{\text{客戶名/人名/標案/內部專案代號/未公開狀態}\} \to \text{ABORT 生成} + \text{列出命中項} + \text{詢問去識別化方案}$$

> 頻道與人聲語言（ChannelVoiceLedger）：選頻道、定 `voice_lang` 一律查 `videos-contract/references/channel-voice-ledger.yaml`（`scripts/channel_ledger.py` 的 `channel_hint`／`voice_for`）；兩邊關鍵字都命中＝歧義、交使用者；未列題材預設 `en`。

## Step 3: ProfileLoad
$$\text{Profile} = \begin{cases}
\exists\;\texttt{.ai-core/personas/ray/ledgers/creator-profile.md} & \to \text{載入（調性/受眾/術語/視覺律/開場紀律注入後續生成）} \\
\sim\exists & \to \text{skill 內建預設值} + \text{提示「未設定 creator-profile」}
\end{cases}$$

> 恆定 vs 情境分層：Profile 管頻道級恆定值；單片主題/hook 屬 per-video 情境，不回寫 config。

**CastPersonaLoad（AutoChain）**：教學片（AI 大腦／心靈科學）企劃同步讀主持人與 UU 個性特色帳 `ledger_store.py render cast-persona --persona host`、`--persona ai-hamster`，依頻道取 `channel` 互動模式；分鏡表須排出中段（15%–85%）主持人↔UU 互動段與夢想宣示點，並為至少一幕媒體畫面寫「觀眾處境」（→ spec `hook_viewer`，UiGate U9／U10）。

## Step 4: TrackResolve
$$\text{Track} = \text{args}[\texttt{--track}] \mid \text{Infer}\begin{cases}
\texttt{long}（> 60s；講述型預設 \sim 3\text{min，range 2:30–4:00，超過先拆集；Profile.track\_defaults 優先}） & \text{完整理論/實作/成果數據；電影短片／歌詞 MV 等 >60s 片種依 video-create types.yaml} \\
\texttt{short}（\leq 60s\;\text{硬上限}） & \text{單一亮點/趨勢/靈感} \\
\texttt{micro}（15\text{-}40s\;\text{目標值}） & \text{單一驚奇點釣鉤：痛點} \to \text{方法閃過} \to \text{結果，留資訊缺口導流指定 long}
\end{cases}$$

$$\text{series}: \text{args}[\texttt{--series}] \to \text{集} \times \text{揭露層級排程單位（對應 M0-M5 分層或 task 分階段結構；每集尾埋下集鉤）}$$

## Step 5: StoryboardGen（AtomicLaw）
$$\text{AtomicLaw}: 1\,\text{片} = 1\,\text{原子主張} + 1\,\text{SESE demo}；\;\text{完整性由系列（[[link]] 互引）承載}$$

$$\text{PoolFirstLaw}: \text{storyboard}=\text{編排}\circ\text{口語化}(\text{Pool}(topic \cup covers))；\;\text{先跑 }\texttt{video\_slate\_atom.py}（\text{過大拆、過小併}）\to\text{逐要點排進分鏡段或標未引用}；\;\neg\text{新增池外事實}；\;\text{SSOT}=\texttt{video-audit/references/pool-gate.formula.md}$$

$$\text{TopicScopeLaw}: \text{主題過載}\Rightarrow\text{拆題}；\;\text{判準}=\text{原子性（一片一主張）}\wedge\text{時長上限（AtomLengthLaw}\le225\,s）\wedge\text{平台政策}\wedge\text{頻道主張}；\;\text{拆出者}\to\texttt{video\_slate.py add}\text{ 另立原子＋prereqs 互指}；\;\text{不值得拍}\Rightarrow\text{wontfix 放棄並記理由}$$

- **改題 vs 保留原題**：子概念講不完就拆，不硬塞進本片；四判準都過才保留原題，理由寫進 fdef。放棄也是選項：題目重複既有片或不扣頻道主張＝標 wontfix、寫一句理由，不為排程硬拍。
- 拆出的原子同輪入帳並寫前備（BarrierGate／CardGate 才查得到），本片講稿一句預告帶過。

生成 `storyboard.md`，每分鏡段標型別：

$$\text{Segment 型別} = \begin{cases}
\texttt{[talk]} & \text{純口播（畫面=前段延續或字卡）} \\
\texttt{[slide]} & \text{AI 簡報頁（文字/數據/版面/動效；標題/術語中英並排，}\textbf{禁}\text{整句雙語）} \\
\texttt{[figure]} & \text{生圖（例外：僅排版無法表達的架構/隱喻圖；預設 0 圖）} \\
\texttt{[demo]} & \text{實操演示（附 runbook：具體指令} \to \text{預期輸出} \to \text{證明論點）}
\end{cases}$$

每段附四件：**參考逐字稿 Reference Script**（中文完整逐字稿，導引定位不強制照念）、**英文跟讀稿 v1**（口語化非直譯，短句利跟讀；**DubTiming**：每段字數 ≈ 預估畫面段秒數 × 120WPM × 0.9）、畫面指示（上畫面的字第一稿就寫英中對照、人聲語言在前，照 `video-script-template` 規則 4 ScreenTextBilingualLaw）、預估秒數。

尾節：hook 候選（long → 3 切片點；short/micro → 3 標題/開場 hook，micro 開場須符合 Profile.opening_discipline：第 1 秒畫面即結果）。

**FormulaShortSampleFirst**：$$\text{無口白公式短片}（\texttt{\{yyMMdd\}-micro-formula-*}\vee\texttt{playlist\_class=formula-short}，\text{且無口白檔}）\Rightarrow\text{跳過逐字稿、審閱包與審稿勾}\to\text{直接做樣片送審（整支短片即樣片）}（\text{同系列已連過 3 支樣片者依 }\texttt{video-create/references/sample-gate.formula.md}\text{ SeriesWaive 直接送成片}）；\;\text{要加口白}\Rightarrow\text{先建 }\texttt{design/script.md}\text{（有這個檔才認得是有口白的片）}\to\text{回一般審稿}；\;∵\;\text{不說話的片看講稿判斷不了}；\;\text{執行者}=\texttt{review\_pack\_gate.formula\_short}$$

**ScriptWithPlanLaw**：$$\text{新一波片清單送審} = \text{def（formula）} \oplus \forall\text{有口白的片}\,\text{完整逐字稿}（\text{口白全文}\,\text{依}\,\texttt{video-script-template}\,\text{格式，含分幕／角色／字卡字}）$$ **ReviewPackLaw**：def＋逐字稿一律以審閱包送審——製作目錄 `review-{yyMMdd}/` 三檔 `script.md`（口白只點名＋complete 等級逐幕 UI 規格）、`formula-def.md`（定義／架構／流程／規則四面＋UI 語意律）、`review.md`（首審寫「首審：無前版」）＋`diagrams/` 程式精雕圖稿（`manifest.yaml` 全 pending，未核准不得入片），照 `/text-to-template video-review --variant fdef|script|review` 寫，送審前跑 `python3 {video-audit}/scripts/review_pack_gate.py submit {製作目錄}`（SubmitGateLaw：check --require＋`review.md` `## 審片帳對照` 逐條符合審片帳（該片 review-notes.json＋slate feedback＋`~/.ai-core/videos/review-lessons.yaml` 跨片律）＋以審稿包講稿重跑稿面閘（`audit_all.py --script`，含 Persona P1b）；exit 1 不送；送審清單列入前 `ready {製作目錄}` 須 exit 0）；`formula-def` 的 `skip` 若點名別的原子主題，該 T-id 須已入帳（缺就 `video_slate.py add --stage idea`）。核准後講稿與幕表照 `video-script-template` 轉成 `design/script.md`（尚無製作目錄則放該波審查目錄 `{wave}/scripts/{slug}.md`）。審查清單逐部給檔案連結，**逐字稿連結在前、formula def 在後**（ScriptFirstReviewLaw；仍須審 def）；只送 def 不送稿＝退件；∵ 使用者讀稿即能發現問題，免渲染後反覆調整燒 token。機械閘＝`video-create/assets/v6-kit/run_v6.sh` 開頭（無非空 `design/script.md`／`script.tts.md` 則 exit 5；既有片自然通過；`V6_SCRIPT_GATE=0` 略過）。

## Step 6: FileInit
**主檔**（`video_paths.py new` 的 `md`＝`.ai-core/videos/{channel}/references/{DirName}.md`；製作目錄＝`work`＝`.ai-core/videos/{channel}/resources/{DirName}/`；mkdir -p）：

```yaml
slug: {DirName}
title: "{中文顯示名}"
title_zh: "{中文上片標題}"   # TitleNameLaw：＝YouTube 中文標題＝Drive 檔名中文段（見 videos-contract/references/title-name-law.formula.md）
title_en: "{English Upload Title}"   # Title Case、空格分詞、無連字號
track: long | short | micro
series: {args[--series] | null}
episode: {n | null}
prereq_depth: {0＝根原子主題 | n | null}   # Step 1.5 PrereqLoad；無 prereq 檔＝null
prereqs: []   # 上游前備主題（prereq 檔的節點標題）
channel: {頻道 ai-brain|mind-science|experiment|使用者層頻道}
status: script   # SSOT＝videos-contract StatusLaw
platforms: [youtube, douyin]
source: {source path | topic}
sources: []   # 來源 note 路徑清單（--next 帶入；video-update --link 發布時與 note expressed 雙向互連）
topic_id: {topics.md 的 topic_id | null}
publish_urls: []   # 發布後由 video-update link 填入
published: []   # PublishSyncLaw：[{platform, date, url}]，經 video_slate.py publish 同步帳本
hooks: []
content_provenance: self_made
resource_status: local
backup:
type: {recording|footage|story|music|lecture|talk|documentary}   # 內容類別（非長度）；SSOT＝video-create/references/types.yaml
share_scope: {work|personal}   # 未確認＝personal
created: {today}
modified: {today}
```

**storyboard.md**（製作目錄內）：Step 5 全文。

**發片帳本**（SlateLaw；SSOT＝videos-contract）：主檔建好即推進帳本到 `script`（缺條目自動建；同題 idea 空位改掛本片）。

```bash
# 先定義 xpkg＝XpkgSh v1（見 Step 0）
VS=$(xpkg videos-contract scripts/video_slate.py) || exit 3   # 跨包 core-video；缺包依 FosGapLaw 推薦安裝，本步略過並在 Confirm 註明
python3 "$VS" stage --video {DirName} --to script --channel {ch} --format {track} [--topic T-{topic_id}]          # 筆記池：ai-brain／mind-science
python3 "$VS" add --channel {圖片池頻道} --pool image --video {DirName} --topic-title "{中文顯示名}" --format {track} --stage script --source {照片目錄} [--series S-img-{相簿} --series-title "{相簿主題}"]   # 圖片池：不畫前備邊，系列＝相簿主題
```

## Step 7: Confirm
```
✅ Video planned

Path:     .ai-core/videos/{channel}/references/{DirName}.md（製作目錄 resources/{DirName}/）
Track:    {long | short | micro}  Series: {series | —}
Profile:  {loaded | 內建預設}
Segments: {N} 段（talk:{n} slide:{n} figure:{n} demo:{n}）
Gate:     SensitivityGate {pass | 去識別化後 pass}
Slate:    {V-{DirName} → script | 略過原因}
Review:   review-{yyMMdd}/（script｜formula-def｜review｜diagrams n 張 pending）review_pack_gate submit {PASS|FAIL}
Next:     人調 storyboard → 錄中文（草稿導軌）→ video-rough-cut → 標題定稿即 video-thumbnail draft（封面草圖隨稿送審）→ 發布前 video-audit
```

---

$$\delta(\text{video-plan}) = \text{NextMode}?(\text{已講／已立項跳過；前備未發}\to\text{根原子}) \to \text{SourceResolve}(\texttt{\{yyMMdd\}-\{track\}-\{slug\}}) \to \text{PrereqLoad}(\text{depth>0}\to\text{前情一句}) \to \text{SensitivityGate}(\text{ABORT+去識別化}) \to \text{ProfileLoad}(\texttt{personas/ray/ledgers/creator-profile.md} \mid \text{預設+提示}) \to \text{TrackResolve}(\texttt{long}\sim3\text{min} \mid \texttt{short} \leq 60s \mid \texttt{micro 15-40s} + \text{series}) \to \text{StoryboardGen}(\texttt{[talk][slide][figure][demo]} + \text{參考逐字稿} + \text{EN v1[DubTiming 120WPM×0.9]} + \text{demo runbook} + \text{hooks}) \to \text{FileInit}(\text{主檔} + \text{storyboard.md} + \text{帳本}[\texttt{video\_slate.py stage}\to script]) \to \text{Confirm}(\to \text{video-audit 發布閘})$$
