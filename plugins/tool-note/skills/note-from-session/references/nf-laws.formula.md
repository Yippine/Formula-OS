# note-from-{session,task,project,card,hub} 共用律（SSOT）

> 5 支 skill 只留各自 Collect 差異；本檔放共用的骨架、CiteGate、BottomUpLaw、落點、模型分工、迭代式 template、增量 renew。機械段＝`note-from-session/scripts/nf_entity.py`（零 LLM），AI 只做 Distill＋CiteGate 判讀。設計與評估正本見 cases.ndjson（law＝Header）。

## §0 Pareto（先讀這 4 段就能做對 80%）

$$\text{先跑 }`collect`\to\begin{cases}`renew.mode=fresh`&\text{直接回報既有筆記路徑，不重算（}`--force`\text{ 才重做）}\\ `incremental`&\text{只讀 }`renew.read`\text{（自上次筆記後新增／變動的來源）＋既有筆記本身（§9）}\end{cases}$$

$$\text{下層有新鮮筆記}\Rightarrow\text{只讀其「一頁結論」段（§3；}`children[].note.onepage`\text{ 給 offset／limit），}\neg\text{下鑽原始 turn}$$

$$\text{讀序}=`sources`\text{ 依 }`rank`\text{ 高到低}：\text{交接包}\to\text{SCROLL}\to\text{TASK}\to\text{原話＋plain（tier A 全讀）}\to\text{ai／writer（tier B 只補數字）}\to\text{tier C 只列存在}$$

$$\text{模型照 }`collect.models`\text{（§6）}\to\text{每條裁決／數字附來源、原話逐字（§2）}\to`cite`\;(exit\,4\Rightarrow\neg\text{落檔})\to\text{落檔}\to`stamp`；\;\text{骨架}=\text{各 skill }`references/note-template.md`\text{（§1、§8）}；\;\text{檔名與容器}=`collect.dest`,\;\text{AI 只給 }`--topic`；\;\text{全篇}=\text{實體現況介紹}，\neg\text{歷史（§9）}$$

## §1 MECE 骨架（SkeletonLaw）

$$\text{Entity}(session\mid task\mid project) = \underbrace{一頁結論}_{\text{最新共識＋現況＋下一步}} \to \underbrace{關鍵\;20\%}_{\text{Pareto：決定結果的 3–5 件事}} \to \underbrace{現況由來}_{\leq 5\text{ 條關鍵轉折}} \to 已裁決（原話＋來源） \to 未結／待裁／風險 \to 下一步（\texttt{- [ ]}） \to 附錄（進度｜references｜關鍵數字表）$$

$$\text{Aggregate}(card\mid hub) = 一頁結論 \to 卡片總覽表（\text{卡｜狀態｜進度｜下一步｜來源}） \to 每卡一頁結論（\text{下層筆記之 §一頁結論，或 handoff Now 改寫}） \to 跨卡風險／依賴（\texttt{A | B}=\text{blocked-by}） \to 附錄$$

