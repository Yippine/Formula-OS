# Video Audit：AuditAll 附屬律全文（SKILL.md Step 4.5）

> 各律出處與原話見 `resources/ledgers/cases.ndjson`；各閘算法細節見其腳本檔頭。

## 1. 入口

- **EntryLaw**：全部閘都從 `audit_all.py` 進，不逐閘手跑（∵ 檢查項多，逐項重複檢查會返工）；批次排查 `audit_all.py .ai-core/videos/ai-brain/resources/{slug}…`（多片一張表）。不過 → 依 route 串 videos／notes 相關 skill 補齊 → 重跑到全過。改講稿＝重做片 → 走 `video-update` RemakeGate；本 skill 只判與派，不親寫稿（SKILL.md R1）。
- **片種分流**：故事片（帳本 genre＝story）自動略過 Complete／Pool／Barrier／Depth／Card，並由 Pace 閘用 C4 同一把 PACE 尺補檢；教學片語速已在 C4，不跑 Pace。展示片見 DemoProfileLaw。
- **route 對照**：Card→`note-concept-card`（缺欄自動串 `note-complete`／research）｜Barrier→`note-prereq`＋`video_slate.py add／prereq／seq`｜Source→`/task-run -w research`＋FixNow｜Pool→`note-complete`｜Complete／Depth→`teach-style` MergeLaw／LineageLaw｜Bilingual→`video-subtitle`｜Recall→RecallLaw｜Integrity→`references/integrity-gate.formula.md`（不過＝不上傳 Drive）｜Route→`video_slate.py channel --to …` 或改講稿語言重配。
- **Route 閘**＝頻道歸屬（RT1）＋人聲語言（RT2）比對 `videos-contract/references/channel-voice-ledger.yaml`（單邊命中才判；pins pending＝只警告）。
- **ReviewPackGate** 已入 `GATES`（PASS 0／WARN 3 不擋，FAIL 1 擋）；送審前仍在 video-plan／video-update 跑 `--require`，未公開片排查用 `review_pack_gate.py scan`。

## 2. 面向與閘清單（AuditFacetLaw／GateList；SSOT＝`scripts/audit_all.py` `GATES`＋`scripts/facets.py`）

| 面向 | 閘與碼 |
|---|---|
| ①定位 | Barrier B1–B6／Recall／Route RT1／C1／C5 |
| ②真確 | C2–C3（「接近 truth」＝C2）／Depth D1–D8／Card（check＋M1–M4）／Source S1–S7／Pool P1–P4 |
| ③表達 | C4／Pace／Ui／Stance／PersonaGate／Hook／StoryRoom SR1–SR5 |
| ④成品 | Feedback F0–F3／Integrity／Bilingual L1–L5／Q1–Q3（含 `SUB-OVERFLOW`）／RT2／Cover |
| ⑤安全 | N1 署名／個資／機敏（永不豁免） |

報告與 `audit-stamp.json` 另按此五面向分組；舊閘名與碼不變（audit-waiver、drive-upload AuditGate 照舊比對），碼級歸屬見 `scripts/facets.py` `CODE_FACET`；新指標掛進既有面向，不再新增閘。

- **UiGate**（`teach-style/scripts/ui_gate.py check`；依 teach-ui-catalog §1 能量排序、§2 觸發表、§10 BgMixLaw；FAIL exit 5 擋、WARN 不擋；不過訊息帶 U 碼）：U1 連發字卡·U2 字卡比例·U3 比較無表·U4 觸發表·U5 多樣性·U6 心靈科學圖影音密度·U7 字卡底·U8 BgMixLaw（深色都市／AI 圖動畫幕／去背件）·U9 情節連結（hook_viewer）·U10 中段能量出現（UU 不只在開頭與片尾）。v7 片另加 U11 動態覆蓋（展示場幕數／動態講解幕比例／能量層）·U12 背景動態感（白板筆畫、背景靜止），規則＝`teach-style/scripts/ui_gate_v7.py`，舊片不判。全片種另加 U13 英主中輔·U14 內部代號·U15 空殼圖／小一戳，教學片 U16 資訊密度預算（表格／首見大圖上限、同幕並排、可讀單位、冷卻），規則＝LegibleUiLaw `teach-style/scripts/ui_legible.py`＋catalog §14。route＝teach-style 改 `design/spec.py` 的 `el`／背景＋video-create 重跑 `build_v6`。現成教學片全閘、不追溯豁免（`ui_legacy`／`u8_strict` 都忽略）；無 `design/spec.py` 或 variant 非教學片＝不適用。
- **PersonaGate**（人與氛圍，host-uu 機械層；`facets.py persona`）：P1 UU 中段 0 句＝FAIL；P1 空區／P2 中段無來回／P5 純陳述 > 80%／P7 無夢想句＝警告；無 UU 的片不適用；P3／P4／P6／P8（LLM rubric）與 P9／P10（上片數據）屬後續。

