---
title: "I4 交付物：ThoughtSphere 16格優先序矩陣 + 建立建議"
task: 260101-demo-7d7aae
item_id: I4
domain: work
tags: [thought-sphere, 16grid, priority-matrix, agent-role, build-plan, A01-final]
status: published
created: 2026-05-24
input: [I3-analysis-report.formula.md, I2-analysis-report.formula.md, a01-naming-and-design-decisions.md]
---
# I4：ThoughtSphere 16格優先序矩陣 + 建立建議

## 評估維度定義

$$\text{三維需求評分} = \begin{cases}
\text{需求真實性}[\text{H/M/L}] & \text{高頻觸發 + AI賦能帶來質的提升} \\
\text{可複現性}[\text{H/M/L}] & \text{有明確步驟可標準化；輸出格式穩定} \\
\varphi\text{明確性}[\text{H/M/L}] & \text{格子邊界清晰；與鄰近格區分明確}
\end{cases}$$

$$\text{系統角色} = \begin{cases}
\text{元導航} & \text{navigate PriorityRank 依賴此格} \\
\text{Validate步驟} & \text{thought-sphere deep 最後驗證環節} \\
\text{前置格} & \text{其他格分析的前置動作} \\
\text{補齊格} & \text{SystemSphere 已部分覆蓋（覆蓋率 < 75\%）} \\
-         & \text{無特殊系統角色}
\end{cases}$$

$$\text{Priority Tier} = \begin{cases}
\text{T1 ⭐⭐⭐} & \text{最高優先，立即建立} \\
\text{T2 ⭐⭐} & \text{高優先，短期建立} \\
\text{T3 ⭐} & \text{中優先，中期建立} \\
\text{T4 ◎} & \text{補齊型，SystemSphere 已部分覆蓋；建立完整版可後排} \\
\text{T5 △} & \text{低優先，需求偏輔助性；可選擇性建立}
\end{cases}$$

## 主矩陣：16格 × 需求評估

依 Priority Tier 排序，同 Tier 內依維度（S→T→E→V）。覆蓋率繼承 I3 確認版（現有 role 全屬 SystemSphere，ThoughtSphere = 0%）。

