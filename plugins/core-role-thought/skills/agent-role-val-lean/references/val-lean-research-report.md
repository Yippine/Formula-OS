---
title: "P2-B Research Report：φ(V,簡) val-lean 商模調研"
task: 260101-demo-e86493
item_id: P2-B
round: r01
grid: val-lean
phi: "φ(V,簡)"
domain: work
tags: [thought-sphere, val-lean, ts-research, commercial-models]
status: published
type: research-report
related: [agent-role-val-lean, val-lean-model-assumption-mapping, val-lean-model-test-card, val-lean-model-lean-startup]
created: 2026-05-27
---

# P2-B Research Report：φ(V,簡) val-lean 商模調研

$$\text{P2-B\_r01} = \text{AxiomConfirm} \to \text{WebSearch}(4\text{ queries}) \to \text{Top}_{3}\text{ 商模確認} \to \text{ToolChoice} \to \text{BoundaryLaw} \to \text{Compose} \to \text{四欄位草案（完整版）}$$

> **執行日期**：2026-05-27
> **對應格子**：φ(V,簡) — 價值 × 輕
> **研究基礎**：P2-A-research-report.formula.md（§一 val-lean 節，已通過 Gate 4 人審）
> **補查目的**：邊界精確化（val-lean ∩ val-deep 切割線）+ 組合 DataFlow 律確認

---

## Step 1：AxiomConfirm

### 格子核心 Axiom（對照 P2-A §一，確認一致）

$$\boxed{\text{Axiom}_{\varphi(V,簡)}: \varphi(V,簡) = \text{對「信念/假設」設計可否證性驗證} \to \text{以最小代價確認信念為真 / 假}}$$

$$\text{核心真理}: \text{行動前先問「我的假設錯了嗎？」} \to \text{設計最小實驗} \to \text{答 Yes/No} \to \text{決定繼續 / 轉向}$$

**一句話命題**：任何信念/假設在被驗證前都只是猜測——val-lean 的使命是把猜測轉化為可否證命題，以最小代價得到 True/False 答案。

### 相鄰格邊界確認

$$
\text{BoundaryMatrix} = \begin{cases}
\varphi(V,簡)\;\text{val-lean} & \text{「我的假設是真的嗎？」→ 橫向最小驗證，出口是 Yes/No} \\
\varphi(V,深)\;\text{val-deep} & \text{「X 對我有什麼意義？」→ 縱向意義追溯，出口是「意義層次圖」} \\
\varphi(V,廣)\;\text{val-broad} & \text{「所有觀察者各怎麼看？」→ 觀察者枚舉，出口是「視角全景」} \\
\varphi(T,簡)\;\text{time-lean} & \text{「怎麼最快完成一次迭代？」→ 迭代速度最小化，出口是「最短閉環」}
\end{cases}
$$

**最危險混淆格：val-lean ∩ val-deep（P2-A 已識別，本報告精確化）**

$$\varphi(V,簡) = \text{「假設是否為真（T/F）？」} \quad \neq \quad \varphi(V,深) = \text{「這件事對你有什麼意義？」}$$

$$
\text{判別切割線} = \begin{cases}
\text{出口是 Yes/No 二元答案} & \to \varphi(V,簡)\;\text{val-lean} \\
\text{出口是意義層次圖（功能→情感→本體）} & \to \varphi(V,深)\;\text{val-deep} \\
\text{觸發器} & \to \text{「為什麼你在乎這個假設？」一出現 → STOP，移交 val-deep}
\end{cases}
$$

**次危險混淆格：val-lean ∩ time-lean**

$$\varphi(V,簡) = \text{信念的可否證性（我的假設對不對？）}$$

$$\varphi(T,簡) = \text{行動的最短閉環（最快完成一次迭代？）}$$

$$
\text{判別切割線}: \begin{cases}
\text{焦點是「假設 T/F」} & \to \text{val-lean（跨迭代，信念收斂為目標）} \\
\text{焦點是「迭代速度/廢除浪費」} & \to \text{time-lean（廢除延遲，閉環速度為目標）}
\end{cases}
$$

$$\text{WebSearch 補強}：\text{Lean Startup 內建「迭代速度」機制，但核心目的是「Validated Learning」（信念收斂）}$$
$$\Rightarrow \text{val-lean 管「學到什麼」；time-lean 管「多快學到」—— 兩格職責不重疊}$$

