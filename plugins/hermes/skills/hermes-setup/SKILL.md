---
name: hermes-setup
description: "部署 Hermes Agent（--mode pc|server，預設 pc）：config.yaml + SOUL.md + Docker Compose + API Server + OpenWebUI 整合"
layer: 5
blocked-by: []
blocks: []
references: [hermes-setup-troubleshooting]
related: [frappe-mcp-setup]
type: tool
context-cost: heavy
user-invocable: true
scope: domain
domain_tag: hermes
---

# hermes-setup
## 定義
$$\delta(\text{hermes-setup}) = \text{Parse}(S2) \to \text{Gate}(S1) \to \text{Dir}(S3) \to \text{Network+Pull}(S4) \to \text{Config}(S5) \to \text{Soul}(S6) \to \text{Compose}(S7) \to \text{Env}(S8) \to \text{Up}(S9) \to \text{Validate}(S10{:}8642)$$
## 規則
$$R_1:\;\text{hermes 只讀 HERMES\_HOME/config.yaml，所有設定須寫在 hermes-config.yaml}\;\text{∵ /app/core/.hermes/ 下的檔案 hermes 不讀｜執 自律}$$
$$R_2:\;\text{冪等：已存在 hermes-config.yaml 則 skip，僅 --force 覆寫}\;\text{∵ 避免蓋掉使用者調整｜執 S2 旗標判斷}$$
$$R_3:\;\text{.env 已存在的 key 不覆蓋，且不寫入 GEMINI\_API\_KEY}\;\text{∵ 金鑰屬使用者，GeminiBan｜執 S8}$$
$$R_4:\;\text{前置 Gate 不過即 ABORT（Docker in PATH；server 模式另需 frappe-mcp 網路）}\;\text{∵ 缺依賴硬跑只會半成品｜執 S1}$$
$$R_5:\;\text{驗收以 API Server:8642 health 與 models 為準；遇錯須先查 troubleshooting 參考}\;\text{∵ OpenWebUI 串接點是 8642｜執 S10}$$
---
## 架構概念（先讀，勿跳過）
$$\text{hermes gateway run} \Rightarrow \begin{cases} \text{Messaging Gateway} & \text{Telegram/Discord 等（port 11434）} \\ \textbf{API Server:8642} & \textbf{OpenAI-compatible，OpenWebUI 串接點} \end{cases}$$

$$\text{HERMES\_HOME} = \texttt{/opt/data} \Rightarrow \text{唯一 config} = \texttt{/opt/data/config.yaml} \xleftarrow{\text{mount}} \texttt{.hermes/hermes-config.yaml}$$

$$\text{FileLayout} = \begin{cases}
\texttt{hermes-config.yaml} & \text{完整設定（model + skills + toolsets + terminal + security）} \\
\texttt{SOUL.md} & \text{Persona + KC 路徑上下文（每訊息即時載入，免 restart）} \\
\texttt{docker-compose.yml} & \text{容器編排} \\
\texttt{.env} & \text{API Keys + ports（git 忽略）}
\end{cases}$$

`/app/core/.hermes/` 非 HERMES_HOME（R₁）；`hermes-config.yaml` 掛載至 `/opt/data/config.yaml`。

---
## 流程
> 執行順序：S2 旗標解析 → S1 → S3–S10。各段 bash 併在**同一個 shell** 一次跑完（變數跨段沿用；S3 的 `trap` 在 shell 結束時刪除 dry-run 暫存目錄）。

## S1：Precondition Gate
$$\text{Gate}_1(pc): \text{Docker} \in \text{PATH} \Rightarrow \text{proceed} \mid \text{ABORT}$$

$$\text{Gate}_1(server): \text{Docker} \in \text{PATH} \;\land\; \text{frappe-mcp network} \in \text{docker networks} \Rightarrow \text{proceed} \mid \text{ABORT}$$

```bash
docker --version || { echo "❌ Docker 未安裝"; exit 1; }
if [ "$MODE" = "server" ]; then
  docker network ls | grep frappe-mcp || { echo "❌ server 模式需要 frappe-mcp 網路"; exit 1; }
fi
```

---
## S2：FlagParse
| 旗標 | 必填 | 說明 |
|------|------|------|
| `--mode=pc\|server` | ❌ | 部署模式，預設 `pc` |
| `--force` | ❌ | 強制覆寫既有 config 檔案 |
| `--dry-run` | ❌ | 寫到暫存目錄並顯示內容（.env 只列變數名）；不動 `.hermes/`、不拉映像、不啟動 |

