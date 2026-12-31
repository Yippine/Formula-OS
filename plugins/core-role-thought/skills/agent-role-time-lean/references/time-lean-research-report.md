---
title: "P3-A ts-research：φ(T,簡) time-lean 商模調研報告"
task: 260101-demo-e86493
item_id: P3-A
grid: time-lean
domain: work
tags: [thought-sphere, time-lean, research, P3]
status: published
created: 2026-05-30
type: research-report
related: [agent-role-time-lean, time-lean-model-bml.formula.md, time-lean-model-pdca.formula.md, time-lean-model-scrum.formula.md]
---

# P3-A Research Report：φ(T,簡) time-lean 商模調研

$$\varphi(T, 簡) = \text{行動序列中最短的完整閉環迭代} \to \text{保留學習 × 最小週期長度}$$

---

## Step 1：AxiomConfirm

### Axiom（格子核心認知宇宙真理）

$$\text{Axiom}[\varphi(T,簡)]: \text{最短完整迭代週期是什麼？}$$

$$\text{命題：} \exists\; C^*_{\min} \;\text{s.t.}\; C^*_{\min} = \arg\min_{C \in \mathcal{C}} \left( |C| \;\Big|\; C \supseteq \{\text{Plan}, \text{Act}, \text{Observe}, \text{Learn}\} \right)$$

**操作語言**：對任一行動序列，找到「仍能完成一次完整學習閉環的最小時間單位」。核心不是「快」，而是「完整且最短」——**壓縮速度卻不能丟棄閉環的四個要素**（計劃、行動、觀察、學習）。

**直覺辨別**：問「這一輪能跑多快而不失去學習？」→ time-lean；問「這個假設是真的嗎？」→ val-lean。

---

### 相鄰格邊界（MECE 切割）

$$\text{邊界表} = \begin{array}{|l|l|l|}
\hline
\textbf{格子} & \textbf{問句方向} & \textbf{切割點} \\
\hline
\varphi(V,簡)\;\text{val-lean} & \text{「這個假設對嗎（Yes/No）？」} & \text{信念可否證性 vs 迭代週期長度；val-lean 問真假，time-lean 問快慢} \\
\varphi(T,深)\;\text{time-deep} & \text{「一個步驟怎麼拆得更細？」} & \text{週期長度（水平）vs 步驟粒度（垂直）；lean=壓縮一周，deep=細化每步} \\
\varphi(T,廣)\;\text{time-broad} & \text{「有哪些可能路徑可走？」} & \text{週期優化 vs 路徑探索；lean=最快一圈，broad=哪條路值得跑} \\
\hline
\end{array}$$

**最重要邊界（val-lean MECE 精確切割）**：

$$\varphi(V,簡) \;\text{vs}\; \varphi(T,簡) = \begin{cases}
\text{val-lean}: & \text{BML 的「M（Measure）」→ 這個信念被數據支持了嗎？} \\
\text{time-lean}: & \text{BML 整個圓的「一周時間」→ 從 B 到 L 要花多久？} \\
\hline
\text{判別：} & \text{對象是信念真偽 → val-lean；對象是循環速度 → time-lean} \\
\text{案例：} & \begin{cases}
\text{「Landing page CTR 達 5\% 才繼續」→ val-lean（假設驗證標準）} \\
\text{「三天內完成一輪 B→M→L」→ time-lean（週期壓縮目標）}
\end{cases}
\end{cases}$$

**time-lean vs time-deep 精確切割**：

$$\varphi(T,簡) \;\text{vs}\; \varphi(T,深) = \begin{cases}
\text{time-lean}: & \text{「一輪迭代可以從 2 週壓到 3 天嗎？」（水平：縮短一圈）} \\
\text{time-deep}: & \text{「這個『部署』步驟可以拆成哪 5 個子步驟？」（垂直：細化一步）} \\
\text{識別}: & \text{若分析焦點從「整圈速度」移向「單步分解」→ STOP，移交 time-deep}
\end{cases}$$

---

## Step 2：WebSearch 調研摘要

執行四組查詢，整合如下：

