---
title: "A01 設計決策：命名體系 + 從零設計路徑確認"
source: conversation
date: 2026-05-24
topic: agent-role 命名體系 + 設計路徑 B 確認
task: 260101-demo-7d7aae
---
# 設計決策紀錄

## 命名體系（最終確認）

$$\text{agent-role-}\{space \mid time \mid rel \mid val\}\text{-}\{broad \mid deep \mid core \mid lean\}\quad(4\,D\times4\,A=16\text{ 格})$$

| 維度 | 英文全名 | 縮寫 | 中文 | 軸定義 |
|---|---|---|---|---|
| S | Space | `space` | 空間 | 靜態結構：它是什麼？ |
| T | Time | `time` | 時間 | 動態演化：它如何變化？ |
| E | **Relation** | `rel` | 延伸 | 關係網絡：它與誰相關？（`ext` 棄用，因有 external 歧義） |
| V | Value | `val` | 價值 | 評估驗證：它值得嗎？ |

| 軸 | 英文 | 中文 | 含意 |
|---|---|---|---|
| 廣 | `broad` | 廣 | MECE 橫向窮舉 |
| 深 | `deep` | 深 | 垂直縱向穿透 |
| 精 | `core` | 精 | 本質提煉（`core` 代表精華/核心） |
| 簡 | `lean` | 簡 | 奧卡姆壓縮（`lean` 代表精簡） |

## 設計路徑確認：路徑 B（從零設計）

$$\text{Path B} = \text{設計 16 個全新 role，每格對應格子完整認知真理；不綁定任何特定工具或領域}$$

現有 role（mece / 3w / sese / critic / react / planning / execution）降格為舊特化版保留，或後續 archive。

## 取代對應

| 新 role | 舊 role | 說明 |
|---|---|---|
| agent-role-space-broad | agent-role-mece | 覆蓋率 ~70% → ~100% |
| agent-role-time-broad | agent-role-3w | 覆蓋率 ~60% → ~100% |
| agent-role-rel-deep | agent-role-critic | 覆蓋率 ~45% → ~100% |
| agent-role-val-core | agent-role-sese | 覆蓋率 ~50% → ~100% |
| agent-role-time-core | agent-role-react | 重新設計取代（映射最弱，~35%，I3 判決） |
| agent-role-time-deep | agent-role-planning | I3 確認 |

I3 更新（覆蓋上表的對應）：agent-role-time-core 確認為目的追溯 role，不取代 react（兩者不同格）。

球別判決（planning／execution／react、三域替換測試）見 thought-sphere-sphere-classification.formula.md。
