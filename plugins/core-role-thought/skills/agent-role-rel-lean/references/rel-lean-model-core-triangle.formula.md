---
note_type: formula
title: "rel-lean 工具 reference：核心三角模型（Iron Triangle / 最小三要素骨架）"
skill: agent-role-rel-lean
tool_class: CoreTriangle
created: 2026-06-13
related: [agent-role-rel-lean, rel-lean-model-mst.formula]
---

# rel-lean 工具 Reference：核心三角模型（Iron Triangle）

$$\varphi(E,簡)\big|_{\text{三角}} = \{A,B,C\}\;\text{s.t.}\; |\mathcal{V}|=3,\;|\mathcal{E}^*|=2,\;\text{移除任一節點} \Rightarrow \text{評估殘缺/生態斷連}$$

---

## 適用場景

$$\text{ToolChoice} \to \text{核心三角}: \begin{cases}
\text{節點數} \leq 5 & \checkmark \\
\text{快速診斷場景（10 分鐘白板）} & \checkmark \\
\text{商業三要素骨架識別} & \checkmark \\
\text{無法量化邊權重} & \checkmark \\
\text{啟動前快速確認「最少要素」} & \checkmark
\end{cases}$$

---

## 核心三角理論

$$\text{Martin Barnes(1969)}: \text{任何交付物由三核心約束完整描述}$$

$$\text{核心結構}: \underbrace{\text{節點 A}}_{\text{時間/客戶/ARR}} \xleftrightarrow{e_1} \underbrace{\text{節點 B}}_{\text{成本/價值/CAC}} \xleftrightarrow{e_2} \underbrace{\text{節點 C}}_{\text{範疇/關係/LTV}} \xleftrightarrow{e_3} \text{節點 A}$$

$$\text{MST 關係}: \begin{cases}
\text{三節點 MST} = 2\;\text{條邊（最小連通樹）} \\
\text{第 3 條邊}(e_3) = \text{驗證環（確認三端點相互制衡）}
\end{cases}$$

$$\text{最小骨架三律}: \begin{cases}
\text{三角最小性} & \text{移除任一節點（如忽略 Cost）→ 評估殘缺，無法交付完整判斷} \\
\text{完整連通性} & \text{三端點相互制衡，任一邊拉動必牽動另外兩端點} \\
\text{奧卡姆壓縮律} & \text{不加第四個節點，除非嚴格必要（先確認現有三角已殘缺）}
\end{cases}$$

---

## 商業場景骨架模板

$$\text{專案管理（PMBOK）}: \begin{cases}
\text{A} & \text{Scope（範疇）} \\
\text{B} & \text{Time（時間）} \\
\text{C} & \text{Cost（成本）}
\end{cases} \quad \text{移除任一 → 專案評估殘缺}$$

$$\text{SaaS 指標骨架}: \begin{cases}
\text{A} & \text{ARR（年度重複收入）} \\
\text{B} & \text{CAC（獲客成本）} \\
\text{C} & \text{LTV（客戶終身價值）}
\end{cases} \quad \text{移除任一 → 業務可持續性判斷失效}$$

$$\text{Lean BMC 壓縮}: \begin{cases}
\text{A} & \text{VP（價值主張）} \\
\text{B} & \text{Customer Segment（客戶群）} \\
\text{C} & \text{Revenue Stream（收入模式）}
\end{cases} \quad \text{移除任一 → 商業模式殘缺}$$

$$\text{商業生態（三端平台）}: \begin{cases}
\text{A} & \text{Producer（供給方）} \\
\text{B} & \text{Platform（平台）} \\
\text{C} & \text{Consumer（需求方）}
\end{cases} \quad \text{移除任一 → 平台網絡效應崩解}$$

---

## 執行步驟

$$\text{Triangle}(X): \begin{cases}
\text{Step 1：列候選節點} & \text{識別 3-5 個可能的核心要素} \\
\text{Step 2：移除測試} & \forall\;v_i:\text{假設移除 }v_i\text{，此生態/評估是否殘缺？} \\
\text{Step 3：確認三角} & \text{找到恰好 3 個「缺一不可」的節點} \\
\text{Step 4：確認橋邊} & \text{2 條 MST 邊 + 1 條驗證環；確認三端點相互制衡} \\
\text{Step 5：奧卡姆壓縮} & \text{確認沒有「第四節點」可以被前三節點表示}
\end{cases}$$

$$\text{節點判別}: \begin{cases}
\text{移除此節點 → 生態斷連/評估殘缺} & \Rightarrow \text{必要節點，入三角} \\
\text{移除此節點 → 生態弱化但仍完整} & \Rightarrow \text{增強節點，不入三角（可選）}
\end{cases}$$

---

## 商業存活（L3 驗證）

$$\text{市場存活}: L_3 \checkmark \quad \begin{cases}
\text{PMI/PMBOK} & \text{全球 100 萬+ PMP 認證，Scope-Time-Cost 三角為標準} \\
\text{Lean Startup} & \text{BMC 九宮格壓縮為三核心，矽谷主流框架} \\
\text{SaaS Metrics} & \text{ARR-CAC-LTV 鐵三角，YC/a16z 投資評估標準}
\end{cases}$$

---

## 代表工具

$$\text{Tool Set}: \begin{cases}
\text{Notion（OKR 三角監控）} & \text{三角關係白板化，快速追蹤} \\
\text{Jira} & \text{Scope/Time/Cost 三軸追蹤（Epic/Sprint/Budget）} \\
\text{Stripe 指標儀表板} & \text{MRR/CAC/LTV 即時骨架監控} \\
\text{Miro/FigJam} & \text{白板三角繪製，10 分鐘快速骨架識別}
\end{cases}$$

---

## 驗證清單

$$\text{三角完成判準}: \begin{cases}
\checkmark & \text{恰好 3 個節點（移除任一則評估殘缺）} \\
\checkmark & \text{2 條 MST 邊確立（最小連通）} \\
\checkmark & \text{驗證環（第 3 條邊）確認三端點相互制衡} \\
\checkmark & \text{無第四節點可被前三節點表示} \\
\checkmark & \text{每個節點的「若移除後果」已明確說明}
\end{cases}$$

---

## 邊界：何時升級至 MST 演算法

$$\text{三角升級條件}: \begin{cases}
|\mathcal{V}| > 5 & \to \text{切換至 Kruskal/Prim（複雜度超出白板可處理範圍）} \\
\text{邊權重明確可量化} & \to \text{MST 演算法（精確最優解）} \\
\text{生態有多個獨立子圖} & \to \text{MST（需處理森林結構）}
\end{cases}$$

---

$$\delta(\text{CoreTriangle}) = \{v_1,\ldots,v_n\} \xrightarrow{\text{移除測試}} \{A,B,C\}_{\text{缺一不可}} \xrightarrow{2\;\text{MST 邊}+1\;\text{驗證環}} \text{三角骨架} \xrightarrow{\text{奧卡姆壓縮}} \text{交付}$$
