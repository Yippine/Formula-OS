---
title: "夢境（睡眠整理）規格白話版：只新增不改舊、產物分層、五章日記模板"
domain: work
tags: ["plain", "dream", "heartbeat", "ai-core-dream"]
status: published
created: "2026-10-19T18:47:55+08:00"
kind: plain
author: "text-to-plain（Low Model）"
audience: user
source: [".claude/skills/ai-core-dream/references/dream.formula.md"]
---

## 一句話
**夢境＝背景自動跑的「睡眠整理」：它只整理、不對外、不續環，每個睡眠日（以清晨 06:35 為日界）最多一次；規格定下五條不變式、五層產物、一份五章節的夢境日記模板，並用程式（不靠 LLM）代記留痕。** 這份規格檔是 `ai-core-dream` skill 的單一正本（SSOT），改它等於改契約，須你裁決。

## Q1｜夢境是什麼身分
夢境是**背景整理者**，不是前景的本尊：只整理、不對外、不續環，同一天內零產出不計次數，一天最多睡一次。

## Q2｜五條不變式（鐵則）
| 名稱 | 白話 | 業界對照 |
|---|---|---|
| AddOnlyLaw（只增不改） | 夢境只能**新增**（新記憶檔／帳本追加／夢境 md）；要改寫或封存既有記憶，只能列在「需要你」等你批准，不自己動手 | Hermes 無人值守只放 add；mem0 退役了 LLM 刪改 |
| DiaryNotSourceLaw（日記不當記憶來源） | 夢境 md 是給人讀的日記與異動清單，**不是**記憶晉升的來源；晉升只認 memory 檔本體 | OpenClaw 的 DREAMS.md ≠ MEMORY.md 來源 |
| SelfExcludeLaw（不拿自己當證據） | 背景 session（睡眠／心跳／排程）的輪次，不能成為反思或歸類的證據 | OpenClaw 排除 cron／heartbeat／subagent |
| AbsoluteDateLaw（絕對日期） | 產出一律寫 `YYYY-MM-DD`，禁止「今天／最近／上週」 | Letta、Claude Code autoDream、mem0 |
| MechanicalTraceLaw（機械留痕） | LLM 只寫內容；留痕（`dream_patrol`）與心情行（`mood-log`）由 `dream_record.py ingest` 代記（10/19 08:53 實測 LLM 漏記兩項） | — |

## Q3｜產物分五層（誰寫、給誰看）
| 層 | 檔案 | 寫者 | 讀者 | 內容 |
|---|---|---|---|---|
| 夢境 md | `.ai-core/self/dreams/{yyMMdd}.md` | LLM（睡眠中，每夜一份） | 使用者（經摘要）＋下次前景 | 日記／記憶異動／洞見／缺口歸類／需要你 |
| 記憶本體 | `.ai-core/memory/{yyMMdd}/*.md` | LLM（反思洞見） | 檢索、晉升 | 洞見本體 |
| 機械產物 | `decay-report.md`、`capability-gaps.jsonl`、`consolidate-tiers.json` | python（零 LLM） | 摘要、vitals | 衰減／晉升候選、缺口帳本 |
| 留痕 | `heartbeat.log`、`mood-log.jsonl` | `dream_record.py` | gate、事後驗證 | 執行狀態、心情 |
| 昨夜摘要 | `.ai-core/self/digest/{yyMMdd}.md` | `night_digest.py`（零 LLM） | 使用者（開場顯示一次） | 心跳＋夢境節錄＋新記憶＋衰減＋停滯＋待裁 |

**邊界**：夢境 md 只放「只有 LLM 才寫得出」的內容；能用程式算的（次數、痛覺、停滯、待裁）一律歸摘要，不進夢境 md——防重複、防 LLM 編數字。

## Q4｜夢境 md 的五章節模板
檔頭欄位（全部必填）：`date`（絕對日期）、`mood_label`（一字心境，如喜／平／惡／憂）、`mood_one_liner`（一句當下心境，當場生成，禁模板句）、`consolidate`（ran／skipped）、`reflection`（ran／skipped／due_no_insight）。

內文五章：
1. **夢境日記**：第一人稱 80–180 字，寫昨夜整理了什麼、哪裡卡住、感覺如何；只寫事實與感受，不寫指令。
2. **記憶異動**：「新增」列新 memory 檔的完整絕對路徑＋一句內容；「待你批」列要改寫／封存的既有記憶路徑＋理由（夢境不自行執行）；沒有就寫「- 無」。
3. **洞見**：每條「洞見一句 → memory 檔完整絕對路徑」；沒反思就寫「- 本夜未反思（原因）」。
4. **缺口歸類**：「gap key ×累計次數 — 一句」，達到推薦門檻的標「達門檻」；沒有寫「- 無」。
5. **需要你**：前景要處理的事，一句白話＋為什麼；沒有寫「- 無」。

**驗證**：必填欄位齊、五章節齊、日記長度 40–400 字元才算 `template_ok`；缺項**不阻斷收錄**，但會記入 `dream_patrol.problems` 並顯示在摘要。

## Q5｜流程鏈（睡眠怎麼跑）
`pulse（零 LLM）→ Gate（到期且未達上限）→ LockCheck（沒人持鎖）→ claude -p（原生路徑）→ 鞏固 → 反思 → 缺口歸併 → 寫夢境 md（以上為 LLM 內容段）→ Ingest（程式代記）→ PostVerify（驗證）→ 摘要重產 → pulse`

斷在哪裡怎麼處理：
| 斷點 | 處置 |
|---|---|
| Gate 不過 | 記 `sleep_skip`，摘要註明原因 |
| `claude -p` 非 0 退出 | 記 `fire_no_trace`，**不佔每日上限** |
| 沒寫出夢境 md | Ingest 記 `no_dream`；PostVerify 仍可靠 memory 檔通過 |
| PostVerify 不過 | 記 `fire_no_trace`，不重產摘要 |

**錨點**：06:35 先產一份摘要；之後若有有效睡眠，用 `--source sleep` 重產，沿用同日窗口起點，開場再顯示一次。

## Q6｜投資優先序（Pareto）
1. **睡得成**：`claude -p` 路徑可靠、零產出不佔上限——不睡一切為零。
2. **看得見**：夢境 md＋摘要節錄＋「需要你」——你感受效益的唯一出口。
3. **改得安全**：只增不改＋待批——無人值守寫入的唯一護欄。
4. **暫不做**：OpenClaw 六訊號加權晉升分數（交 I11 評分器地基）、向量去重、Light／REM／Deep 三段拆分（單輪已涵蓋，拆了沒增益）。

## Q7｜與既有契約的關係
觸發、上限、事後驗證仍照 `ai-core-dream` SKILL 的「觸發律」不變；洞見規程仍照 `memory-create` 的「Reflection 洞見律」不變；摘要欄位以 `night_digest.py` 為實作正本，本檔只規定「夢境」段的來源與邊界。

## 📌 要你做
1. 若夢境模板（五章）沒意見，不用回；10/20 09:00 後心跳端會驗證實際睡眠有沒有產出。
