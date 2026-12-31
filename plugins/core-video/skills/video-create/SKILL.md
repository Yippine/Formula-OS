---
name: video-create
description: "影片總入口：網址→note-from-{來源}、給檔即登記、brief 依 types.yaml 轉交（短鏡頭→video-clip）。Trigger: 做影片, 動畫影片, 影片特效, 存影片"
argument-hint: "<URL> | <video-file|dir...> [-n/--channel c] [--type T] [--share work|personal] [--keep-source] [--rename old=new] | <slug|brief.md|note|主題> [--genre <type>（見 references/types.yaml）] [--style teach-style|story-style|epic-style|motion-explainer-style|dialogue-explainer-style|none|A+B] [--experimental] [--ratio 16:9|9:16|1:1] [--dur S] [--voice off] [--bgm auto|off|<path>] [--sfx auto|off] [--stills t1,t2] [--engine hf|playwright] [--allow k1,k2] [--publish]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [references/types.yaml, references/register.md, references/first-user-gate.md, references/sample-gate.formula.md, references/compose-guide.md, references/depth-parallax.md, references/final-review-prompt.md, references/roadmap.formula.md, references/live-action-fx.md, ../styles-contract/SKILL.md]
related: [styles-contract, style-audit, teach-style, story-style, epic-style, motion-explainer-style, dialogue-explainer-style, cast-look-ledger, meme-ledger, video-clip, note-to-topics, note-prereq, agent-role-teach-director, agent-role-epic-director, video-script-template, note-from-youtube, note-from-bilibili, video-plan, video-assets, video-soundtrack, text-to-speech, video-subtitle, video-audit, video-package]
type: tool
context-cost: heavy
scope: tool
iteration: eternal
renamed_from: video-animate   # 261026 i28：入口化改名；舊名緩衝殼已封存（skills/archived/video-animate）
entry: note-to-video
---

# Video Create（影片總入口）

## 定義

$$\text{VideoCreate} = \text{RouteLaw}(\text{source}\to\text{type}\to\text{pipeline}) \xrightarrow{\text{pipeline}\ni self} \text{QG0} \to \text{StyleLoad} \to [\text{StyleGate}] \to \text{FUG} \to \text{Plan} \to [\text{PVG}] \to \text{Assets}\,\|\,\text{Bed} \to \text{Compose}\circlearrowleft_{\le 3}(\text{QG3}\to\text{QG4}) \to \underbrace{\text{SampleGate}}_{\text{樣片使用者審}} \to \text{QG2} \to \text{Mix} \to \text{Render} \to \text{QG5}\to\text{QG6}\to\text{QG7} \to \text{QG8}(\text{揭露表}) \to \text{video-update}(animated)$$

> 一個入口：使用者只打 `/video-create`；網址交 `note-from-{來源} --video-only`、純給檔案走 Register、生成單鏡交 `video-clip`、剪輯類交 `video-rough-cut` 等，皆依 RouteLaw；以下 QG0–QG8 為 self 內建流程。素材交 `video-assets`、聲音交 `video-soundtrack`（各可單獨使用）。片種（type）以 `references/types.yaml` 為準：active＝explainer（說明片）、hype（卡點短片）、footage-fx（實拍特效）；incubating＝cinematic（電影短片）、procedural（零素材程式大片：單檔 HTML 即時算圖，瀏覽器直接開＝即時版、渲染器錄＝mp4）、lyric-mv（歌詞 MV），需 `--experimental`，範本見 `references/types/{slug}.md`。輸入為**實拍影片**→ type＝footage-fx（平台成片／手機錄影要去片尾、加特效、更動態）→ livefx 分流：What＝流程表＋Time／Interp／Camera／Matte／Watermark 律＋迭代翻車表；When＝判定輸入為實拍、動工前；**MUST** 讀 `references/live-action-fx.md`，合成器從 `references/livefx-example-v3.py` 複製改常數起步。

## 規則

$$R_1:\;\begin{aligned}
\text{RouteLaw}: \text{SourceDetect}=\begin{cases}\text{URL} & \to \texttt{note-from-\{來源\} --video-only}\;(\text{要筆記一起}\to\texttt{--video}；\text{無對應來源 skill}\to\text{回報 gap，G5})\\ \text{檔案}\wedge\neg\text{加工意圖} & \to \text{Register}\;(\texttt{references/register.md}；\text{純音訊}\to\texttt{audio-create}，\text{靜態圖}\to\texttt{image-create})\\ \text{brief}\vee(\text{檔案}\wedge\text{加工意圖}) & \to \text{TypeLaw}\to type\to\texttt{types.yaml}\texttt{pipeline}\end{cases}；\text{pipeline}=[s_1,\dots]：s=self\Rightarrow\text{本 skill QG0–QG8}，s=X@S_n\Rightarrow self\text{ 第 }n\text{ 步呼叫 }X，\text{否則 AutoChain}(s)\text{ 帶 brief／first-gate 參數}\to\text{回本 skill Exit}；\;executor\in\text{pipeline} \\
\text{TypeLaw}: \texttt{genre}\equiv\text{type slug}\in\texttt{types.yaml}；\text{身分}=\underbrace{\text{op}(generate|illustrate|enhance|cut)\times\text{clock}(music|speech|story)}_{\text{格}}\times\text{discriminator}；\text{Route}=\text{輸入}\to\text{op}\to\text{格}\to\text{discriminator}\to\text{aliases（只在格內挑）}；\text{ChainRule}:\text{有 cut 即 cut}；\;executor\neq\text{本 skill}\Rightarrow\text{AutoChain}(\texttt{executor\_now}[executor])\to\text{回本 skill Exit}；\text{track／ratio}=\text{type 宣告範圍}；\text{新 type}=planned\xrightarrow{G_a:\text{調研報告}+\text{登錄卡}}incubating\xrightarrow{G_b:\text{樣片 QG7 PASS}+\text{QG8}}active \\
\text{SkillSplitLaw}: \text{owner}=\text{入口（恆一個）}；\;executor=\text{入口}\Leftarrow engine=\text{fos-sp}\wedge\text{共用步驟比}\geq50\%\wedge\neg\text{自有中間產物}；\text{否則}\;executor=\text{子 skill}(G1\texttt{video-\{產出物名詞\}})；\text{子 skill 建立}\Leftarrow G_a\wedge\text{分岔累積}(\text{type 專屬步驟}\geq3\vee\text{types/\{slug\}.md}>300\text{ 行}\vee\text{active 成片}\geq3\vee\text{新引擎／自有中間產物})；\text{未達}\Rightarrow\text{通用流程留入口、分岔放 types/\{slug\}.md}
\end{aligned}$$

> What：入口第一層先判輸入來源（`types.yaml` `source_routes` 為 SSOT），第二層判片種再照 `pipeline` 轉交；When：每次呼叫最先執行、FUG 之前；網址與 Register 兩路不進 FUG。路由完整度＝每個 type 都有 owner＋pipeline，子 skill 只在 SkillSplitLaw 門檻達標才拆（`split_target` 為預留名）。

> What：判片種、取預設 ratio／track／專屬閘；When：FUG A1 判定（以 brief 比對 `aliases` 推 `--genre`，推不出→explainer）；`executor`＝主責做片 skill（self＝本入口）、`pipeline`＝轉交鏈、`split_target`＝未拆子 skill 預留名；新增 type 先寫登錄卡再寫 `types/{slug}.md`，SKILL.md 不堆各片種細節。