---

## Step 2：WebSearch 查詢摘要

### Q1：Lean Startup vs JTBD 邊界差異（val-lean vs val-deep 補強）

**查詢**：lean startup vs jobs to be done difference assumption validation vs meaning exploration

**關鍵發現**：

- Lean Startup 核心是「Validated Learning」：把假設轉為可測實驗，答 True/False，決定 Pivot or Persevere
- JTBD 核心是「意義探索」：用 Switch Interview 重構決策動機，問「為什麼在某情境切換到某產品」
- **Steve Blank 的精確分工**：先用 JTBD 定義市場（探索意義），再用 Lean Startup 驗證假設（可否證檢驗）——兩者序列互補，而非競爭

$$\text{邊界補強}: \varphi(V,簡) = \text{Validated Learning（假設 T/F）} \neq \varphi(V,深) = \text{JTBD Switch Interview（意義探索）}$$

**φ(V,簡) 映射確認**：Lean Startup 的「Validated Learning」與 val-lean Axiom 精確對應——設計可否證實驗 + 最小代價確認。

### Q2：Assumption Mapping + Test Card 組合工作流

**查詢**：assumption mapping test card learning card workflow sequence Strategyzer Bland combination

**關鍵發現**：

- **Assumption Mapping 到 Test Card 的 DataFlow 是標準最佳實踐**：先用 2×2 識別「Unknown + Critical」假設 → 每個高優先假設各建一張 Test Card
- Test Card 四格：假設（We believe）→ 實驗設計（To verify）→ 成功標準（We are right if）→ 信心指標
- Learning Card 四格：觀察（We observed）→ 洞察（We learned）→ 行動決定（Therefore we will）→ 假設更新
- **完整閉環**：Assumption Mapping → Test Card → 執行實驗 → Learning Card → 返回更新假設優先序

$$\text{組合 DataFlow（確認）}: \text{Assumption Mapping}.out(\text{優先假設清單}) \to \text{Test Card}.in \to \text{Learning Card}.in \to \text{Assumption Mapping}.update$$

### Q3：Lean Startup 工具組合律（Lean Canvas + Validation Board + MVP）

**查詢**：lean startup assumption mapping combination workflow validated learning

**關鍵發現**：

- **Lean Canvas + Validation Board 組合最優**：Lean Canvas 定義整體 Business Model 假設集 → Validation Board 逐一追蹤每個假設的驗證狀態
- 工具等價關係：Validation Board ≈ Assumption Mapping 的視覺化執行版本（均服務「假設優先排序 + 狀態追蹤」）
- MVP 的精確定位：不是「最小產品」，而是「最小可學習單元」——每個 MVP 對應一個具體假設的驗證實驗

$$\text{Lean Canvas DataFlow}: \text{Lean Canvas}.out(\text{假設清單}) \to \text{Validation Board}.in(\text{假設排序}) \to \text{MVP}.in(\text{最小實驗設計})$$

### Q4：val-lean vs time-lean 邊界精確化

**查詢**：val-lean validation lean vs time-lean iteration speed difference belief testing vs iteration cycle

**關鍵發現**：

- Lean 流派有兩個分支：Lean Startup（重學習驗證）vs Lean Software Development（重消除浪費/加速）
- 核心差異：Lean Startup 問「這個迭代學到了正確假設嗎？」；Lean Software 問「這個迭代有沒有浪費？」
- **Agile 對比補強**：Agile 強調「迭代速度 + 反饋」→ 更接近 time-lean；Lean Startup 強調「學習內容品質」→ 屬 val-lean

$$
\text{邊界精確化}: \begin{cases}
\text{val-lean}: & \text{迭代的「學習品質」（假設 T/F 是否被確認）} \\
\text{time-lean}: & \text{迭代的「速度效率」（廢除浪費，最短時間完成閉環）}
\end{cases}
$$

**P2-A 已足夠，WebSearch 進一步強化了邊界定義，無需修改 P2-A 結論。**

---

## Step 3：Top 商模清單（P2-A 確認 + WebSearch 補強）

### Model₁：Lean Startup（Eric Ries, 2011）

$$\text{Model}_1 = \textbf{Lean Startup (Eric Ries, 2011)} \quad [L3\;\text{✅ 強商業對應}]$$