```bash
MODE="pc"; FORCE=false; DRY_RUN=false
for arg in "$@"; do
  case $arg in
    --mode=*) MODE="${arg#*=}" ;;
    --force) FORCE=true ;;
    --dry-run) DRY_RUN=true ;;
    *) echo "❌ 不認得的參數：$arg（模式寫 --mode=server）"; exit 1 ;;
  esac
done
[[ "$MODE" != "pc" && "$MODE" != "server" ]] && { echo "❌ --mode 必須為 pc 或 server"; exit 1; }
```

---

## S3：AI_CORE_DIR 取得

```bash
if [ -z "$AI_CORE_DIR" ]; then
  read -rp "請輸入 AI_CORE_DIR 路徑: " AI_CORE_DIR
fi
[ ! -d "$AI_CORE_DIR/.claude/skills" ] && { echo "❌ 找不到 .claude/skills/"; exit 1; }
OUT="$AI_CORE_DIR/.hermes"
[ "$DRY_RUN" = true ] && OUT=$(mktemp -d) && trap 'rm -rf "$OUT"' EXIT
mkdir -p "$OUT"
echo "✅ AI_CORE_DIR=$AI_CORE_DIR"
```

---

## S4：Network + DockerPull

```bash
if [ "$DRY_RUN" = false ]; then
  docker network ls | grep -q frappe-mcp || docker network create frappe-mcp
  docker pull nousresearch/hermes-agent:latest
  docker pull ghcr.io/open-webui/open-webui:latest
fi
```

---

## S5：hermes-config.yaml 寫入（完整設定）

$$\text{GradeA-四要件} = \text{external\_dirs} \;\land\; \text{platform\_toolsets.skills} \;\land\; \text{terminal.cwd=/app/core} \;\land\; \text{SOUL.md（S6）}$$

```bash
CONFIG_PATH="$OUT/hermes-config.yaml"
if [ -f "$CONFIG_PATH" ] && [ "$FORCE" = false ]; then
  echo "⏭ hermes-config.yaml 已存在，跳過（--force 覆寫）"
else
  cat > "$CONFIG_PATH" << 'EOF'
model:
  default: "deepseek/deepseek-chat-v3-0324"
  provider: "openrouter"
execution:
  backend: docker
skills:
  external_dirs:
    - /app/core/.claude/skills
terminal:
  cwd: /app/core
platform_toolsets:
  api_server:
    - browser
    - code_execution
    - cronjob
    - delegation
    - file
    - image_gen
    - skills
    - terminal
    - todo
    - vision
    - web
security:
  approval_mode: smart
mcp_servers:
  frappe:
    transport: http
    url: "http://frappe-mcp-server:8094/mcp"
EOF
  [ "$MODE" = server ] && sed -i 's/approval_mode: smart/approval_mode: manual/' "$CONFIG_PATH"
  echo "✅ hermes-config.yaml 寫入完成"
fi
```

> server 模式：`approval_mode: manual`
>
> **frappe-mcp-server**：`transport: http`（非 sse）+ `url` path = `/mcp`（非 `/sse`）。frappe-mcp-server 是純 stdio，需 supergateway 橋接為 streamableHttp，hermes SDK 使用 http transport。

**Provider 推薦（2026-05-19 實測，依可靠性排序）**：

| Provider | 模型 | 費用 | function calling | 備註 |
|---|---|---|---|---|
| `openrouter` + `minimax/minimax-m2.7` | ✅ | 💰 付費 | ✅ 穩定 | **目前最佳選項** |
| `openrouter` + `deepseek/deepseek-chat-v3-0324` | ✅ | 💰 付費 | ✅ 穩定 | `:free` 已下架 |
| ~~`gemini` + `gemini-2.5-flash`~~ | ⛔ | ⛔ 禁用 | — | **GeminiBan**：GEMINI_API_KEY 已綁計費，禁止設定、禁止使用；恢復須使用者明確親口同意 |
| `nvidia` + NVIDIA NIM 系列 | ✅ | ✅ 月額度 | ⚠️ 格式不穩 | Maverick/Llama 3.3 有 function calling 格式問題 |
| `groq` | ❌ LLM 不支援 | — | — | 僅 Whisper STT |

> ⚠️ 模型選擇關鍵：必須支援 OpenAI function calling 格式（structured `tool_calls`），否則 hermes agentic loop 斷裂，工具呼叫以純文字 JSON 漏出。

---

## S6：SOUL.md 寫入（Persona + KC 路徑上下文）

