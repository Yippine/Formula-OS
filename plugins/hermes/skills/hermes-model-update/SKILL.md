---
name: hermes-model-update
description: "管理 Hermes claude-proxy 型號清單：check-models.py 偵測漂移→確認→改 server.py→重建容器。Trigger：模型請更新/型號更新"
argument-hint: "[--probe]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [.ai-core/memory/260611/110003-feedback-claude-p-proxy-fixes.md]
related: [hermes-setup]
type: tool
context-cost: light
disable-model-invocation: false
scope: domain
domain_tag: hermes
---
# hermes-model-update
## 定義
$$\text{Goal} = \text{讓 claude-proxy 的型號靜態清單與官方最新型號對齊，人力介入收斂為單一確認門}$$

$$\text{SSOT} = \texttt{.hermes/claude-proxy/server.py}：\{AVAILABLE\_MODELS,\; MODEL\_MAX\_TURNS,\; DEFAULT\_CLAUDE\_MODEL\}$$

> 為何不全自動：Anthropic「列出型號」端點只收 REST key，但 proxy 走 `claude -p` 訂閱 OAuth——**列出 ≠ 可用**。
> 故本 skill 只偵測漂移並提案，型號清單的最終修改一律經人工確認門。
## 規則
$$R_1:\;\text{模型表 SSOT 唯一為 server.py 的 AVAILABLE\_MODELS／MODEL\_MAX\_TURNS／DEFAULT\_CLAUDE\_MODEL}\;\text{∵ 多處改動會漂移｜執 自律}$$
$$R_2:\;\text{任何改動前必經 ConfirmGate（唯一人力介入點）}\;\text{∵ 模型表影響所有下游呼叫｜執 自律}$$
$$R_3:\;\text{新增模型必同時補 MODEL\_MAX\_TURNS}\;\text{∵ 缺 turn 上限會使代理失控｜執 自律}$$
$$R_4:\;\text{binary 路徑不釘死，由 \_resolve\_claude\_bin 自動取最新版}\;\text{∵ WSL2 inode 失效｜執 自律}$$
## 架構
`check-models.py`（exit 0/3/1）→ `.hermes/claude-proxy/server.py`（SSOT）→ `.hermes/docker-compose.yml` force-recreate claude-proxy；相關 hermes-setup
---
## Step 1: Detect（偵測漂移）
$$\text{Detect} = \texttt{python3 .hermes/claude-proxy/check-models.py}\;[\text{--probe}] \to \text{exitcode} \in \{0,3,1\}$$

$$\begin{cases}
\text{exit } 0 & \to \text{無漂移} \to \text{Step 5（回報無需更新，結束）} \\
\text{exit } 3 & \to \text{有漂移} \to \text{Step 2} \\
\text{exit } 1 & \to \text{執行錯誤} \to \text{回報 stderr，中止}
\end{cases}$$

$$\text{模式自動選擇}: \exists\,\texttt{ANTHROPIC\_API\_KEY} \to \text{REST diff} \mid \sim \to \text{probe（本地 claude binary 驗證可用性）}$$
## Step 2: Present（顯示 diff）
$$\text{Present} = \text{new\_families（官方有/清單無）} + \text{stale\_families（清單有/官方無）} + \text{probe.unavailable}$$
## Step 3: ConfirmGate（唯一人力介入點）

$$\text{ConfirmGate} = \text{AskUser}(\text{逐項：新增 / 移除 / 不動}) \to (Y) \to \text{Step 4} \mid (N) \to \text{中止}$$

> 新增型號需同時補 `MODEL_MAX_TURNS`（依能力給 turn 上限）與評估是否更動 `DEFAULT_CLAUDE_MODEL`。

## Step 4: Apply（改 SSOT + 重建）

$$\text{Apply} = \text{Edit}(\texttt{server.py}: AVAILABLE\_MODELS \oplus MODEL\_MAX\_TURNS \oplus DEFAULT\_CLAUDE\_MODEL)$$

$$\to \texttt{docker compose -f .hermes/docker-compose.yml up -d --force-recreate claude-proxy}$$

> binary 走 `_resolve_claude_bin` 自動偵測最新版（掛目錄不掛單檔，避 WSL2 inode 失效）；
> 故 binary 升級零改動，本 skill 只動「型號 id 清單」。

## Step 5: Confirm

```
✅ hermes-model-update
Detect: {無漂移 | 已套用 N 項變更}
SSOT:   .hermes/claude-proxy/server.py
{有變更時：列出 AVAILABLE_MODELS 前後 diff + 容器重建結果}
```

---

$$\delta(\text{hermes-model-update}) = \text{Detect（check-models.py，exit 0/3/1）} \to \text{Present（diff）} \to \text{ConfirmGate（唯一人力門）} \to \text{Apply（Edit server.py 三處 + force-recreate claude-proxy）} \to \text{Confirm}$$