$$\text{架構}: \text{Build-Measure-Learn} \times \text{Validated Learning} \times \text{Pivot or Persevere}$$

$$
\text{核心機制}: \begin{cases}
\text{假設識別} & \text{把 Business Model 的每個元素視為「需驗證的假設」} \\
\text{MVP 設計} & \text{最小可學習單元（非最小功能集）→ 對應單一假設} \\
\text{Validated Learning} & \text{每次迭代必須產出可測量的「假設 T/F」判定} \\
\text{Pivot or Persevere} & \text{假設被推翻 → Pivot；假設成立 → Persevere + 下一假設}
\end{cases}
$$

$$
\text{工具生態}: \begin{cases}
\text{Lean Canvas（Ash Maurya）} & \text{9格假設地圖：Problem / Customer Segments / UVP / Solution / Channels / Cost / Revenue / Key Metrics / Unfair Advantage} \\
\text{Validation Board（Lean Startup Machine）} & \text{假設追蹤 + 驗證狀態視覺化} \\
\text{MVP（最小可學習單元）} & \text{Landing Page / Concierge / Wizard of Oz / Smoke Test 等變體}
\end{cases}
$$

$$
\text{市場地位}: \begin{cases}
\text{全球百萬以上創業者、Y Combinator、500 Startups 等頂級加速器採用} \\
\text{Eric Ries LTSE（Long-Term Stock Exchange）已成功上市} \\
\text{《The Lean Startup》全球翻譯 30+ 語言，銷售超過百萬冊} \\
\text{Steve Blank（Customer Discovery 創始人）公開背書 Lean Startup 流程}
\end{cases}
$$

**φ(V,簡) 映射**：Lean Startup 的 Validated Learning = val-lean Axiom 的商業化落地——假設 → 最小實驗 → T/F 判定 → 繼續/轉向，精確對應「以最小代價確認信念為真/假」。

---

### Model₂：Strategyzer Test Card + Learning Card（Osterwalder）

$$\text{Model}_2 = \textbf{Strategyzer Test Card + Learning Card (Osterwalder)} \quad [L3\;\text{✅ 強商業對應}]$$

$$
\text{Test Card 四格}: \begin{cases}
\text{We believe [假設]} & \text{明確宣告待驗信念} \\
\text{To verify, we will [實驗設計]} & \text{設計最小可執行驗證行動} \\
\text{We are right if [成功標準]} & \text{可量化的「假設成立」判斷標準} \\
\text{Confidence level} & \text{執行前的信心水準（1-5）→ 與結果比對學習}
\end{cases}
$$

$$
\text{Learning Card 四格}: \begin{cases}
\text{We observed [現象]} & \text{客觀記錄實驗觀察到的事實} \\
\text{From that we learned [洞察]} & \text{提煉假設驗證結論（T/F + 細節）} \\
\text{Therefore we will [行動決定]} & \text{Pivot / Persevere / Zoom-in / Zoom-out 等} \\
\text{Hypothesis update} & \text{更新假設地圖（返回 Assumption Mapping）}
\end{cases}
$$

$$\text{組合工作流}: \text{Assumption Mapping}.out \xrightarrow{\text{優先假設}} \text{Test Card}.in \xrightarrow{\text{實驗執行}} \text{Learning Card}.in \xrightarrow{\text{洞察}} \text{假設地圖更新}$$

$$
\text{市場地位}: \begin{cases}
\text{Strategyzer 平台 + ISBM（International School of Business Management）課程體系} \\
\text{《Business Model Generation》《Value Proposition Design》作者（Osterwalder）背書} \\
\text{適用企業內部新業務驗證（非僅 startup）：Google、LEGO、GE 等大型企業採用} \\
\text{WebSearch 新增：Test Card PDF 已成 Strategyzer 平台核心工具，有 AI 輔助版本（2026）}
\end{cases}
$$

**φ(V,簡) 映射**：Test Card 把 val-lean Axiom 的每個操作步驟顯式化——假設（信念宣告）→ 實驗（可否證設計）→ 標準（T/F 判準）→ Learning Card（答 T/F 後的決策）。

---

### Model₃：Assumption Mapping（David J Bland）

$$\text{Model}_3 = \textbf{Assumption Mapping (David J Bland)} \quad [L3\;\text{✅ 強商業對應}]$$