| Query | 核心發現 |
|---|---|
| Q1 shortest iteration cycle agile sprint minimum viable loop | Sprint 1-4週（最常見 2週）= 最小可交付迭代；PDCA = 每個 Sprint 的骨架；「短週期學得更快」是 Agile 第一原理 |
| Q2 PDCA cycle Deming wheel continuous improvement | PDCA 起源 1920s（Shewhart）→ 1950s Deming 推廣；Plan-Do-Check-Act 四步為所有迭代框架的祖先；已被 Six Sigma / Lean 整合 |
| Q3 build measure learn loop cycle time optimization | 「Cycle time 是 BML 最被忽視的變數」；管理 cycle time = 控制風險與時間兩大敵人；AI 工具已將 Build 階段從月壓縮至天 |
| Q4 iteration speed vs hypothesis validation lean vs agile | Lean = Validated Learning（測真假）；Agile = Working Software（完成一輪）；兩者焦點不同：前者問 What's True，後者問 How Fast One Loop |

**關鍵發現**：商業界「迭代速度優化」與「假設驗證」長期混用，但理論層面邊界清晰。time-lean 的 L3 市場生存對應框架明確（PDCA / BML / Scrum Sprint 三線並行）。

---

## Step 3：Top 3 商業模型

### Model₁：PDCA / Deming Wheel（最古老的閉環迭代框架）

$$\text{PDCA} = \text{Plan（計劃）} \to \text{Do（執行）} \to \text{Check（檢查）} \to \text{Act（行動）} \xrightarrow{\text{repeat}} \cdots$$

$$
\text{起源}: \begin{cases}
1920s & \text{Walter Shewhart 統計過程控制（SPC）原型} \\
1950s & \text{W. Edwards Deming 在日本豐田推廣 → 品質管理革命} \\
\text{現代} & \text{已整合進 Six Sigma / Lean / ISO 9001 標準}
\end{cases}
$$

$$\text{time-lean Axiom 對應}: C^*_{\min}(\text{PDCA}) = \text{最小有效改善週期；不可省略任何一步而仍保留學習}$$

$$
\text{市場生存}: \begin{cases}
L_3 & \text{✅ 全球製造業、醫療、政府、服務業標準；ISO 9001 明確採用} \\
\text{採用度} & \text{Toyota Production System / Lean Manufacturing 的核心基礎設施}
\end{cases}
$$

$$
\text{代表工具}: \begin{cases}
\text{A3 Report（Toyota）} & \text{單頁 PDCA 紀錄表；將一輪迭代壓縮為 A3 紙大小} \\
\text{PDSA（Deming 原始版）} & \text{Plan-Do-Study-Act；Study 替代 Check，強調學習而非僅核對} \\
\text{Kaizen Event（持續改善衝刺）} & \text{3-5 天密集 PDCA；time-lean 的極端壓縮形式}
\end{cases}
$$

$$\text{組合可能性}: \text{PDCA} \times \text{val-lean（Test Card 填入 Plan 格）} \to \text{每輪同時優化速度與驗證假設}$$

---

### Model₂：Build-Measure-Learn（BML Loop，Lean Startup 核心）

$$\text{BML} = \text{Build（最小可學單元）} \to \text{Measure（收集信號）} \to \text{Learn（驗證學習）} \xrightarrow{\text{Pivot or Persevere}} \cdots$$

$$
\text{起源}: \begin{cases}
2011 & \text{Eric Ries《The Lean Startup》；核心主張：縮短 cycle time = 降低風險} \\
\text{理論基礎} & \text{Toyota Production System + Agile + Steve Blank Customer Development}
\end{cases}
$$

$$\text{time-lean Axiom 對應}: \min(\text{cycle time}) = \min(\text{B時間}) + \min(\text{M時間}) + \min(\text{L時間})$$

$$\text{注意（與 val-lean 的分工）}: \begin{cases}
\text{val-lean 聚焦} & \text{M 格：信號是否支持假設？（Yes/No）} \\
\text{time-lean 聚焦} & \text{整個圓的週期長度：B→M→L 最快幾天？}
\end{cases}$$

$$
\text{市場生存}: \begin{cases}
L_3 & \text{✅ 全球數百萬創業者、Y Combinator / 500 Startups 加速器標準} \\
\text{企業採用} & \text{GE FastWorks / Intuit Design for Delight / Amazon 兩個 Pizza 團隊}
\end{cases}
$$

$$
\text{代表工具}: \begin{cases}
\text{MVP（Minimum Viable Product）} & \text{最小可學習單元；Build 的 time-lean 形式} \\
\text{Smoke Test / Landing Page MVP} & \text{24-48小時完成一輪 BML（極端 time-lean）} \\
\text{Sprint（週）} & \text{固定時間框架確保 BML 不無限延伸}
\end{cases}
$$

