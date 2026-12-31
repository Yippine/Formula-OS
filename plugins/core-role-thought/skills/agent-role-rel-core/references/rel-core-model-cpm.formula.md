---
title: "CPM：φ(E,精) rel-core 商模參照"
tool: cpm
grid: rel-core
layer: L3
created: 2026-05-31
related: [agent-role-rel-core, rel-core-model-pareto.formula.md, rel-core-model-meadows.formula.md]
---

# CPM（關鍵路徑法 Critical Path Method）

$$\text{起源} = \{\text{Du Pont + Morgan Walker + James Kelley (1957)},\; \text{PERT (1958, 美國海軍)},\; \text{PMI PMBOK / ISO 21500 標準化}\}$$

---

## Axiom 對應

$$\varphi(E,精)_{\text{cpm}}:\; v^* = \{n \in G(V,E) \mid \text{TotalFloat}(n) = 0\} \Rightarrow \text{關鍵路徑} \Rightarrow v^*_{\text{single}}$$

$$\text{CPM原則} = \text{Critical Path} = \{v \in G(V,E) \mid \text{Float}(v) = 0\}$$

$$v^* = \arg\max_{v \in \text{CriticalPath}}\; \Delta_{\text{project\_duration}}(\text{壓縮}\; v)$$

$$\text{Float}(v) = 0 \;\Leftrightarrow\; v \in \text{Critical Path} \quad (\text{數學嚴格判準，無主觀成分})$$

---

## 操作公式

$$\text{Flow} = \text{Step}_1 \to \text{Step}_2 \to \text{Step}_3 \to \text{Step}_4 \to \text{Step}_5 \to \text{Step}_6 \to \text{Step}_7$$

$$\text{Step}_1:\; \text{WBS} = \{v_i\}_{i=1}^n,\quad E = \{(v_i \to v_j) \mid v_j \text{ depends on } v_i\}$$

$$\text{Step}_2:\; t_e(v) = \frac{O + 4M + P}{6} \quad (\text{PERT期望工期})$$

$$\text{Step}_3:\; \text{AON Graph} = G(V,E),\quad \text{節點} = \text{任務},\quad \text{邊} = \text{依賴關係}$$

$$\text{Step}_4:\; \text{Forward Pass}:\; EF(v) = ES(v) + t_e(v),\quad ES(v) = \max_{u \in \text{pred}(v)} EF(u)$$

$$\text{Step}_5:\; \text{Backward Pass}:\; LS(v) = LF(v) - t_e(v),\quad LF(v) = \min_{w \in \text{succ}(v)} LS(w)$$

$$\text{Step}_6:\; \text{Float}(v) = LS(v) - ES(v) = LF(v) - EF(v)$$

$$\text{Critical Path} = \{v \mid \text{Float}(v) = 0\}$$

$$\text{Step}_7:\; v^* = \arg\max_{v \in \text{CriticalPath}} \left[ t_e(v) \;\vee\; \frac{\Delta_{\text{duration}}}{\text{CrashCost}(v)} \right]$$

---

## rel-core 映射

$$\Phi_{\text{cpm}} = \begin{cases} G(V,E) & \mapsto \text{任務依賴網絡（AON 圖）} \\ v^* & \mapsto \text{關鍵路徑上最高影響力任務（Float=0 首要節點）} \\ \Delta_{\text{system}} & \mapsto \text{壓縮}\; v^* \;\text{所縮短的總工期} \\ E & \mapsto \text{Finish-to-Start / Start-to-Start 依賴關係} \\ \text{精選（非廣）} & \mapsto \text{Critical Path} \subsetneq V \end{cases}$$

$$\text{AntiPattern} = \text{多條關鍵路徑並存} \Rightarrow v^* \text{需額外壓縮成本判準}$$

---

## 工具判斷律（ToolChoice）

$$\text{Select(CPM)} = \begin{cases} \text{適用} & \text{if}\; \exists\; \text{明確時序依賴} \;\wedge\; \text{交期為核心約束} \;\wedge\; \text{任務邊界明確} \\ \text{改用 Pareto} & \text{if}\; \text{靜態分布不對稱問題}（\text{無時序依賴}) \\ \text{改用 Meadows} & \text{if}\; \text{節點間無時序依賴}（\text{社會/市場/組織網絡}) \end{cases}$$

---

## L3 市場存活

$$\text{L3} = \left\{ \begin{aligned} &\text{標準}: \text{PMI PMBOK v7},\; \text{ISO 21500:2021} \\ &\text{認證}: \text{PMP 全球 100 萬+ 持證者必考} \\ &\text{工具}: \text{MS Project / Oracle Primavera P6 / Smartsheet / Wrike / Monday.com / Jira} \\ &\text{市場}: \text{建築 / 航太 / 國防 / IT / 製藥重大工程標準配備} \end{aligned} \right\}$$

---

## 侷限律

$$\text{Limitation} = \{L_1,\; L_2,\; L_3,\; L_4,\; L_5,\; L_6\}$$

$$L_1: \text{Garbage-In-Garbage-Out} \Rightarrow t_e \text{ 偏差直接影響 Critical Path 正確性}$$

$$L_2: \text{CPM}(\text{靜態依賴假設}) \Rightarrow \text{動態依賴變化需重算}$$

$$L_3: \text{Pure CPM} \not\supseteq \text{Resource Conflict} \Rightarrow \text{需配合 Resource Leveling}$$

$$L_4: |\text{Critical Paths}| > 1 \Rightarrow v^* \text{ 選擇需額外 CrashCost 判斷}$$

$$L_5: \nexists\; \text{時序依賴}（\text{市場/社會/組織網絡}）\Rightarrow \text{CPM 失效，改用 Pareto/Meadows}$$

$$L_6: \text{Near-Critical Path}:\; 0 < \text{Float}(v) \ll 1 \Rightarrow \text{同等監控義務}$$

---

$$\delta(\text{cpm}) = \varphi(E,精)\text{[Zero-Float判準]} \to v^* = \text{CriticalPath}_{[\text{max impact}]} \to \text{L3存活} \to \text{rel-core.ToolRef}$$
