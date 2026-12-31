---
name: entity-recommend
description: "讀 Ω index → PriorityRank_Ω weighted-linear 五維打分 → 8% explore → top-k 推薦 + 回流 rank-weights。"
argument-hint: "[-k N] [--type task|project|event] [--feedback accept|dismiss|reject {id}]"
user-invocable: true
blocked-by: []
blocks: []
references: [attention-contract, conscience-contract, self-management-contract]
related: [task-sort, project-sort, event-sort, ai-core-audit]
type: tool
layer: 4
context-cost: light
scope: core
---

# Entity Recommend（G^v4_4 推薦引擎）
## 定義
$$\text{EntityRecommend} = \text{IndexRead} \to \text{Score}_\Omega \to \text{Explore}(8\%) \to \text{TopK} \to \text{ConscienceHandoff} \mid \text{FeedbackNudge}$$

$$\text{分工}: \text{掃描/計分} = \text{純算術（本 skill + omega\_index）} \perp \text{surface 裁決} = \text{conscience-contract（消費，不重定義）}$$
## 規則
$$R_1:\;\text{掃描／計分}=\text{純算術}\perp\text{surface 裁決}=\text{conscience-contract（只消費不重定義）}；∵\;\text{計分可重現、裁決歸單一源}；\text{自律＋omega\_index}$$
$$R_2:\;w_k\in[0.05,0.60]\wedge\textstyle\sum w=1\;\text{恆成立，回饋只經 rank\_nudge 寫 rank-weights.json}；∵\;\text{防權重塌縮、git 留痕}；\text{自律＋h7／h8}$$
## 架構
`hooks/omega_index.py`（index.json）＋`rank-weights.json`＋`hooks/rank_nudge.py`；h7 pending→h8 順結；裁決＝conscience-contract；姊妹＝entity-recall、task-sort／project-sort／event-sort。
## Step 1: IndexRead

$$\text{Index} = \texttt{.ai-core/index.json} \;;\quad \nexists \vee \text{stale}(>24h) \to \text{Bash}(\texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/omega\_index.py --from-wal})$$

## Step 2: Score（PriorityRank_Ω weighted-linear，A03v4 §二）

$$\text{Score}(e) = \sum_{k \in \{U,I,S,B,FA\}} w_k \cdot f_k(e)\;;\quad w_\ast = \texttt{.ai-core/rank-weights.json}$$

$$f_{U,I,S,B} = \text{index.features（已預算）}\;;\quad f_{FA} = \text{AI 以當前對話焦點自評 } [0,1]\text{（index 無此維，turn 內語意判斷）}$$

$$\text{Filter}: \text{status} \in \{pending, in\_progress, active, scheduled\}\;;\quad \text{--type 縮域}$$

## Step 3: Explore（防 coverage collapse）

$$\text{TopK 末位} \xleftarrow{8\%} \text{隨機未上榜實體（標注 [explore]，A03v4 §2.2 三道防護）}$$

## Step 4: ConscienceHandoff

$$\text{輸出} = \text{top-}k\;\text{表（id/status/priority/score/deadline/title）} \to \text{依 conscience}: \begin{cases} \text{雙焦分歧} > \theta \wedge \neg(C \vee U) & \to recommend\text{（一句話）} \\ \text{否則} & \to \text{靜默呈表，}F_{\text{user}}\text{ 恆主軌} \end{cases}$$

## Step 5: FeedbackNudge（--feedback 路徑，G^v4_5）

$$w_k \leftarrow \text{clamp}_{[0.05, 0.60]}\Big(\text{EMA}_{0.95}\big(w_k + 0.05 \cdot signal \cdot f_k(e)\big) + 0.001 \cdot (prior_k - w_k)\Big) \to \text{renorm}\textstyle\sum w = 1$$

$$signal = \{accept{:}\,{+}1,\; ignore{:}\,{-}0.02,\; dismiss{:}\,{-}0.5,\; reject{:}\,{-}1\}\;;\quad \text{寫回 rank-weights.json（git 版控留痕）+ event\_count{+}{+}}$$

$$\text{執行器（i10 260705）} = \texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/../../hooks/rank\_nudge.py \{signal\} \{id\}}\text{（公式 SSOT 仍在本節，腳本勿改公式）}$$

$$\text{自動採集（結構性判定，Letta 行為 ≻ 自報）}: \text{h7 每 fire 寫 pending} \to \begin{cases} \text{注入後被實際存取} & \to accept\text{（h8 Stop 順結）} \\ \text{機會窗關（新 fire ∨ SessionEnd）未存取} & \to ignore\;\text{（隱式＝沒看到≠不要；261019 修 U/I/S 塌縮：≈2160 隱式 dismiss／3 accept 把三維壓到下限，改微弱信號使 prior\_pull 主導）} \\ \text{顯式 --feedback accept|dismiss|reject} & \to \text{人工通道（dismiss 僅顯式）} \end{cases}$$

$$\delta(\text{entity-recommend}) = \text{IndexRead}(\text{stale} \to \text{rebuild}) \to \text{Score}_\Omega(w \cdot f；FA\;\text{turn 內自評}) \to \text{Explore}(8\%) \to \text{TopK} \to \text{ConscienceHandoff}(\text{分歧裁決歸 conscience}) \mid \text{FeedbackNudge}(\text{EMA+prior-pull+clamp} \to \text{rank-weights})$$