$$R_2:\;\begin{aligned}
\text{FirstGateLaw}: \forall\,type\text{FUG 恆執行（短長片皆問）}；\text{閘頂揭露}(type,executor)\to\forall\text{格}\text{建議值}+\text{一句理由}\to\text{使用者 OK 或改}\to\texttt{first-gate.md}(suggested,overrides)；\text{previz 檔次}=f(type,dur,\hat T_{gen},paid)\;(\text{FORCED}\mid\text{RECOMMENDED}\mid\text{OPTIONAL})；\text{用量}=\texttt{previz\_scale}(type,dur,scenes,asset\_rich)；\text{FugIterLaw}:\texttt{fug\_stats.py}\;n\geq5\Rightarrow\text{定型／校準}；\texttt{allow}\text{來源}=\text{E 區勾選}\cup\text{使用者主動點名的 N（NcOptInLaw）}；\text{FORCED 略過須使用者明確指示並入 exceptions} \\
\text{StyleLoadLaw}: style=\texttt{--style}\vee\text{DefaultBind}(type,ch)\vee\text{AutoPick}(\text{brief})\;(\texttt{styles-contract}\S4)\to\text{Mix}(P+\texttt{style-base}+\texttt{style-refs},\S5)\to\text{Read}(\text{各}\texttt{SKILL.md})\to\text{依序跑該風格的}\;PreGates（\text{Step 0.2}）\to Script（\text{Step 0.8}）\to Look\to Review（\text{QG7＋}\texttt{style-audit}）；\;style=\varnothing\Rightarrow\text{不套風格}；\text{本 skill}\neg\text{寫死任何風格的敘事、終點、口徑、look} \\
\text{SampleFirstLaw}: \forall\,type\;\text{新片}:\;\texttt{render.py full}\text{ 整支正式渲染}\Leftarrow\texttt{design/sample-verdict.json}\in\{approved,waived\}（\texttt{sample\_verdict.py}\text{，}\texttt{--src}\wedge\texttt{--quote}\text{ 必填，AI 無原話}\neg\text{寫 approved}）；\text{樣片}=\text{全片縮影（開場＋第 1 段實速＋每段關鍵鏡＋收尾，長度開發端決議）＋全鏡定格表（SSOT＝}\texttt{references/sample-gate.formula.md}\text{ SampleForm）}；\text{缺段}\Rightarrow\texttt{render.py full --sample}\text{ 與 }\texttt{approve}\text{ 皆 exit 6（越過只有使用者原話 }\texttt{partial}\text{）}；\text{豁免}=\text{目錄建立日}<\text{SINCE（2026-12-17）}\vee\text{已有成片（重渲／換版）}\vee\text{已排程／已公開}；∵\;\text{使用者要新片先審樣片（原話見 cases）；舊片不追溯以保每日準時發片} \\
\text{CompleteGate}=\texttt{complete\_gate.py \{vd\}}\;(\text{video-audit 的 scripts，tool-media 包})；\text{寫稿後（C1 主題卡估秒·C2 真理·C3 depth）}\to\text{TTS 後（C4 語速＋字幕實秒）}\to\text{QG7 輸入}；\text{FAIL}\Rightarrow\text{SlowTriage}\text{三因全查}\;(\text{不等使用者點評})
\end{aligned}$$

> What：建議先行的六區單子（片種規格、素材清單、缺素材補法、看樣層級與用量、授權開關、預算）；預演一律用本片同一引擎出低保真畫面，生圖模型只在 cinematic 起始幀用；When：QG0 後、建實體前；**MUST** 讀 `references/first-user-gate.md`。

> What：風格（教學 `teach-style`＝mece＋truth、故事 `story-style`＋預設組合大片 `epic-style`、純旁白講解片 `motion-explainer-style`＝動態圖解風、blog 與大理論講解片 `dialogue-explainer-style`＝對談圖解風；AI 大腦講解片由 AI 依 AtomStyleAskLaw 三選一）與本入口分離；未給 `--style` 時照 styles-contract §4 綁定表自動挑（blog 文章→對談圖解風、純旁白就夠→動態圖解風、故事→大片、零素材程式大片 `procedural`→大片、教學→mece＋truth，其餘 AI 依 brief 終點判），`--style` 一律可覆寫、`A+B` 混用，本入口只管品質、效率、效能與載入掛點；換風格＝新增 `{x}-style` 或 `--style`，不改本 skill。When：FUG A1 判 type 時一併判風格，閘頂寫「風格：{style}（理由）」。頻道、語言、片長預設讀 `~/.ai-core/personas/ray/ledgers/creator-profile.md`（長片 3:00 左右，range 2:30–4:00，超過先拆集）。

> **BatchLaw（多部並行）**：輕階段全平行、重階段由腳本內建 resgate 租約排隊，同時幾部由 resgate 依設備推導，委派端不自決；SSOT＝`videos-contract` §十之一。製作鏈寫成依賴圖鏈檔交 `videos-contract/scripts/video_chain.py run`（ChainDagLaw：輕步驟不掛重活後、ASR 只擋交付；樣板 `videos-contract/references/chain.template.chain`），禁手寫單線 `chain_*.sh`。`new.py` 建立時印出 `resgate status` 一行。重工作一律經 resgate（`run`／腳本內建租約；腳本外守門用 `resgate.py wait`，禁自寫 hwguard），SSOT＝`self-management-contract/references/resgate.formula.md`。