## 3. 降級、豁免、戳記、渲前

- **WarnDemoteLaw**：$\text{警告不擋}=\text{Recall（整閘 exit 1）}\cup\text{Bilingual}\{L1,L4,Q1,Q2,Q3\}\cup\text{Source}\{S1,S5,S6,S7\}\cup\text{Pool}\{P1,P2,P3\}\cup\text{Ui}\{U3\}\cup\text{Hook}\{H0,H4,H5\}$；該閘不過碼**全數**落在警告集才降級（結果標 `warned`、報告列 WARN、戳記記 `warned`），混有他碼照常擋；Bilingual L2／L3／L3b／N1、Source S2–S4、Pool P4、Ui 其餘碼、其他閘語意不變。降級先於 AuditWaiver 判，仍擋者照常可由使用者裁定豁免。

$$\text{AuditWaiverLaw}:\;\texttt{vN/design/audit-waiver.json}=[\{gate,code,reason,verdict\_ref,by\}]；\;\text{五欄缺一拒收},\;by=\texttt{user},\;verdict\_ref\to\text{使用者裁決紀錄}；\;\text{該閘不過碼全被列入}\Rightarrow\text{⚠ WAIVED（不擋，仍列報告與戳記 }\texttt{waived}\text{，理由進戳記）}，\text{一碼未列}\Rightarrow\text{照擋}$$
$$\text{可豁免}=\text{使用者已裁定的內容閘警告}（\text{如片長偏多 C3、演化鏈前身缺出處 D8}）；\;\text{拒收}=\{P*,LG*,\text{secret},\text{pii},\text{license}\}\cup\text{Stance 閘}\cup\text{不過碼無法解析的閘（Route／Pace／Integrity／Card 等）}；\;\text{禁}\{\text{AI 自行豁免},\text{為過閘而代寫}\}$$
$$\text{AuditStamp}:\;\text{完整審核（不帶 }\texttt{--only}／\texttt{--skip}\text{）}\to\text{每片寫 }\texttt{vN/work/audit-stamp.json}；\;\text{閘本身出錯＝不過}；\;\text{drive-upload FinishedGate}:\;\text{缺戳}\vee\text{未過}\vee\text{戳記早於成品 mp4}\vee\text{戳記壞掉}\Rightarrow\neg\text{上傳}；\;\therefore\text{成品渲好}\to\text{完整 audit\_all 全 ✅}\to\text{sync}$$
$$\text{GateSetStamp}:\;\texttt{gateset}=\text{hash}(\text{閘名}＋\texttt{GATESET\_VERSION})；\;\text{閘集變動}\Rightarrow\text{舊戳記失效，重跑完整 audit\_all}；\;\text{AuditGate 以 }\texttt{audit\_all.stamp\_current(stamp)}\text{ 比對（drive-upload }\texttt{drive\_gate.audit\_state}\text{ 接線待補）}$$
$$\text{DemoProfileLaw}:\;\exists\,\texttt{vN/design/room.json}\Rightarrow\text{room-kit 展示片（無講稿、無 sources）}\to\texttt{scripts/demo\_gate.py}\text{ 只跑 Integrity（字幕時序／配音音軌對齊）＋Tech（1920x1080、時長對 manifest、響度 −14 LUFS ±1、true peak ≤ −1.5，同 qa.py A1／A2）＋Bilingual（中英皆有、中文不以標點開頭）}；\;\text{其餘閘}=\text{「不適用（展示片）」，非 ✅ 非 ❌}；\;\text{demo 組全過才寫戳}（\texttt{profile: demo}＋\texttt{na}\text{ 清單}），\text{drive-upload AuditGate 只認 pass＋時間、照常放行}；\;\text{教學片（無 room.json）跑全閘}；\;\text{禁偽造戳記或繞閘}；\;\text{IterateFirstLaw：先改規則再改腳本}$$
$$\text{ApprovalTickLaw（SSOT＝}\texttt{video-review-template}\text{〈審稿勾勾〉）}:\;\neg\text{打勾}\Rightarrow\neg\text{生片重渲}；\;\text{審過}=\text{講稿＋圖（formula-def 為 AI 自審，不要求勾；UserReviewScopeLaw）}；\;\text{最新審稿包 }\texttt{script.md}／\texttt{diagrams/}\text{ 任一未勾（}\texttt{approved: true}\text{＋hash）}\vee\text{勾後本文被改或圖重產}\vee\text{圖閘 D2／D3 不過}\Rightarrow\texttt{audit\_all.py --prerender}\text{ 報 }\texttt{Approval}\text{ 不過}\wedge\{\texttt{run\_v6.sh},\texttt{rerun\_v6\_chain.sh}\}\text{ exit 8}；\;\text{不適用}=\text{展示片、無審稿包舊片}；\;\text{指令與掛點見 }\texttt{references/review-pack-gate.formula.md}$$

