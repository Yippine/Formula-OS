---
title: "思維球 16格白話參考：Role 全景 × 工具真理 × MECE/SESE 兌現"
domain: work
tags: [thought-sphere, 16grid, agent-role, plain-language, reference]
status: published
created: 2026-05-24
updated: 2026-05-24
task: 260101-demo-7d7aae
synced: I3-analysis-report.formula.md
---
# 思維球 16格白話參考

思維球（ThoughtSphere）是一個**知識海綿體**：16 個格子的維度組合足以分類宇宙中任何一種知識，任何問題都可由其中一個（或幾個組合）來思考和解決。命名與維度／軸定義見 thought-sphere-naming-decisions.md。

$$\text{ThoughtSphere（思維球，認知層：16格×通用認知真理，任何領域皆適用）} \perp \text{SystemSphere（系統球，工程層：code→software→system→server→multi-node→container）}$$

兩球平行，不互相包含；現有 mece / 3w / sese / critic / react / planning / execution 是系統球舊特化版，降格保留。思維球問怎麼思考和分析任何問題，16 個 role 組合可服務任何工程任務；系統球問怎麼設計和建造軟體系統，是工程實作本身的專屬認知框架，建立時亦可直接呼叫思維球 role（系統球計畫中：A01 完成後 `/schedule-create`）。

## 16格

16 格狀態皆 ❌ 待建；⭐ = 特別值得優先建立。優先序與評分見 thought-sphere-priority-matrix.md；planning／execution／react 球別判決見 thought-sphere-sphere-classification.formula.md。