$$
\text{架構}: 2 \times 2 = \begin{cases}
\text{軸 1（重要性）} & \text{Critical（假設若錯則 Business Model 崩潰）↔ Not Critical} \\
\text{軸 2（確定性）} & \text{Known（已有信念/數據）↔ Unknown（純猜測）}
\end{cases}
$$

$$
\text{四象限動作}: \begin{cases}
\text{Unknown + Critical（右上）} & \text{Leap-of-Faith Assumptions → 最優先 Test Card} \\
\text{Known + Critical（左上）} & \text{已知假設 → 確認文件化，作為後續推理基礎} \\
\text{Unknown + Not Critical（右下）} & \text{次優先驗證 → 資源允許時測試} \\
\text{Known + Not Critical（左下）} & \text{低優先 → 記錄即可，暫不需驗證行動}
\end{cases}
$$

$$
\text{WebSearch 補強（來自 Q2）}: \begin{cases}
\text{Assumption Mapping 作為 Test Card 的「前置優先排序工具」是業界最佳實踐} \\
\text{Bland《Testing Business Ideas》已成 Design Thinking sprint 起點的標準框架} \\
\text{四格分類幫助識別「Unknown Knowns」（以為知道但實際未驗證）這個最危險的假設類型}
\end{cases}
$$

$$
\text{市場地位}: \begin{cases}
\text{《Testing Business Ideas》（Bland + Osterwalder, 2019）} \\
\text{廣泛整合至 IDEO / Stanford d.school / SAP Design Thinking workshop} \\
\text{Agile Sprint 起點工具（Scrum Master 培訓常用）} \\
\text{與 Lean Canvas 結合：Canvas → Assumption Mapping → 優先假設列表}
\end{cases}
$$

**φ(V,簡) 映射**：Assumption Mapping = val-lean 的「假設優先排序引擎」——多假設並存時，它識別出最應優先驗證（最 Critical × 最 Unknown）的信念，確保 val-lean 的「最小代價」原則被正確應用。

---

## Step 4：ToolChoice（工具選擇律）

### 場景條件 → 工具判斷樹

$$
\text{ToolChoice}(\varphi(V,簡)) = \begin{cases}
\text{Assumption Mapping} & \text{if } \begin{cases}
\text{多假設並存，需要優先排序} \\
\text{不確定「先驗證哪個假設」} \\
\text{使用時機：啟動驗證流程前的前置步驟}
\end{cases} \\[10pt]
\text{Test Card + Learning Card} & \text{if } \begin{cases}
\text{單假設已確認優先，需設計可測實驗} \\
\text{需要系統化記錄驗證過程（可審計）} \\
\text{適用：企業級驗證，需要跨團隊透明度}
\end{cases} \\[10pt]
\text{Lean Canvas + MVP} & \text{if } \begin{cases}
\text{早期 Startup，整體 Business Model 尚未成形} \\
\text{需要同時管理多維度假設（市場+產品+收益）} \\
\text{適用：0→1 階段，資源嚴重有限}
\end{cases} \\[10pt]
\text{組合模式} & \text{if 複雜驗證場景（先 Assumption Mapping 排序 → 再 Test Card 設計執行）}
\end{cases}
$$

### 企業 vs Startup 場景補充

$$
\text{場景差異} = \begin{cases}
\text{早期 Startup（0→1）} & \text{Lean Canvas + Validation Board + MVP（整體 Business Model 驗證）} \\
\text{成長期 Startup（1→10）} & \text{Assumption Mapping + Test Card（聚焦關鍵增長假設）} \\
\text{企業內部新業務} & \text{Test Card + Learning Card（系統化，可向管理層報告）} \\
\text{產品迭代假設} & \text{Assumption Mapping + Test Card（功能假設優先排序 + 設計實驗）}
\end{cases}
$$

**快速判斷規則**：

$$
\text{判別問題} = \begin{cases}
\text{「我有哪些假設？哪個最危險？」} & \to \text{Assumption Mapping} \\
\text{「我有一個假設，怎麼設計最小實驗驗證它？」} & \to \text{Test Card} \\
\text{「實驗做完，學到了什麼？接下來怎麼辦？」} & \to \text{Learning Card} \\
\text{「我需要整體驗證 Business Model 的可行性」} & \to \text{Lean Canvas + MVP}
\end{cases}
$$

---

## Step 5：BoundaryLaw（跨格 MECE 邊界律）

