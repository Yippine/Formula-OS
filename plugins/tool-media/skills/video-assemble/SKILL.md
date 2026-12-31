---
name: video-assemble
description: "reframe 分類結果→乾淨成片：ok｜ok|sr 時間軸聯集｜ok+sr 串接，無燒字重渲染→final.mp4"
argument-hint: "<feature-set-dir> [ok | ok|sr | ok+sr] [--output FILE]"
layer: 5
user-invocable: true
blocked-by: [video-reframe]
blocks: []
references: []
related: [video-reframe, video-highlights, video-upscale]
type: tool
context-cost: medium
scope: tool
---

# Video Assemble
## 定義
$$\text{Assemble} = \text{ExprParse} \to \text{Select}(\text{manifest 分段}) \to \text{ReRender}(\text{原片}+\text{plan}，\text{無燒字標籤}) \to \texttt{final.mp4}\;(\text{特徵集目錄內})$$
## 規則
$$\texttt{<feature-set-dir>} = \texttt{<stem>/<nnn>-<fs>.v<K>/}\;(\text{使用者指定版；未指定取最大 K})；\;\texttt{final.mp4}\;\text{寫入該版，不另開版號}$$

> 分類輸出（ok.mp4、review.mp4…）帶燒字標籤，**絕不重用**；每段由原片依 manifest＋plan 以同一渲染核心（`video-reframe/scripts/reframe_render.py`）與同編碼設定重渲染，標籤關閉。

### Resource law（資源律）
$$\text{CPU 渲染（libx264）一律 }\texttt{nice -n 10}；\;\text{本 skill 不用 GPU（若上游改用 GPU 解碼，須} \le \sim 35\%\text{）}$$

> **警告使用者**：任何長時間 GPU 作業（reframe detect、upscale）期間不可讓電腦睡眠（2026-10-01 睡眠中 BSOD 0x9F DRIVER_POWER_STATE_FAILURE）。
## 架構
腳本＝`scripts/assemble.py`
## 流程
## Step 0: Runtime
$$\text{python}=\texttt{\~/.venvs/fbcrop/bin/python}\;(\text{見 video-reframe Step 0；本 skill 匯入其 }\texttt{scripts/reframe\_render.py}\text{，故 blocked-by: video-reframe})$$

## Step 1: ExprParse
$$\text{expr} = \begin{cases}
\texttt{ok} & \text{僅該類（預設）} \\
\texttt{ok|sr} & \textbf{聯集}：\text{兩類段落依原片時間順序合併} \\
\texttt{ok+sr} & \textbf{串接}：\text{ok 全部（時間序）後接 sr 全部（時間序）}
\end{cases}\qquad\text{operand} \in \{ok,\; sr,\; sr.enhanced,\; ng.\langle reason\rangle\}$$

- 一條 expr 只用一種運算子，`|` 與 `+` 混用即報錯（請跑兩次再接）；shell 中 `|` 須加引號。
- 段落增刪（留 #57、砍 #22）不在本 skill：回 `video-reframe --set` 改分類，review／ok／manifest 才一致。
- 垂直段（crop）與寬幅段（`ng.no-<subject>` 等 gap 為 16:9）不可混在同一 expr。
- `sr.enhanced` 需先有 `sr.enhanced.mp4`＋`sr.enhanced.index.json`（見 video-upscale）；增強段讀取尚未實作，用了報錯，請改用 `sr`。

## Step 2: Plan 解析與渲染
$$\text{plan 路徑} = \text{manifest.render.plan（hint）} \succ \texttt{\_data/plan.npz} \succ \text{legacy }\texttt{plan.npz}\;(\text{特徵集目錄根})$$

```bash
nice -n 10 ~/.venvs/fbcrop/bin/python ${CLAUDE_SKILL_DIR}/scripts/assemble.py "<feature-set-dir>" "ok|sr" [--output FILE]
```

預設輸出 `<feature-set-dir>/final.mp4`（H.264 CRF 20＋AAC 192k，段邊 15 ms 淡入淡出）。原片找不到時依序試 manifest 絕對路徑、`<dir>/../../<source_file>`，兩處皆無即報錯；原片為重渲染來源，須保留。

## Confirm
```
✅ Assemble  {expr} → {n} 段 {sec}s
Output: {feature-set-dir}/final.mp4
```

$$\delta(\text{video-assemble}) = \text{expr}(ok \mid ok|sr\;\text{聯集} \mid ok+sr\;\text{串接}) \to \text{plan}(\text{hint}\succ\_data\succ legacy)+\text{原片} \to \text{re-render}(\text{無標籤，nice}) \to \texttt{final.mp4}$$