- **PreRenderAuditLaw**（先過稿、先過稽核再渲）：入佇列預檢 `audit_all.py --prerender <vN>`、分側、戳記與 exit 7 全在 `references/prerender-audit.formula.md`。

## 4. KitRuleGate（Integrity K1–K11；全過才留在 `待審核`）

- **K1**：組片時間（vN/work/build.json mtime）早於 `video-create/assets/v6-kit/kit-rules.json` 任一規則 `since` → FAIL，route＝重渲（`needs: sofa`＝有客廳幕才查）。現收 RoomV6SofaLaw（客廳新外型互動）、NameCardOnceLaw（名稱卡只在第一次進客廳亮、頭貼不亮）、FigPopLaw／DropFadeLaw／SubStillLaw／AvatarNoPopLaw／SceneXfadeLaw。渲染器新增行為規則 → 同輪在 kit-rules.json 加一行（∵ 規則無稽核閘必退化）。客廳幕判定兼讀 build.json `bg: sofa`（room-kit 路由的片 spec.py 無字面 sofa，CastGate 同受惠）。
- **K2–K11** 為內容閘（`scripts/flash_gate.py`＋`integrity_gate.look_churn`），讀 `comp/data/{timeline,spec,room}.js`，不看渲染時間（`since: null`），舊片也抓得到；FAIL 都重渲，不手改成片：

| 碼 | FAIL |
|---|---|
| K2 IntroWideLaw | 第一次進客廳名稱卡（幕首 +0.4 s 亮 3.2 s）與近景（shot≠two）重疊 ≥ 1 s（< 1 s 只剩淡出尾巴，放行）；渲染器 `room-kit/v6_sofa.py hold_intro_wide` 於卡淡出前維持全景 |
| K3 EdgeHoldLaw | 客廳幕（`room.js` beats）每幕（`cut: true` 起算）內任一次姿勢／位置／鏡頭變動距幕首（轉場進入）或幕尾（轉場離開）< 1 s（`EDGE_HOLD_S`；溶接 0.5 s＋至少 0.5 s 全亮）；渲染器 `room-kit/v6_sofa.py hold_edges` 不動、沿用前一拍 |
| K5 SubStillGate | 同一字幕 cue 期間欄位（置中⇄客廳近景右欄）改變；已套 SubStillLaw＝定格則不判；CueSplitLaw 拆出的半句 `split:1` 容忍少數欄位 ≤ 0.5 s |
| K4／K6／K7／K8／K9 | LookDwellLaw 姿勢／表情連換 < 1.5 s／AvatarPopGate 頭貼片段（說話區間扣客廳幕）< 0.8 s／FigFlashGate 人物顯隱區間 < 1.5 s／CardDwellGate card／big／word 可見秒數 < 每字 0.25 s（2–6 s）／ListenerReactGate 聽者表情與字幕同時切 |
| K10 SceneMidCueGate | 進出客廳幕的轉場點落在一句字幕中段（距 cue 頭尾各 > 0.3 s）＝角色講到一半瞬移 → 轉場點挪到句界 |
| K11 CardUnitGate（不需客廳幕） | bars 列缺 unit（`text` 取代數字時，字裡要自帶單位如 `37%`；`used well` 這類形容詞不算）、scale 階梯數字缺 unit、bars／scale／table／pie 無內容、card／big／word 無文字 |