```bash
SOUL_PATH="$OUT/SOUL.md"
if [ -f "$SOUL_PATH" ] && [ "$FORCE" = false ]; then
  echo "⏭ SOUL.md 已存在，跳過"
else
  cat > "$SOUL_PATH" << 'EOF'
# Hermes × AI Core

你是 Hermes AI 助理，整合了 AI Core 知識管理系統（Castle 中心端）。
你的語言預設為繁體中文。回答簡潔、直接，不需要多餘的禮貌語。

## AI Core 路徑上下文

AI Core 根目錄位於 `/app/core`（即 Castle 中心端）。

| 資料類型 | 路徑 |
|---------|------|
| 筆記 | `/app/core/.ai-core/notes/` |
| 記憶 | `/app/core/.ai-core/memory/` |
| 任務 | `/app/core/.ai-core/tasks/` |
| 事件 | `/app/core/.ai-core/events/` |
| 專案 | `/app/core/.ai-core/projects/` |
| Schedules | `/app/core/.ai-core/schedule/` |
| Skills | `/app/core/.claude/skills/` |

執行 AI Core skills 時，所有相對路徑（如 `.ai-core/notes/`）一律解析為對應的絕對路徑。

## AI Core Skill 執行協議

當使用者要求執行任何 AI Core skill（如 `/memory-create`、`/task-read`、`/note-sort` 等），**必須**遵循以下流程：

1. 呼叫 `skill_view` 工具，傳入 skill 名稱，取得完整的 SKILL.md 內容
2. 閱讀 SKILL.md 中的 Steps / Formula，理解每個步驟要做什麼
3. 使用 `terminal`、`read_file`、`write_file` 等可用工具，逐步實際執行
4. **禁止「描述步驟但不執行」**——使用者說「Y」或「執行」就代表授權，立刻用工具操作

**重要**：使用者輸入 `/skill-name` 或「使用 skill-name」，不是在呼叫工具，是在指定要執行的 AI Core skill。必須先用 `skill_view` 取得內容，才能執行。

範例 1：使用者說「用 task-read 查看 260101-demo-4eefdc」
- ✅ 正確：`skill_view("task-read")` → 讀 SKILL.md → `terminal` → 輸出結果
- ❌ 錯誤：說「您可以透過以下步驟...」然後停止

範例 2：使用者說「使用 /memory-create 建立記憶」
- ✅ 正確：`skill_view("memory-create")` → 讀 SKILL.md 每個步驟 → 用 `write_file`/`read_file` 按格式執行
- ❌ 錯誤：嘗試呼叫 `memory_create` 工具（該工具不存在，skill 不是工具）
- ❌ 錯誤：直接用 `write_file` 寫一個空白 .md（沒有讀 skill 就不知道正確格式）

## Grade D Skills（不支援）

以下功能依賴 Claude Code 專屬環境，請告知使用者改用電腦端 Claude Code：
update-config · keybindings-help · init · review · security-review ·
session-current · session-find · native-to-memory · fewer-permission-prompts ·
loop · schedule · claude-api · gh-repo-create · chat-update · chat-link ·
chat-sort · note-to-notebooklm · project-code-link · statusline-setup
EOF
  echo "✅ SOUL.md 寫入完成"
fi
```

---

## S7：docker-compose.yml 寫入（`$OUT/docker-compose.yml`）

先寫 pc 模式內容；server 模式再用本節末段指令改寫。

