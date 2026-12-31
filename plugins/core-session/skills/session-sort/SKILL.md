---
name: session-sort
description: session-sort
desc-omitted: grammar
argument-hint: "[關鍵字（AI 判讀→--filter）] [-a|--all] [--filter kw] [--acs id,..] [--crash|--orphan|--dup|--stale Nd] [--by created|updated|name|turn|ram] [--resume] [--json] [--quadrant [ongoing|archived|all]] [--all-projects]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [sessions-contract, session-link, session-find]
related: []
type: crud
context-cost: light
scope: core
---
# Session Sort（ACS ⋈ CCS）
## 定義
$$\text{SessionSort}:\;\text{args}\to\text{Scan}(ACS\oplus CCS\oplus Registry)\to\text{Join}\to\text{Display}_{verbatim}\to\texttt{sessions/index.json}$$
## 規則
$$R_1:\;\text{Scan}=\texttt{session\_sort.py}\;\text{唯一入口}\wedge\neg\text{手動 ls/grep 替代}；\;∵\;\text{三源 join 與狀態律只在腳本內一致}；\;\text{執行者}=\text{自律}$$
## 架構
$$A:\;\texttt{scripts/session\_sort.py}\;(\text{三源掃描＋join＋渲染})\to\texttt{scripts/build-index.py}\to\texttt{sessions/index.json}；\;\text{ACS}\bowtie\text{CCS}\bowtie\text{Registry}；\;\text{references}=\{\texttt{sessions-contract},\texttt{session-link},\texttt{session-find}\}$$
## 流程
## ⚠ 執行協議（MUST）

下方 `⟪OUTPUT-BEGIN⟫` 到 `⟪OUTPUT-END⟫` 之間的內容已由腳本在載入時產生（`$ARGUMENTS` 已套用）。**先看 OUTPUT 首行**：

- 首行是 `⟪ARG-TRANSLATE⟫` → 使用者給的是裸字串（非旗標），腳本**沒有掃描**，只印判讀提示。**不得貼出此塊**。改走 **Step 0 ArgTranslate**：判讀意圖 → 轉旗標 → 自行執行 `python3 "${CLAUDE_SKILL_DIR}/scripts/session_sort.py" {轉譯後旗標}` → 把該次 stdout 逐字貼出，首行前加 1 行「已將「{原句}」判讀為 `{旗標}`」；意圖不明則不執行，向使用者確認。
- 否則 → **你的回覆正文 = 兩個標記之間的內容逐字複製**（標記本身不貼）——Markdown 原樣、不包 code block、不刪行、不摘要、不重排、不寫「見上方」。使用者看不到任何工具結果，只看得到你的正文。貼完後最多加 1 行。

**`⟪OUTPUT-END⟫` 之後的一切（分隔線、δ 公式、步驟說明）是 skill 內部定義，絕不貼給使用者。** 若 OUTPUT 為空或報錯，才自行執行 `python3 "${CLAUDE_SKILL_DIR}/scripts/session_sort.py" $ARGUMENTS`（`${CLAUDE_SKILL_DIR}` 由 Claude Code 於載入時文字代換為本 skill 目錄，KC 本地與 plugin 部署皆適用；勿用 `${VAR:-default}` 語法，代換只認精確 `${VAR}`） 並同樣逐字貼出。

## OUTPUT

⟪OUTPUT-BEGIN⟫
!`python3 "${CLAUDE_SKILL_DIR}/scripts/session_sort.py" $ARGUMENTS 2>&1`
⟪OUTPUT-END⟫

---

$$\text{SessionSort} = \text{Scan}(\text{ACS} \oplus \text{CCS} \oplus \text{Registry}) \to \text{Join}(\text{ACS} \ni \text{CCS}) \to \text{Annotate}(\star \mid \text{orphan}) \to \text{Group}(\text{QuadrantMatrix}) \to \text{Sort/Filter} \to \text{Display}_{verbatim} \to \text{GenerateIndex}$$

