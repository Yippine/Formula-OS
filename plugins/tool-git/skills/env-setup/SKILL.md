---
name: env-setup
description: "初始化或修復 AI Core 環境變數。無 args：互動補齊；有 args（KEY=VALUE）：直接寫入 .env。"
argument-hint: "[KEY=VALUE ...]"
disable-model-invocation: false
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [gitignore-sync]
type: tool
context-cost: light
scope: tool
---

# env-setup（AI Core 環境變數統一管理）
## 定義
$$\text{EnvSetup} = \text{Mode} \to \begin{cases} \sim\!\text{args} & \to \text{Check} \to \text{Report} \to \text{InteractiveFill?} \\ \text{args}(K\!=\!V) & \to \text{DirectWrite} \end{cases} \to \text{Confirm}$$
## 規則
$$R_1:\;\texttt{.env}\;\text{恆 gitignored、只存本機值；}\texttt{.env.example}\;\text{版控、只宣告 KEY 不含值}；∵\;\text{值入版控＝外洩}；\text{自律＋SecretHygiene 三層閘}$$
$$R_2:\;\text{寫入 }K\!=\!V\Rightarrow\texttt{.env.example}\;\text{同步宣告 K；報告只列 KEY 名與狀態，不印值}；∵\;\text{需求可文件化而值不外露}；\text{自律}$$
## 架構
無 scripts／hook；讀寫 `.ai-core/config/.env`（本機）與 `.env.example`（版控），並核對 `.gitignore` managed section；純流程 skill。
## 路徑律

$$\text{ConfigDir} = \texttt{.ai-core/config/}\quad \text{（不存在則自動建立）}$$

$$\text{Files} = \begin{cases}
\texttt{.env.example} & \to \text{版控（文件化需求，無實際值）} \\
\texttt{.env} & \to \text{gitignored（本機實際值）}
\end{cases}$$
## 流程
## Mode A：無 args → Check + InteractiveFill

### Step 1: Check

```bash
# .env.example 宣告的 KEY
grep -E '^[A-Z_]+=' .ai-core/config/.env.example | cut -d= -f1

# .env 中已有值的 KEY（排除空值）
grep -E '^[A-Z_]+=' .ai-core/config/.env | grep -v '=$' | cut -d= -f1
```

$$\text{Missing} = \text{Keys}(\texttt{.env.example}) \setminus \text{Keys}(\texttt{.env（有值）})$$

### Step 2: Report

```
🔍 AI Core Env — {project}

✅ {KEY1}
✅ {KEY2}
⚠️  {KEY3}  ← 未設定（見 .env.example 說明）
```

### Step 3: InteractiveFill（有 Missing 時）

$$\forall k \in \text{Missing} \to \text{輸出用途說明（取 .env.example 上方 \# 註解）} \to \text{提示使用者輸入值} \to \text{append}\;\texttt{K=V} \to \texttt{.env}$$

$$\sim\!\text{Missing} \to \text{「All set ✅」直接結束}$$

## Mode B：有 args（KEY=VALUE ...）→ DirectWrite

$$\forall (K\!=\!V) \in \text{args}:$$

$$\text{.env}: \begin{cases}
\exists\; K & \to \text{原地替換該行} \\
\sim\!\exists\; K & \to \text{append}\; K\!=\!V
\end{cases}$$

$$\text{.env.example}: \begin{cases}
\exists\; K & \to \text{保持（已宣告）} \\
\sim\!\exists\; K & \to \text{append}\; K\!=\;\text{（空值）+ \# 說明 placeholder}
\end{cases}$$

$$\text{.gitignore 確認}: \texttt{.ai-core/config/.env} \in \text{managed section} \lor \text{警告}$$

## Confirm

```
✅ env-setup

Config:  .ai-core/config/
Tracked: .env.example
Local:   .env

{KEY1}  ✅
{KEY2}  ✅  (newly set)
Status:  All set ✅  |  {N} missing ⚠️
```

---

$$\delta(\text{env-setup}) = \begin{cases}
\sim\!\text{args} & \to \text{Check}(\text{Missing}) \to \text{Report} \to \text{InteractiveFill}(\text{Missing}) \to \text{Confirm} \\
\text{args}(K\!=\!V) & \to \text{DirectWrite}(\texttt{.env} + \texttt{.env.example}) \to \text{GitignoreCheck} \to \text{Confirm}
\end{cases}$$
