---
name: video-clip
description: "自然語言/圖→本機短鏡頭生成引擎（WAN2.2 clip≤49f×FLF2V＋--voice/--sfx）；入口 video-create 轉交。Trigger: i2v, 圖生影片, 生成鏡頭"
argument-hint: "<自然語言需求|image path> [--voice] [--sfx] [--frames 49] [--size 480x704] [--clips N] [--seed N]"
user-invocable: true
layer: 4
blocked-by: []
blocks: []
references: [videos-contract]
renamed_from: video-create   # 261026 i28：名稱讓給影片總入口
related: [video-create, image-create, video-read, video-update, video-link, video-plan, video-package, text-to-speech, video-subtitle, video-rough-cut]
type: tool
context-cost: medium
scope: tool
---
# Video Clip（Stage 2 生成線）
## 定義
$$\text{VideoClip} = \text{Parse} \to \text{ClipPlan}(\leq 49f \times N) \to \boxed{\text{EstimateShowdown}_{\text{恆強制}}} \to [\text{human-gate 可調參}] \to \text{Generate}(\text{clip} \times N) \to \text{AudioLayer}(\texttt{--voice} \mid \texttt{--sfx}) \to \text{Assemble} \to \text{Persist}$$
> 定位：**原子鏡頭生成引擎**——非單發成片機。呼叫方＝`video-create` 入口（type `clip` 單鏡、cinematic S6 批次鏡頭當素材）或使用者直呼。入口職責（網址→`note-from-{來源} --video-only`、給檔案即登記 Register、片種路由）屬 `video-create`，成片要入 videos 實體（會單獨觀看／重用）→ 完成後交 `/video-create {成片目錄}` Register（`status: animated`、`made_with: video-clip`）；只當某支片素材者留在該片 `resources/{slug}/assets/`，不登記（BoundaryLaw）。
## 架構
本機 ComfyUI 單線（軸0）→ clip×N → `video-package` 拼裝；聲音層＝`text-to-speech`（`--voice`）／MMAudio（`--sfx`）；環境 Gate 沿用 `image-create`；基準 SSOT＝軸3 所引 r02 探針表；references＝videos-contract。
### 軸0：引擎（本機 ComfyUI 單線）
| 線路 | 模型 | 狀態 |
|---|---|---|
| i2v 主線 | WAN 2.2 A14B Q5_K_M（GGUF，27.1GB 已落地）＋ Lightning 4-step LoRA（lightx2v I2V Seko-V1 rank64 高低噪雙支，Apache-2.0） | 模型✅；LoRA✅（`models/loras/Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1_{high,low}_noise.safetensors`，各 1.23 GB；`LoraLoaderModelOnly` 分接高／低噪模型，strength 1.0）；lightx2v repo 原檔名為 `high_noise_model`／`low_noise_model`，官方 NativeComfy.json 引用名不一致，以本機檔名為準 |
| t2v 副線 | TI2V-5B FP8（~8–10GB） | ⏸ 未下載；16GB 支援度存疑（潛伏債③），首用前先查證再攤牌下載 |

雲端 API（Veo/WAN2.5）恆棄枝（預算軸）。工作流模板 SSOT＝`tasks/260101-demo-a8b7ab/resources/i2-poc/workflow.api.json`（拖回 ComfyUI 即還原）。
### 軸2：聲音層（獨立開關，預設全關＝純無聲最快）
| 旗標 | 串接 | 增量成本 |
|---|---|---|
| `--voice` | `text-to-speech` skill（edge-tts 口白＋時間軸）→ mux | ~數十秒/支（雲端合成＋ffmpeg） |
| `--sfx` | MMAudio（video→音效）；權重 CC-BY-NC 4.0（class N），**預設關、AI 不主動建議**（$R_3$）：使用者主動帶 `--sfx`／點名 MMAudio 時，才一句告知「此模型禁止商用、責任由使用者承擔」，確認即放行，入帳 `license_id: mmaudio`、`--allow mmaudio`，揭露表恆標（NcOptInLaw）；未點名時音效走 Freesound CC0／程式合成 | 首用下載 ~10GB（攤牌徵求同意）；5s clip ≈ 2–3min 推理 |