### val-lean ∩ val-deep = ∅（最危險邊界，精確操作定義）

$$\text{val-lean 判準（TRUE）}: \text{問題句型} = \text{「這個假設是 True 還是 False？怎麼用最小代價驗證？」}$$

$$\text{val-deep 判準（TRUE）}: \text{問題句型} = \text{「這件事/假設對你有什麼深層意義/動機？」}$$

**WebSearch 補強：JTBD 作為邊界精確化工具**

$$\text{JTBD (val-deep)} = \text{Switch Interview → 探索「為什麼切換到這個產品」的深層動機（意義）}$$

$$\text{Lean Startup (val-lean)} = \text{MVP → 驗證「這個產品假設是否成立」的可否證性（T/F）}$$

$$\text{Steve Blank 序列律（WebSearch Q1 新增）}: \varphi(V,深)(\text{JTBD定義市場}) \xrightarrow{\text{前置}} \varphi(V,簡)(\text{Lean Startup驗證假設})$$

$$\Rightarrow \text{val-deep 的輸出可作為 val-lean 的輸入（單向，非循環）}$$

**五組邊界對照**：

$$
\text{Case 1}: \begin{cases}
\text{val-lean}: & \text{「使用者願意付 \$10/月嗎？設計 Landing Page 測試轉換率」} \\
\text{val-deep}: & \text{「使用者說願意付錢，這對他的生活意味著什麼？他真正的動機是？」}
\end{cases}
$$

$$
\text{Case 2}: \begin{cases}
\text{val-lean}: & \text{「這個功能假設：『使用者會分享給朋友』→ 設計分享按鈕，測量 7 日分享率 > 20\%」} \\
\text{val-deep}: & \text{「使用者說他願意分享，分享背後的社交動機是什麼（JTBD 社交維度）？」}
\end{cases}
$$

$$
\text{Case 3（灰色地帶）}: \text{「深入了解使用者需求以設計更好的假設」} \Rightarrow \begin{cases}
\text{「了解使用者需求（意義層次）」} & \to \text{val-deep 先執行} \\
\text{「設計可測假設」} & \to \text{val-lean 接續執行}
\end{cases}
$$

### val-lean ∩ time-lean = ∅（次危險邊界）

$$
\text{精確切割} = \begin{cases}
\text{val-lean（學習品質）}: & \text{「這次 Sprint 的假設有沒有被明確驗證？學到了什麼？」} \\
\text{time-lean（迭代速度）}: & \text{「這次 Sprint 有哪些浪費？怎麼縮短到下次 Sprint 的時間？」}
\end{cases}
$$

$$\text{WebSearch 補強（Q4）}: \text{Lean Startup（val-lean）vs Lean Software Development（time-lean）}$$

$$
\begin{cases}
\text{Lean Startup} & \text{→ 重「Validated Learning 品質」} \\
\text{Lean Software Development（7原則）} & \text{→ 重「消除浪費、加速交付」} \\
\text{Agile} & \text{→ 重「迭代速度 + 客戶反饋」（接近 time-lean）}
\end{cases}
$$

### val-lean ∩ val-broad = ∅（輔助邊界）

$$\varphi(V,簡) = \text{針對「一個假設」設計可否證驗證（縱向 → 答 T/F）}$$

$$\varphi(V,廣) = \text{枚舉「所有觀察者的視角」（橫向 → 觀察者 MECE）}$$

$$\text{識別}: \text{若「哪些人持有這個假設？」出現 → 是 val-broad；「這個假設對不對？」 → val-lean}$$

---

## Step 6：Compose（組合可能性分析）

### val-lean 的系統角色

$$\varphi(V,簡) = \text{假設驗證格（可否證機制）}$$

$$
\text{系統位置} = \begin{cases}
\text{前置格（提供 val-lean 輸入）}: & \varphi(V,廣)\;\text{（枚舉視角）} \vee \varphi(V,深)\;\text{（識別深層假設）} \\
\text{後置格（接收 val-lean 輸出）}: & \varphi(T,精)\;\text{（確認 Telos）} \vee \varphi(S,深)\;\text{（拆解已驗證假設的解法）}
\end{cases}
$$

### 典型組合路徑

$$\text{Path}_1: \varphi(V,深) \to \varphi(V,簡) \to \varphi(T,精)$$