> 兩層實體：**ACS**（`.ai-core/sessions/`，共筆對話）與 **CCS**（`~/.claude/projects/{key}/*.jsonl`，Claude Code 原生對話）N:1 綁定（BindingLaw），故唯一 sort 入口 = join 視圖；ACS 四象限保留為 `--quadrant`（archive ≠ delete）。
## Step 0: ArgTranslate（`$ARGUMENTS` 直入 argparse，裸字串由 AI 判讀）
$$R_2: \text{ArgTranslate}(\text{args}) = \begin{cases}
\text{args} = \emptyset \;\vee\; \forall\,tok: \text{flag}(tok) \vee \text{flag-value}(tok) & \to \text{直通腳本（不判讀，argparse 為準）} \\
\exists\,\text{裸字串}\;nl & \to \text{腳本印}\;\texttt{⟪ARG-TRANSLATE⟫}\;\text{提示塊（exit 0，不掃描）} \to \text{Intent}(nl)
\end{cases}$$

$$\text{Intent}(nl) = \begin{cases}
\text{SearchIntent} & nl\;\text{指涉某個對話主題／實體／人名／專案（名詞短語，或「找／查／關於／有關 X」）} \to \texttt{--filter "kw"} + \text{保留旗標} \\
\text{FlagIntent} & nl \in \{\text{全部／含已關閉} \to \texttt{-a},\; \text{還原／resume／視窗全關} \to \texttt{--resume},\; \text{崩潰／殘留} \to \texttt{--crash},\; \text{象限／舊視圖} \to \texttt{--quadrant},\; \text{失聯} \to \texttt{--orphan},\; \text{重複} \to \texttt{--dup}\} \\
\text{Unclear} & \text{其餘（疑問句、動作指令、語意不清）} \to \textbf{不執行}（\text{禁一律塞 }\texttt{--filter}\text{），列 2–3 個候選旗標請使用者選}
\end{cases}$$

$$\texttt{⟪ARG-TRANSLATE⟫}\;\text{提示塊與裸字串的 argparse 錯誤皆不呈給使用者}$$

$$\text{kw} = \text{提示塊中最具辨識度者}（\text{去掉「任務／報告／撰寫／的」等泛詞；優先取命中 1–5 筆且 }T_3\text{ 集中於一個 ACS 的片段；勿取命中 20+ 筆、}T_3\text{ 動輒數百的泛詞如「AI」}）；\;\text{全部片段零命中} \to \text{換 1–2 個同義詞重試一次，仍零則貼空表＋1 行「零命中，候選：…」}$$