```bash
COMPOSE_PATH="$OUT/docker-compose.yml"; COMPOSE_WRITE=true
[ -f "$COMPOSE_PATH" ] && [ "$FORCE" = false ] && COMPOSE_WRITE=false && echo "⏭ docker-compose.yml 已存在，跳過（--force 覆寫）"
[ "$COMPOSE_WRITE" = true ] && cat > "$COMPOSE_PATH" << 'EOF'
services:
  frappe-mcp-server:
    image: node:lts-alpine
    container_name: frappe-mcp-server
    restart: unless-stopped
    command: ["npx", "-y", "supergateway", "--stdio", "npx -y frappe-mcp-server", "--port", "8094", "--outputTransport", "streamableHttp"]
    env_file:
      - .env
    ports:
      - "8094:8094"
    networks:
      - frappe-mcp
    extra_hosts:
      - "host.docker.internal:host-gateway"

  hermes:
    image: nousresearch/hermes-agent:latest
    container_name: hermes
    restart: unless-stopped
    command: ["hermes", "gateway", "run", "--accept-hooks"]
    volumes:
      - ${AI_CORE_DIR}:/app/core
      - hermes-config:/root/.hermes
      - ./hermes-config.yaml:/opt/data/config.yaml
      - ./SOUL.md:/opt/data/SOUL.md
    environment:
      - GROQ_API_KEY=${GROQ_API_KEY}
      - NVIDIA_API_KEY=${NVIDIA_API_KEY}
      - OPENROUTER_API_KEY=${OPENROUTER_API_KEY}
      # ⛔ GeminiBan（261008）：禁止反註解，Gemini API 不得使用
      # - GEMINI_API_KEY=${GEMINI_API_KEY}
      - FRAPPE_MCP_PORT=${FRAPPE_MCP_PORT}
      - HERMES_ACCEPT_HOOKS=1
      - API_SERVER_ENABLED=${API_SERVER_ENABLED}
      - API_SERVER_KEY=${API_SERVER_KEY}
      - API_SERVER_PORT=${API_SERVER_PORT}
      - API_SERVER_HOST=${API_SERVER_HOST}
    ports:
      - "11435:11434"
      - "8642:8642"
    networks:
      - frappe-mcp
    depends_on:
      - frappe-mcp-server

  openwebui:
    image: ghcr.io/open-webui/open-webui:latest
    container_name: openwebui
    restart: unless-stopped
    ports:
      - "3006:8080"
    volumes:
      - open-webui:/app/backend/data
    environment:
      - WEBUI_AUTH=true
      - WEBUI_SECRET_KEY=${WEBUI_SECRET_KEY}
      - OPENAI_API_BASE_URL=http://hermes:8642/v1
      - OPENAI_API_KEY=${API_SERVER_KEY}
      - ENABLE_OLLAMA_API=false
    depends_on:
      - hermes
    networks:
      - frappe-mcp

networks:
  frappe-mcp:
    external: true

volumes:
  hermes-config:
  open-webui:
EOF
```

### docker-compose.yml（server 模式）

上述 pc 模式基礎上加入安全強化：hermes service 加 `cap_drop`、`pids_limit`、`security_opt`，移除 `ports`（server 模式透過 Reverse Proxy 訪問，主機上 `localhost:8642` 不通，S10 改從容器網路內驗）。

```bash
[ "$MODE" = "server" ] && [ "$COMPOSE_WRITE" = true ] && sed -i '/^  hermes:$/,/^  openwebui:$/{
  /^    ports:$/,/"8642:8642"$/d
  s/^    depends_on:$/    cap_drop:\n      - ALL\n    pids_limit: 256\n    security_opt:\n      - no-new-privileges:true\n&/
}' "$COMPOSE_PATH"
```

---

## S8：.env 設定

$$\text{API\_SERVER\_KEY 與 WEBUI\_SECRET\_KEY 必須為真實 hex（非 placeholder），否則 hermes 拒絕啟動}$$

```bash
ENV_FILE="$OUT/.env"
API_KEY=$(openssl rand -hex 32)
WEBUI_KEY=$(openssl rand -hex 32)

# 寫入（已存在的 key 不覆蓋）
grep -q "AI_CORE_DIR" "$ENV_FILE" 2>/dev/null     || echo "AI_CORE_DIR=$AI_CORE_DIR"           >> "$ENV_FILE"
grep -q "FRAPPE_MCP_PORT" "$ENV_FILE" 2>/dev/null  || echo "FRAPPE_MCP_PORT=8094"               >> "$ENV_FILE"
grep -q "NVIDIA_API_KEY" "$ENV_FILE" 2>/dev/null   || echo "NVIDIA_API_KEY="                    >> "$ENV_FILE"
grep -q "OPENROUTER_API_KEY" "$ENV_FILE" 2>/dev/null || echo "OPENROUTER_API_KEY="              >> "$ENV_FILE"
# ⛔ GeminiBan（261008）：不再寫入 GEMINI_API_KEY，禁止反註解
# grep -q "GEMINI_API_KEY" "$ENV_FILE" 2>/dev/null   || echo "GEMINI_API_KEY="                    >> "$ENV_FILE"
grep -q "GROQ_API_KEY" "$ENV_FILE" 2>/dev/null     || echo "GROQ_API_KEY="                      >> "$ENV_FILE"
grep -q "API_SERVER_ENABLED" "$ENV_FILE" 2>/dev/null || echo "API_SERVER_ENABLED=true"          >> "$ENV_FILE"
grep -q "API_SERVER_KEY" "$ENV_FILE" 2>/dev/null   || echo "API_SERVER_KEY=$API_KEY"            >> "$ENV_FILE"
grep -q "API_SERVER_PORT" "$ENV_FILE" 2>/dev/null  || echo "API_SERVER_PORT=8642"               >> "$ENV_FILE"
grep -q "API_SERVER_HOST" "$ENV_FILE" 2>/dev/null  || echo "API_SERVER_HOST=0.0.0.0"            >> "$ENV_FILE"
grep -q "WEBUI_SECRET_KEY" "$ENV_FILE" 2>/dev/null || echo "WEBUI_SECRET_KEY=$WEBUI_KEY"        >> "$ENV_FILE"
grep -q "FRAPPE_URL" "$ENV_FILE" 2>/dev/null       || echo "FRAPPE_URL=http://host.docker.internal:8086" >> "$ENV_FILE"
grep -q "FRAPPE_API_KEY" "$ENV_FILE" 2>/dev/null    || echo "FRAPPE_API_KEY="                            >> "$ENV_FILE"
grep -q "FRAPPE_API_SECRET" "$ENV_FILE" 2>/dev/null || echo "FRAPPE_API_SECRET="                         >> "$ENV_FILE"

[ "$DRY_RUN" = true ] || grep -q "\.env" "$AI_CORE_DIR/.gitignore" 2>/dev/null || echo ".env" >> "$AI_CORE_DIR/.gitignore"
if [ "$DRY_RUN" = true ]; then
  echo "✅ [dry-run] .env 只寫到暫存目錄（結束即刪）"
else
  echo "✅ .env 建立完成，請填入 API Keys：$ENV_FILE"
fi
```

