---
persona: fos
title: VideoRenderLaw（已升級併入 WorkloadLaw，指路）
law: VideoRenderLaw → WorkloadLaw
ssot: false
---

# VideoRenderLaw → WorkloadLaw

$$\text{VideoRenderLaw}\xrightarrow{\text{併入}}\text{WorkloadLaw}：\;\{\text{輕／重載時段},\text{PresenceLaw},\text{DiskGate},\text{RevoiceGate}\}\subset\text{WorkloadLaw}（\text{全機共用，新增預約時段、可調時段、任意重活掛牌執行}）；\;\text{正本}=\text{core-foundation}\;\text{`self-management-contract/references/workload-law.formula.md`}；\;\text{判定唯一處}=\text{`self-management-contract/scripts/workload.py`}$$

$$\text{Adapter}:\;\text{`scripts/video_render.py`}\vee\text{`render_window.py`}=\text{轉接}（\text{指令與 }\text{`profile`}\text{ 輸出鍵 RW\_* 不變}）；\;\text{`/video-render`},\text{`/render-window`}=\text{指路 stub}\to\text{`/workload-mode`}；\;\because\;\text{判定單一處，本包不再自持}$$