| # | 格 | role | 一句話 | 核心工具 | MECE／SESE 兌現 | 理想 role／舊 role／備註 |
|---|---|---|---|---|---|---|
| 1 | φ(S,廣) | `agent-role-space-broad` | 把一個東西分成不重疊、完全覆蓋的類別 | MECE 分類（互不重疊、完全窮舉）、心智圖橫向展開、亞里斯多德範疇論（哲學版 MECE）、圖書館分類學、生物分類學 | MECE 直接體現（本格本質即互不重疊＋完全覆蓋）；Simple（最少類別）+ Exhaustive（不遺漏任何一類） | 自動選最佳分類維度、多層次分類樹設計、輸出完整互不重疊且完全覆蓋的類別集合。超越 mece（~70% 特化版）處：維度選擇＋多層分類＋分類系統演化重構 |
| 2 | φ(S,深) | `agent-role-space-deep` | 把一個概念一層一層拆解，直到拆不動 | Ontology（知識本體）、層次分解（Hierarchical Decomposition）、知識圖譜、哲學「屬差分析」（Genus-Differentia） | MECE：每層拆解完整（不漏子概念）；Systematic（按層次順序）+ Exhaustive（每層完整拆解） | 給任意概念，自動產出「概念層次樹」，每節點有明確「父概念/子概念」關係，直到最小不可分的原子概念 |
| 3 | φ(S,精) | `agent-role-space-core` | 去掉所有偶然性和表象，找到為什麼它必然是這樣的最底層公理 | 第一性原理（First Principles，馬斯克/亞里斯多德）、蘇格拉底問答（一直問「這到底是什麼」直到問不下去）、奧卡姆剃刀（去不必要假設）、現象學（懸置先入為主，回到事物本身） | Simple（最少公理）+ Effective（每個公理都有決定性力量）；「精」＝可刪的全刪，留下不可刪的 | 「懸置假設 → 追問本質 → 輸出最小公理集合」，每個公理是「不可再化簡的最底層真理」 |
| 4 | φ(S,簡) | `agent-role-space-lean` | 用最少的概念，把這個東西說得完整又清楚 | 費曼技術（能用最簡單的話說清楚才是真懂）、最小描述長度（MDL，信息論）、電梯簡報法、奧卡姆剃刀 | Simple（最少詞彙）+ Effective（每個詞都不可省略）；強調壓縮後的完整性 | 優先度低：通常是其他格分析完後的輸出包裝步驟，很少需要獨立 role |
| 5 | φ(T,廣) | `agent-role-time-broad` | 把一件事的完整時間軌跡攤開：過去怎麼來的、現在什麼狀態、未來會怎樣 | 3W 分析（What happened / What is / What will be）、因緣果（原因×條件×結果）、成住壞空（宇宙/文明週期觀）、情境規劃（Scenario Planning，多條未來路徑）、PEST（宏觀環境時間全景） | MECE：過去/現在/未來三段完整覆蓋不漏；Exhaustive（重要時間節點都列出）+ Systematic（依時間順序） | 超越 3w（~60% 特化版）的商業敘述：多條未來情境規劃（Scenarios）、超長時間尺度（文明/地質視野）、非線性因果的複雜條件網絡 |
| 6 | φ(T,深) | `agent-role-time-deep` | 要達到一個目標，從目標一路拆到現在可以做的最小動作 | WBS（工作分解結構）、SOP 設計（標準作業程序）、GTD（Getting Things Done）、Agile Sprint 計畫 | MECE：步驟不重疊、不遺漏（走完即達標）；Systematic（依序執行）+ Exhaustive（無缺漏步驟） | 任意領域的目標→最小可執行步驟分解工具，不綁定 AI Core 上下文。planning（~30% 特化版）→系統球（I3） |
| 7 | φ(T,精) | `agent-role-time-core` | 剝去所有手段和工具，找最底層動力：為什麼要做這件事的終極答案 | Toyota 5 Whys（一直問為什麼直到根本原因）、目的樹（Goal Tree）、動機追溯（手段層層往上追到終極目的）、亞里斯多德目的論（萬物有終因）、存在主義意義追問（Frankl）、Telos 追溯 | Effective（找到真正根本動力）+ Simple（一個最終目的，不是很多個）；「精」＝只留「不可再追問的終極目的」 | 5 Whys 式目的追溯，任意領域適用，全新待建（原空缺）。react 映射錯誤→系統球（I3） |
| 8 | φ(T,簡) | `agent-role-time-lean` | 找最短完整迭代週期：走完一次計畫→執行→學習且不漏關鍵步驟的最小閉環 | PDCA（Plan-Do-Check-Act，最古老最簡閉環）、Lean Startup Build-Measure-Learn、Agile Sprint（固定時間盒的最小完整迭代）、科學方法（假設→實驗→觀察→修正） | Simple（最少步驟）+ Effective（每步必要）+ 閉環完整（不能省略任何環節）；最快獲得有效反饋 | — |
| 9 | φ(E,廣) | `agent-role-rel-broad` ⭐ | 把所有相關的人、組織、系統、競爭者都列出來，沒有漏掉任何重要端點 | 利益相關者映射（Stakeholder Mapping）、生態圖（Ecosystem Map）、競品分析全景（Feature Matrix）、關係網絡全圖、依賴關係全量圖 | MECE：生態中端點全列出、互不重疊、完全覆蓋；Exhaustive（不漏端點）+ Systematic（按類別列出） | 對任意主題 MECE 式窮舉端點（人/組織/系統/資源）與關係類型，輸出零遺漏的完整關係生態圖。重要因：漏掉誰是最普遍盲點，很多決策失敗是一開始沒看到關鍵相關方；本格是所有關係分析起點 |
| 10 | φ(E,深) | `agent-role-rel-deep` | 找兩端點間的深層互動機制：挖到根本的依賴、利益、制約關係 | 系統動力學（因果迴路圖、增強/調節迴路）、Porter 五力（產業深層結構）、博弈論（各方深層利益結構）、社會學場域理論（Bourdieu，權力關係） | Systematic（從表層到深層逐層）+ Effective（找到決定一切的深層機制） | 超越 critic（~45% 特化版，E深 的紅隊對抗版）的假設攻擊：納入共生迴路、增強/調節系統動力學、博弈論等非對抗性深層機制，是完整的關係深層機制工具 |
| 11 | φ(E,精) | `agent-role-rel-core` | 在所有相關端點中，找撬動它能帶來最大連鎖效應的關鍵節點 | 帕累托法則（20% 端點造成 80% 影響）、圖論中心性（PageRank、Betweenness）、關鍵路徑法（CPM）、槓桿點（Donella Meadows 12 個） | Effective（找到真正槓桿點）+ Simple（一個就夠） | — |
| 12 | φ(E,簡) | `agent-role-rel-lean` | 把複雜關係網絡壓到最核心骨架：最少端點和關係，但理解整個生態所需結構都在 | 最小生成樹（MST，圖論）、核心三角模型（三個最重要端點）、簡化系統圖 | — | 優先度低：通常是 φ(E,廣) 分析後的精簡輸出步驟，很少需要獨立 role |
| 13 | φ(V,廣) | `agent-role-val-broad` ⭐（元導航格） | 這件事對不同的人各有什麼意義：攤出所有觀察者視角，不漏任何重要觀點 | 六頂帽思考法（De Bono，強制切換視角）、德菲法（多專家多輪意見聚合）、利益相關者價值分析、設計思維同理心地圖 | MECE：窮舉觀察者（個人/組織/社會/未來世代），不重疊不遺漏；Exhaustive（相關視角都看到）+ Systematic（按觀察者類型列出） | 重要因：是思維球 navigate 模式第二步（決定分析哪幾格前先問對誰、從什麼視角，才知哪格最重要），為 16格系統的優先順序決定者；目前 0% 覆蓋，系統最大缺口 |
| 14 | φ(V,深) | `agent-role-val-deep` | 一層層往下挖最底層意義：「你說要 A，但為什麼要 A？A 背後的 B 是什麼？最終在追求什麼？」 | Value Laddering（廣告/行銷研究方法）、馬斯洛需求層次（工具性→終端性→本體性需求）、Frankl 意義療法（最深層生命意義）、5 Whys（問「為什麼要？」而非「為什麼壞？」） | Systematic（一層層往上追）+ Effective（找到最深、「不可再問」的意義）；從表層需求追到最深意義感、揭示真正動機 | — |
| 15 | φ(V,精) | `agent-role-val-core` | 只能留一個評估標準時，哪個最能代表真正在乎的事：找統攝一切的元標準 | OKR 的 O 提取（精煉到最核心 Objective）、決策矩陣加權（權重最高標準）、憲法（法律的元標準）、自然界最小作用量原理（物理的元標準） | Simple（一個元標準）+ Effective（能統攝所有其他標準） | 超越 sese（~50% 特化版）的軟體品質審計：倫理/美學/法律/物理等任意領域的元標準提煉，任何評估情境皆適用 |
| 16 | φ(V,簡) | `agent-role-val-lean` ⭐（驗證格） | 用最小代價和最少步驟，設計能確認假設對或錯的實驗 | 科學方法（假設→實驗→觀察→修正，人類最重要認知工具）、Popper 可否證性（真科學假設要能被否定）、Lean Startup Build-Measure-Learn、A/B 測試、Spike（工程固定時間盒驗證可行性） | Simple（最少步驟）+ Effective（能真正確認或否定假設） | 特殊身份：思維球 deep 模式掃完 16 格後用本格驗證整體分析是否自洽；重要因：知道自己知道什麼，是所有分析的最終驗證步驟，沒有它分析只是想像、不是知識 |
