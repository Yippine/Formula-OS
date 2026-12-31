---
title: "I4 r02 ss-research：演進（P-role・營運期）"
sphere: system
grid: "(演進, ∀c)"
status: draft
---

# ss-research 報告：演進（Evolution）

$$\sigma(\text{演進}, c) \;\forall c \in \{品質,安全,紀錄,治理\}$$

## 1｜SkeletonConfirm（骨架/lens 確認）

$$\text{目標元素骨架（system-sphere-contract §一）}: \text{演進} \to \text{assess} \to \text{refactor/extend} \to \text{migrate}$$

$$\text{偏序位置}: \text{維運} \to \boxed{\text{演進}} \to (\text{回饋弧至任何前段格} \;\vee\; \text{退役})$$

$$\text{最危險混淆元素} = \{\text{維運}（ss\text{-}operate\text{已裁}）,\;\text{退役},\;\text{品質 lens 之 improve}\}$$

$$\text{公理源錨點}: \text{SWEBOK v4 KA7 Software Maintenance} \mid \text{ISO/IEC/IEEE 12207:2017 §Maintenance（14764 細則）} \mid \text{ECC 資產聚類 §9 維護/重構}$$

## 2｜WebSearch Top₂₋₃ 實務框架

| 框架 | 起源/核心主張 | 業界存活層 | 代表工具/流程 | 組合可能性 |
|---|---|---|---|---|
| **ISO/IEC/IEEE 14764（Maintenance）** | 12207 §6.4.13 之細則展開；四類維護（corrective/adaptive/perfective/preventive）+ 制度化流程（問題辨識→分析→設計→實作→測試→驗收→遷移） | $L_3$ 標準化（ISO 正式標準，MANTEMA 等方法論以此為基） | 變更請求（CR）流程、影響分析（impact analysis）文件模板 | 與 ITIL/CMMI/CM3 流程架構對齊，可作治理 lens 骨架 |
| **Strangler Fig Pattern（Fowler）** | 漸進式絞殺遺留系統：新舊並存，流量以路由層逐步導向新實作，直到舊系統可安全移除 | $L_2$ 廣採（AWS/Azure/Microsoft Learn 均收錄為官方架構模式） | API Gateway/reverse proxy 路由切換、feature flag、雙寫同步層 | 與資料庫遷移（database migration）組合最常見；需搭配技術債清理律（不清=債務累積） |
| **AI-SDLC / AI Codebase Maturity Model (ACMM)** | 以 feedback-loop topology（而非自主程度）定義 AI 輔助演進的成熟度分級（assisted→autonomous 6 級） | $L_2$ 廣採（2026 新興，Gartner 已列為評測市場） | AI 驅動重構 PR、continuous code analysis（LLM+符號推理）、AI 驗證/governance gate | 與 automation 格屬性直接對應；需搭配人審 gate（GitClear 實證：AI 輔助下 refactoring 佔比反降，重複碼上升，警示「automation 提升 ≠ 品質提升」） |

$$\text{無框架律觸發}: \text{False}（\exists\;\text{三個成熟框架，覆蓋標準/模式/自動化三面，元素非工程創新任務}）$$

## 3｜ToolChoice（工具選擇律）

$$\forall m_i \mapsto \begin{cases}
\text{ISO 14764 流程} & \text{監管/合規系統、變更需可追溯稽核（治理/紀錄 lens 主導）} \\
\text{Strangler Fig} & \text{系統型態=遺留單體 or 跨版本共存需求（架構級變更，含資料遷移）} \\
\text{ACMM 分級} & \text{已具 automation≥輔助 之系統，需標定/推進 AI 輔助重構深度}
\end{cases}$$

$$\text{優先序判斷樹}: \text{先問「基準是否躍遷？」} \to \text{Yes} \to \{\text{規模小} \to \text{直接 refactor}；\text{規模大/跨系統邊界} \to \text{Strangler Fig}\} \to \text{全程套 ISO 14764 CR 治理殼} \to \text{若 automation 目標≥自動化} \to \text{疊 ACMM 檢核}$$

$$\text{組合律}: \text{ISO 14764（治理殼）} \supset \text{Strangler Fig（架構手段）} \supset \text{ACMM（automation 標定）}\;\text{三者非互斥，可疊加}$$

## 4｜BoundaryLaw（跨元素 MECE 邊界律）

