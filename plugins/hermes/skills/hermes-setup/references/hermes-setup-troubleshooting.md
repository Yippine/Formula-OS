---
title: "Hermes Setup 常見錯誤排查"
created: 2026-05-19
type: troubleshooting
---

# Hermes Setup 常見錯誤排查

| 症狀 | 原因 | 修復 |
|---|---|---|
| `Refusing to start: API_SERVER_KEY is a placeholder` | KEY 太簡單被 hermes 拒絕 | `openssl rand -hex 32` 重新生成後寫入 .env，`docker compose down && up -d` |
| `curl:8642 connection refused` | `API_SERVER_HOST=127.0.0.1`（loopback，容器間不通） | 確認 .env 有 `API_SERVER_HOST=0.0.0.0` |
| OpenWebUI 401 Unauthorized | `WEBUI_SECRET_KEY` 改變，舊 session token 失效 | 重新登入即可；key 固定後不再發生 |
| OpenWebUI 回應為 JSON tool call | hermes memory/skill_view tool 輸出未過濾 | hermes-config.yaml 加 `platform_toolsets.api_server`（排除 memory/session_search）或換較強模型（gemma-4-31b-it）|
| `docker exec hermes hermes model` 無輸出 | hermes model 需要 TTY | 改用 `docker exec -it hermes bash` 後再執行 |
| `hermes tools disable` OSError 16 | bind mount 不支援 atomic rename | 直接在 host 編輯 `hermes-config.yaml` 加 `platform_toolsets:` 區段 |