$$\text{cycle time 優化策略}: \begin{cases}
\text{縮 B} & \text{用 Fake Door / Wizard of Oz 代替真實構建} \\
\text{縮 M} & \text{Continuous Integration / 自動測試 / A/B Testing} \\
\text{縮 L} & \text{預先定義 Learning Milestone（避免事後詮釋）}
\end{cases}$$

---

### Model₃：Scrum Sprint（固定迭代節奏的時間盒）

$$\text{Scrum Sprint} = \text{Sprint Planning} \to \text{Daily Scrum} \to \text{Sprint Review} \to \text{Sprint Retrospective} \xrightarrow{1-4\;\text{週}} \cdots$$

$$
\text{起源}: \begin{cases}
1986 & \text{Takeuchi + Nonaka《Harvard Business Review》「The New New Product Development Game」} \\
1995 & \text{Schwaber + Sutherland 正式化 Scrum；2001 Agile Manifesto 簽署} \\
2020 & \text{Scrum Guide 精簡化（最新版）}
\end{cases}
$$

$$\text{time-lean Axiom 對應}: \text{Time-Box} = \text{強制最大週期上限；Sprint = }C^*_{\max}\text{（允許的最長一圈）}$$

$$
\text{market survival}: \begin{cases}
L_3 & \text{✅ 全球軟體開發事實標準；State of Agile 調查 58\% 以上採用 Scrum} \\
\text{企業採用} & \text{Microsoft / Apple / Google / Spotify（Squad Model 基礎）}
\end{cases}
$$

$$
\text{代表工具}: \begin{cases}
\text{Jira / Linear / GitHub Issues} & \text{Sprint Backlog 管理} \\
\text{Burndown Chart} & \text{週期內進度視覺化} \\
\text{Retrospective Templates} & \text{Sprint 結束後的 Act 層（PDCA 的 A 格）}
\end{cases}
$$

$$\text{time-lean 的特殊貢獻}: \text{Sprint = 對 BML 的「不可超越上限」；若無 time-box，cycle time 會無限膨脹}$$

---

## Step 4：工具選擇律

$$
\text{time-lean 工具選擇律} = \begin{cases}
\text{製造/服務品質改善，組織已有改善文化} & \to \text{PDCA（A3 Report + Kaizen Event）} \\
\text{新創/新產品，需在市場快速學習} & \to \text{BML（MVP + Smoke Test + Pivot/Persevere）} \\
\text{軟體開發，需固定節奏交付} & \to \text{Scrum Sprint（2週 Time-Box + Retrospective）} \\
\text{假設量多但資源有限（需速決策）} & \to \text{BML × val-lean 組合（每輪 BML 嵌入 Test Card）} \\
\text{組織規模化後需跨團隊同步} & \to \text{SAFe PI Planning（PDCA 的企業規模版）}
\end{cases}
$$

| 問題類型 | 組織規模 | 週期目標 | 推薦工具 |
|---|---|---|---|
| 製程品質 | 中大型製造業 | 月/季 | PDCA + A3 |
| 產品市場驗證 | 早期 Startup | 天/週 | BML + MVP |
| 軟體功能交付 | 任意規模 | 1-2週 | Scrum Sprint |
| 假設密集期 | 小型團隊 | 天 | BML + Smoke Test |

---

## Step 5：跨格 MECE 境界律（BoundaryLaw）

### 5.1 val-lean 精確切割（最重要）

$$
\text{ME 邊界} = \begin{array}{|l|l|}
\hline
\varphi(V,簡)\;\text{val-lean} & \varphi(T,簡)\;\text{time-lean} \\
\hline
\text{問：這個信念/假設是真是假？} & \text{問：完成一輪需要多久？} \\
\text{出口：Yes / No（信念真偽裁定）} & \text{出口：更短的週期（速度改善）} \\
\text{核心工具：Test Card（一張假設表）} & \text{核心工具：Sprint / BML Loop（一個時間框）} \\
\text{BML 聚焦 Measure 格} & \text{BML 聚焦整圓的 cycle time} \\
\hline
\end{array}
$$

$$
\text{操作判別條件}: \begin{cases}
\text{情境 A}: & \text{「我們要測 CTR 是否 > 5\%」} \to \text{val-lean（假設可否證）} \\
\text{情境 B}: & \text{「我們要在三天內跑完一輪測試」} \to \text{time-lean（週期壓縮）} \\
\text{情境 C}: & \text{「我們要以最快速度確認假設是否成立」} \to \text{time-lean × val-lean 組合} \\
\text{識別}: & \text{若焦點從「信念對不對」移向「一圈多快」→ STOP，移交 time-lean}
\end{cases}
$$

