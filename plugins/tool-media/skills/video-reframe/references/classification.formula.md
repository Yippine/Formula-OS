---
note_type: formula
tags: [video-reframe, classification, gates]
---

# 分類規則（現行線上版）

$$\Omega = B_{match}\sqcup B_{tech}\sqcup B_{other}：\;primary = \text{閘序第一個失敗者}\Rightarrow \text{每段唯一歸檔}$$

| 桶 | 名稱 | 來源 |
|---|---|---|
| $B_{match}$ | `no-<subject>`、`no-<attribute>` | 特徵式逐項求值，機械推導 |
| $B_{tech}$ | `out-of-frame` `whip-pan` `motion-blur` `out-of-focus` `low-res` `too-short` | 封閉核心表（成像鏈順序） |
| $B_{other}$ | `manual` `crowded` `other` | 使用者覆寫或未歸類；同理由累計 ≥ 3 次 → 晉升核心表（Rule of Three） |

固定的是**生成規則**而非名單。`crowded`（人群擁擠＋前景遮擋，身分分數與工作人員同分）目前仍須人工 `--set "A-B=ng:crowded"`。

## 解析度三態（逐段 zoom 中位數）

$$z=\frac{\text{輸出像素}}{\text{原片像素}}:\quad \textbf{ok}\;z<1.40\;\le\;\textbf{sr}\;z<2.75\;\le\;\textbf{ng.low-res}\qquad(\texttt{--ok-zoom},\;\texttt{--sr-zoom})$$

- 空檔（gap）中主體獨自在遠景且需放大 ≥ sr-zoom → `ng:low-res`（需身分分數 ≥ −1.75 才判 low-res）。
- whip-pan：穩定化後仍晃或真的糊才 ng；可穩定者 → 先穩定化再分類（處理狀態 ⊥ 分類）。
- 中間類 `sr` 單一類（可用超解析補救）。

## 尚未實作

SSOT＝SKILL.md〈Pending calibration〉；未校準前以 zoom 規則為準。