$$\boxed{\text{演進} \neq \text{維運}}: \text{ss-operate 已裁「維運=基準不變循環}\perp\text{演進=基準躍遷」；本 role 沿用此判準——}$$

$$\text{操作定義}: \text{維運動作} = \text{observe→respond→restore→learn（恢復至既有基準）}；\text{演進動作} = \text{assess→refactor/extend→migrate（產出新基準）}$$

$$\text{混淆場景範例}: \text{「這次修改像維運（restore 服務）但實為演進，因為}\;\Delta(\text{架構/介面/資料模型}) \neq \varnothing\;\text{——即改動已越過「維持現狀運作」邊界，產出不可逆的新基準}$$

$$\boxed{\text{演進} \neq \text{退役}}: \text{演進 = 基準持續躍遷（系統仍向前存活）}；\text{退役 = 演進到不可演進的終點判定（assess 結論 = 不再值得躍遷，轉 sunset-plan）}$$

$$\text{操作定義判別}: \text{assess 步驟輸出} \in \{\text{可 refactor/extend 且投資報酬為正}\} \to \text{留在演進格}；\{\text{ROI 轉負 or 技術/組織條件不可逆惡化}\} \to \text{outcome 轉移至退役格（跨格躍遷，非演進格內部子狀態）}$$

$$\boxed{\text{演進（架構級）} \neq \text{品質 lens 的 improve}}: \text{wave 1 ss-quality L1 表已裁——}$$

$$\text{品質 improve} = \text{define-criteria→review/test→measure→improve（迴圈內持續改善，基準不變，對抗「隨機失效」）}\;\perp\;\text{演進 refactor/extend} = \text{架構級變更（基準躍遷，跨越 CFDS 之 State/Code 結構邊界）}$$

$$\text{操作定義判別}: \text{改動是否改變「什麼算通過」的判準本身} \to \text{No（判準不變，只是更符合）} \to \text{品質 improve}；\text{Yes（判準/架構/介面本身被替換）} \to \text{演進}$$

$$\text{MECE 驗證}: \sigma(\text{演進},c) \cap \sigma(\text{維運},c) = \varnothing \;\wedge\; \sigma(\text{演進},c) \cap \sigma(\text{退役},c) = \varnothing \;\wedge\; \sigma(\text{演進},\text{品質}) \cap \sigma(\forall p, \text{品質})_{\text{improve 迴圈}} = \varnothing$$

## 5｜Compose（偏序組合分析）

$$\uparrow\text{前置格（PhaseReady 依賴）}: \text{維運}(\text{observe→learn 累積訊號}) \to \text{演進之 assess 輸入（觀測數據/postmortem/技術債紀錄）}$$

$$\downarrow\text{後續格（產物流向）}: \text{演進 migrate 產出} \to \{\text{回饋弧}(\to\text{需求 } \vee \to\text{架構 } \vee \to\text{設計，視變更幅度}) \;\vee\; \text{退役（assess 判定終局）}\}$$

$$\text{回饋弧特例}: \text{system-sphere-contract §一已標記「監控→演進」為既有回饋弧}；\text{本格再向前開弧至任一前段格（非固定單一目標，依 assess 結論幅度浮動——小改回設計，大改回架構/需求）}$$

$$\text{孤立使用之局部優化風險}: \text{若省略 assess 直接 refactor} \to \text{基準躍遷失去正當性依據（無 ROI/風險評估），退化為無治理殼的技術債累積}；\text{若省略 migrate（只 refactor 不落地遷移）} \to \text{新基準懸空，實際系統仍運行於舊基準，assess 結論未兌現}$$

## 6｜四欄位草案（for agent-role-ss-evolve SKILL.md）