| Tier | 格 | role | 格子真理核心（Axiom） | 需求真實性 | 可複現性 | φ明確性 | 系統角色 |
|---|---|---|---|---|---|---|---|
| T1 | φ(V,廣) | `agent-role-val-broad` | 窮舉所有觀察者視角，揭示完整意義空間（V × MECE） | H 極高：任何分析的前置動作；視角偏盲是最普遍認知陷阱 | H 六頂帽/德菲法有標準流程；可輸出結構化視角矩陣 | H 元導航格，邊界最清晰（navigate Step 2 依賴） | 元導航：PriorityRank 依此格決定分析優先軸 |
| T1 | φ(E,廣) | `agent-role-rel-broad` | MECE 窮舉所有端點與關係類型（關係生態全景） | H 極高：有沒有漏掉誰是最普遍分析盲點；利害關係人遺漏代價最高 | H 利益相關者映射有標準流程；輸出關係圖格式穩定 | H 廣＝窮舉，與E深（機制）/E精（槓桿）邊界明確 | 前置格：E深/E精 的前置（先知道有誰才能深挖） |
| T1 | φ(T,精) | `agent-role-time-core` | 手段追溯終極目的（5 Whys / Telos / 根因動機） | H 高：為什麼要做這件事是高頻決策工具；I3 確認 react 映射錯誤後完全空缺 | H Toyota 5 Whys / Goal Tree 有標準追溯流程 | H I3 確認：目的追溯 ≠ 迭代探索（react） | 確認空缺：react 映射糾正後無任何覆蓋，最高缺口 |
| T2 | φ(S,深) | `agent-role-space-deep` | 垂直穿透概念層次直至不可分最小單元（Ontology / WBS-空間版） | H 高：學習新領域/知識結構化高頻；層次拆解是分析基礎工具 | H 層次分解有標準步驟；樹狀輸出穩定 | H 深＝縱向穿透，與S廣（橫向窮舉）/S精（本質命題）區分明確 | — |
| T2 | φ(S,精) | `agent-role-space-core` | 懸置假設，追問至不可再化簡的最底層公理（第一性原理/本質命題） | H 高：本質是什麼是重大決策前置需求；被表象迷惑是常見陷阱 | M 第一性原理有方法，但結論高度依賴洞察力；輸出較開放 | H 精＝本質命題，與S深（組成分析）/S廣（分類窮舉）邊界清晰 | — |
| T2 | φ(V,簡) | `agent-role-val-lean` | 將任意假設轉化為最小代價驗證實驗（科學方法 / Falsifiability / MVP） | H 高：假設驗證設計普遍適用；可否證性思維是高品質分析必備 | H 科學方法積累最完整；實驗設計輸出高度可標準化 | H 簡＝最小代價驗證；與V深（意義追溯）/V精（元標準）邊界清晰 | Validate步驟：thought-sphere deep 最後 V 環節執行格 |
| T2 | φ(V,深) | `agent-role-val-deep` | 追溯價值鏈：工具值→終端值→本體值（意義感）（Maslow / Frankl / Value Laddering） | H 高：用戶說要 A、真正需求是什麼，是產品/諮商/生涯規劃高頻場景 | H Value Laddering 有標準訪談流程；馬斯洛層次提供輸出框架 | H 深＝縱向意義追溯；與T精（why act）區分：V深追問 what I value | — |
| T3 | φ(T,深) | `agent-role-time-deep` | 目標→逐層分解至最小可執行步驟（WBS 通用版 / GTD / SOP設計） | M+ 中高：任務分解普遍，但 planning（SystemSphere）已覆蓋 AI Core 版；通用版觸發場景稍窄 | H WBS/GTD 有明確方法論 | H 深＝垂直步驟分解；與T廣（全景展開）/T精（目的追溯）/T簡（最短閉環）邊界清晰 | planning 降格後此格完全空缺 |
| T3 | φ(E,精) | `agent-role-rel-core` | 在關係網絡中識別最具槓桿性節點（帕累托 / CPM / Leverage Point） | H 高：資源有限先搞定誰最有效，是戰略決策高頻需求 | M+ 有方法（圖論中心性/Meadows 清單），但需較多判斷力 | H 精＝識別最重要節點；與E廣（全量窮舉）/E深（機制剖析）邊界明確 | — |
| T3 | φ(T,簡) | `agent-role-time-lean` | 找到最短完整閉環（PDCA / Build-Measure-Learn / Sprint 最小可行迭代） | M 中：MVP/Sprint 設計常見，但多為其他任務的輸出步驟而非獨立需求 | H PDCA/Lean Startup 步驟明確；最短閉環可標準化 | H 簡＝最短閉環（極致壓縮）；與T深（最多步驟）相反 | — |
| T4 | φ(E,深) | `agent-role-rel-deep` | 加入系統動力學因果迴路、非對抗性深層關係（共生/依賴/增強迴路）、博弈論利益結構 | M | H | H | 補齊 critic（~45%） |
| T4 | φ(S,廣) | `agent-role-space-broad` | 加入分類維度自動選擇、多層次分類樹設計、分類系統演化與重構 | M | H | H | 補齊 mece（~70%） |
| T4 | φ(T,廣) | `agent-role-time-broad` | 加入情境規劃（多條未來路徑）、超長時間尺度（文明/生態視野）、非線性因果「緣」網絡 | M | H | H | 補齊 3w（~60%） |
| T4 | φ(V,精) | `agent-role-val-core` | 任意領域元標準提煉（倫理/美學/法律/科學公理）；去軟體品質特化 | M | H | H | 補齊 sese（~50%） |
| T5 | φ(S,簡) | `agent-role-space-lean` | 信息壓縮到極限：最少元素重新描述整體（費曼技術 / 奧卡姆剃刀 / 電梯簡報） | M- 中低：多為其他分析的最後輸出步驟，獨立觸發偏弱；可合入其他 role 的輸出階段 | H | H | — |
| T5 | φ(E,簡) | `agent-role-rel-lean` | 關係網絡壓縮至最小骨架（MST / 核心三角模型） | M- 中低：自然作為 φ(E,廣) 的後處理步驟；獨立需求弱；可作為 val-broad 的後處理輸出 | H | H | — |

