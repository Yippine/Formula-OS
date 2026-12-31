---
name: video-upscale
description: "reframe 的 sr 段→SeedVR2 高清化→sr.enhanced.mp4（可選；先估成本給使用者決定，守資源律）"
argument-hint: "<feature-set-dir> [crops|run|join] [--limit N] [--repo DIR]"
layer: 5
user-invocable: true
blocked-by: [video-reframe]
blocks: []
references: []
related: [video-reframe, video-assemble]
type: tool
context-cost: medium
scope: tool
---

# Video Upscale
## 定義
$$\text{Upscale} = \text{crops}(\text{sr 段原片解析度裁切，不放大}) \to \text{run}(\text{SeedVR2 單步放大至 }1080\text{ 短邊}) \to \text{join}(\texttt{sr.enhanced.mp4}+\text{index}) \to \text{使用者 UI 目視驗收}$$
## 規則
> `<feature-set-dir>`＝`<stem>/<nnn>-<fs>.v<K>/`（指定版；產物 `sr.enhanced.mp4` 與 `_data/upscale/` 寫入該版，不另開版號）。
> **已驗證**：3 段各 60 幀 PoC＋本 skill 單段 smoke（58 幀，170 s，VRAM 總占用峰值 9.6 GB）。**未驗證**：整支 `sr.mp4`（34 段、約 2800 幀，按 3.3 s／幀推算約 2.5 小時；reference 的 80–90 分鐘是舊門檻 1576 幀的估值）全量跑、5 幀 chunk 邊界的時序閃爍。PoC 出處與參數實測＝`references/seedvr2-poc-notes.formula.md`。

### 限制（誠實聲明）
- **Real-ESRGAN**：僅 PoC 比較用（`sr_preview.py` 綁死 task 路徑，**未收入本 skill**），本 skill 不提供其管線；∵ 使用者裁決提升有限、稜角感、光影不自然（GAN 過度銳化／幻覺），正臉段臉部扭曲。
- 本 skill＝可選階段，開跑前先給成本估算（≈3.3 s／幀×sr 幀數）由使用者決定；∵ 使用者看 SeedVR2 對照認為有改善但不划算（6 秒對照≈10 分鐘；全量當時估 80–90 分鐘），當時該片**不做**高清化、直接 `video-assemble ok`。
- 順序律：先由 reframe 剔 NG＋限放大（`ng.low-res`），只對剩下的 `sr` 段跑；禁止整片全跑。
- `video-assemble` 的 `sr.enhanced` operand 尚未能讀取增強段（見其 SKILL.md）；成品暫以 `sr.enhanced.mp4` 單檔交付。
- 16 GB 卡上 `blocks_to_swap`／chunk 設定勿擅改：PoC 多組參數觸頂 12 GB 上限。

### Resource law（資源律）
$$\text{一律 }\texttt{nice -n 10}；\;\text{GPU 記憶體} \le 0.75 \times \text{偵測顯存（看門狗，16 GB 卡≈12 GB）}，\;\text{使用率可近滿載（PoC 87–98\%，桌面不卡）}；\;\text{全量須分批並監看}$$

> **警告使用者**：長時間 GPU 作業期間**不可讓電腦睡眠**（Windows 於作業中睡眠會 BSOD 0x9F DRIVER_POWER_STATE_FAILURE）。開跑前先確認電源計畫與螢幕鎖定設定；風扇 GPU 期間「標準」、結束提醒切回「安靜」。
> GPU 期間背景每 5 s 記 `nvidia-smi` 至 log，結束回報平均／峰值使用率、顯存、溫度；實測卡頓主因＝顯存滿載溢位至共用記憶體（非使用率 100% 本身）。
## 架構
腳本＝`scripts/requirements.txt`、`scripts/resgate_client.py`、`scripts/upscale.py`；references＝`references/seedvr2-poc-notes.formula.md`
## 流程
## Step 0: Runtime（兩套 venv）
$$\text{crops/join}=\texttt{\~/.venvs/fbcrop}\;(\text{見 video-reframe})；\quad \text{run}=\texttt{\~/.venvs/seedvr2}\;+\;\text{SeedVR2 repo}\;(\texttt{--repo}\vee\texttt{SEEDVR2\_REPO})$$

建立清單與驗證版本見 `${CLAUDE_SKILL_DIR}/scripts/requirements.txt`（torch 2.11+cu128、sageattention、權重首跑自動下載，Apache-2.0）；細節與 PoC 結論 **MUST** 讀 `references/seedvr2-poc-notes.formula.md`。

## Step 1: crops
```bash
nice -n 10 ~/.venvs/fbcrop/bin/python ${CLAUDE_SKILL_DIR}/scripts/upscale.py crops "<feature-set-dir>"
```

$$\text{每個 sr 段} \to \texttt{\_data/upscale/in/seg\_NNN.mp4}\;(\text{原片解析度裁切框，首幀框尺寸統一，近無損})$$

$$\textbf{鐵律}: \text{SeedVR2 輸入} = \text{原片解析度裁切（未放大）}；\;\text{餵已放大 1080×1920 成片} = \text{二次放大（像素 3.2×、VRAM 尖峰）} = \text{PoC r1 失敗根因}$$

## Step 2: run（GPU）
```bash
SEEDVR2_REPO=<clone> nice -n 10 ~/.venvs/fbcrop/bin/python ${CLAUDE_SKILL_DIR}/scripts/upscale.py run "<feature-set-dir>" [--limit N]
```

$$\text{參數（PoC group E）}: \text{3B FP8、}resolution\,1080、batch/chunk\,5、temporal\_overlap\,0、color\,lab、blocks\_to\_swap\,0、VAE\,tile\,512、sdpa$$

$$\text{看門狗}: \text{總 VRAM} > 0.75 \times \text{偵測顯存（resgate probe 最大卡；16 GB→12288 MB；env FOS\_UPSCALE\_VRAM\_KILL\_MB 可覆寫）或 MemAvailable} < 4\,\text{GB} \to \text{終止該段並中止}；\;\texttt{--limit/--load-cap}\;\text{供 smoke（smoke 輸出不會被 join）}$$

## Step 3: join
```bash
nice -n 10 ~/.venvs/fbcrop/bin/python ${CLAUDE_SKILL_DIR}/scripts/upscale.py join "<feature-set-dir>"
```

$$\text{各段幀數須等於索引} \to \text{concat} \to \text{縮放至 manifest 輸出尺寸（SeedVR2 輸出可能差數 px，PoC 見 1924）} \to \texttt{sr.enhanced.mp4}\;(\text{音軌取自 sr.mp4})+\texttt{sr.enhanced.index.json}$$

## Confirm
```
✅ Upscale  {n} 段 / {frames} 幀 → {nnn}-{fs}.v{K}/sr.enhanced.mp4（+ index.json）
待使用者 UI 目視驗收（臉部自然度、chunk 邊界閃爍）
```

$$\delta(\text{video-upscale}) = \text{crops}(\text{原解析度，禁二次放大}) \to \text{SeedVR2}(\text{group E，nice，VRAM}\le0.75\times\text{偵測顯存看門狗}) \to \text{join}(sr.enhanced.mp4) \to \text{UI 驗收；可選階段，整片全量與閃爍}=\text{未驗證}$$