**邊界模糊場景與判別**：

$$
\text{BML 本身橫跨兩格} = \begin{cases}
\text{val-lean 成分}: & \text{Learning Card（假設是否被驗證？）} \\
\text{time-lean 成分}: & \text{Cycle Time 管理（B→M→L 用了多久？）} \\
\text{使用 BML 時的拆分}: & \begin{cases}
\text{強調「驗證對錯」} \to \text{val-lean 格啟動} \\
\text{強調「縮短一圈」} \to \text{time-lean 格啟動}
\end{cases}
\end{cases}
$$

### 5.2 time-deep 切割

$$
\text{ME 邊界} = \begin{cases}
\varphi(T,簡)\;\text{time-lean}: & \text{「這一輪能從 2週壓到 3天嗎？」→ 水平：縮短整圈} \\
\varphi(T,深)\;\text{time-deep}: & \text{「『部署』步驟怎麼拆成可並行的 5 個子動作？」→ 垂直：細化單步} \\
\text{識別}: & \text{若分析從「整圈速度」移向「單步分解」→ STOP，移交 time-deep}
\end{cases}
$$

### 5.3 邊界模糊場景彙整

| 場景 | 可能誤入 | 判別鍵 | 正確格 |
|---|---|---|---|
| 「加快 A/B 測試流程」 | val-lean | 目的是縮短一輪時間？ | time-lean |
| 「確認 A/B 測試結果是否顯著」 | time-lean | 目的是判斷假設真假？ | val-lean |
| 「把 Sprint 拆分成更小任務」 | time-lean | 目的是細化步驟結構？ | time-deep |
| 「縮短 Sprint 從 2 週到 1 週」 | time-deep | 目的是壓縮整圈長度？ | time-lean |

---

## Step 6：Compose（組合律 + 局部最優風險）

### 6.1 前置格

$$
\text{Compose}_{\text{前置}} = \begin{cases}
\varphi(T,廣)\;\text{time-broad} & \text{先確認「走哪條路？」，再問「這條路怎麼跑最快？」} \\
\varphi(V,簡)\;\text{val-lean} & \text{先確認「這一輪要驗證什麼假設」，再設計最短閉環執行} \\
\varphi(S,深)\;\text{space-deep} & \text{先分解目標結構（WBS），再決定每個 Work Package 的迭代節奏}
\end{cases}
$$

### 6.2 後置格

$$
\text{Compose}_{\text{後置}} = \begin{cases}
\varphi(T,深)\;\text{time-deep} & \text{週期壓縮完後，進一步細化每個步驟的內部粒度} \\
\varphi(V,簡)\;\text{val-lean} & \text{跑完幾輪最短閉環後，收斂：這些迭代學到了什麼假設真偽？} \\
\varphi(T,精)\;\text{time-core} & \text{完成迭代加速後，反問：我們為什麼要反覆迭代？終極目的是？}
\end{cases}
$$

### 6.3 局部最優化風險（Anti-Pattern）

$$
\text{Risk}_{\text{time-lean}} = \begin{cases}
\text{速度麻痺（Speed Blindness）}: & \text{週期越來越短，但每圈「學到的東西」越來越少} \to \text{成了 Shallow Iteration} \\
\text{假設省略（Assumption Skip）}: & \text{為求快速跳過 Plan 格} \to \text{迭代圈完整但無明確學習目標} \\
\text{收斂失敗（Infinite Loop）}: & \text{每圈都在跑但沒有 Pivot or Persevere 決策 → 永遠在「探索模式」} \\
\text{局部最優（Local Optimum）}: & \text{最短的圈不一定是對的圈；time-lean 不負責「走哪條路」（val/time-broad 負責）}
\end{cases}
$$

$$\text{對策}: \text{time-lean 必須搭配明確的 Learning Milestone 定義（出口條件），否則退化為空轉}$$

---

## Step 7：SKILL.md v2 四欄位草案

### Diagnose

$$
\text{Diagnose}_{time\text{-}lean} = \begin{cases}
\text{陷入}: & \text{迭代圈不斷縮短但沒有 Check/Learn 環節 → 只有 Do，不是完整閉環；需補回 Check} \\
\text{跑偏}: & \text{開始問「這個假設對不對」→ 已進入 val-lean；STOP + 移交} \\
\text{跑偏}: & \text{開始拆分單步驟的子動作 → 已進入 time-deep；STOP + 移交} \\
\text{過快}: & \text{週期壓縮到「沒有學習時間」→ 每圈必須 ≥ 一個 Learning Milestone}
\end{cases}
$$

