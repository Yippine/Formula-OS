---
name: frappe-mcp-setup
description: "配置 frappe-mcp-server：Claude Code(.mcp.json) 或 Hermes Docker(supergateway+streamableHttp)。禁明文 secret。"
argument-hint: "[--claude | --hermes]"
layer: 3
type: tool
context-cost: light
user-invocable: true
blocked-by: []
blocks: []
references: [frappe-contract]
related: [frappe-api-design, hermes-setup]
scope: domain
domain_tag: frappe
---

# Frappe MCP Setup
## 定義
$$\text{Flag}: \begin{cases} \texttt{--env A} \mid \texttt{--claude} & \to \text{Env A（Claude Code）Steps 1–5} \\ \texttt{--env B} \mid \texttt{--hermes} & \to \text{Env B（Hermes Docker）Steps 1, 3–4, 6–7} \\ \sim\text{flag} & \to \text{詢問使用者選擇} \end{cases}$$
## 規則
$$\text{frappe-mcp-server} = \text{StdioServerTransport only};\quad \text{無 SSE/HTTP 原生支援} \Rightarrow \text{Env B 需 supergateway 橋接}$$
$$\text{DevSkills}(\text{scaffold/deploy/migrate}) \perp \text{RuntimeMCP}(\text{CRUD 業務資料});\quad \text{互補不重疊}$$
$$R_3: \text{secret 只以 } \$\{VAR\} \text{ 引用 .env，.env} \in \text{.gitignore，prod secret 定期 rotate} \;\because\; \text{明文進 .mcp.json／Git 即外洩}（\text{自律}）$$
## 架構
無腳本；Env A＝project root .mcp.json＋frappe-mcp-server；Env B＝.hermes/docker-compose.yml＋supergateway＋hermes-config.yaml
## 流程
## Step 1：安裝 + 選型（雙環境共用）

$$\text{Server} = \begin{cases} \text{Sena-IT/frappe-mcp-server} & \to v16\text{（推薦）} \\ \text{tuanle96/mcp-frappe} & \to v14/v15 \end{cases}$$

> Step 2／6 的啟動指令只適用 `frappe-mcp-server`；選 `tuanle96/mcp-frappe`（v14/v15）時，啟動指令須依該專案 README 改寫（本 skill 未提供）。

$$\text{Env A}: \texttt{npx frappe-mcp-server}（Claude Code spawn，無需全域安裝）$$

$$\text{Env B}: \texttt{node:lts-alpine} + \texttt{npx supergateway}（Docker 容器內自動下載）$$

---

## Step 2：Env A — Config（.mcp.json）

$$\text{Config}: \texttt{.mcp.json}(\text{project root}) \times \{mcpServers.frappe\};\quad \text{env 值依 } R_3$$

> 設定須寫入 project root 的 `.mcp.json`，**不是** `.claude/settings.json`。

```json
{
  "mcpServers": {
    "frappe": {
      "command": "npx",
      "args": ["frappe-mcp-server"],
      "env": {
        "FRAPPE_URL": "${FRAPPE_URL}",
        "FRAPPE_API_KEY": "${FRAPPE_API_KEY}",
        "FRAPPE_API_SECRET": "${FRAPPE_API_SECRET}"
      }
    }
  }
}
```

> `${VAR}` 引用 shell env（需 `~/.bashrc` 以 `set -a; source .env; set +a` 掛載）。

---

## Step 3：.env 律（雙環境共用）

$$\text{Env}: \{FRAPPE\_URL,\;FRAPPE\_API\_KEY,\;FRAPPE\_API\_SECRET\} \subset \texttt{.env}$$

$$\text{FRAPPE\_URL} = \begin{cases} \texttt{http://localhost:\{port\}} & \text{Env A（Shell 行程，宿主機直連）} \\ \texttt{http://host.docker.internal:\{port\}} & \text{Env B（Docker 容器，localhost 指向容器自身）} \end{cases}$$

> ⚠️ Env B 必須改為 `host.docker.internal`，並在 docker-compose service 加 `extra_hosts: ["host.docker.internal:host-gateway"]`。

---

## Step 4：API Key 產生（雙環境共用，User 操作）

$$\text{APIKey}: \texttt{/desk} \to \text{User} \to \text{API Access} \to \text{Generate Keys} \to \{key,\;secret\} \to \texttt{.env};\quad \text{secret 只顯示一次}$$

---

## Step 5：Env A — 驗證（Claude Code）

$$\text{Verify}_A = \text{BashCheck}(\text{auto}) \oplus \text{MCPTest}(\text{新 session})$$

$$\text{BashCheck（自動）}: \begin{cases} \texttt{env | grep FRAPPE} & \Rightarrow \text{三變數均出現} \\ \texttt{curl \$\{FRAPPE\_URL\}} & \Rightarrow 200 \\ \texttt{curl -H "Authorization: token \$\{KEY\}:\$\{SECRET\}" .../frappe.auth.get\_logged\_user} & \Rightarrow \{message:\text{username}\} \end{cases}$$

$$\text{MCPTest（新 session）}: \texttt{.mcp.json} \text{ 變更後必須開新 session} \to \text{呼叫 list\_documents（DocType）}$$

---

## Step 6：Env B — docker-compose service

在 `.hermes/docker-compose.yml` 的 `services:` 加入（hermes service 之前）：

```yaml
frappe-mcp-server:
  image: node:lts-alpine
  container_name: frappe-mcp-server
  restart: unless-stopped
  command: ["npx", "-y", "supergateway", "--stdio", "npx -y frappe-mcp-server",
            "--port", "8094", "--outputTransport", "streamableHttp"]
  env_file:
    - .env
  ports:
    - "8094:8094"
  networks:
    - frappe-mcp
  extra_hosts:
    - "host.docker.internal:host-gateway"
```

$$\text{supergateway}: \text{stdio} \to \text{streamableHttp};\quad \texttt{--outputTransport streamableHttp}\;\text{（非 sse，hermes SDK 不相容 SSE）}$$

> WSL2 注意：檔案修改後 bind-mount inode 失效，必須 `docker compose down && docker compose up -d`，不能用 `docker restart`。

---

## Step 7：Env B — hermes-config.yaml + 驗證

```yaml
mcp_servers:
  frappe:
    transport: http
    url: "http://frappe-mcp-server:8094/mcp"
```

$$\text{transport: http} \neq \text{sse};\quad \text{url path} = \texttt{/mcp}\;(\text{非 /sse})$$

$$\text{Verify}_B = \begin{cases} \texttt{docker ps | grep frappe-mcp-server} & \Rightarrow \text{Up} \\ \texttt{hermes agent: ping} & \Rightarrow \texttt{"pong"} \\ \texttt{hermes agent: list\_documents} & \Rightarrow \text{DocType 清單回傳} \end{cases}$$

---

$$\delta(\text{frappe-mcp-setup}) = \text{Flag}(\texttt{--claude}\mid\texttt{--hermes}\mid\text{ask}) \to \begin{cases} A: \text{Config}(\texttt{.mcp.json}:\${VAR}) \to \text{Env}(\texttt{localhost}) \to \text{APIKey} \to \text{BashCheck} \xrightarrow{\text{new session}} \text{MCPTest} \\ B: \text{Env}(\texttt{host.docker.internal}) \to \text{APIKey} \to \text{Compose}(\text{supergateway:streamableHttp}) \to \text{HermesConfig}(\text{transport:http,/mcp}) \to \text{Verify} \end{cases}$$