$$\text{語義}: \text{先探索深層意義/動機（val-deep）→ 提煉可測假設（val-lean）→ 確認 Telos 方向（time-core）}$$

$$\text{DataFlow}: \text{val-deep.out（意義層次圖）} \xrightarrow{\text{轉化為假設命題}} \text{val-lean.in} \xrightarrow{\text{假設 T/F + 學習卡}} \text{time-core.in}$$

$$\text{適用}: \text{產品方向決策（先理解使用者深層需求，再驗證解法假設，最後確認戰略目的）}$$

---

$$\text{Path}_2: \varphi(V,廣) \to \varphi(V,簡) \to \varphi(S,深)$$

$$\text{語義}: \text{先枚舉觀察者視角（val-broad）→ 識別關鍵假設並驗證（val-lean）→ 拆解已驗證解法（space-deep）}$$

$$\text{DataFlow}: \text{val-broad.out（視角全景 + 關鍵假設識別）} \xrightarrow{\text{假設排序}} \text{val-lean.in} \xrightarrow{\text{驗證完畢}} \text{space-deep.in}$$

$$\text{適用}: \text{多利益相關者場景（先確認誰的假設最關鍵，再驗證，再拆解實施方案）}$$

---

$$\text{Path}_3\text{（Startup 完整流程）}: \varphi(V,簡)\text{（Lean Canvas）} \to \varphi(V,簡)\text{（MVP 迭代）} \to \varphi(T,精)$$

$$\text{語義}: \text{Lean Canvas 地圖化所有假設 → MVP 逐一驗證關鍵假設 → 找到 Pivot 方向（time-core）}$$

$$\text{DataFlow}: \text{Lean Canvas.out（假設清單）} \to \text{Assumption Mapping.in} \to \text{Test Card.in} \to \text{Learning Card.out} \to \text{Pivot/Persevere 決策}$$

---

### 組合內部 DataFlow 律（三工具完整序列）

$$\text{組合 DataFlow} = \text{Assumption Mapping.out（優先假設清單）} \to \text{Test Card.in（設計可測實驗）} \to \text{Learning Card.in（記錄學習）}$$

$$
\text{詳細 DataFlow}: \begin{cases}
\text{Assumption Mapping.out} & \text{→ Leap-of-Faith Assumptions（Unknown + Critical）清單} \\
\text{Test Card.in} & \text{← 每個 Leap-of-Faith Assumption 各一張 Test Card} \\
\text{Test Card.out} & \text{→ 實驗結果（觀察數據 + Signal）} \\
\text{Learning Card.in} & \text{← Test Card.out（觀察數據）} \\
\text{Learning Card.out} & \text{→ T/F 判定 + 行動決定（Pivot/Persevere/Zoom-in/Zoom-out）} \\
\text{Assumption Mapping.update} & \text{← Learning Card.out（更新假設優先序）}
\end{cases}
$$

### ME 警戒（局部優化風險）

$$\text{ME 警戒}_1: \text{「意義深挖」出現 → 移交 val-deep，不在 val-lean 內追問「為什麼在乎這個假設」}$$

$$\text{ME 警戒}_2: \text{「迭代速度優化」出現 → 移交 time-lean，不在 val-lean 內追問「怎麼做得更快」}$$

$$\text{ME 警戒}_3: \text{「局部優化風險」= 只驗證「容易驗證」的假設，而非「最關鍵」的假設 → Assumption Mapping 防止此偏誤}$$

---

## Step 7：四欄位草案（完整版）

### 7.1 Diagnose

$$
\text{Diagnose}_{val\text{-}lean} = \begin{cases}
\text{陷入（D1：假設模糊）} & \text{假設停在「提高使用者滿意度」等無法否證的描述 → 重新 Define：拆解成可測命題} \\
\text{陷入（D2：跑偏 val-deep）} & \text{開始追問「為什麼使用者在乎這個假設」→ 已進入意義探索；STOP + 移交 val-deep} \\
\text{陷入（D3：實驗設計太軟）} & \text{「問問使用者感覺如何」不算可否證實驗 → 需明確可量化 Signal（行為/數據，非感想）} \\
\text{陷入（D4：跑偏 time-lean）} & \text{焦點從「假設 T/F」移向「怎麼做得更快」→ 已進入迭代速度優化；STOP + 移交 time-lean} \\
\text{陷入（D5：驗證容易不重要的）} & \text{優先驗證「容易驗證」而非「最關鍵」假設 → 先做 Assumption Mapping 優先排序再驗證}
\end{cases}
$$

