---
title: "F2 — ATAM（Architecture Tradeoff Analysis Method，權衡評估）"
parent: agent-role-ss-architecture
related: [ss-architecture-model-adr, ss-architecture-model-c4]
---

# F2：ATAM（Architecture Tradeoff Analysis Method）

$$\text{起源核心主張}: \text{SEI（Kazman 等）學術嚴謹法；以 quality attributes 效用樹 + 情境分析，系統性揭露架構中的 tradeoff/sensitivity/risk 點}$$

$$\text{業界存活層} = L_3\;\text{標準化（SEI 方法論，企業級架構評審採用）}$$

## 核心機制（Utility Tree + Scenario-based evaluation）

$$\text{Utility Tree} = \text{quality attributes（如效能/可用性/安全性/可修改性）} \to \text{細化為具體情境（scenario）} \to \text{依業務優先序打分}$$

$$\text{評估產出三類點}: \begin{cases}
\text{sensitivity point} & \text{單一架構決策，某 quality attribute 對其變化高度敏感} \\
\text{tradeoff point} & \text{該決策同時影響} \geq 2\;\text{quality attributes，且方向互斥（改善 A 犧牲 B）} \\
\text{risk} & \text{決策存在但未被充分驗證之潛在問題點}
\end{cases}$$

## 適用場域判準

$$\text{ATAM 全套 workshop} \to \text{高風險/長生命週期系統（金融/醫療/大型分散式）成本合理}\quad;\quad\text{中小型/快速迭代場景} \to \text{省略正式 workshop，改用輕量比較表}$$

$$\text{不可逆性判斷}: \text{不可逆度高（無法簡單重構回頭）先做 ATAM 式分析；可逆性高（易改）直接進 decide，跳過正式評審}$$

## L3 商業存活層（工具/流程，具體名僅入此節）

- Utility Tree 工作坊模板：SEI 官方 ATAM workshop 引導表
- Scenario-based evaluation：情境卡片 + 利害關係人打分會議
- 敏感點記錄工具：一般以會議記錄 + 決策矩陣（試算表）承載，無強制專用軟體

## 組合可能性

$$\text{輸出銜接 ADR}: \text{ATAM 產出 tradeoff 分析結論} \to \text{轉譯為 ADR 之 Context + Consequences 段落，成為決策留痕之證據來源}$$

$$\text{與 C4 之關係}: \text{ATAM 評估對象（組件/連接器）可先由 C4 圖示釐清邊界，降低 Utility Tree 討論之邊界歧義}$$

$$\delta(F_2) = \text{Utility Tree}(\text{quality attributes 分級}) \to \text{sensitivity/tradeoff point}(\text{系統性揭露}) \to \text{ADR.in}(\text{評估證據}) \mid L_3\text{標準化}$$