T4 四格（rel-deep 等）「格子真理核心」欄列的是對應 SystemSphere role 尚未覆蓋的部分。

## 分期執行（Phase N = Tier N）

建立優先序：`{val-broad, rel-broad, time-core}` > `{space-deep, space-core, val-lean, val-deep}` > `{rel-core, time-lean, time-deep}` > `{space-lean, rel-lean}`（T4 四格見下表 Phase 4）。

$$\text{Role}_{\varphi(d,a)} = \text{格子認知真理} \times \text{AI賦能} \times \neg\{\text{領域假設} \cup \text{AI Core 操作上下文} \cup \text{特定輸出規格}\}\quad(\text{所有格通用；須通過球別判決測試})$$

| Phase | 成員 | 建立順序／條件 |
|---|---|---|
| 1（觸發：A01完成後） | `val-broad`、`rel-broad`、`time-core` | val-broad（元導航，其他格需要它）→ rel-broad（高頻缺口）→ time-core（I3 確認最大空缺） |
| 2 | `space-deep`、`space-core`、`val-lean`、`val-deep` | val-lean（Validate 步驟角色，系統完整性）→ space-deep（高頻基礎工具）→ val-deep（用戶需求挖掘）→ space-core（本質追問，複現性較低需更多設計） |
| 3 | `time-deep`、`rel-core`、`time-lean` | — |
| 4 | `rel-deep`、`space-broad`、`time-broad`、`val-core` | 需完整重設計去特化：從格子完整認知真理重新設計（非擴展現有 SystemSphere role）；完整版＝去掉 AI Core 特化、擴展至全領域認知真理；SystemSphere 版降格保留，ThoughtSphere 版建立並驗證後可考慮 archive |
| 5 | `space-lean`、`rel-lean` | 獨立觸發需求驗證後再建：space-lean＝概念壓縮/電梯簡報被多次獨立觸發（否則作 space-broad / space-deep 輸出後處理選項）；rel-lean＝關係骨架最簡化需求與 E廣 分離出現（否則作 rel-broad 輸出的壓縮後處理） |

## SystemSphere 現有 Role 處置

$$\text{處置律}: \text{SystemSphere role} = \text{降格保留（不刪除）} \quad \text{直至對應 ThoughtSphere 版本建立並驗證}$$

| SystemSphere Role | 對應 ThoughtSphere Role | 建議時機 |
|---|---|---|
| `agent-role-planning` | `agent-role-time-deep` | Phase 3 完成後可考慮 archive |
| `agent-role-react` | `agent-role-time-core` | Phase 1 完成後可考慮 archive |
| `agent-role-mece` | `agent-role-space-broad` | Phase 4 完成後可考慮 archive |
| `agent-role-3w` | `agent-role-time-broad` | Phase 4 完成後可考慮 archive |
| `agent-role-critic` | `agent-role-rel-deep` | Phase 4 完成後可考慮 archive |
| `agent-role-sese` | `agent-role-val-core` | Phase 4 完成後可考慮 archive |
| agent-role-execution | workflow-template（降格） | 現行可直接降格為 SystemSphere workflow-template，不需新格對應 |

## SystemSphere schedule 建議時機

$$\text{Phase 1 完成} \wedge \text{val-broad/rel-broad/time-core 三格驗證通過} \to \text{可建立 SystemSphere schedule（schedule-create）}$$

$$\text{建議內容}: \begin{cases}
\text{schedule 名稱} & \text{thought-sphere-system-sphere（暫定）} \\
\text{scope} & \text{所有 SystemSphere roles 的系統化管理 + 與 ThoughtSphere 協作模式設計} \\
\text{前置條件} & \text{Phase 1 三格建立完成；雙球架構於實際使用中驗證無歧義} \\
\text{注意} & \text{由使用者確認後推進（A02 亦同），I4 僅建議不自行建立}
\end{cases}$$
