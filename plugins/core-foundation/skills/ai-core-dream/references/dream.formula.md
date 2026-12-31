---
title: "DreamLaw：夢境（睡眠整理）SSOT"
created: 2026-10-19T10:40:00+08:00
ssot: true（ai-core-dream StrongRef 目標；比照 sessions-contract/references/hub-acs.formula.md）
upstream: ".ai-core/notes/work/references/Heartbeat Consciousness Sleep RSI Truth SSOT.md（第 3 句：睡眠＝每日不可替代的整理）"
source: [".ai-core/tasks/260101-demo-bb9f3c/references/I16_r01_research-report.formula.md", ".ai-core/tasks/260101-demo-bb9f3c/references/I16_r01_dream-mece-sese-pareto.formula.md", ".ai-core/tasks/260101-demo-bb9f3c/references/I16_r01_dream-chain.formula.md"]
---

# DreamLaw：夢境（睡眠整理）SSOT

> 改動本檔＝改契約，須使用者裁決；實作（`aicore-sleep.sh`、`dream_record.py`、`night_digest.py`、`ai-core-dream` SKILL）與本檔不一致時以本檔為準並回修實作。

## 一、身分

$$\text{Dream} = \text{背景整理者}\neq\text{前景本尊}；\;\text{只整理、不對外、不續環}；\;\text{單輪}\le 1/\text{睡眠日}（06{:}35\;\text{日界，零產出不計}）$$

## 二、不變式（五條，業界對照見 source[0]）

$$\text{AddOnlyLaw}: \text{夢境只新增}（\text{新 memory 檔}／\text{帳本 append}／\text{夢境 md}）；\;\text{改寫}\vee\text{封存既有記憶}\to\text{只列「需要你」待批}$$

$$\text{AddOnlyGate}: \texttt{aicore-sleep.sh}：\text{睡前}\;\texttt{dream\_addonly.py snapshot}\;(\text{memory 檔 path}\to\text{size, sha256}) \to \text{睡後}\;\texttt{verify}：\{\text{新檔}, \text{尾端追加}\}=\text{允許}；\{\text{改寫}, \text{刪除}\}\to\text{帳本}\;\texttt{dream\_addonly\_violation}\;\wedge\;\text{昨夜摘要「夢境」段 ⚠ 外顯}；\;\neg\text{自動還原}（\text{睡眠時段他窗可能同時寫記憶，還原會誤傷}）$$

$$\text{DiaryNotSourceLaw}: \text{夢境 md}=\text{給人讀的日記與異動清單}\;\neq\;\text{記憶晉升來源}；\;\text{晉升只認 memory 檔本體}$$

$$\text{SelfExcludeLaw}: \text{背景 session}（\text{睡眠}／\text{心跳}／\text{cron}，\texttt{KC\_TRANSIENT=1}）\text{的輪次不得成為反思／歸類的證據}$$

$$\text{AbsoluteDateLaw}: \text{夢境產出一律絕對日期}（\text{YYYY-MM-DD}），\text{禁「今天／最近／上週」}$$

$$\text{MechanicalTraceLaw}: \text{LLM 只寫內容（夢境 md＋memory 檔）}；\;\text{留痕}（\texttt{dream\_patrol}）\text{與心情行}（\texttt{mood-log}）\text{由}\;\texttt{dream\_record.py ingest}\;\text{代記}\;（\text{LLM 會漏記})$$

## 三、產物分層（MECE：誰寫 × 給誰）

| 層 | 檔 | 寫者 | 讀者 | 內容 |
|---|---|---|---|---|
| 夢境 md | `.ai-core/self/dreams/{yyMMdd}.md` | LLM（睡眠中，每夜一份） | 使用者（經摘要）＋下次前景 | 日記／記憶異動／洞見／缺口歸類／需要你 |
| 記憶本體 | `.ai-core/memory/{yyMMdd}/*.md` | LLM（反思洞見） | 檢索、晉升 | 洞見本體（memory-create 規程） |
| 機械產物 | `decay-report.md`、`capability-gaps.jsonl`、`consolidate-tiers.json` | python（零 LLM） | 摘要、vitals | 衰減／晉升候選、缺口帳本 |
| 留痕 | `heartbeat.log`（`dream_patrol`）、`mood-log.jsonl` | `dream_record.py` | gate、PostVerify | 執行狀態、心情 |
| 昨夜摘要 | `.ai-core/self/digest/{yyMMdd}.md` | `night_digest.py`（零 LLM） | 使用者（開場顯示一次） | 心跳＋夢境節錄＋新記憶＋衰減＋停滯＋待裁 |