**觸發問題**：「我的假設，如果被推翻，整個計畫會崩潰嗎？這個實驗，它能給我一個明確的 Yes 或 No 嗎？」

### 7.2 Terminate

$$
\text{Terminate}_{val\text{-}lean} = \begin{cases}
\text{成功判準} & \begin{cases}
\text{T1}: & \text{假設被明確驗證（True）或推翻（False）；Learning Card 完成} \\
\text{T2}: & \text{有可量化的 Signal 支持判定（行為數據，非感想）} \\
\text{T3}: & \text{行動決定已記錄（Pivot / Persevere / Zoom-in / Zoom-out）} \\
\text{T4}: & \text{Assumption Mapping 已更新（假設優先序反映最新學習）}
\end{cases} \\[10pt]
\text{MaxIter} & n \geq 3\;\text{rounds 仍無法 T/F 判定 → FuzzyDeliver} \\[10pt]
\text{FuzzyDeliver} & \begin{cases}
\text{情境 A（假設本質模糊）}: & \text{輸出「無法否證」聲明 + 已知 Signal 清單 + 建議移交 val-deep 探索意義} \\
\text{情境 B（市場本質模糊）}: & \text{輸出「假設列表 + 風險排序」代替 T/F 結論（承認不確定性）} \\
\text{禁止}: & \text{因多次實驗失敗而跳過結論，逃避 FuzzyDeliver 輸出}
\end{cases}
\end{cases}
$$

### 7.3 Compose

$$
\text{Compose}_{val\text{-}lean} = \begin{cases}
\text{前置格} & \begin{cases}
\varphi(V,廣)\;\text{val-broad}: & \text{先枚舉所有觀察者視角，識別哪個視角的假設最關鍵} \\
\varphi(V,深)\;\text{val-deep}: & \text{先深挖使用者深層動機，提煉成可測假設（Steve Blank 序列律）}
\end{cases} \\[8pt]
\text{後置格} & \begin{cases}
\varphi(T,精)\;\text{time-core}: & \text{假設驗證完畢 → 確認接下來的 Telos 是什麼} \\
\varphi(S,深)\;\text{space-deep}: & \text{假設成立 → 拆解解法的層次結構（實施方案分解）}
\end{cases} \\[8pt]
\text{ME 警戒} & \begin{cases}
\text{進入「意義追問」}: & \to \varphi(V,深)\;\text{val-deep（移交）} \\
\text{進入「迭代速度優化」}: & \to \varphi(T,簡)\;\text{time-lean（移交）} \\
\text{組合序列律}: & \varphi(V,深) \xrightarrow{\text{前置}} \varphi(V,簡) \xrightarrow{\text{後置}} \varphi(T,精)\;\text{（最常見全路徑）}
\end{cases}
\end{cases}
$$

### 7.4 SESE

$$
\text{SESE}_{val\text{-}lean} = \begin{cases}
\text{Simple} & \text{核心操作一句話：「把假設變成可否證命題 + 設計最小實驗 → 答 Yes/No」} \\[6pt]
\text{Effective} & \begin{cases}
\text{每步都服務「縮短信念不確定性」} \\
\text{無要求「理解意義/關係/結構」的步驟} \\
\text{Assumption Mapping 確保優先驗證「最關鍵」假設，而非「最容易」假設}
\end{cases} \\[6pt]
\text{Systematic} & \begin{cases}
\text{相同假設輸入 → 輸出格式穩定：Test Card（假設/實驗/標準）× Learning Card（觀察/洞察/行動）} \\
\text{Lean Startup Build-Measure-Learn 三步驟確保可複現} \\
\text{Assumption Mapping 2×2 框架確保優先序客觀化}
\end{cases} \\[6pt]
\text{Exhaustive} & \begin{cases}
\text{✅ 假設類型覆蓋：價值假設（使用者願意用）/ 成長假設（使用者會推薦）/ 可行性假設（技術可實現）} \\
\text{✅ 驗證形式覆蓋：定量（轉換率/留存率）× 定性（訪談/觀察）} \\
\text{✅ 企業與 Startup 場景：Lean Canvas+MVP（Startup）/ Test Card（企業）均被覆蓋} \\
\text{⚠️ 已知缺口：超長週期假設（如政策/社會假設）驗證周期難以最小化 → FuzzyDeliver 處理}
\end{cases}
\end{cases}
$$

