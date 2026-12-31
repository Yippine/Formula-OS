---
name: video-reframe
description: "橫式影片→9:16 單主體逐鏡重構圖＋ok/sr/ng 分段分類；AI 先把中文特徵轉 features.json 回顯確認。Trigger: 直版, 9:16, reframe"
argument-hint: "<video> [--features features.json] [--out-root DIR] [--set \"SHOT=ok|sr|ng,START-END=ng:reason\"] [--ok-zoom 1.40] [--sr-zoom 2.75] [--no-render] [--dry-run] [--force]"
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [video-assemble, video-highlights, video-upscale]
type: tool
context-cost: heavy
iteration: converge
scope: tool
---

# Video Reframe
## 定義
$$\text{Reframe} = \underbrace{\text{FeatureSpec}}_{\text{AI：中文描述}\to\text{features.json}} \xrightarrow{\text{使用者確認 gate}} \text{detect} \to \text{analyze} \to \text{render} \to \text{Confirm}\quad(\text{reframe.py 單入口，每步冪等})$$
## 規則
> 橫式原片 → 追蹤指定主體 → 9:16 逐主體裁切；每一段依 Step 4 閘序分入 `ok` / `sr`（可高清化補救）/ `ng.<reason>`。下游：`video-assemble`（成片）、`video-highlights`（亮點照片）、`video-upscale`（sr 段高清化）。

### Resource law（資源律，硬約束）
$$\text{一律 }\texttt{nice -n 10}；\;\text{顯存} \le 35\%\;(\text{detect }\texttt{--gpu-frac 0.35})\text{、工作週期 }\texttt{--duty 0.6}\;(\text{GPU 留空檔給桌面})；\;\text{MemAvailable} < 4\,\text{GB 即中止}$$

> **警告使用者**：長時間 GPU 作業期間**不可讓電腦睡眠**（Windows 於作業中睡眠會 BSOD 0x9F DRIVER_POWER_STATE_FAILURE）。啟動前提醒關閉睡眠／螢幕保護鎖定，或確認電源計畫為「永不睡眠」；風扇 GPU 期間「標準」、結束提醒切回「安靜」。
> detect 內建每 30 s 記 `nvidia-smi`＋`free` 至 `.work/<fs>/gpu.log`；GPU 階段結束 AI 須回報平均／峰值使用率、顯存、溫度（證明真的有用 GPU 且未超限）。卡頓主因＝顯存滿載溢位共用記憶體，非使用率本身。
## 架構
腳本＝`scripts/reframe.py`、`scripts/reframe_analyze.py`、`scripts/reframe_analyze_base.py`、`scripts/reframe_analyze_checks.py`、`scripts/reframe_analyze_motion.py`、`scripts/reframe_analyze_seg.py`、`scripts/reframe_detect.py`、`scripts/reframe_render.py`、`scripts/requirements.txt`、`scripts/resgate_client.py`；references＝`references/classification.formula.md`、`references/features-schema.formula.md`、`references/naming-layout.formula.md`
## 流程
## Step 0: Runtime（venv 與權重）
$$\text{Runtime} = \texttt{\~/.venvs/fbcrop}\;(\text{cv2, numpy, scipy, ultralytics, open\_clip, torch+CUDA})$$

```bash
python3 -m venv ~/.venvs/fbcrop && ~/.venvs/fbcrop/bin/pip install -r ${CLAUDE_SKILL_DIR}/scripts/requirements.txt   # 建立 runtime（一次）
```

> YOLO 權重（不入 repo）：`--yolo` 指定者最優先；否則 `${CLAUDE_SKILL_DIR}/models/yolo11m.pt` 存在才用（`models/` 已列入本 skill 的 `.gitignore`），否則 ultralytics 首跑自動下載 `yolo11m.pt` 至 `~/.cache/ultralytics/`。

!`test -x ~/.venvs/fbcrop/bin/python && echo "fbcrop venv: OK" || echo "fbcrop venv: MISSING -> 依 Step 0 建立"; true`

## Step 1: FeatureSpec（AI 步驟，必經 human-gate）
$$\text{使用者中文描述（主體＋屬性）} \xrightarrow{\text{AI}} \texttt{features.json}\;(\text{slug 英文 kebab、}prompts\;\text{英文 CLIP 句、}negatives\text{、可選 }rescue) \xrightarrow{\text{回顯：expr＋slug＋prompts}} \text{使用者「確認／改」} \to \text{才跑 Step 2}$$

- schema＝`terms[]`（`role: subject|attribute`）＋`negatives{}`＋`bootstrap_negative`＋可選 `rescue{}`；**MUST** 讀 `references/features-schema.formula.md`（欄位、範例、回顯樣板、slug 規則）。
- `name` = slug 以 `_` 並列（`flying-bug_silver-pants`），長度 ≤ 40 字元；超過須使用者給別名。

$$\textbf{v1 範圍} = \text{單一主體}+\text{其屬性（AND）}；\quad \textbf{不支援}: \underbrace{\text{鏡頭層級條件（如「只要特寫鏡」）}}_{\text{shot-level}},\;\underbrace{\text{多目標（同時追兩人）}}_{\text{multi-target}},\;\underbrace{\text{布林式（OR／NOT／括號）}}_{\text{boolean expressions}}$$

> 使用者描述超出 v1 → 明說不支援項並請其改為單主體＋屬性；禁止靜默降級或假裝支援。