### Terminate

$$
\text{Terminate}_{time\text{-}lean} = \begin{cases}
\text{成功判準}: & \text{達到最小可行週期（不可再壓縮而不失去學習）；團隊感知「一圈就夠快了」} \\
\text{MaxIter}: & n \geq 5 \text{ 輪調整仍未達目標速度 → FuzzyDeliver：輸出「當前最快可行週期」+ 瓶頸分析} \\
\text{FuzzyDeliver}: & \text{組織/技術限制無法再壓縮 → 輸出「結構性瓶頸報告」+ 移交 time-deep（細化瓶頸步驟）}
\end{cases}
$$

### Compose

$$
\text{Compose}_{time\text{-}lean} = \begin{cases}
\text{前置}: & time\text{-}broad\text{（確認路徑）} \vee val\text{-}lean\text{（確認本輪假設）可先執行} \\
\text{後置}: & \text{週期確立 → time-deep（細化各步驟）；或 val-lean（每輪後驗證信念）} \\
\text{ME 警戒}: & \text{進入「假設真偽」→ val-lean；進入「步驟分解」→ time-deep；進入「目的追溯」→ time-core}
\end{cases}
$$

### SESE

$$
\text{SESE}_{time\text{-}lean} = \begin{cases}
\text{Simple}: & \text{核心操作 = 「找到不可再縮短但仍保留完整閉環的最小週期」} \\
\text{Effective}: & \text{每步都在「壓縮週期長度」或「識別週期瓶頸」；無假設驗證/步驟分解的動作} \\
\text{Systematic}: & \text{PDCA / BML 框架確保輸出穩定：每輪都有 Plan + Do + Check + Learn 四格} \\
\text{Exhaustive}: & \text{T 域（時間×簡）的所有瓶頸來源（B/M/L 各階段）均被檢查；不遺漏任一環節}
\end{cases}
$$

---

## Step 8：最終 Axiom 精緻化

$$\boxed{
\text{Axiom}[\varphi(T,簡)] = \text{找到「保留完整 Plan→Act→Observe→Learn 閉環」的最短週期} C^*_{\min}
}$$

$$C^*_{\min} = \arg\min\; |C| \quad \text{s.t.} \quad C \supseteq \{\text{Plan, Act, Observe, Learn}\}$$

**精緻化補充**：

$$
\text{精緻化}: \begin{cases}
\text{（1）完整性優先}: & \text{寧可週期略長而保持四格完整，不可為求快而省略 Learn 格} \\
\text{（2）學習密度}: & \text{time-lean 的真正目標是最大化「單位時間學習量」，不只是最小化時間} \\
\text{（3）與 val-lean 互補}: & \text{time-lean 問「How fast one loop」；val-lean 問「What's true this loop」} \\
\text{（4）瓶頸識別}: & \text{找 }C^*_{\min}\text{ 的過程 = 識別目前哪個環節（B/M/L/Plan）是瓶頸並消除它}
\end{cases}
$$

---

## 附錄：三模型 L3 市場生存驗證彙整

$$
\text{L3 驗證彙整} = \begin{array}{|l|l|l|l|}
\hline
\textbf{模型} & \textbf{起源年} & \textbf{主要採用場域} & \textbf{L3 狀態} \\
\hline
\text{PDCA (Deming Wheel)} & 1920s/1950s & \text{製造、醫療、服務、ISO 9001} & \checkmark\; L_3 \\
\text{Build-Measure-Learn} & 2011 & \text{Startup、企業創新、產品開發} & \checkmark\; L_3 \\
\text{Scrum Sprint} & 1995/2001 & \text{軟體開發、專案管理（全產業）} & \checkmark\; L_3 \\
\hline
\end{array}
$$

---

$$
\delta(\text{P3-A}) = \text{WebSearch}(4\;\text{queries}) \to \text{ThoughtSphere}(\text{time-lean}) \to \begin{cases}
\text{Axiom 精緻化（完整閉環最短週期）} \\
\text{Top 3 商業模型（全部 }L_3\text{）：PDCA × BML × Scrum Sprint} \\
\text{工具選擇律（5種情境）} \\
\text{ME 邊界律（val-lean 精確切割 × time-deep 切割）} \\
\text{Compose（前置/後置格 + 局部最優風險）} \\
\text{SKILL.md v2 四欄位草案（Diagnose/Terminate/Compose/SESE）}
\end{cases}
$$
