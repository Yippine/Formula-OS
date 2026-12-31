---
persona: fos
title: "agy-delegate 借鑒出處與授權"
---

# 借鑒出處（第三方內容只當資料，程式為本 skill 自寫）

| 來源 | 授權 | 借了什麼 | 方式 |
|---|---|---|---|
| yuting0624/antigravity-for-claude-code | MIT（Copyright (c) 2026 linyuting） | `agy -p … </dev/null` 非互動呼叫、JSON 信封欄位（status／response／conversation_id／usage／denied_actions）、錯誤字樣分類（quota／rate limit／resource exhausted → 額度；sign in／unauthenticated → 登入）、「判斷與驗證留在 Claude」 | 設計＋錯誤字樣清單（`providers/agy.json` error_patterns） |
| openai/codex-plugin-cc | Apache-2.0 | command → 腳本 → job 檔；status／result／cancel 生命週期 | 設計 |
| antigravity-plugin | MIT | argv 陣列呼叫（不拼 shell 字串）、偵測 OAuth 字樣回報 auth_required | 設計 |
| BeehiveInnovations/pal-mcp-server（clink） | Apache-2.0 | provider 以 JSON 宣告、預設 1800 秒逾時 | 設計（`providers/agy.json`） |
| pingdotgg/t3code | MIT | job 結束四態＋resumable、統一 result.json、續聊需 driver＋帳號＋session 一致、錯誤碼分類、結束碼 0／1／2、任何結束都寫最終狀態 | 設計 |
| delegate-agy | 無 LICENSE | 大 prompt 寫 0600 檔、`--add-dir` | 只借想法，不借程式 |

> MIT 授權條款要求再散布「實質部分」時保留著作權與許可聲明；本 skill 未複製上述 repo 的程式碼本體，僅以本表註明設計出處。日後若直接引入程式片段，須把對應 LICENSE 全文附於本檔。