兩旗標正交可疊加；`--voice --sfx` = 口白＋音效雙軌 mux。
## 規則
$$R_1:\;\text{單 clip}\le49f\,@\,480\times704；\;\text{超檔請求}\to\text{自動改寫 clip}\times N\text{ 並告知，不硬跑}；\;∵\;\text{超檔位 VRAM thrash}；\;\text{EstimateShowdown／自律}$$
$$R_2:\;\forall\,\text{生成請求}\xrightarrow{\text{送出前}}\text{本機探針實測三行預估}\to\text{Y 才送出}，\text{無論旗標恆強制}；\;∵\;\text{耗時數十秒到數十分鐘，使用者須先可調}；\;\text{自律}$$
$$R_3:\;\text{聲音旗標正交、預設全關}；\;\texttt{--sfx}（\text{MMAudio 非商用授權}）\text{AI 不主動建議}，\text{使用者帶才放行並入帳揭露}（\text{NcOptInLaw}）；\;∵\;\text{非商用責任歸使用者}；\;\text{自律}$$
$$R_4:\;\text{本 skill 只管「需求／圖}\to\text{鏡頭檔」}；\;\text{入口與 Register}\in\texttt{video-create}（\text{BoundaryLaw}）；\;∵\;\text{入口與引擎分責}；\;\text{自律}$$
$$R_5:\;\text{產出前過 Gate}（\text{環境／鬼影接觸印樣／真人起始幀／下載徵求同意／超檔}）；\;∵\;\text{qa／lint 抓不到這些缺陷}；\;\text{自律}$$
### 軸1：檔位天花板（懸崖律）
$$\text{單 clip} \leq 49f\,@\,480 \times 704\;(\text{15s/it，344.7s/支@20-step；Lightning 4-step 推估 70\text{–}90s/支})$$
$$\text{9:16 檔位}: 448 \times 800 \times 41f\;(14.7\text{M 像素幀} < 16.6\text{M 基準})；\;\text{Lightning 4-step 實測 86 s／支（不含排隊）}；\;\text{人臉前 30 幀穩、後段臉型略寬} \Rightarrow \text{角色鏡只取前 60–70\% 幀}$$
$$\text{禁區}: 61f\,(443s/it\,\text{thrash}) \mid 81f\,(1557s/it) \mid 720p@Q5\,(\text{推定 thrash，Q4 落地前禁）} \Rightarrow R_1$$
$$\text{長片} = \text{FLF2V 首尾幀續接 clip} \times N \to \texttt{video-package} \text{ 拼裝（30s 有聲片全自動粗估 15–25min）}$$
### 軸3：EstimateShowdown（攤牌律，**無論旗標與否恆強制**）
$$\forall\;\text{生成請求} \xrightarrow{\text{送出前}} \text{以本機探針實測數據攤牌三行預估}: \begin{cases} ①\;\text{目前設定}(\text{clips} \times \text{frames} \times \text{size}) \to \text{預估 } T_0 \\ ②\;+\texttt{--voice} \to T_0 + \Delta_{voice} \\ ③\;+\texttt{--sfx} \to T_0 + \Delta_{voice} + \Delta_{sfx}(\text{僅使用者已帶 --sfx 時列；含首用下載另列}) \end{cases} \to \text{{user}當場可調}(\text{砍時長/降解析度/加減聲音}) \to \text{Y 才送出}$$
預估基準 SSOT＝`tasks/260101-demo-a8b7ab/references/i2_r02_strategy-tree.formula.md` §0 探針表；新檔位（Q4/Lightning/TI2V）實測後回寫更新基準，禁用外部數據充當本機預估。
## 流程
1. **Parse**：{需求, 輸入模式 i2v(圖)/t2v(⏸副線), 目標時長, 聲音旗標} → ClipPlan（目標時長 ÷ ~3s/clip → N，超檔自動分段）
2. **EstimateShowdown**：三行預估＋參數摘要（`{engine}｜{clips}×{frames}f@{size}｜seed {seed}｜①… ②… ③…`）
3. **[human-gate]**：整包 Y 或逐項調參（frames/size/clips/聲音旗標）
4. **Generate**：ComfyUI API 提交 workflow（Lightning 4-step 主線）→ clip×N → FLF2V 續接 →（--voice→text-to-speech；--sfx→MMAudio）→ ffmpeg mux → `video-package` 拼裝
5. **Persist**：成片＋各 clip＋`prompt.txt` 全文＋`workflow.api.json`＋預估vs實測對照行（回饋基準表）
### Gate
- **環境 Gate**：ComfyUI server 未起（exit 2）→ 依 `image-create` 環境 Gate 從 WSL 啟動，不得擅自換引擎；VRAM 需清場（VTuber stack 等佔卡進程先停，重啟時機由{user}定）。多 worker 並行時遵守 `image-create` 的 SharedGpuLaw（server 由 job 層單例擁有、worker 只連不關、flock 只包單一推理）。
- **產出 Gate（鬼影）**：新物件入鏡的 0.3 s 內最容易出半透明鬼影（qa／lint 抓不到）→ 每支 clip 出 fps=8 接觸印樣先審，合成取段避開入鏡前 0.3 s；更多 WAN 慣例（走向鏡頭寫結果、倒放救轉身、易失真物理事件改程式疊加）見 `video-create/references/types/cinematic.md`。
- **真人起始幀 Gate**：臉從第 12–22 幀起會漂移（膚色變亮、臉變寬、鼻型下巴改變）→ 預設只取前 12 幀（0.75 s）再 0.5× 慢放；需要更長才看後段並逐幀比對起始幀；動作與 prompt 相反時可倒放（抬頭→倒放成低頭）。**prompt 禁用 slowly 修飾眨眼**（16 fps 會生出約 10 幀閉眼的 0.6 s 慢眨，調播放速度救不回）：眨眼寫 `blinks once naturally`；要慢動作氛圍只放慢頭髮／光，眼睛播放速度 ≥ 0.9×。
- **下載 Gate**：MMAudio / TI2V-5B 任一未落地（多 worker 同時首用 → 下載包 `flock`，先寫 `.part` 再改名） → 攤牌大小＋磁碟餘量徵求同意後才下載，禁靜默拉檔。
- **超檔 Gate**：frames>49 或 size>480×704@Q5 → 拒單發、改寫 clip×N 方案攤牌（懸崖律，潛伏債①②③④復活條件見 r02 §5）。

---
$$\delta(\text{video-clip}) = \text{Parse} \to \text{ClipPlan}(\leq 49f \times N,\;\text{FLF2V}) \to \text{EstimateShowdown}_{\text{恆強制}}(①現行\;②+\texttt{voice}\;③+\texttt{sfx}，\text{本機探針基準}) \to [\text{human-gate 調參}] \to \text{Gen}(\text{WAN2.2 Q5+Lightning 4-step}) \to \text{AudioLayer}(\texttt{--voice} \to \text{text-to-speech} \perp \texttt{--sfx} \to \text{MMAudio}_{\text{NcOptIn}}) \to \text{Assemble}(\texttt{video-package}) \to \text{Persist}(\text{片}+\text{prompt}+\text{workflow JSON}+\text{預估vs實測}) + \text{Gate}(\text{環境/下載/超檔懸崖律})；\;\text{入口／Register}=\texttt{video-create}$$