---

## Step 8：報告摘要

### 研究完整性自查

$$
\text{七項必含 Checklist} = \begin{cases}
\checkmark & \text{Step 1 AxiomConfirm：Axiom 一句話命題 + 相鄰格邊界（val-deep/val-broad/time-lean）+ 最危險混淆格} \\
\checkmark & \text{Step 2 WebSearch：4 組查詢（Q1邊界精確化 / Q2組合DataFlow / Q3工具律 / Q4次要邊界）} \\
\checkmark & \text{Step 3 Top 商模：Lean Startup（L3）+ Strategyzer Test Card（L3）+ Assumption Mapping（L3）} \\
\checkmark & \text{Step 4 ToolChoice：場景條件判斷樹（4場景）+ 企業 vs Startup 補充 + 快速判斷規則} \\
\checkmark & \text{Step 5 BoundaryLaw：val-lean ∩ val-deep = ∅ + val-lean ∩ time-lean = ∅ + val-lean ∩ val-broad = ∅（操作定義 + Case）} \\
\checkmark & \text{Step 6 Compose：3條路徑 + 組合內部 DataFlow 律（3工具序列）+ ME警戒（3條）} \\
\checkmark & \text{Step 7 四欄位草案：Diagnose(5症狀) + Terminate(T1-T4+MaxIter+FuzzyDeliver) + Compose + SESE（SEES四節齊備）}
\end{cases}
$$

### 關鍵發現摘要

$$\text{Finding}_1: \text{Steve Blank 序列律（WebSearch Q1 新增）}:$$

$$\varphi(V,深)\;(\text{JTBD 市場定義}) \xrightarrow{\text{前置}} \varphi(V,簡)\;(\text{Lean Startup 假設驗證})$$

$$\Rightarrow \text{val-deep 的輸出（意義層次）可作為 val-lean 的輸入（假設定義），這是最佳實踐序列}$$

$$\text{Finding}_2: \text{組合 DataFlow 精確化（WebSearch Q2 補強）}:$$

$$\text{Assumption Mapping} \to \text{Test Card} \to \text{Learning Card} \to \text{Assumption Mapping（更新）}$$

$$\Rightarrow \text{這是一個閉環，而非線性序列；迭代更新假設優先序是關鍵}$$

$$\text{Finding}_3: \text{val-lean vs time-lean 精確切割（WebSearch Q4 補強）}:$$

$$\text{val-lean（Lean Startup）} = \text{「Validated Learning 品質」} \neq \text{time-lean（Lean Software）} = \text{「廢除浪費 + 迭代速度」}$$

$$\text{Finding}_4: \text{P2-A 結論完全確認，無需修改}:$$

$$\text{三個 L3 商模（Lean Startup / Strategyzer / Assumption Mapping）均通過 WebSearch 補強驗證}$$

---

## ToolRef 草案（for Step 5 Build）

SKILL.md MUST 含 StrongRef 塊：

$$
\text{StrongRef} = \begin{cases}
\text{What}: & \texttt{.claude/skills/agent-role-val-lean/references/} \\
& \text{val-lean-model-lean-startup.md（Lean Startup 操作指南）} \\
& \text{val-lean-model-test-card.md（Strategyzer Test Card + Learning Card 操作指南）} \\
& \text{val-lean-model-assumption-mapping.md（Assumption Mapping 操作指南）} \\[6pt]
\text{When}: & \text{ToolChoice 決定後、執行前（Before executing validation experiment）} \\[6pt]
\text{MUST Read}: & \begin{cases}
\text{所有場景}: & \text{val-lean-model-assumption-mapping.md（前置排序）} \\
\text{if 單假設驗證}: & \text{val-lean-model-test-card.md} \\
\text{if Startup 整體驗證}: & \text{val-lean-model-lean-startup.md}
\end{cases}
\end{cases}
$$

---

$$\delta(\text{P2-B\_r01\_ts-research\_val-lean}) = \varphi(V,簡) \xrightarrow{\text{Axiom + 4×WebSearch + Top3商模（L3）+ ToolChoice + BoundaryLaw + Compose(DataFlow) + 四欄位}} \text{val-lean SKILL.md v2 完整設計輸入}$$