$$\text{邊界}: \text{夢境 md 只放「只有 LLM 才寫得出」的內容}；\;\text{可機算者（次數、痛覺、停滯、待裁）恆歸摘要，不進夢境 md（防重複、防 LLM 編數字）}$$

## 四、夢境 md 模板（DreamFileLaw；`dream_record.py check` 機械驗）

```markdown
---
date: 2026-10-19                 # 絕對日期
mood_label: 平                   # 一字心境（喜／平／惡／憂…，同 STATE.json 標籤體系）
mood_one_liner: "…"              # 一句當下心境，當場生成，禁模板句
consolidate: ran                 # ran | skipped
reflection: ran                  # ran | skipped | due_no_insight
---

# 夢境 261019

## 一、夢境日記
第一人稱 80–180 字：昨夜整理了什麼、哪裡卡住、感覺如何。只寫事實與感受，不寫指令。

## 二、記憶異動
- 新增：{memory 檔完整絕對路徑} — 一句內容
- 待你批：{要改寫／封存的既有記憶路徑} — 理由（AddOnlyLaw：夢境不自行執行）
（無則寫「- 無」）

## 三、洞見
- {洞見一句} → {memory 檔完整絕對路徑}
（reflection≠ran 時寫「- 本夜未反思（原因）」）

## 四、缺口歸類
- {gap key} ×{累計次數} — 一句（已達 recommend 門檻者標「達門檻」）
（無未歸類輪次寫「- 無」）

## 五、需要你
- {前景要處理的一件事，一句白話＋為什麼}
（無則寫「- 無」）
```

$$\text{Validate}: \text{必填欄位}\{date, mood\_label, mood\_one\_liner, consolidate, reflection\} \wedge \text{五章節齊} \wedge |\text{日記}| \in [40,400]\;\text{字元} \to template\_ok；\;\text{缺項不阻斷收錄，記入}\;\texttt{dream\_patrol.problems}\;\text{並顯示於摘要}$$

## 五、流程（chain，條件鏈詳見 source[2]）

$$\text{SleepChain} = \underbrace{\text{pulse}}_{c_1\,\text{零 LLM}} \to \underbrace{\text{Gate}(due \wedge \neg cap)}_{c_2} \to \underbrace{\text{LockCheck}(\neg held)}_{c_3} \to \underbrace{\texttt{claude -p}\;(\text{原生路徑})}_{c_4} \to \underbrace{\text{Consolidate} \to \text{Reflection} \to \text{SentinelFold} \to \text{Write 夢境 md}}_{c_5\,\text{LLM 內容段}} \to \underbrace{\text{Ingest}}_{c_6} \to \underbrace{\text{PostVerify}}_{c_7} \to \underbrace{\text{Digest 重產}}_{c_8} \to \underbrace{\text{pulse}}_{c_9}$$

$$\text{鏈斷處置}: \begin{cases} c_2\,\text{Fail} & \to \texttt{sleep\_skip}（\text{摘要註明原因}） \\ c_4\,\text{exit}\ne 0 & \to \texttt{fire\_no\_trace}，\text{不佔 cap} \\ c_5\,\text{缺夢境 md} & \to c_6\;\texttt{no\_dream}；c_7\;\text{仍可由 memory 檔過} \\ c_7\,\text{Fail} & \to \texttt{fire\_no\_trace}，\text{不重產摘要} \end{cases}$$

$$\text{Anchor}: \text{06:35 錨點先產摘要}；\;\text{之後若有有效睡眠} \to c_8\;\text{以}\;\texttt{--source sleep}\;\text{重產，沿用同日窗口起點，開場再顯示一次}$$

## 六、Pareto（投資優先序）

1. **睡得成**（c₄ 可靠：原生 claude 路徑、cap 不計零產出）——不睡則一切為零。
2. **看得見**（夢境 md＋摘要節錄＋「需要你」）——使用者感受效益的唯一出口。
3. **改得安全**（AddOnlyLaw＋待批）——無人值守寫入的唯一護欄。
4. 暫不做：OpenClaw 六訊號加權晉升分數（交 I11 評分器地基，共識前不引入）、向量去重、Light/REM/Deep 三段拆分（AI Core 單輪已涵蓋，拆段無增益）。

## 七、與既有契約的關係

- 觸發、cap、PostVerify：`ai-core-dream` SKILL「觸發律（I7）」不變；本檔只新增產物與留痕分工。
- 洞見規程：`memory-create`「Reflection 洞見律」不變。
- 昨夜摘要欄位：`night_digest.py` 為實作 SSOT；本檔只規定「夢境」段的來源與邊界。