## Step 2: Run（`scripts/reframe.py`）
```bash
nice -n 10 ~/.venvs/fbcrop/bin/python ${CLAUDE_SKILL_DIR}/scripts/reframe.py --src "<video>" --features features.json [--out-root DIR] [--set "..."]
```

$$\text{detect}(\text{shots, YOLO+ByteTrack+CLIP, identify, refine, rescue}) \to \text{analyze}(\text{分段、穩定化、分類}) \to \text{render}(\text{libx264，CPU})；\;\text{變更 --ok-zoom/--sr-zoom/--set/--thr 只重跑 analyze+render，不重跑 detect}$$

$$\text{覆寫（Overrides）}: \texttt{--set "57=ok,22=ng"}\;(\text{鏡 id}) \mid \texttt{--set "336.4-340.3=ng:crowded"}\;(\text{原片秒區間，僅作用於 gap；reason 為 kebab-case}) \to \text{入 manifest.overrides，可重現}$$

## Step 3: Layout（命名律，`references/naming-layout.formula.md`）
$$\texttt{<stem>/<nnn>-<feature-set>.v<K>/}\;\{\texttt{ok.mp4, sr.mp4, ng.<reason>.mp4, review.mp4, manifest.json, \_data/plan.npz}\}；\;\text{版本律}=\forall\text{輸出目錄帶 }\texttt{.vK}\;(\max K=\text{最新})；\;\text{重跑}\wedge\Delta\text{輸入} \to \texttt{.v(K+1)}，\text{舊版不改名不寫入}；\;\text{未完成版沿用}；\;\text{無版號舊目錄}\to\text{自動補號}$$

$$\texttt{-}=\text{單名內連字},\quad \texttt{\_}=\text{並列清單},\quad \texttt{.}=\text{限定詞（分層／衍生）}；\;\text{預設值不入名}；\;\text{JSON 欄位／值一律英文}$$

> 輸出必帶原聲（段邊 15 ms 淡入淡出）；燒字標籤須手機可讀（白字黑底、`#段號 類別`）；gap 類（`ng.no-<subject>` 等無裁切框）輸出 16:9 寬幅，不塞進直版加黑邊。

## Step 4: Classify（現行規則；細節 `references/classification.formula.md`）
$$\text{zoom } z=\text{輸出像素／原片像素（逐段中位數）}：\;\textbf{ok}: z<1.40 \;\le\; \textbf{sr}: z<2.75 \;\le\; \textbf{ng.low-res}$$

$$\text{閘序（primary = 第一個失敗閘）}: \text{內容}(no\text{-}\langle subject\rangle, no\text{-}\langle attribute\rangle) \succ \text{構圖} \succ \text{鏡頭} \succ \text{畫質} \succ \text{解析度}(low\text{-}res) \succ \text{剪輯}(too\text{-}short)$$

> 各閘逐項名稱、桶（match／tech／other）與 `crowded` 晉升規則：**MUST** 於分類或解讀 `ng.<reason>` 時讀 `references/classification.formula.md`。

## Pending calibration（尚未校準，勿當定論）
$$\text{目標}: \text{primary verdict} \leftarrow \underbrace{\text{輸出域主體 ROI 銳度}}_{\text{以輸出尺寸渲染裁切，量人框內，逐片百分位正規化}}；\quad \text{zoom} \to \underbrace{\text{硬 ng 上限（}z\ge2.75\text{）}}_{\text{僅封頂}} + \text{fallback}$$

- **現況**：僅 zoom 規則在線；銳度主判**未實作、未校準**（須第二支影片 vlog／淺景深）。manifest 預計列出「zoom 判定 vs 銳度判定」分歧清單（待實作）。
- zoom 規則只在「整片同清晰度」素材成立；風險：vlog 人小但清楚（誤殺）、原片手震失焦（誤放）、淺景深（須只量人身）。在放大**前**的原片量銳度方向相反（人越小分數越高），勿回退。
- 使用者以 `--set` 的覆寫＝**校準樣本**（zoom 說 ok/sr、人改判者最有價值）；累積後以 `/skill-update video-reframe` 調參。

## Step 5: Verify（AI 自驗 → 使用者審片）
$$\text{AI 自驗} = \text{抽樣縮圖拼貼}(\text{保留段}\;\wedge\;\text{剔除段})\;\text{確認主體／構圖／漏抓}；\;\neg\text{AI 逐格看完整片（token 爆量）}\;\to\;\text{使用者看 review.mp4，以 }\#\text{段號回報}\to\texttt{--set}$$

## Confirm
```
✅ Reframe  {stem}/{nnn}-{feature-set}.v{K}/   （最大 K＝最新）
Features: {expr}（確認於對話）   Seconds: ok {n}s / sr {n}s / ng {n}s
Files:    ok.mp4 sr.mp4 ng.*.mp4 review.mp4 manifest.json _data/plan.npz
Next:     /video-assemble（成片）· /video-highlights（亮點）· /video-upscale（sr 高清化）
```

$$\delta(\text{video-reframe}) = \text{FeatureSpec}(\text{AI}\to\text{features.json，使用者確認}) \to \text{reframe.py}(\text{detect}\to\text{analyze}\to\text{render，冪等，nice＋顯存}\le35\%) \to \text{<stem>/<nnn>-<fs>.vK/}\{ok,sr,ng.\langle r\rangle,review,manifest,\_data\} \to \text{Verify}(\text{AI 抽樣}\to\text{使用者 \#段號}\to\texttt{--set})\;+\;\text{Pending calibration}(\text{ROI 銳度主判未校準})$$