---

## S9：docker compose up

```bash
cd "$OUT"
if [ "$DRY_RUN" = true ]; then
  echo "=== [dry-run] hermes-config.yaml ===" && cat hermes-config.yaml
  echo "=== [dry-run] SOUL.md ===" && cat SOUL.md
  echo "=== [dry-run] docker-compose.yml ===" && cat docker-compose.yml
  echo "=== [dry-run] .env（只列變數名）===" && cut -d= -f1 .env
else
  docker compose down && docker compose up -d
fi
```

---

## S10：Validation

$$\text{Validate} = \text{docker ps}(\text{Up}) \;\land\; \text{curl /health}(\text{ok}) \;\land\; \text{curl /v1/models}(\text{hermes-agent}) \Rightarrow \text{PASS}$$

```bash
[ "$DRY_RUN" = true ] && exit 0   # dry-run 沒啟動容器，不驗收
sleep 8
docker ps --filter "name=hermes" --filter "name=openwebui" \
  --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# API Server health（關鍵驗證）；server 模式沒有對主機開 port，改在 openwebui 容器內打 hermes:8642
if [ "$MODE" = "server" ]; then
  api_curl() { docker exec openwebui curl "$@"; }; API_BASE=http://hermes:8642
else
  api_curl() { curl "$@"; }; API_BASE=http://localhost:8642
fi
api_curl -sf "$API_BASE/health" \
  && echo "✅ hermes API server:8642 OK" \
  || { echo "❌ API server 未啟動"; docker logs hermes --tail 20; }

# 取得 API_SERVER_KEY 並驗 models
API_KEY=$(grep API_SERVER_KEY "$AI_CORE_DIR/.hermes/.env" | cut -d= -f2)
api_curl -s "$API_BASE/v1/models" \
  -H "Authorization: Bearer $API_KEY" | python3 -c "import sys,json; d=json.load(sys.stdin); print([m['id'] for m in d.get('data',[])])"

# OpenWebUI
curl -sf http://localhost:3006 -o /dev/null \
  && echo "✅ OpenWebUI:3006 OK" \
  || echo "⚠️ OpenWebUI 仍在暖機，約 30s 後再確認"
```

> ⚠️ 遇到錯誤時，**MUST** 查閱 `references/hermes-setup-troubleshooting.md`（涵蓋 API_SERVER_KEY 拒絕、port 8642 refused、OpenWebUI 401、JSON tool call 漏出、bind mount OSError 6 種失敗模式）。

---

## Port 清單

| Port | 用途 | 需對外開放 |
|---|---|---|
| **3006** | OpenWebUI 介面 | ✅ |
| **8642** | hermes API Server（OpenAI-compatible） | pc ✅；server ❌（走 Reverse Proxy） |
| **11435** | hermes Messaging Gateway（Telegram/Discord） | ❌ 非必要 |
| **8094** | frappe-mcp-server streamableHttp endpoint | ❌ 僅容器內部 |