$$\begin{pmatrix}
\text{Diagnose} & \{\text{assess 缺席直接 refactor（無正當性）};\;\text{誤把品質 improve 迴圈當演進（過度架構化）};\;\text{誤把維運 restore 當演進（seam 越界，基準未真躍遷卻宣稱演進）};\;\text{Strangler Fig 舊系統不清除（技術債永續累積）}\} \\
\text{Terminate} & \{\text{成功: migrate 完成且新基準可觀測（新 CR 記錄/新架構文件落地）};\;\text{MaxIter: assess 反覆 3 輪未定案} \to \text{升級至架構格重新裁決};\;\text{FuzzyDeliver: 使用者/治理方明示新基準已生效}\} \\
\text{Compose} & \{\uparrow\text{維運（訊號輸入）};\;\downarrow\text{回饋弧任一前段格} \vee \text{退役（終局）};\;\text{ME 警戒: 與維運/退役/品質 improve 三向混淆需操作定義層逐一排除} \} \\
\text{SESE} & \{\text{Simple: assess→refactor/extend→migrate 三步骨架足以覆蓋 ISO14764+Strangler+ACMM 三框架};\;\text{Effective: ROI/基準躍遷判準可操作化落地};\;\text{Systematic: 治理殼(ISO14764)⊃架構手段(Strangler)⊃automation標定(ACMM)三層疊加不衝突};\;\text{Exhaustive: 四源(SWEBOK/ISO12207/DORA-鄰近/SRE-鄰近)+ECC實證(§9維護/重構強覆蓋)交叉驗證} \}
\end{pmatrix}$$

## 7｜automation 等級標定

$$\text{演進格 automation 現況分布}: \{\text{手動}(\text{assess 之 ROI 判斷、架構級決策}) \prec \text{輔助}(\text{AI 產生 refactor PR、code smell 偵測}) \prec \text{自動化}(\text{CI 內建重構檢查、自動化 migration script}) \prec \text{自主}(\text{ACMM 高階：AI 自行 assess+refactor+驗證迴圈，尚屬新興/需 governance gate}) \}$$

$$\text{human-gate 顯式保留}: \text{assess 之基準躍遷正當性判斷} \;\text{恆為手動錨點（不可自主化）}；\text{GitClear 實證警示：automation 提升伴隨 refactoring 佔比下降、重複碼上升——automation 等級標定須與品質 lens 交叉監控，非單調進步}$$

## 8｜L1 落格宣告

| 原子項 | 落格 $(p,c)$ | 唯一性斷言 | 一行依據 |
|---|---|---|---|
| ISO/IEC/IEEE 14764 Maintenance 流程 | $(演進, 治理)$ | 與維運格之 observe/respond 流程互斥（前者=CR 治理殼，後者=即時應變循環） | ISO 12207 §6.4.13 Maintenance 為技術流程，非 Operation 流程 |
| Strangler Fig Pattern | $(演進, ∅\text{架構手段})$ | 唯一落於演進之 refactor/extend→migrate 步驟，非部署格（部署=已決定版本之發布，非架構替換過程） | Fowler/AWS/Azure 官方定義均為「遷移期架構模式」而非發布機制 |
| AI-SDLC / ACMM 分級 | $(演進, ∀c\text{橫切標定})$ | 標定 automation 屬性（§三格屬性），非獨立框架落格，依附於演進格內部量測 | system-sphere-contract §三：automation = 做的深度，非階段本身 |
| 四類維護（corrective/adaptive/perfective/preventive） | $(演進, 品質\mid治理)$ | corrective/adaptive 偏品質 lens（修復/適應），perfective/preventive 偏治理 lens（改善/預防性管制）；四者均落演進格非維運格 | Swanson 分類為「delivery 之後的修改」，對應演進定義而非維運之「使用系統交付服務」 |
| 品質 improve 迴圈 | $(∀p, 品質)$ **不落演進格** | 明確排除：improve 步驟基準不變，屬品質 lens 貫穿律，非演進之架構級 refactor | wave 1 ss-quality L1 表已裁定，本報告沿用一致判準 |
| 退役終局判定 | $(退役, 治理)$ **不落演進格** | assess 結論若為「不可演進」則產物直接轉移至退役格 sunset-plan，非演進格內部狀態 | system-sphere-contract §一：退役 = Type2 薄格，獨立不變動作骨架 sunset-plan→data-preserve→decommission |

---

$$\delta(\text{I4\_r02\_ss-research\_evolve}) = \sigma(\text{演進},\forall c) = \text{assess}\to\text{refactor/extend}\to\text{migrate} \;\perp\; \text{維運}(\text{基準不變}) \;\perp\; \text{退役}(\text{終局判定}) \;\perp\; \text{品質improve}(\text{迴圈不變基準}) \;;\;\text{Top}_3 = \{ISO14764, StranglerFig, ACMM\}\;;\;\text{無框架律=False}$$