$$R_3:\;\begin{aligned}
\text{SceneProtocolLaw}: \text{SSOT}=\texttt{comp/index.html}\,[+\,\texttt{comp/scenes/*.js}\text{一幕一檔}]\,(\texttt{fos-motion.js}；\;t\mapsto\text{畫面純函數}；\neg\{\texttt{Math.random},\texttt{Date.now},\texttt{rAF},\text{CSS 動畫},\text{GSAP}\})；\text{引擎只是可替換後端} \\
\text{ClockLaw}: clock=\begin{cases}voice & voice\neq off\;(\text{畫面追口白；拍點只 }\pm\tfrac12\text{ 拍吸附})\\ music & \text{type.clock}=music\wedge bgm\neq off\;(\text{切點吸附 beats.json，誤差}\le 3f)\\ plan & \text{otherwise（切點盡量落小節線）}\end{cases} \\
\text{EngineLaw}: \text{HyperFrames}@\text{lockfile}\;(\texttt{scripts/engine/package-lock.json}，\text{離線快取 }\texttt{\textasciitilde/.cache/fos-video-create/engine})\text{經 }\texttt{registerFrameSource}+\texttt{data-no-timeline}\;(\text{無 GSAP})；\text{失敗}\Rightarrow\text{Playwright 平行後備}+\text{揭露}；\text{升版須過黃金樣片 PSNR 回歸}；\text{GPU}=\texttt{FOS\_GPU}(auto)\to\text{ANGLE gl-egl}\to\text{Mesa d3d12}\;(\text{WSL2，免 render 群組／BIOS})\oplus\text{NVENC}；\text{全片同一後端}
\end{aligned}$$

$$R_4:\;\begin{aligned}
\text{DisclosureLaw}: \texttt{disclosure.md}=f(\texttt{render.manifest.json},\texttt{assets.ledger.json},\texttt{qa/*})\text{機械產生}；\text{AI 不得手填}；\text{缺欄}\Rightarrow\text{QG8 不開} \\
\text{LicenseBaseline}: \text{預設只用 免費}\wedge\text{開源}\wedge\text{可商用}\wedge\text{可二改}\;(\text{class B})；\;O\Leftarrow\texttt{--allow}；\text{NcOptInLaw}: N(\text{非商用：MMAudio、F5-TTS、Fish-Speech、MusicGen、RMBG-2.0、FLUX.1-dev、*-NC-*})\text{預設關閉，FUG 與任何建議不列、不提責任}；\text{使用者主動點名}\Rightarrow\text{一句「禁止商用、責任由使用者承擔」}\to\texttt{--allow <key>}\;(\text{QG2 warn＋揭露表恆標})；\;X(\text{UNKNOWN／ND})\text{恆禁}；\text{未入帳不准進渲染（video-assets QG2）} \\
\text{VoiceIdentityLaw}: \text{本人聲音複製}\Leftarrow\text{本人授權本人}\wedge\text{只用於本人頻道}\wedge\text{YouTube「變造或合成」勾選}；\neg\,\text{他人（家人、朋友）錄音當參考音}；\text{人聲}=\text{現成 AI 語音（初期）}\to\text{本人 AI 聲（GPT-SoVITS／CosyVoice2）或本人真聲錄音} \\
\text{RedactLaw}: \text{匯入錄屏／截圖}\Rightarrow\texttt{/video-redact}\text{掃描（OCR）}\to\text{命中機敏}\Rightarrow\text{自動馬賽克}；\text{遮不掉（大面積／遮了失去教學意義）}\Rightarrow\text{請使用者重錄}；\text{未過不准進渲染}
\end{aligned}$$

$$R_5:\;\begin{aligned}
\text{LiveFxLaw}: \text{input}=\text{實拍} \Rightarrow \text{Probe}\to\text{Matte}\to\text{逐幀合成}(\texttt{engine.name=livefx})；\text{動態}=\text{時間}(\text{拍錨正弦變速})\oplus\text{鏡頭}(\text{多機位})\succ\text{疊光效}；\text{炸裂}\approx10\text{–}20\%；\text{QG5-J}(\texttt{livefx\_jank}：dips\le3\wedge spikes=0) \\
\text{EvidenceLaw}: \text{驗收看產物（成片抽格、ffprobe、ebur128）}\succ\text{看 HTML}；\text{AI 聽不到}\Rightarrow\text{聽感交使用者（QG8）} \\
\text{IterBudgetLaw}: \text{創作型迭代（「做到滿意為止」）開工前講明輪數上限 }N\;(\text{預設 }2)\text{ 與每輪預估工具呼叫數}；\text{第一版關鍵格一出即停等使用者，}\neg\text{看到缺點就自動開下一版}；\text{到 }N\vee\text{單輪超估 }30\%\Rightarrow\text{停並回報已用量} \\
\text{DeliverLaw}: \text{已回報路徑的成片／HTML }\neg\text{原地改寫：在 }\texttt{work/}\text{ 副本改}\to\text{自檢過}\to\text{原子替換，被換下的版本改名保留並寫明可退回}；\text{交人看的 mp4 恆出傳閱版}\le 25\text{ MB＋母版}；\text{回報逐項標「我親看／子代理看／沒人看」} \\
\text{QG7Converge}: \text{SelfScan}(\text{開發端每 2 s 抽格全片先清一眼可見缺陷}) \to r_1 \to r_{n\geq2} \ni \texttt{qa/regression.md}(\text{前輪必修回歸表}) \wedge \text{必修}\equiv\text{正常播放一眼可見}(\text{需暫停放大}\to\text{可選}) \wedge \text{RoundFile}(\texttt{final-review.r\{N\}.md}) \wedge \texttt{ffmpeg -nostdin}；\text{範本}=\texttt{references/final-review-prompt.md}
\end{aligned}$$

$$R_6:\;\begin{aligned}
\text{SpliceLaw}: \text{單幕修正} \Rightarrow \texttt{--only}\;ids\texttt{--splice}；\exists\,\texttt{work/\{slug\}.raw.mp4} \Rightarrow \text{回寫 raw} \to \text{重跑}\texttt{--post}（\text{顆粒連續}）；\text{音軌沿用成片}；\text{manifest.engine.splices 記錄}；\text{段落檔落}\texttt{work/}\text{且回寫成功即刪（out/ 只放成片）}；\text{改到混音或總長} \Rightarrow \text{全片重渲}；\text{AAC 一律 320k（256k 會被 QG5 A2 擋）}
\end{aligned}$$

$$R_7:\;\neg\begin{aligned}
\text{手填或改寫 `disclosure.md` 列值（欄位錯→修推導來源或跑 `manifest_media.py --write` 後重產）} \\
\text{單幕修正為了換一幕而全片重渲（改用 `--only --splice`）；QG7 審查員直接寫 `qa/final-review.md`} \\
\text{背景等待前一工作用 `pgrep -f "<字串>"`（自我匹配）→ 用 `flock` 排隊或等完成標記檔} \\
\text{開沒有登記擁有者開發端、沒人掛監看的背景渲染／生成鏈（ChainOwnerLaw）；開發端無條件、無期限地等背景結果（WaitDeadlineLaw，用 `chain_guard.py wait --check --deadline`）} \\
\text{用未登錄、planned 或 routed 的 type 開工；把不同片種硬掛既有 type（電影短片、實拍特效、零素材程式片掛 hype）} \\
\text{cinematic 以純程式圖形當主角與世界；跳過 G-Read 無聲 animatic 直接生成} \\
\text{procedural 用模型細節求人物寫實（改逆光剪影＋輪廓光，SilhouetteFirstLaw）；即時循環不包 live-only 標記、讓 lint 帶著 error 過版；為守零素材把配樂全部程式合成卻沒先問（SoundLaw）} \\
\text{沒講輪數上限就連開下一版；原地改寫已回報路徑的檔；只交一支上百 MB 的預覽檔} \\
\text{場景依賴 GSAP、`Math.random`、wall clock、CSS 動畫；`npx -y hyperframes` 未鎖版執行} \\
\text{未入帳素材、UNKNOWN 授權素材進渲染；FUG 或任何建議主動列出非商用（N）選項；N 未經使用者主動點名＋告知「禁止商用、責任由使用者承擔」就用；HeyGen 等 O 層來源未經 `--allow` 使用} \\
\text{用他人（家人、朋友）錄音做聲音複製；本人 AI 聲用在本人頻道以外（VoiceIdentityLaw）；幾何圖形當人物（R8）；錄屏／截圖未過 `/video-redact` 就入帳} \\
\text{以 HTML 截圖代替成片抽格做驗收；宣稱「聽起來很好」（AI 聽不到）} \\
\text{Sonnet 改使用者可見畫面；QG 失敗時降低門檻放行} \\
\text{照片幕只做 Ken Burns＋HUD 疊字就送 QG7；高潮主角不動只靠閃白；物件空位淡入才覆蓋（露糊塊）} \\
\text{livefx：倒帶重播／定格／跳幀式變速、每幀高頻震動、每拍瞬推；雙幀混合補幀；甩鏡平移出界；浮水印隨推鏡被切半}
\end{aligned}$$

> 執行者：R_1 路由與 FUG 由 `scripts/new.py`／FUG 閘自律；R_2 風格與 CompleteGate 由 `style_bind.py`／`complete_gate.py`，SampleFirstLaw 由 `sample_verdict.py`（`render.py full` 進場 exit 6）；R_3 引擎確定性由 `lint.py`／`render.py`；R_4 授權與揭露由 `qg2.py`／`disclosure.py`；R_5 證據與終檢由 `qa.py`／QG7；R_6 渲染與接續由 `chain_guard.py`；R_7 禁項由 h43／自律。細則與案例：`references/v6-kit-laws.md`、`resources/ledgers/cases.ndjson`。

## 架構

| 項 | 位置 |
|---|---|
| 細則（v6-kit、客廳 v5／v6、V7、閃爍律、RoomKit） | `references/v6-kit-laws.md`（Step 3 掛點） |
| 案例（日期補丁、原話） | `resources/ledgers/cases.ndjson` |
| 片種／路由 | `references/types.yaml`、`references/register.md`、`references/first-user-gate.md` |
| 先出樣片（SampleGate） | `references/sample-gate.formula.md`（樣片形式的單一參照點）、`scripts/sample_verdict.py`、`design/sample-verdict.json` |
| 合成／驗收 | `references/compose-guide.md`、`references/final-review-prompt.md`、`references/live-action-fx.md`、`references/depth-parallax.md` |
| v6 套件 | `assets/v6-kit/`、`assets/room-kit/` |

### ModelTier

| 站 | 模型 |
|---|---|
| 分鏡、風格、場景撰寫與修正、QG4 自審 | Opus（main／單一擁有者） |
| QG7 獨立終檢 | Opus [sub]（乾淨上下文） |
| 素材抓取、去背、寫帳、選曲、混音、閘腳本執行與整理 | Sonnet [sub] |
| beat 網格、ffprobe／ebur128 解析、拼圖、外部授權頁隔離摘要 | Haiku [sub] 或無模型腳本 |
| adapt／render／disclosure | 無模型腳本 |

### 腳本（`scripts/`）

| 腳本 | 用途 |
|---|---|
| `preflight.sh` | QG0 |
| `finish.py` | procedural 收尾：無聲母版＋混音 → 有聲母版＋傳閱版（≤ 25 MB）＋音軌內嵌單檔 HTML＋成片抽格總覽，舊版改名保留；`--audio-only`＝換配樂不重渲不重編碼（`references/types/procedural.md` FinishLaw／RescoreLaw） |
| `title_v3.py` | 已出片改片尾大標（shorts title template）：英文主標在上、中文在下同一中心，字色取收尾鏡主光＋上亮下暗漸層＋上緣受光，光暈減半；每片一筆設定（`references/shorts-title.template.md`） |
| `jump_tame.py` | 安靜後突跳壓制：`report` 量、`apply in.wav out.wav`；只削比前 2.5 秒最大聲高 8 dB 以上的那一下（最多 10 dB，0.8 秒釋放），其餘逐樣本不動；`finish.py --mix` 吃壓制後的檔 |
| `new.py` | 建影片實體骨架（repo 根預設往上找含 `.ai-core/` 的目錄；落在 `.claude/` 底下 exit 2） |
| `fos-motion.js` | FOS-SP 執行期 1.3（含 `cam.screen(x,y,z)`、`draw.mark`）：ease 庫（含 bezier、`spring(ζ,ω)`）、`tw／stagger／cue／scene／transition／hero／impact／hold／lag`、`rng`／`noise`、字型／圖片載入；`lyrics`／`audio` 查表 API、一幕一檔 `defScene`＋`renderScenes`；美術工具組（`camera`／`subject`／`depthCue`／`draw.writeOn`／`textOnPath`／`callout`／`glsl.hash`，見 compose-guide §3.5） |
| `meta.py` | 抽 motion-log／cue-sheet／page.meta（每 0.5 s 收 canvas 字×字幕條碰撞 → `text_overlaps`） |
| `lint.py` | QG3（M1–M13、V1–V5、V7 DOM 字級（16:9 ≥28px／9:16 ≥40px，各幕 25／60／90% 實測）、V8 主角物件、V9 canvas 字碰撞／出界、V10 安全區（主文字距邊 <3.5% 連續 ≥1 s＝error）、V11 游標壓字、V12 DOM 卡／大字框／prop 互疊（card_overlap.py；同一對連續 ≥2 個取樣點＝依 `FOS_V12_SEVERITY` 預設 warn，待片修完切 error；卡×prop 圖＝warn）、V13 文字被 overflow 容器裁切（text_clip.py；連續 ≥2 取樣點＝error，單點＝warn；需 meta.py ≥ 261129）、M15 活鏡頭、LG9、DET／DET2 著色器 sin 雜湊、C1–C2） |
| `sample_verdict.py` | SampleFirstLaw：`check`（exit 6＝擋）／`approve｜reject｜waive <vd> --src {acs}/{turn} --quote 原話` 寫 `design/sample-verdict.json`；舊片、重渲、已排程／已公開豁免；`coverage <vd> [--only] [--film]` 驗全片縮影（缺段 exit 6，approve 前自動重算）；`partial <全片> --src --quote` 部分樣片豁免（越過缺段） |
| `render.py` | `stills`（QG4）／`full`（S10，HF→Playwright 後備；整支渲染前過 SampleGate，`--sample` 樣片寫 `work/{slug}.sample.mp4` 不受核可閘擋、但缺段受 SampleForm 涵蓋閘擋，`--film` 指全片目錄）；`--only id` 隔離單幕；`--samples N --shutter S` 子幀動態模糊（走 Playwright）；`--post film [--tone filmic]` bloom＋halation＋顆粒＋暗角（`--post-crf 21 --post-maxrate 12M`，未後製版存 `work/{slug}.raw.mp4`）；`--only ids --splice` 單幕回寫；stills auto 加 LAND 格；`--gpu auto|on|off`（預設 auto）、`--encoder auto|x264|nvenc`；子幀平均預設線性光（`--linear-blur 0` 回舊法 A/B） |
| `lyric.py` | lyric-mv：`export`（lyrics.json／audio.json → `comp/data/*.js`）／`gates`（lyric-sync-2f、cut-on-strong-beat-90、carrier-unique、style-bible） |
| `adapt.py` | comp → HF 專案（`comp/.hf/`，機械產生勿手改） |
| `qa.py` | QG5（響度 A1 全片種 −14 LUFS） |
| `speech_lint.py` | QG-S1／S2（製作聖經 v3）：字數＝片長×口白占比×語速÷60（±12%）、語速（text-to-speech `speech-stats.json`，修頭尾後段長量法；英文片 WPM）、口白占比（心靈 72–76%、LRA ≥7，r4 S-5）、片長 range（U9）；`--script` 做 TTS 前檢查（含【靜】與停頓的預估片長），另查心靈片至少 3 段【靜】（QG-S3 error）；出界建議 rate＝(1＋實際 rate)×目標中值÷實測−1；kind＝spirit／tech／story／hype／explainer → `qa/speech-lint.json` |
| `depth_layers.py` | 照片 → far／mid／near 三層（Depth Anything V2 Small，Apache-2.0，ONNX 本機 CPU）＋自動入帳 |
| `split_object.py` | 照片主角拆層：plate（空位壓暗）＋物件＋遮擋層，自動入帳 |
| `faces.py` | QG5-F1 有人無臉幀偵測（rembg venv＋opencv-python-headless） |
| `disclosure.py` | QG8 揭露表（`engine.name=livefx` 不標降級；缺欄由 `manifest_media.py` 機械推導；AI 生成成分列 `gen.model` 去重；N 類非商用恆列責任行） |
| `manifest_media.py` | `render.manifest.json` 的 audio／voice／subtitle 推導（舊片可 `--write` 補欄） |
| `animatic.py` | V2 一鍵全片粗略預演：定格依 `scenes.json` 的 `dur_plan_s`（沒有就讀 `shots.json`）串成 mp4＋暫用音（`--audio` 或 beats 拍音），缺定格補字卡；`--res` 預設 640 寬 |
| `fug_stats.py` | FUG：`--plan` 算 D 區預演用量；無參數＝彙整全部 `first-gate.md` 的使用者改動與預演偏差（FugIterLaw 定型／校準候選） |
| `livefx_probe.py` | livefx：平台片尾起點＋浮水印版位／換位幀 → `work/probe.json`、`work/wm_med.npy` |
| `livefx_jank.py` | livefx QG5-J：成片非切點驟停／暴衝計數（LAG 閘） → `qa/jank.json` |
| `film_metrics.py` | `carry <vd>` 交接連續性＋落拍空白（只量不擋）→ `qa/continuity.json`；`breakdown <mp4> [--crop] [--vs <mp4>]` 參考片拆解（能量、切點、靜止比、細節密度、黑位／高光、調色盤） |

## 流程

$$\delta(\text{video-create}) = \text{ScriptChain}(\text{topics}\to\text{prereq}\to\text{原子}\to\text{導演 role}\to\texttt{script.md})\wedge\text{FiveElements} \wedge \text{Route}(\text{URL}\to\texttt{note-from-\{來源\} --video-only}\mid\text{檔案}\to\text{Register}\mid\text{brief}\to type\to\texttt{pipeline})\;\xrightarrow{self} \text{QG0}(\text{preflight}) \to \text{PrereqGate}(explainer\wedge ch\in\{ai\text{-}brain,mind\text{-}science\}\to\texttt{note-prereq}，\neg\text{擋片}) \to \text{FUG}(\texttt{first-gate.md}) \to \text{CompleteGate}(\text{主題卡}\cdot\text{真理}\cdot\text{depth}\cdot\text{語速}\to\text{SlowTriage}\to\texttt{chapter}) \to \text{Plan}(\texttt{new.py}+\text{scenes.json},\text{Opus}) \to (\text{video-assets}\,\|\,\text{video-soundtrack bed})[sub,sonnet] \to \text{PhotoSpace}(\texttt{depth\_layers}\oplus\texttt{split\_object}) \to \text{Compose}(\text{FOS-SP},\text{Opus})\circlearrowleft_{\le3}(\text{meta}\to\text{QG3 lint}\to\text{QG4 stills}) \to \text{SampleGate}(\texttt{--sample}+\texttt{stills}\to\text{使用者審}\to\texttt{sample\_verdict.py approve}) \to \text{QG2} \to \text{mix} \to \text{render}(\text{HF}\mid\text{Playwright}) \to \text{QG5}\to\text{QG6}\to\text{QG7}[sub,opus] \to \text{QG8}(\text{disclosure}) \to \text{video-update}(animated) \to \text{Slate}(\text{render}\to production；\text{QG7 PASS}\wedge\text{publish 齊}\to ready)；\;\text{實拍}\Rightarrow\text{LiveFx}(\texttt{livefx\_probe}\to\text{matte}\to\text{逐幀合成}\to\texttt{livefx\_jank})$$

> 每步照 R_i 執行；細節與命令列如下。

## Step 0: QG0 Preflight

`scripts/preflight.sh [--install]` → Node22／ffmpeg／Playwright／HF 釘版一致（漂移即 `npm ci` 重裝）／遙測關閉；`browser_gpu` 回報 GPU 探測（WSL2 經 Mesa d3d12＋`/dev/dxg`，不需 render 群組、不動 BIOS／驅動）；探測失敗自動退軟體繪圖並揭露。

## Step 0.2: StyleGate（載入風格的前置閘）

StyleLoadLaw 判出風格後，照該 `{style}-style` 的 PreGates 段執行；無 PreGates 直接進 FUG。**MindTeachEpicSubset**：心靈科學教學片與故事＋教學混合片判出 `teach-style` 時，除 `teach-style` 外自動加載 `epic-style` 的 Craft 子集（`styles-contract/scripts/style_bind.py` 的 `craft`；畫面要動、冷開場、關鍵處 AI 圖／AI 短片整幕），不跑 EpicGate 送審；SSOT＝`teach-style/references/teach-ui-catalog.formula.md` §8。現役：`teach-style`＝PrereqGate（`/note-prereq`，不擋片）→ **ContentFormulaGate**（MiniDefLaw：`video_slate.py fdef` 把本片寫成 `slate.fdef` 極簡 formula def——LaTeX、中文、aligned ≤ 5 列（片名｜頻道｜片長、真理 ¬X∧Y、選材 {講}∖{不講}、拍點 →、？一題）→ `video_slate.py review` 產總表 → **STOP** 等使用者審；OK 才 `fdef --ok --quote`；`cfg_gate.py check` exit 0 才進 FUG、寫講稿；`render.py full` 進場再擋一次，未過 exit 5；模板＝`videos-contract/references/fdef.template.md`）；`story-style`（含 base `epic-style`）送審時同用 fdef（使用者 要看故事片）；epic-style 的 EpicGate 是 Step 0.8 寫完幕表與鏡頭卡後的 AI 自審，不停等使用者。
### Step 0.3: ConceptCardChain＋NoBarrier（教學片寫稿前）

**每一部教學片（非故事片、非展示片；全頻道、不限序號，含 001、002 等重出）**在 CFG 前 **AutoChain** `/note-concept-card {本片原子概念}`（心靈科學一律加 `--history`：出現朝代／鼎盛時間／取代沿襲鏈三必填欄，講稿演化鏈多一行朝代＋沿襲）（缺欄自動串 `note-complete`／research 補到 PASS）→ `cc_card.py lineage` 草稿貼進講稿 `## 概念演化鏈`；講稿 frontmatter 寫 `concept_card: {卡片路徑}`。影片只唸最重要的（前身＋誕生年份一句、上限或下限擇要、下一演化／突破點接下一步卡；年份與前身／接手要和卡片一致，CardGate 會 `match`），一部一原子、約 3 分鐘。同時依 `note-prereq` 樹寫 `## 前備鋪陳`（NoBarrierLaw，入口片另加 `## 架構節點`）。完稿後跑 `video-audit/scripts/audit_all.py {製作目錄}`，全 ✅ 才渲染。
## Step 0.5: FUG First User Gate（短長片皆執行）

依 `references/first-user-gate.md` v2：閘頂先寫「本片判定 type＋執行 skill（executor≠本 skill 即 auto chain）」，六區（A 片種規格｜B 素材清單｜C 缺素材補法｜D 看樣層級與用量｜E 授權開關｜F 預算交付）每格給建議值＋一句理由，一次送出；使用者回 OK 或「格號: 新值」即過閘，禁逐題追問。結果寫製作目錄 `first-gate.md`（含 `suggested` 快照與 `overrides`）；D 區用量用 `scripts/fug_stats.py --plan` 算；Plan 只讀此檔，`new.py --genre／--ratio／--dur` 照帶。

> **FUG 交付格式（MiniDefLaw）**：使用者看到的只有該片 fdef 那一塊（LaTeX 中文 ≤ 5 列）；A–F 六區建議值由 AI 直接寫進 `first-gate.md`（機器自用，不送使用者、不產白話檔），只有真要使用者裁的一格才併成 fdef 的「？」列（附預設，沉默＝預設）。多部同批＝一張 `video_slate.py review` 總表。新增任何要使用者看的影片檔前先過 videos-contract R7 三問（進帳本？壓成 fdef 一列？既有視圖重產？）。
## Step 0.8: Script（Opus＋導演 role，v5）

人聲語言（ChannelVoiceLedger）：開寫講稿前以 `channel_ledger.py` 的 `voice_for(題材)` 決定人聲語言（中華文化專屬＝zh，其餘預設 en；AI 大腦教學片恆 en），成片經 video-audit Route 閘核對。

PersonaHook：動筆前先 Read 每個出聲角色的人格檔 `personas/{人格}.formula.md`＋`cast-look-ledger show {人格}`，台詞照人格檔寫；QG7 `/style-audit` G4／G5 逐句驗。MemeHook：動筆前先跑 `/meme-ledger pick --brief "{主題＋講稿關鍵字}" --lang {片語言} --channel {ch}`，候選只在講稿某處剛好接得上才用（一片 ≤ 2 個，零命中＝不用梗，禁為接梗改稿）；寫稿或討論中遇到使用者新梗當輪 `meme-ledger add`。依當前風格 `{style}-style` 的 Script 段（導演 role＋`/text-to-template video-script --variant {v}`；無風格時 montage 等照片種預設）寫 `design/script.md`（主旨、能量表、對比、幕表、帶表演標記的講稿、五元素檢查），再抽出 `design/script.tts.md` 交 text-to-speech；要發的片同時寫 `publish/metadata.md`（`--variant publish`），並當場寫 `publish/thumb.json`＋跑 `/video-thumbnail make {slug} --stage draft` 出封面草圖，與講稿一同送審（ThumbTimingLaw①；渲後 `post_render.py` 自動出定稿②，上架前 `check` 閘③；SSOT＝`video-thumbnail`）。講稿定稿後接著寫鏡頭卡 `design/shots.md`（`/text-to-template video-shot`：每幕背景模式 sofa／html／image／clip × 元素 × 運鏡 × 動作，BackdropByContentLaw）與角色造型卡 `design/cast.md`（`/text-to-template image-character`，預設取各角色外型審美帳 `cast-look-ledger show {人格}` ≻ `creator-profile.md` `cast`）；Assets 照鏡頭卡素材清單備料，Compose 照背景模式選骨架、頭像一律讀 cast.md 路徑並以 `FOS.speaker()` 只在說話時顯示（SpeakerGateLaw，v6）。clip 幕整段循環播放不定格（LoopClipLaw）、運鏡幅度跟情節能量走（CamEnergyLaw）、沙發幕用循環背景影片＋只動嘴＋偶爾互看、`cast.md` 未定案的沙發幕不進要發布的成片（SofaGateLaw）、片尾用「簽名照」不用頭貼——細則見 `video-shot-template` 與 `references/compose-guide.md` §4.5。EndcardLaw：片尾卡一律跑 `video-endcard-template` 的 `scripts/render_endcard.py --channel {頻道} --variant coins --topic {片名} [--spec design/endcard.yaml]`，成品 mp4 從簽名幕起點接上，不在單片手刻片尾 HTML；**長片片尾統一 r12 金幣版**，紙鈔只在使用者點名時用。HostPlaceholderLaw：主持人全身外型未定稿前，`cast.md` 主持人的**客廳／沙發場景造型**（坐姿／坐姿說話／坐姿手勢）一律填 creator-profile `host_placeholder`（問號立板，依片語言選 zh／en，單張靜態），**頭像（說話圓框）不用立板**、照外型帳 profile「頭像」定案路徑放；**禁用第一版主持人**（黑色工裝坐姿 `me-workwear-sit*` 與其說話差分）；含第一版主持人的片：YouTube 已公開者不重渲不重傳（`videos-contract/references/published-freeze-law.formula.md`），未公開者重出。

## Step 0.9: CompleteGate（教學片必查必驗）

- 講稿表頭必填 `## 主題卡`（第一次講出片名主題的行，≤ 22 s，目標 ≤ 15 s）與 `## 真理判準`（句／顛覆／轉人／夢想，各標講稿行）；格式與判準 SSOT＝`video-audit/references/complete-gate.formula.md`；三因去向：A1 原子太碎 → `teach-style` MergeLaw 併章，**同輪** `video_slate.py chapter --video {slug} --topic T-主 --absorb T-x… --why` 更新帳本（ChapterMergeLaw，禁只改講稿不改帳）；A2 養分未吸收 → 回讀來源 note／`/note-complete` 再改 formula；A3 語速 → `pace_fit.py --apply`。語速拉正後片長變短 → 重跑本閘看 A1／A2。
- PoolGate：與 CompleteGate 同輪跑 `python3 {video-audit}/scripts/pool_gate.py {vd} --require-map`（來源池＋`## 來源映射`＋未溯源事實行 ≤ 1＋口播 500–1100 字）；不過回池補（`/note-complete`）或拆併題，不由模型補寫；SSOT＝`video-audit/references/pool-gate.formula.md`。
- exit 1 不進 Render；Step 5 QG7 審查員輸入附本閘輸出。

## Step 1: Plan（Opus）

`scripts/new.py <slug> --title … --genre … [--dur]`（未給 `--track` 依 `--dur` 推 micro≤40s／short≤60s／long；矛盾即 warn）→ 經 `videos-contract/scripts/video_paths.py` 落 `.ai-core/videos/{channel}/references/{yyMMdd}-{track}-{slug}.md`（主檔 `format: motion`）＋製作目錄 `resources/{yyMMdd}-{track}-{slug}/`（scenes.json、comp/ 骨架＋fos-motion.js）；`--domain` 須在白名單。分鏡寫入 scenes.json（一幕一件事、intent、dur_plan_s、on_screen_text、assets_needed）；事實與數字必查證來源；`new.py` 建片即落 `publish/sources.md` 待填樁（判定＝待查，SourceGate S4 擋；教學片補 L1–L2、故事／個人沉澱片改 `exempt: personal`，SSOT＝`videos-contract/references/source-law.formula.md`）。QG1：一幕一件事、總長 vs track、M2（最慢／最快 ≥3×）、第 1 秒即結果。
## Step 1.5: PVG Previz Gate（`previz` 含 V1–V3 時）

依序產出勾選層（V1 風格定格 → V2 無聲預演 → V3 成品樣段），張數／秒數照 `first-gate.md` 的 `previz_plan`；V2 一鍵 `scripts/animatic.py <製作目錄>`（定格依 dur_plan_s 串片＋暫用音，缺定格補字卡）；一律用本片同一引擎低保真出圖（`render.py stills`／`--only`），生圖模型只在 engine 含 gen-i2v 時產起始幀；每層交使用者看樣；OK 才進下一層或批次生成；否決回最近的閘（V1→風格、V2→拍點／鏡頭表、V3→生成參數）。QG8 前把實際用量寫回 `previz_actual`。V3 成品樣段可直接當 Step 3.5 SampleGate 的樣片（同一段不必出兩次）；沒勾 V3 也一樣要過 SampleGate。
## Step 2: Assets ∥ Bed（[sub, sonnet]）

- 素材：`video-assets`（user→本機庫→Openverse CC0/BY→程式手刻；去背 `cutout.py`；全部 `ledger.py add` 入帳）。
- 機敏掃描（RedactLaw）：錄屏／截圖入帳前先跑 `/video-redact <檔>`；exit 2（需重錄）即停下請使用者重錄，馬賽克版取代原檔入帳。配樂：`video-soundtrack`（策展曲庫選曲 → `beats.json`）；hype 必須先有 beats 再寫畫面。
- 照片空間化（Opus 選門檻／多邊形，腳本執行）：`depth_layers.py`（Depth Anything V2 三層視差）、`split_object.py`（主角拆層＋遮擋）；兩者自動 `ledger.py derive` 入帳。做法見 `references/depth-parallax.md`。

## Step 3: Compose（Opus main，單一擁有者）

依 `references/compose-guide.md` 寫 `comp/index.html`，循環 ≤3 輪：

```
python3 scripts/meta.py <vd>                 # 抽 motion-log / cue-sheet / page.meta（字型、外部請求、錯誤早停）
python3 scripts/lint.py <vd>                 # QG3 去 AI 味（error 必修）
python3 scripts/render.py stills <vd> auto   # QG4 接觸印樣 qa/contact-stills.jpg（含每幕 t0+0.1s 紅標 LAND 格）→ 自審；多 worker 並行時加 --gpu off
```
超過 3 輪仍不過 → halt 回報（U）。lint V9（需 fos-motion ≥1.3）、V10（主文字 ≥40px 出 5% 安全區，含鏡頭漂移後位置）、V11（游標／裝飾直線壓字形，斜體加 0.15 em 外伸）error 必修（SelfScan 2 s 抽格看不出貼邊幾 px）。

**OutroCardLaw（掛點）**：長片片尾＝風格 skill 的「預告對話段」＋頻道結尾語，一個 HTML 一次渲染、xfade 接片、片長跟聲音、禁停格；幕表 outro 列 `bg: outro`（正片不渲染、留黑佔位）。機制與腳本（`render_outro.py`、`splice_outro.py`）見 `video-endcard-template`，本入口不複寫。
**細則掛點**：v6-kit（V6Kit、VersionParamLaw）、客廳 v5／v6（RoomV5DefaultLaw、NameCardCanon、RoomV6SofaLaw、EdgeHoldLaw）、V7ArchLaw、LegibleUiLaw、GanttLabelFitLaw、FlashLaws、RoomKit 全文見 `references/v6-kit-laws.md`；日期與原話見 `resources/ledgers/cases.ndjson`。

## Step 3.5: SampleGate（先出樣片；SSOT＝`references/sample-gate.formula.md`）

$$\text{代表段做到成品畫質（含配樂與音效）}\to\texttt{render.py full <vd> --sample [--only ids] --audio …}（\to\texttt{work/\{slug\}.sample.mp4}，\neg\texttt{out/}）+\texttt{render.py stills <vd> auto}（\text{全鏡定格表}）\to\text{交使用者（傳閱版}\leq25\text{ MB＋定格表，路徑逐行）}\to\textbf{STOP}\to\begin{cases}\text{OK}&\to\texttt{sample\_verdict.py approve <vd> --src \{acs\}/\{turn\} --quote 原話}\\\text{意見}&\to\texttt{reject}\to\text{改}\to\text{重出樣片}\\\text{明說免樣片}&\to\texttt{waive}\end{cases}；\;\texttt{render.py full}\text{ 無核可}\Rightarrow\text{exit 6}；\;\texttt{--sample}\text{ 或 approve 時樣片缺段（非全片縮影）}\Rightarrow\text{exit 6，使用者明說只看部分段落}\to\texttt{partial}；\;\text{豁免}=\text{SampleExempt}；\;\text{不走 }\texttt{render.py full}\text{ 的出片路徑（procedural }\texttt{finish.py}\text{、livefx、video-clip、剪輯類）}\Rightarrow\text{QG8 前 }\texttt{sample\_verdict.py check <vd>}；\;\text{PVG（Step 1.5）}=\text{FUG 勾選的看樣層}，\text{SampleGate 在其上、不由 FUG 勾掉}$$

樣片＝全片縮影（開場＋第 1 段實速＋每段關鍵鏡＋收尾）＋全鏡定格表，長度由開發端依片長決議（SampleForm，D78.1 已核可）。

## Step 4: QG2 → Mix → Render

```
python3 ../video-assets/scripts/qg2.py <vd> [--allow …] [--publish] --json-out qa/qg2.json
python3 scripts/speech_lint.py <vd> [--kind spirit|tech|story|hype] [--lang en]   # QG-S1／S2（判準見 `speech_lint.py` 列）；TTS 前可加 --script 先算
python3 ../video-subtitle/scripts/clause_cues.py <vd>/audio/voice --stem <slug> [--aspect 9:16]   # 字幕逐句（SentenceRevealLaw：一句一 cue、太長才依語意切半、書名號／引號不切；雙語講稿行「英文 ‖ 中文」）→ subs/<slug>.clauses.json
video-soundtrack mix（comp/cue-sheet.json＋bgm＋design/energy.json → audio/mix/mix.wav；全片種 −14 LUFS，電平＝製作聖經 v2，不再片內覆寫）
video-soundtrack listen_sample.py <vd>                              # QG-U1：每輪第一片 30 s 試聽樣本交使用者聽
python3 ${CLAUDE_SKILL_DIR}/assets/v6-kit/post_render.py <vd>      # v6 渲後閘一鍵串接 qg2→lint→qa→qg6→disclosure，任一 FAIL 停並列出（--keep-going 跑完；run_v6.sh 渲完自動跑，V6_POST=0 略過）；另查影片主檔 `.ai-core/videos/{channel}/references/{製作目錄名}.md` 存在，缺則警告並印建立指令（`--check-master` 單查）；混音 LRA 不足時 mix.py exit 3，run_v6.sh 在 render 前即停
python3 scripts/render.py full <vd> --audio audio/mix/mix.wav    # 相對路徑以製作目錄為準（找不到即 exit 2，不降級）；HF → 失敗自動降 Playwright；無樣片核可 exit 6（Step 3.5）
python3 scripts/render.py full <vd> --only s7 --splice [--post film]   # 單幕修正：只重渲 s7 並幀精準回寫成片（SpliceLaw）
```
**ChainOwnerLaw**：全片渲染、重渲佇列、批次生成凡丟背景（nohup／setsid）一律包 `CG=$(xpkg sessions-contract scripts/chain_guard.py) || exit 3; python3 "$CG" run --acs {ACS} --label {片/批次} --log {chain.log} -- {指令}`（XpkgSh v1，見 ai-core-contract/references/plugin-layout-law.formula.md §一）（已在跑者 `register --pid`），並同輪 Monitor 掛 `python3 "$CG" follow --id {鏈 id}`（鏈跑完／佇列空／閒置自行結束，結束後不重掛；手寫 `tail -F chain.log` 會被 h44 擋＝UntilLaw）；擁有者窗消失由 chain_guard 自動移交（SSOT＝`sessions-contract/references/chain-owner.formula.md`）。
**成片檔名＝序號制（SerialLaw；SSOT＝videos-contract §十之二）**：`out/` 成片檔名一律 `{yyMMdd}-{序號3碼}-{其餘}`（`-001-long-ai-tool-calls.mp4`）；計數鍵＝頻道 × 片種（每個 Drive 資料夾內連號，AI 大腦教學、心靈科學教學各自從 001 起），序號以發片帳本 `slate.serial` 為準。開渲前（或 stage 進 production 時自動）跑 `video_slate.py serial {slug}` 定號；`render.py` 經 `video_paths.final_stem` 自動寫帶序號檔名，slug／製作目錄／主檔不改。手動出新版（`-v{n}`）、剪輯成片沿用同一 stem：`{yyMMdd}-{NNN}-{其餘}-v{n}.mp4`。

**開新版 `v{n+1}`（VersionLaw，SSOT＝`videos-contract/references/version-law.formula.md`）**：①同 design 重渲＝覆寫 `v{n}`，不升版；要升版就 `video_slate.py version {slug} --bump --reason {content|engine|reading|review} --why "…"`，並在新版 progress 檔頂端寫一行 changelog；②新目錄只從 `v{n}` 複製 `design/`、`publish/`，**不帶** `audio/voice` 的 pace-raw 與 `seg_*.wav`（否則 `pace_fit --apply` 用舊 pace-raw 覆寫新段、舊 wav 讓名字閘誤報）、`*.bak*`、`k8dry.*`、`stale-out/`、`work/*.mp4`；③舊版保留／清理照該律 RetentionLaw（本機最新 `v{n}` 都保留）。
**TitleNameLaw＋TitleGate（SSOT＝`videos-contract/references/title-name-law.formula.md`）**：本機 `out/` 照上行序號制；**Drive／上片名＝`{yyMMdd}-{NNN} - {title_zh} | {title_en}.mp4`**（上傳端經 `video_title.drive_name_for` 命名，本機不改名）。寫 `publish/metadata.md` 時同輪擬 `title_zh`／`title_en` → `python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_title.py lint {slug}` exit 0＋AI 自審 T2–T6 → 寫主檔 frontmatter → AutoChain `video_slate.py title {slug}`（鏡像帳本）；未過 TitleGate 不得 stage ready。
發片帳本（SlateLaw）：全片 render 開渲即 `python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_slate.py stage --video {slug} --to production --channel {ch} --format {track}`（只准前進；缺條目自動建；圖片池頻道（使用者層 `video_channels` 的 `image: true`）首建改 `add --pool image`）。

## Step 5: QG5 · QG6 · QG7

- **新媒體元件**：`frame`／`vid`／`imggrid`／`annot` 見 teach-ui-catalog §9；`build_v6` 把 frame／imggrid／annot-lens 的 `src` 複製進 `comp/img`（缺檔報錯），`vid` 的 `clip` 自動登記並抽幀（與 `bg:'clip'` 共用）；背景配比表與 U8 折抵見 catalog §10。
- **StaleMetaLaw（v6-kit）**：`build_v6.py` 結尾自動跑 `scripts/meta.py`（更新 `comp/page.meta.json`／`motion-log.json`，`V6_SKIP_META=1` 略過）；`lint.py` 偵測 meta 比 `comp/index.html` 舊 → `STALE_META` 退出，先跑 meta 再 lint。

- `scripts/qa.py <vd>` → qa/qa-report.json＋qa/contact-film.jpg（規格、黑幀／凍結、暫停測試 M14、切點 M9、響度 A1/A2、HF check 摘要、E4 drop 畫面律、F1 逐幀臉部律）。
- E4（r4 S-4）：有口白的片（audio/voice 或 scenes.json speech_kind），`design/energy.json` 每個 E4 段起 3 s 的平均亮度與動量算全片逐秒百分位 → `qa-report.json` `e4_drop`；亮度落全片後 25%（全黑底 drop）＝error，任一未達前 10%＝warn。
- F1：帳上有 `identifiable_person` → qa.py 自動呼叫 `scripts/faces.py`（YOLOX 人物框×YuNet 臉，轉場 ±0.5s 逐幀），產 qa/faces.json＋faces-flagged.jpg；只出 warn，命中幀由 QG7 逐一判真偽（側臉／淡入可能誤報）。
- **GateWriteBackLaw**：`qg2.py`／`qg6.py` 執行時把結果寫回 `render.manifest.json` 的 `gates.QG2／QG6`（pass／fail）並落 `qa/qg2.json`／`qa/qg6.json`（已有不覆蓋）；`disclosure.py` 閘欄位報告檔缺時退回 manifest gates（讀 `qa/qg6.json` ≻ `audio/mix/qg6.json`）。
- `video-soundtrack` qg6 → qa/qg6.json＋audio/mix/stems-curve.png（QG-A3 分軌曲線，QG7 審聲音的唯一證據）；響度門檻全片種 −14 LUFS（qa.py A1 同）。
- 連續性（D36.1，只量不擋）：`scripts/film_metrics.py carry <vd>` → qa/continuity.json（carry <0.5＝換頁式）附進 QG7 輸入，explainer／hype 各 3 支校準後再議轉擋閘。QG7：派 `[sub, opus]` 乾淨上下文獨立終檢（只給成片抽格＋qa 報告＋compose-guide＋當前風格 SKILL.md 的 Review 表，不給撰寫過程；加查 Review 表與 RhythmLaw 檢查點；同跑 `/style-audit {style} <vd>`），審查員寫 `qa/final-review.r{N}.md`，main 收件後才複製成 `qa/final-review.md`；首行 `VERDICT: PASS|FAIL`，逐條附幀號證據（slideshow-risk、M14、V4 版面姿態、C3 標語具體、C4 換題測試、整體節奏）。FAIL → 回 Step 3 ≤2 輪。修正一律由 Opus 改 comp，Sonnet 只回報。

## Step 6: QG8 Accept

`scripts/disclosure.py <vd>` → `disclosure.md`；成片＋揭露表交使用者觀看與聽感裁決；通過 → `video-update <slug> --status animated`；`--publish ∧ ¬--no-audit` → `video-audit`（ChainLaw）。

- 梗回寫（MemeHook）：成片定稿後，講稿真的用了的梗逐條 `/meme-ledger used {ID} --video {slug}`；沒用就不寫。
- 準發布庫存：QG7 `VERDICT: PASS` 且 `publish/` 素材齊（標題、說明、字幕、封面）且 TitleGate 過且 `video-thumbnail check {slug}` PASS（ThumbGate） → `python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_slate.py stage --video {slug} --to ready`，回報附 `video_slate.py level` 一行水位；主檔 status 依 StatusLaw 由 video-package／video-update 推進（帳本 ready ⇔ 主檔 packaged）。