$$R_3: \text{FilterScope（三層字面，不做 embedding）}: \texttt{--filter kw} \;\text{比對}\; \text{CCS.name} \cup \text{ccs\_id} \cup \underbrace{T_1(\text{acs\_id} \cup \text{ACS.title} \cup \text{ACS.tags})}_{\text{檔名層 T1}} \cup \underbrace{T_2(\texttt{SESSION.md}\;\text{正文})}_{\text{摘要層 T2}} \cup \underbrace{T_3(\texttt{turns/*.md}\;\text{全文，計次})}_{\text{對話層 T3}}；\;\text{含 archived，跳過}\;\texttt{*.plain.md}；\text{去空格比對}；\text{實測 13MB／2k 檔 ≈ 30ms}$$

$$\text{SearchResume}: \texttt{--filter} \to \text{Resume} = \text{表中 ACS} \cup \text{全部命中 ACS}（\text{含封存／無存活視窗}），\text{依}\;T_1 \succ T_2 \succ T_3\text{次數排序，每列標「命中 T3×n」}\quad（\text{搜尋目的 = 找到並 resume；概念詞常只出現在 turns 全文}）$$

$$\text{語意層分工}: \text{同義／改寫／跨語言}（\text{字面零命中}） \to \text{由 Step 0 的 AI 判讀擴詞（換 1–2 個同義詞重跑 }\texttt{--filter}\text{），非 embedding；}\text{脫離 context-cost: light 的方案（向量索引／常駐服務）需另立 task 且須先證明字面三層失效率}$$

## Step 1: Scan（三源，腳本 MUST）
每次 session-sort 依 $R_1$ 跑 `python3 ${CLAUDE_SKILL_DIR}/scripts/session_sort.py [flags]`。

$$\text{CCS}(f) = \{ccs\_id,\; name = \text{FirstHumanPrompt}[:60],\; model = \text{LastMainAssistant.model},\; ccs\_turn = |\text{origin.kind=human}|,\; created = \text{FirstTimestamp},\; updated = mtime\}$$

$$\text{Registry}(\texttt{\textasciitilde/.claude/sessions/\{pid\}.json}) = \{pid,\; sessionId,\; status,\; lastActive\} \xrightarrow{/proc/\{pid\}} \begin{cases} \exists & \to live(ram = VmRSS,\; orphan = \text{祖先 IDE-server hash} \notin \texttt{\textasciitilde/.\{cursor|vscode\}-server/bin/}) \\ \nexists & \to crash\;\text{（曾開啟）} \end{cases}$$

$$\text{ACS}(\texttt{SESSION.md}) = \{session\_id,\; title,\; turn\_count,\; concluded,\; status,\; claude\_session\_ids\}；\quad \text{Self} = \text{腳本父進程鏈} \cap \text{Registry.pid} \to \text{標「← 本視窗」（不依賴 env）}；\; \text{Registry 有活進程而無 jsonl} \to \text{合成列「（尚無對話）」}$$

$$\text{CardsSource}: \text{hub-cards 來源} = \texttt{.ai-core/sessions/hub-cards-\{中心名\}.yaml}\;\text{（不用 md）；讀取經 }\texttt{session\_views.py cards list}\;\text{，卡的 Task／ACS 鍵可與 ACS 列互指；整檔重排僅在使用者指令觸發 sort 時允許（CardLaw WriteTriggers）}$$

$$\text{RoleLane（顯示）}: \forall\,ACS：\text{role/lane} \in \{develop,\,discuss\text{[-}topic\text{]}\}\;\text{標於 ACS 行}（\text{依 SESSION.md.}develop\_ccs\,/\,discuss\_ccs\;\text{比對該列 CCS；split ACS 另註 turns 版面}）；\;\text{舊 ACS 平鋪 turns/ ≡ develop}；\;\text{顯示由腳本負責，本 skill 不手算}$$
## Step 2: Join + Annotate
$$\text{Bind}(ccs) = \underbrace{\{a : ccs\_id \in a.claude\_session\_ids\}}_{\text{explicit}} \cup \underbrace{\{a : a.id \in \text{FirstPrompt}(ccs) \wedge \text{FirstPrompt} \notin \texttt{/session-sort|find} \vee \texttt{sessions/\{a.id\}/turns/} \in \text{AssistantText}(ccs)\}}_{\text{implicit（首句提及且非查詢指令 ∨ 正文曾寫入該 ACS turn），標 } \sim}$$

$$\star_{a,\,fam} = \operatorname{argmax}_{\,updated}\{ccs : a \in \text{Bind}(ccs),\; \text{family}(model) = fam\},\quad fam \in \{fable, sonnet, opus, haiku\} \quad \text{（= 該 ACS 應還原的視窗）}$$

$$\text{dup}(ccs) = |live(ccs)| > 1；\quad \text{crash}(ccs) = \text{registry 有檔} \wedge \nexists\,live$$

$$R_5: \text{StateLaw}(ccs) = \begin{cases} \text{已關} & \nexists\,live \\ \text{活躍} & \exists\,l.status{=}busy \\ \text{待命} & \min(now - lastActive) < 15m \\ \text{空閒} & \geq 15m \end{cases}\quad（\texttt{IDLE\_MIN}=15）$$

$$R_4: \text{ResumeLaw}: \text{Resume.ACS} = \text{Table.ACS}（\text{零存活 fallback／}\texttt{--resume}\text{ 時} = \{a : updated \leq 1d\}）；\;\forall(acs,fam): \exists\,live \to \text{全列} \mid \nexists\,live \to \operatorname{argmax}_{updated}(\text{已關})+\text{標齡}；\;\text{未綁 ACS 存活視窗}\to\text{「（未綁定 ACS）」}；\;\text{CrashFallback}: \text{無旗標} \wedge live=\emptyset \to \text{只印警示行 + Resume}$$

## Step 3: Group（QuadrantMatrix，Law 9）

$$\text{Axis}_1 = live: \{\text{live},\; \text{closed}\}；\quad \text{Axis}_2 = recency: \{created \leq 7d,\; > 7d\}$$

$$\text{QuadrantMatrix}(live \times recency) = \begin{cases} Q_1(\text{live, recent}) & \to \text{工作中} \\ Q_2(\text{live, old}) & \to \text{關閉候選（附 pid，kill 由使用者執行）} \\ Q_3(\text{closed, recent}) & \to \text{該 resume 的} \\ Q_4(\text{closed, old}) & \to \text{歷史} \end{cases}$$

$$\text{自適應}: \texttt{--quadrant} \to \text{ACS 舊模式}(status \times recency \mid \texttt{--ongoing}: pending \times recency)；\quad \text{否則 join 視圖}$$

## Step 4: Sort / Filter（三軸 MECE；`--all` 依 docker ps 慣例）

$$R_7: \text{Flags} = \underbrace{\text{View}}_{\text{table(預設)}\mid\texttt{--resume}\mid\texttt{--json}\mid\texttt{--quadrant}} \times \underbrace{\text{Set}}_{\text{live(預設)}\mid\texttt{-a/--all}\mid\text{diag}} \times \underbrace{\text{Range}}_{\texttt{--filter}\mid\texttt{--acs}\mid\texttt{--all-projects}\mid\texttt{--root}} \times \underbrace{\text{Order}}_{\texttt{--by}}\quad（\text{Range} \perp \text{Set}\text{：縮範圍不隱含放寬集合，}\texttt{docker ps --filter}\text{ 同理）}$$

| 軸 | flag | 語意 |
|---|---|---|
| View | （預設）第一張表 | ACS⋈CCS record-card＋**對齊該表 ACS 的 Resume**（有表必有 Resume） |
| View | `--resume` | 只印 Resume（視窗全關／WSL 重啟用；無參數跑到零存活也自動切到這裡，範圍=近一天有動靜的 ACS） |
| View | `--json` | AI·skill 消費（`latest_by_acs` + 全欄位）；無表無 Resume |
| View | `--quadrant [active\|ongoing\|archived\|all]` | **ACS 舊象限視圖，只看 ACS 不碰 CCS**；無表無 Resume。舊寫法 `--quadrant --ongoing/--archived` 仍相容 |
| Set | （預設）live | 只列看得到的存活視窗（`docker ps` 慣例） |
| Set | `-a` / `--all` | 含已關閉（`docker ps -a`／`systemctl --all` 慣例） |
| Set | `--crash` / `--orphan` / `--dup` / `--stale Nd` | 診斷集合：registry 殘留但進程已死／進程在但終端已關／同 CCS 多進程／存活但 updated>N 天；各自定義、可疊加 |
| Range | `--filter kw` / `--acs id,..` | 在**當前集合內**縮範圍（比對範圍＝$R_3$），不放寬集合。`--filter` 的 Resume 依 SearchResume；`--acs X` 無存活時表空但 Resume 仍給 X（查的目的就是找到並 resume） |
| Range | `--all-projects` / `--root DIR` | 跨專案掃 CCS／指定 castle 根（內部） |
| Order | `--by created(預設)\|updated\|name\|turn\|ram` | 列內排序（updated 會被 resume 刷新，只作 stale 判據） |

$$\text{無表即無 Resume}: \texttt{--json} \vee \texttt{--quadrant} \to \neg\text{Resume}；\quad \texttt{--resume} \vee \text{零存活 fallback} \to \text{只有 Resume}$$

$$\text{已砍}: \texttt{--live}（\text{預設即存活}）、\texttt{--ongoing}/\texttt{--archived}（\to\texttt{--quadrant} \text{ 值}）；\;\texttt{allow\_abbrev=False}$$

## Step 5: Display（VerbatimLaw）

$$R_6: \text{VerbatimLaw（MUST）}: \text{Display} = \text{stdout}(\texttt{session\_sort.py})\;\textbf{原樣貼出、不包 code block}\text{：執行者的回覆正文} = \text{stdout 全文逐字複製（Bash 結果在 UI 被折疊，使用者只看得到回覆正文）}\quad \text{（stdout 已是 Markdown 表格，CC 會渲染邊框；包 fence = 失去表格；}\textbf{禁止}\;\text{摘要／重排／省略）}$$

$$\text{貼出後} \to \text{至多 3 行補充（kill／dup／resume 皆提示，不自動執行）}$$

輸出結構（record-card 縮排列表；筆數少×屬性多異質 ⇒ 列表 ≻ 表格，`kubectl describe` 定式）：
```
**SESSIONS** N 個 · x GB [· 失聯 k 個 · y GB] · ACS a 個 · created 倒序
1. 活躍|待命|空閒|已關 · **[★ ]Fable|Sonnet** — {首句 name}[ ← 本視窗]   （剛開、jsonl 未落檔的視窗顯示「（尚無對話）」，模型取自進程 `--model`）
   - CCS `{ccs-id}` · {輪} 輪 · 建立 {ts} · 更新 {ts}
   - ACS `{acs-id}` · {輪} 輪 · 建立 {ts} · 更新 {ts}
   - [★ ]進程 {pid} · {RAM} MB · 運行 {now−start} · 閒置 {now−lastActive} [· 失聯]   （多進程每個一行，★ 最近活動者；失聯 = 宿主 IDE server 已換代，視窗不可見）
**符號說明** 五條（★／運行／閒置／狀態律／失聯）· 失聯下一層「一鍵清理：`kill …`」（提示，不自動執行）
**Resume**（對齊上表 ACS · 存活視窗全列 · 無存活視窗列最新）【有第一張表就有；`--json`/`--quadrant` 無表無 Resume；`--resume`/零存活只有 Resume】：- {ACS title} — `{acs-id}` → 子項 {模型} — `cc --resume {id}`[ · 已關]；未綁 ACS 之存活視窗歸「（未綁定 ACS）」組；多綁 ACS 之 CCS 在每個 ACS 下皆列，非主屬者標 `· 主屬 {acs}`；本視窗標 `← 本視窗`
```

## Step 6: GenerateIndex

$$\forall\;\text{非 } \texttt{--json} \to \texttt{scripts/build-index.py} \to \texttt{sessions/index.json}\;\text{（T3 完整域快照，含 archived，與 Display 過濾無關）}$$

$$\delta(\text{session-sort}) = \text{ArgTranslate}(\text{flag} \to \text{直通} \mid nl \to \text{Intent}\{\text{Search} \to \texttt{--filter} \mid \text{Flag} \to \text{旗標} \mid \text{Unclear} \to \text{問}\}) \to \text{Scan}(\text{ACS} \oplus \text{CCS.jsonl} \oplus \text{Registry}) \to \text{Join}(\text{explicit} \cup \text{implicit}\sim) \to \text{Annotate}(\star_{acs,fam} \mid dup \mid crash) \to \text{Quadrant}(live \times recency \mid \texttt{--quadrant}: status \times recency) \to \text{Sort}(\texttt{--by}) \to \text{Display}_{\text{VerbatimLaw: stdout 原樣}}(+\texttt{cc --resume}) \to \texttt{--json}(latest\_by\_acs)$$