## 5. 單閘判準與鏈

- **FigureGate**（`scripts/figure_gate.py`，audit_all `Figure` 閘）：F1 beats 涵蓋缺口／缺姿勢（渲前可判）；F2 成片客廳幕抽 30 fps 幀抓人物閃現（A-B-A 消失又出現）與透明度凹陷（渲後）；F3 AvatarBlinkGate 進出客廳前後看成片的頭貼圓框，亮起又消失 < 0.8 s＝閃現（渲後；∵ K6 只讀資料，渲染器沒套 AvatarNoPopLaw 時看不出來；UU 頭貼對比較低會漏：模擬閃現 13 次抓到 10 次、主持人 104 次抓到 103 次）。根因修在渲染器：NoOpacityDipLaw（room-engine.js `figLayers`，∵ 兩層半透明疊合不透明度只剩 75%）、SofaSameRoomLaw（客廳→客廳溶接整幅 over，不走人物中點圖層）；kit-rules 有時間規則，舊渲染片由 K1 列需重渲。測試含 `video-create/assets/room-kit/tests/test_fig_layers.py`。
- **SyllablePaceLaw**（`scripts/syllable_pace.py`，併入 C4／PaceGate；讀 `audio/voice/segments-timeline.json`）：每個配音段（一句）算「音節／有聲秒」，單句超上限即 FAIL（∵ 平均數會吃掉單句念太快）；門檻 en 6.0、zh 6.3 音節／秒（38 部已配音片逐句 p99 5.69／6.05 上取；中位 en 3.81／zh 4.38）；< 1.5 s 短句不判。英文用規則式母音群＋例外表，數字／年份／單位／縮寫先展開成念法再數（GPT＝3、16 GB＝5、2024＝5）；中文一字一音節，夾雜英數同法展開。不過 → 依訊息列的句序與需補秒數放慢該句 rate 或拆句，只重配該段。
- **L5 SUB-MISPAIR**（`bilingual_gate.py`）：cue 中英欄位錯位（en 欄是中文／zh 欄無中文）、單一語言相鄰三條「甲、乙、甲」交錯重複（兩語言同時交錯＝台詞真的重複，另一語言三條同一句＝長譯文沿用，都不算）、cue 時序倒退或重疊、bilingual.srt 區塊數 ≠ cue 數，任一＝FAIL 重出字幕。相鄰問題歸屬：字幕寬度＝L2 SUB-OVERFLOW（PIL＋渲染字型實測，中英皆測；過長 cue 先由 video-subtitle 依語意單位自動拆分）；跨場景移位＝K5；句尾副詞＝clause_cues TailAdverbLaw（too／either／as well／again／though／anyway／instead 綁前子句）。
- **OutroVoiceGate**（`scripts/outro_voice_gate.py`；OV1–OV3 見檔頭）：頻道有核可預錄收尾人聲 ⇒ 成片片尾自介段 ≡ 預錄檔，且每條呼叫 `splice_outro.py` 的鏈都接上它（pytest 掃全部鏈）；無預錄檔頻道不適用。∵ 素材備好但鏈沒接＝規則無稽核閘必退化。
- **PitSyncGate**（`scripts/pit_sync_gate.py`；PS0–PS4 見檔頭）：片尾提示顯示秒數 ≡ 主持人講到那句的起點；規則與適用範圍 SSOT＝`video-endcard-template` PitSyncLaw。缺資料＝不過。
- **NameReadingGate**（`scripts/name_reading_gate.py`）：含專名（讀音詞表內的名字）的 TTS 段須帶換讀音證據（`extra.lex`），缺＝FAIL → 重跑 text-to-speech tts_segments（預設讀音詞表）只重生含專名的段。
- **HookGate**（`scripts/hook_gate.py`，閘名 Hook）：擋——H1 前 5 秒有問候／自介／頻道詞、H2 前 5 秒無旁白或字幕（標題／logo 卡佔開頭）、H3 標題關鍵詞未在前 30 秒字幕重現（故事片不判，守「不說破」）；只警告——H4 前 30 秒畫面變化 < 5 次、H5 前 30 秒有訂閱／按讚請求、H0 缺資料（數字為起始值，待自家 A/B 校準，改檔頭 HOOK_* 常數）。已公開（frozen）片不適用，不追溯 001／002。
- **StoryRoomGate**（`scripts/story_room_gate.py`，閘名 StoryRoom；律文＝`story-style` StoryRoomOutroLaw）：AI 大腦頻道故事片（slug 含 `long-story` 或 `variant: story`）結尾須有主持人＋大 UU 客廳閒聊幕。FAIL：SR1 結尾幕段無 UU 台詞｜SR2 講稿空／缺 channel／閘出錯（別當通過）｜SR3 客廳幕 < 3 句或單方開口｜SR4 講稿有對話但 `shots.md` 最後內容幕非 `bg: sofa`｜SR5 `design/outro.cues.json` 存在時收尾卡起點 t0 < `shots.md` fiction-chat 幕結束秒（收尾卡蓋住客廳幕＝成片沒有沙發幕；設計通過不代表成片有；渲前由 `outro_cues` 產 cues 後即可判，跳過時必印原因）。非故事片、心靈科學故事片 exit 0 但必印 `SKIP … 不適用——原因`，不靜默。
- **FeedbackGate**（`videos-contract/scripts/review_notes.py gate`，閘名 Feedback；律文＝`videos-contract/references/review-notes-law.formula.md`）：該片 `review-notes.json` 逐條對帳——F0 發片帳有審片意見但未逐條登帳（先 `ingest`）｜F1 仍有待修｜F2 已改未驗證（改了沒驗＝沒改）｜F3 已驗證條目的回歸檢查（`--present`／`--absent`）在本版失敗（例：紙張 UI 消失）→ `reopen`；無意見帳且發片帳無意見＝SKIP（印原因）。
- **CoverGate**（`video-thumbnail/scripts/thumb.py cover`，閘名 Cover，渲後才判、渲前預檢略過；律文＝`video-thumbnail/references/thumbnail-spec.formula.md` §6）：長片（所有頻道）封面須英文（主）＋繁中＋簡中三版且字與語言相符（缺哪版訊息列出）｜三張各過單張規格閘（黑邊、背景糊、舊規格）｜任一版近單色格占比 > 0.20＝背景空洞；未公開片 FAIL、已公開片（PublishedFreezeLaw 凍結）只 WARN。
- **ChainFailReasonLaw**：`audit_all.py` 非 `--json` 模式報告末尾每片印一行 `AUDIT_FAIL {片}：{閘} {原因首行}；…`／`AUDIT_PASS {片}`（`--prerender` 為 `PRERENDER_FAIL／PRERENDER_PASS`）。任何鏈腳本呼叫 audit_all 失敗時，`CHAIN_FAIL`／`ONE_FAIL` 行附上 `grep -m1 '^AUDIT_FAIL'` 的內容（截 500 字），不只寫閘名；全文留 `work/audit_all.log`。
- **GateRolloutLaw**：新閘或閘門檻改動合併前，先對全庫未公開片乾跑 `audit_all.py --only {新閘} {全部製作目錄}`（不寫戳記），把「會被擋的片數＋片名」寫進該閘的 commit／progress；受影響 > 3 片＝同輪排定重做批次或先以 WARN 上線（WarnDemoteLaw），∵ 不讓渲染鏈在半夜逐片撞牆。改「送 TTS 文字」或渲染行為的規則另照 `text-to-speech` LegacyLexLaw／KitRuleGate K1 讓舊產物同輪失效。
- **AbaRepairLaw**（`scripts/aba_repair.py`，渲後固定步驟；插點＝`video-create/assets/v6-kit/rerun_v6_chain.sh` splice 後、輸出前，與 `videos-contract/references/chain.template.chain` 的 `aba` 步）：∵ 渲染器單一 worker 偶發錯幀＝成片 ABA 單格。渲完整片掃一次，孤立單格（整幅平均差或區塊最大差）以前一格補（音訊原樣、格數片長不變，紀錄 `work/aba-repair.json`）→ 重跑 FigureBlink 閘；連續 2..`RUN_MAX` 格壞且相鄰壞格彼此也不同（各是各的錯幀）＝拆成單格逐格以前一好格補；壞格彼此近乎相同、前一格不可用或補後閘不過＝FAIL（exit 1）交重渲，不手修；更長的壞段不歸本步，由 FigureGate 判。必修樣本＝`scripts/tests/fixtures/aba_013_frames.npz`。
