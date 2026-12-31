# schedule 排程清單格式選型：YAML vs JSON vs TOML

$$\text{結論} = \text{宣告層 YAML（每筆一檔 frontmatter）} \oplus \text{機器狀態層 JSON} \;；\;\text{TOML 不選}$$

**一句話**：YAML 確實是「人手寫排程宣告」的業界主流，維持原決定；但要配三條護欄（字串必加引號、一檔一筆、註解寫正文不寫 frontmatter）。JSON 留給 agent 自己產生、不給人改的狀態（觀測結果、上次執行），這是 Hermes 的做法。日後不會出現「JSON 比較好」的翻案，因為兩者分工不同、各在各的層。

## 1. 業界實例

| 系統 | 排程宣告格式 | 時間欄位 | 證據等級 |
|---|---|---|---|
| GitHub Actions `on.schedule` | YAML | `cron: "15 4,5 * * *"`（POSIX 五欄，範例一律加引號） | 本輪抓取官方文件 docs.github.com（events-that-trigger-workflows） |
| Kubernetes CronJob | YAML 為慣用（API 同時收 JSON） | `spec.schedule: "*/5 * * * *"` | 既有知識，本輪未抓原文 |
| Ansible `cron` 模組 | YAML playbook | 分欄 `minute:`／`hour:` … | 既有知識，本輪未抓原文 |
| systemd timer | INI 單元檔（非 YAML/JSON/TOML） | `OnCalendar=`／`OnUnitActiveSec=` | 本機 `~/.config/systemd/user/aicore-*.timer` 實物 |
| Windows Task Scheduler | XML（`schtasks /query /xml`） | `CalendarTrigger`＋`Repetition` | 本機實查兩個心跳工作 |
| crontab | 每行一筆純文字 | 五欄 | POSIX |
| Hermes Agent（NousResearch） | **JSON** `~/.hermes/cron/jobs.json`，agent 原子寫入 | 支援 cron 字串、間隔、單次延遲、時間戳 | 本輪 WebSearch 摘要（官方 developer-guide cron-internals）；欄位細節未核原始碼 |

觀察：**人手寫的宣告層**（GHA、K8s、Ansible）全是 YAML；**OS 原生層**各用各的（INI／XML／純文字），所以不管選什麼都要翻譯；**agent 自管狀態**（Hermes）用 JSON，因為它是程式讀寫、不給人改。

## 2. 四軸比較

| 軸 | YAML | JSON | TOML |
|---|---|---|---|
| 人手編輯性 | 高（無括號逗號） | 低（引號、逗號、不可尾逗號） | 中高 |
| 註解 | 有 `#`（但 PyYAML 重寫會丟） | **無** | 有 `#`（stdlib 只能讀不能寫） |
| Python 解析器 | PyYAML 6.0.1（本機已裝；全庫 frontmatter 已依賴） | stdlib `json` | stdlib `tomllib`（3.11+）**只讀**，寫入需第三方 |
| 與 AI Core 既有實體一致 | 一致（TASK.md／PROJECT.md 皆 YAML frontmatter） | 部分（TASKLIST.json、VITALS.json 等機器檔） | 無先例 |
| 陷阱 | `*` 開頭＝alias、`yes/no`＝布林、縮排 | 無 | 少 |

TOML 出局的決定性理由：skill 要「寫」登記簿，stdlib 不能寫 TOML，且全庫零先例。JSON 出局（宣告層）的理由：無註解、人手改易壞，業界宣告層無人用。

## 3. 採用 YAML 的三條護欄（寫入 schedule-contract FormatLaw）

1. **字串必加引號**：`cron: "0 */2 * * *"`。腳本寫入時自動加（鍵與 enum 例外）。GHA 官方範例同樣一律加引號。
2. **一檔一筆 frontmatter**，不用單一 `manifest.yaml`：PyYAML 重寫丟註解 → 人手說明一律寫正文、frontmatter 不放註解；一檔一筆也避開多視窗並寫衝突（skills-contract Law 13）、git diff 清楚（格式仍是 YAML，只改成分檔）。
3. **觀測狀態不寫回登記簿**：`sync`／`read --live` 的 OS 實況只輸出（必要時落 JSON），宣告與實況分層，避免「誰才是真相」混淆。

## 4. 來源

- GitHub Actions events（schedule）：https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
- Hermes Agent cron internals：https://hermes-agent.nousresearch.com/docs/developer-guide/cron-internals
- Hermes Agent cron guide：https://hermes-agent.nousresearch.com/docs/guides/automate-with-cron

## 契約補充理由（自 SKILL.md 移入）

- 實體名回收為單數 `schedule`，契約 `schedule-contract`（不可數名詞）。
- 「接受 cron 語法」＝每筆排程的 `cron:` 欄位值用 POSIX 五欄字串（分 時 日 月 週），因為它是全業界通用的時間表示法（GitHub Actions、K8s、crontab、Hermes 皆用）。實體不叫 cron（Linux 專屬詞會誤導 Windows／systemd 也歸它管），但時間表示照用 cron 字串；同步時由腳本翻譯成各平台原生格式。
- 未來 bot 實體（Line／Telegram）建立後：`drives: [bot:{slug}]` 升為雙向（bot 側 `scheduled_by` ← schedule），即「某排程到點發動某 bot」。
- 舊期程登記簿 260101-demo-3d2117 已轉 parent task，與本實體各條目 related 雙向（路徑見 resources/ledgers/cases.ndjson）。