$$\text{SkeletonMeta}: \text{骨架正本}=`note-from-{kind}/references/note-template.md`（`collect.template.path`）\succ\text{本段摘要（不一致以 template 為準）}；\;\text{章節標題}=\text{固定字樣（「## 一、一頁結論」「## 四、已裁決事項」等）}\;\because\;\text{上層抓「一頁結論」段}\wedge`cite`\text{ 憑「已裁決」查無來源條目}；\;\text{SESE}=\text{每條一行}\wedge\text{短句}\wedge\text{手機一屏}\wedge\neg\text{推理過程}\wedge\text{工程細節}\to\text{一行}\vee\text{附錄}；\;\text{H1 下一行}=\text{讀法提示（}`先看一頁結論與關鍵 20%，其餘當查表用`\text{）}$$

## §2 CiteGate（硬規則，AI 自查＋`cite` 機械查）

$$\text{CiteGate} = \forall\,\text{裁決}\cup\text{數字}: \exists\,\text{來源}（\texttt{(develop 168)}｜\texttt{(discuss 165、173)}｜\texttt{(develop 006～037)}｜\texttt{(\{yyMMdd-hhmmss\} ACS discuss 003)}｜\text{反引號檔名}｜\texttt{TASK.md／TASKLIST／SCROLL}）\;\wedge\;\text{原話逐字「」}\;\wedge\;\text{外部素材}\not\to\text{使用者情境}\;\wedge\;\text{查無}\to「未查到」\;\wedge\;\text{機敏遮罩}$$

| 機械項（`nf_entity.py cite MD`） | 不過 → |
|---|---|
| 引用的 turn 檔存在（lane＋編號；跨 ACS 用 id 前綴） | exit 4，修引用 |
| 「已裁決」段每條都有來源 | exit 4，補來源或刪 |
| 機敏樣式：key／token／密碼、bot token、長 token、`acme_key_*`、手機、市話、完整門牌（只回行號＋類別） | exit 4，遮罩（門牌只留到路段） |
| 歷史堆疊段：標題含 更新紀錄／本次更新／變更紀錄／修訂紀錄／版本紀錄／changelog 等（NoHistoryLaw §9） | exit 4，把內容併回現況各段後刪掉該段 |
| 反引號檔名解析不到 | 警告：改成真實檔名 |

$$\text{CiteBase}: \text{草稿}\in\text{暫存區}\Rightarrow\text{帶 }`--base {dest.container}`\;\because\;\text{反引號檔名才會在落點容器與來源 ACS 目錄解析}$$

$$\text{SourceAttribution}: \text{外部素材}\in\{\text{Google AI 回覆},\text{網路文章},\text{他人留言},\text{主管轉述}\}\Rightarrow\text{標出處}\wedge\neg\text{寫成使用者自身判斷}；\;\text{cards yaml 底線鍵}\{`_帳密`,`_notes`,`_takeover`\}\xrightarrow{\text{引擎讀入略過}}\text{值}\notin\text{manifest}\cup\text{筆記}$$

## §3 BottomUpLaw（分層組合，成本線性）

$$hub \supset card \supset \{task,\,project,\,ACS\} \supset turns；\;\text{Distill}(X) = f\big(\text{X 自身 tier A},\;\{\text{一頁結論}(c) \mid c \in \text{children}(X)\}\big)$$

$$\text{一頁結論}(c) = \begin{cases} \text{note}(c).\text{fresh} & \to \text{讀該段（offset／limit）} \\ \neg\text{fresh} \wedge \text{handoff Now} & \to \text{Now 段（≤ 800 字）} \\ \text{否則} & \to \text{meta-only（標題＋狀態＋進度）；要細節先跑下層 skill} \end{cases}$$

$$\text{Fresh}(X)=\begin{cases}\text{側檔差集}=\varnothing\;(\S9) & \text{本實體有側檔}\\ `source_snapshot`\ge\text{來源指紋（下層檔案最大 mtime）} & \text{舊筆記無側檔}\\ \text{檔案 mtime} & \text{兩者皆無}\end{cases}；\;\text{下層 }`children[].note.fresh`\text{ 用 snapshot 判}\;\because\;\text{免為每個下層重算差集}；\;\text{Cost}:\text{每層輸入}\le\text{子數}\times\text{一頁}\Rightarrow\text{總成本}\approx\text{內容量線性}\;(\text{平鋪全讀隨扇出相乘；實測 personal 中心：平鋪 12.3 MB turn vs 分層估 ≈ 10 萬字})$$

$$\text{DeepLaw}=\begin{cases}`--deep` & \to\text{缺筆記／不新鮮下層逐一跑對應 skill}\to\text{組合；main 只編排（排序、派工、收件），下層照該 skill 模型分工（haiku 讀者＋sonnet 整理，§6），}\neg\text{每下層開 opus 子代理}\\ \text{預設（**不遞迴**）} & \to\text{只組合；}`meta-only`\text{ 偏多}\Rightarrow\text{回報附 }`可先跑 note-from-session {acs}`\text{ 清單}\end{cases}$$

## §4 落點（DestLaw＋CardBoundDest）

> 卡欄位定義見 `sessions-contract/references/hub-cards.formula.md`；裁定原話見 cases.ndjson，law＝DestLaw。

$$\text{Dest} = \begin{cases} \texttt{-t/-p/-n} & \to \text{該容器}\;\texttt{references/} \\ \text{existing}\wedge\neg\texttt{--new} & \to \text{原檔覆寫更新（renew 依 §9 增量或全量；改版直接覆蓋，不備份）} \\ task\mid project & \to \text{自身容器} \\ session\mid card \wedge \text{Bound} \neq \varnothing & \to \text{Bound}[0]\;\texttt{references/} \\ \text{否則（含 hub）} & \to \texttt{notes/\{domain\}}（\text{SESSION.domain} \succ \text{卡所在中心：work}\to work，personal\to life \succ work） \end{cases}$$

$$\text{Bound} = [\text{task}：\text{SESSION.task} \succ \text{卡 Task}] \mathbin{+\!\!+} [\text{project}：\text{SESSION.project} \succ \text{卡 Project}]（\text{只收目錄存在者，含 archived/}）；\;\text{檔名}=\texttt{\{yyMMdd\}-\{主題\} \{ACS|Task|Project|Card|Hub\} 完整整理.md}$$

$$\text{DestOps}: `collect.dest`=\langle`rule`\in`flag｜existing｜self｜card-bound:{task|project}｜domain`,\;`candidates`=\text{卡綁定的全部實體容器}\rangle；\;\text{預設取第一個}；\;\text{內容明顯屬另一綁定實體}\Rightarrow\text{AI 自行改帶 }`-t／-p`\text{ 重跑 collect}\;(\neg\text{問使用者})$$

$$\text{CardDocLaw}: \text{產物}\mapsto\begin{cases}\text{References} & `.md`\text{（本族產物恆 md）}\\ \text{Resources} & \text{非 md／目錄／網址}\end{cases}；\;`collect.dest.card_register`=\{\text{卡 id},\text{欄},\text{標籤},\text{路徑}\},\;\text{寫入器}=`session_views.py cards add-doc`（\text{實體接管卡第 1 波}）；\;\begin{cases}`status=ready`\text{＋argv} & \to`nf_entity.py stamp`\text{ 落檔後自動以 }`--cards {本 repo 卡檔}`\text{ 呼叫（冪等，同值已在＝unchanged；}`--no-register`\text{ 跳過）}\\ `status=pending-api`\vee\text{error} & \to\neg\text{手改 cards yaml},\;\text{回報附一行 }`待登記 References：{卡}｜{標籤}｜{路徑}`\end{cases}；\;\text{hub}\Rightarrow\neg\text{登記（}`card_register=null`\text{）}$$

- 主題由 AI 依內容給中文短名（`--topic`，≤ 12 字）；預設＝卡名 ≻ 標題。
- 本族為 **transform**（note-io-laws L2 N/A）：原文就是 ACS／task 本身，已在 `.ai-core/` 保全，不另 note-import；ImportGate N/A（來源不是檔）。
- 寫檔前 `python3 "$(xpkg notes-contract scripts/cjk_typo.py)" --code`（L7）；落檔用暫存檔→`os.replace`，**禁** `open(f,'w')` 後再讀同檔。

## §5 frontmatter

```yaml
title: "{主題} {類別}完整整理（副標）"
domain: work | life | …
tags: [...]
status: published
created: YYYY-MM-DD
source_kind: session | task | project | card | hub
source_id: "{acs id | slug | center:group/卡名 | center}"
source_snapshot: "{collect.source_snapshot}"   # 由 stamp 回填
template_version: 1                             # 由 stamp 回填（§8）
source_manifest: "{stem}.sources.json"          # 由 stamp 回填（§9）
```

$$\text{FrontmatterStamp}: \text{寫者}(`source_kind／source_id`)=\text{Distill}；\;\text{寫者}(\text{後三鍵})=`nf_entity.py stamp {md} --collect {W}/collect.json`\;(\neg\text{手寫})$$

## §6 模型與分段（ModelFitLaw）

> 取捨依據（原話）見 cases.ndjson，law＝ModelFitLaw。

$$\text{ModelFit} = \begin{cases} \text{Collect／cite／stamp} & \to \text{腳本（0 token）} \\ \text{大量閱讀（分段抽取）} & \to [sub,\;haiku]\;\times\;\texttt{models.readers}（\text{待讀 tier A}> 4\text{ 萬字或多段才派}） \\ \text{Distill（合併成骨架、取捨、改寫成現況）} & \to [sub,\;sonnet]\;\times 1 \\ \text{CiteGate AI 自查} & \to \text{同一個 sonnet 寫手} \\ \text{編排（}\texttt{--deep}\text{ 排序／派工／收件）} & \to \text{main（可為 opus，只看 manifest 與摘要，不讀原始量）} \\ \text{深度裁決} & \to \text{main 親判，僅限 sonnet 回報「來源互相矛盾無法判定」的裁決項} \end{cases}$$

$$\text{ModelDuties}=\begin{cases}\text{haiku 讀者} & \text{**抽取不判斷**：每段五欄（時間線｜原話逐字＋turn｜數字＋來源｜未結｜被推翻→現行說法）}\to`{W}/seg-{n}.md`；\;\neg\text{改寫原話}\wedge\neg\text{下結論}\\ \text{sonnet 寫手} & \text{讀}\{\text{manifest（}`collect.json`\text{）},\text{template},\text{haiku 分段檔（待讀}\le 4\text{ 萬字則直讀 tier A 原文）},\text{既有筆記全文（renew 時）}\}\to\text{依 template 寫草稿}\to`cite`\text{ 修到過}\to\text{回傳草稿路徑}；\;\text{main 不重讀原始來源}\end{cases}；\;\text{每段待讀}\le`--budget`（\text{預設 6 萬字＝haiku 一段安全量}）；\;`collect.models`=\text{腳本依量算好的分工}\Rightarrow\text{照做}；\;\text{子代理寫域}=\text{自身暫存檔}\;(\neg\text{改 }`.ai-core/`)；\;\text{派工 prompt 寫明禁跑 }`plugin marketplace add/remove`／`plugin uninstall`\text{、禁改 }`~/.claude`$$

## §7 `--pdf` 鏈

$$\texttt{--pdf} \Rightarrow \texttt{/note-to-pdf \{md\}}（\text{預設 pocket 手機筆記版；不自加講義版；}\texttt{--pc}\text{ 只在使用者明說時轉交}）$$

## §8 迭代式 template（TemplateLaw）

$$\text{Template}(kind) = \texttt{note-from-\{kind\}/references/note-template.md}（\text{frontmatter }template\_version）；\;\text{筆記 frontmatter 記 }template\_version；\;\text{collect 比對：落後} \Rightarrow renew = full（\text{依新骨架整篇重整}）$$

$$\text{TemplateUse}: \text{Distill 照 template 骨架填寫}；\;\text{HTML 註解}=\text{寫手提示}\notin\text{筆記}；\;\text{五支各一份（session／task／project}\to\text{Entity 七段；card／hub}\to\text{Aggregate 五段）},\;`collect.template`\text{ 給路徑與版本}$$

$$\text{TemplateIteration}(fb)=\begin{cases}`skill-update`\text{ 改該 template}\wedge`template_version`\text{ +1}\wedge\text{頂部註解「版本」加一行（日期＋改了什麼＋原話出處）} & fb=\text{使用者對**結構**的回饋（加段、刪段、改順序、改表格欄）}\\ \text{改那篇筆記，不動 template} & fb=\text{只針對某篇**內容**}\\ \text{回報附一行「template 建議」，使用者同意才改（沉默即同意適用）} & fb=\text{AI 自察某段常空或常塞爆}\end{cases}$$

## §9 增量 renew 與現況律（RenewLaw＋NoHistoryLaw）

> 取捨依據（原話）見 cases.ndjson，law＝RenewLaw／NoHistoryLaw。

$$\text{sigs} = \{path \mapsto sha1_{16}(\text{內容})\;|\;\text{大檔／資料檔 } m\{mtime\}\text{-}\{size\}\} \cup \{\texttt{child:\{kind\}:\{id\}} \mapsto fingerprint｜note.snapshot｜card\_sig\} \cup \{\texttt{self} \mapsto \text{卡片欄位指紋（card）}\}$$

$$\text{stamp}: \text{落檔後寫}\;\texttt{\{stem\}.sources.json}（\text{與筆記同目錄；檔名含「完整整理」故不被當來源}）；\;\text{collect}: \Delta = sig\_delta(\text{側檔}, \text{現在}) \Rightarrow renew.mode = \begin{cases} new & \text{無既有筆記或 }\texttt{--new} \\ fresh & \Delta = \varnothing \\ incremental & \Delta \neq \varnothing\;（\texttt{renew.read}=\text{新增＋變動來源；}\texttt{children\_changed}） \\ full & \text{無側檔且不新鮮｜template 改版｜}\texttt{--full} \end{cases}$$

$$\text{RenewOps}(incremental): \text{寫手讀}\{\text{既有筆記全文},\;`renew.read`（\text{只這些來源，分段也只算這些}）,\;`renew.removed`（\text{被刪來源}\Rightarrow\text{拿掉依賴它的敘述}）\}\to\text{逐段改寫成「現在」}\to\text{整篇覆寫}；\;\text{未受影響段落}=\text{原樣保留}$$

$$\text{NoHistoryLaw}: \text{筆記}\equiv\text{實體現況介紹}\Rightarrow\begin{cases}\text{被推翻說法}\to\text{直接改成新說法}\;(\neg\text{留舊版})\\ \text{不成立裁決}\to\text{刪，只留現行有效者}\\ \{\text{更新紀錄／本次更新／變更紀錄／修訂紀錄 類段落},\;`（{日期} 更新）`\text{ 式標註累積}\}=\bot\;(\text{cite 擋標題})\\ \text{「現況由來」}=\le 5\text{ 條解釋現況所需的轉折（非流水帳）}\end{cases}；\;\because\;\text{歷史在原始 turn 與交接包，筆記不承擔}$$

## δ

$$\delta(\text{nf-laws}) = \text{Pareto 四段} + \text{Skeleton}(\text{Entity 七段}\mid\text{Aggregate 五段}) + \text{CiteGate}(\text{來源｜逐字｜外部標出處｜未查到｜遮罩；cite exit 4 擋}) + \text{BottomUp}(\text{一頁結論重用，fresh＝snapshot}\geq\text{指紋}) + \text{Dest}(\text{卡綁 task}\succ\text{卡綁 project}\succ\text{notes 領域}；\text{CardDoc 登記 References}) + \text{ModelFit}(\text{haiku 讀｜sonnet 整理｜opus 只編排與矛盾裁決}) + \text{Template}(\text{各 skill note-template.md，版本落後}\to full) + \text{Renew}(\text{stamp 側檔指紋}\to\text{只讀差集；現況律禁歷史堆疊}) + \texttt{--pdf}\to\text{pocket}$$
