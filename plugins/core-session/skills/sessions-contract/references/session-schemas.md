# sessions-contract Schema 與範本（逐字自 SKILL.md 抽出）

> 主律見 `SKILL.md` 對應章節；本檔僅存 schema／範本本體。

## 不變式（φ₁..φ₁₀；以下各節為其 schema／模板／細則，日期、使用者原話、事故一律在 `resources/ledgers/cases.ndjson`）
$$\phi_1\;\text{Pointer}:\;\text{指標}=\texttt{\{acs\} | \{turn\} | \{item\}}；\;\text{item block 內一律 [name](path) 連結（解析不到拒寫）；對話 T4 只寫 name；表格列內寫 }\texttt{\textbackslash|}\;\;\text{∵ 使用者只從卷軸／對話點進去讀｜執 }\texttt{link\_pointers}\text{、}\texttt{pointer\_lint}$$
$$\phi_2\;\text{ScriptWrite}:\;\text{turn／plain／SCROLL 只經 }\texttt{turn-write｜plain-write｜scroll.py}\;\text{落檔（原子寫、O\_EXCL、全 ACS 單一計數線）}\;\;\text{∵ 手寫會漏 frontmatter、進度行與登記｜執 h24、h7、h3}$$
$$\phi_3\;\text{SingleTruth}:\;\text{卷軸單位 }state\;\text{唯一真相，只經轉移表 }\texttt{transition()}\text{ 改；被擋的轉移什麼都不改；}sent\;\text{不還原（除使用者點名展開）}\;\;\text{∵ 多規則各改旗標曾致浮回／消失｜執 }\texttt{scroll\_state.py}$$
$$\phi_4\;\text{WriteMoment}:\;\text{中心 SCROLL.md 只在 reply｜report｜user 三時機各恰一次原子寫；背景只寫 SCROLL.json}\;\;\text{∵ 頻繁重排＝抖動｜執 }\texttt{scroll\_moment.py}$$
$$\phi_5\;\text{Preserve}:\;\text{任何改寫閱讀面先比 body\_sha 與磁碟；使用者改過未送的字原位保留；使用者編輯中延後寫盤}\;\;\text{∵ 覆寫＝使用者的字消失｜執 CompareBeforeWrite／QuietGuard／GhostGuard}$$
$$\phi_6\;\text{Marks}:\;\text{塊內使用者加的行首 }?\to\text{提問（不算已閱，答案接回原塊並保留原文）}；\;@\to\text{稍後再看（不回不閱）}；\;\%\to\text{已過期}；\;\text{清空本文／閱／同意字樣}\to\text{已閱無意見；整份未改}\to\text{未看，不當同意}\;\;\text{∵ 靜默同意只准來自明確已看證據｜執 }\texttt{scroll\_plan.py}$$
$$\phi_7\;\text{LineCap}:\;\text{中心 SCROLL.md 上限見 hub-acs }\phi_6\text{；預算內依 }T_0\succ T_1\succ\text{WRR}(T_2..T_4)\text{ 填；預算外 }omit\text{ 不畫、不算已閱、可展開}\;\;\text{∵ 超長卷軸讀不完｜執 }\texttt{scroll.compose／flush／tail}$$
$$\phi_8\;\text{ChatOut}:\;\text{對話預設只寫標頭組＋逐行指標（無新檔＝固定一行）；直出僅在 h7 注入 ⟪直出⟫ 時；指標照抄腳本回傳，禁手寫}\;\;\text{∵ 手寫指標曾與卷軸標頭不同值｜執 }\texttt{pointer-status}\text{、}\texttt{h7\_direct\_ask.py}$$
$$\phi_9\;\text{Relay}:\;\text{送出＝WAL 與待送紀錄先落盤，轉送冪等可重放，失敗不回滾已送單位}\;\;\text{∵ 中斷曾使單位浮回或重送｜執 }\texttt{scroll\_extract.py}\text{、}\texttt{scroll\_relay.py}$$
$$\phi_{10}\;\text{Gate}:\;\text{落檔閘（T1LintLaw、TodoContentGate、PlainContentGate、ReaskGuard、AnsweredGuard、NamedWaitGate、DriveLinkGate）在 turn-write／plain-write 機械擋}\;\;\text{審核物見 hub-scroll-ledger Feed｜執 }\texttt{t1\_lint}\text{、}\texttt{todo\_content.py}$$

## 二、SESSION.md Frontmatter 欄位表（必填／選填）

必填欄位：

| 欄位 | 格式 | 說明 |
|------|------|------|
| `session_id` | string | 與目錄名一致（`{yyMMdd}-{slug}`，IdFormatLaw；舊目錄 `{yyMMdd}-{hhmmss}-{slug}` 照讀） |
| `created` | ISO 8601 `+08:00` | session 建立時間 |
| `modified` | ISO 8601 `+08:00` | 最後修改時間（session-update 必須更新） |
| `status` | `active \| archived` | lifecycle 狀態（建立即 active） |
| `title` | string | AI 生成的對話摘要標題（SSOT 在此，可 session-update 更新） |
| `tags` | `[tag1, tag2]` | AI 生成，lowercase-kebab，2–5 個（SSOT 在此） |
| `turn_count` | integer | 目前 turn 數量（session-update AddTurn 時 +1） |
| `persona` | slug | PersonaTagLaw：建卡窗的人格（`python3 "$H/persona_paths.py" current`；使用者本人匯入內容＝`ray`）。**與「卡歸屬哪個中心」不同義——歸屬仍看 hub-cards 卡檔**；舊檔缺欄讀成 `fos`，不補 |

選填欄位：

| 欄位 | 格式 | 說明 |
|------|------|------|
| `parent` | string \| null | 父 session-id（fork 時填入） |
| `children` | `[]` | 子 session-id 列表（由 children 回寫律維護） |
| `merge_from` | `[]` | 引用血緣審計標記（**不做自動合併演算法**——多來源匯入由 §十一 WriterLaw 多 writer append 承載，本欄僅記錄內容曾自哪些 session 引入，供審計） |
| `claude_session_id` | string | **deprecated（v2）**：唯讀保留供舊 session 相容，新寫入一律走 `claude_session_ids`（Archive ≠ Delete 延伸至 schema 欄位層） |
| `claude_session_ids` | `[]` | CC session ID 列表（N:1：多 CC session 續接同一 AIC session，見 §九 BindingLaw）；v3 語意＝**develop 側歷任 CCS** |
| `develop_ccs` | `null \| cc-id` | 現任開發端 CCS（單值；最後下 `/session-develop` 者，見 §十九 RoleLaw） |
| `discuss_ccs` | `[]` | 討論端 CCS 列表（不進 `claude_session_ids`，防 BackfillMissing 誤補） |
| `solo_ccs` | `null \| cc-id` | 現任 solo 端 CCS（單值；`/session-solo` 寫入，同時進 `claude_session_ids`；與 develop_ccs／discuss_ccs 互斥，ExclusiveGate，§二十六） |
| `concluded` | `true \| false` | 對話是否自然結束（有別於 archived）。預設值因 skill 而異：session-create = false；session-from-md = true（import 歸檔預設已完成）。session-update --concluded 可變更，true 需使用者確認 |
| `references` | `[[path]]` | 單向引用（我消費此資源，來源不必追蹤我）。用於外部根目錄、跨 repo 路徑等無法雙向回寫的目標 |
| `hub` | hub id 字串：`personal`｜`work`｜其他中心名（省略＝不是中心；舊值 `true` 仍可讀）| 中心 ACS 唯一判定標記；同一中心名每位使用者跨所有 repo 至多一個，位置隨中心 ACS 所在 .ai-core、不綁 KC（HubIdLaw＝`hub-acs.formula.md` §一；§二十五 HubLaw）；臨時中心另見 `hub_temp`（歷次起訖存 `.hub-temp.jsonl`）|
| `related` | `[[target]]` | session-link 寫入，雙向連結所有實體（project/task/schedule/repo/calendar/note/memory/session） |

## 三、SESSIONLIST.json（T1）Schema

```json
{
  "session_id": "{session-id}",
  "generated_at": "{ISO 8601 +08:00}",
  "turn_count": 0,
  "turns": [
    {
      "index": 1,
      "user": "{TurnsDir}/001-user.md",
      "ai": "{TurnsDir}/001-ai.md",
      "created": "{ISO 8601 +08:00}",
      "ccs": "{cc-id}",
      "role": "develop | discuss",
      "model": "{model}"
    }
  ]
}
```

## 五、index.json（T3）Schema

```json
{
  "generated_at": "{ISO 8601 +08:00}",
  "total": 0,
  "entries": [
    {
      "session_id": "",
      "title": "",
      "status": "active",
      "created": "",
      "modified": "",
      "turn_count": 0,
      "parent": null,
      "children": [],
      "project": "",
      "task": "",
      "tags": []
    }
  ]
}
```

## 二十、ReplyTemplateLaw T1–T4 模板

> **版面正本＝`{x}-template`**（套用入口 `/text-to-template {x}`）：T1＝`turn-template`／`hub-turn-template`｜T2＝`plain-template`／`hub-plain-template`｜T3＝`send-template`｜T4＝`chat-template`｜卷軸＝`scroll-template`／`hub-scroll-template`。本節不抄骨架，只留模板沒收的流程細則與落檔閘。
> **AtomBlockLaw**：T2 的 D／T 塊與中心白話的待裁／待辦／優化塊是卷軸最小裁決單位，背景須交代來龍去脈（≥2 句、不只丟編號）、現況附證據、建議附理由；SSOT＝`hub-plain-template`〈開頭律〉，機械閘＝`hub_atom.py`。

```
T1（開發端 ai turn）
待裁延續行型已廢：舊待裁只留原 turn 與原編號；φ₁₀ 閘＝t1_lint 拒延續行、CarryoverGuard 拒用既有 turn 編號、ReaskGuard 拒已有裁決的 D 再列；clarify／silent 不算裁決。
  待批、待裁一律驗 rec＋理由／∵＋例：（ReviewFormGate，不看卡的做法設定）；回可＝已核可直接實作（PhaseByVerdictLaw）。⊢ 你 的對照行落檔自動改寫成指標連結（φ₁），ReaskGuard 不檢查對照行；使用者已回或已表態者禁再列（AnsweredGuard）。
  BudgetLaw stale／缺檔時末行附 ⟪ctx 來源缺／逾時，請自行評估 /session-next⟫；over 時自動 session-next，不寫此行。
寫法（φ₂ φ₁₀）：T1LintLaw 機檢骨架（首行檔頭、≥1 行 Q 或 ⊢、禁 # 章節）；Q 行只寫事實與證據、段落背景交 T2；⊢ 行自帶背景與後果（DecisionContextLaw）；
  ⊢ 你 比照 ⊢ 待裁（TodoContentGate）：要使用者審／填／照做的東西須同行附內容、內容所在檔路徑，或指向本 T1 的 Q 行，否則 t1_lint 拒寫（詞表＝scripts/todo_content.py TODO_REF_WORDS）；
  標籤 #arch／#value 才登 FOS 版本帳本（FosLedgerSync），#routine 不登；他檔編號與術語同處附一句白話（DecisionContextLaw）；使用者問 X 好了嗎 → 先 scroll find {acs} --q X，命中只回對照行；
  D{turn} 原樣寫、落檔代換（手寫成未來輪號會改正；編號以 T1 為準，中心來源指標指不到即拒寫＝T1IdLaw，scripts/t1_ids.py）；一般檔案路徑依 RepoRelPathLaw，審核物依 hub-scroll-ledger Feed；不寫對話輸出、旁白、客套、重述提問。
  T1FieldGaps：SESSION.md `plain_by: hub`（預設關）→ develop-close 回 field_gaps（只提示）。Q 子彈以「背景：」「之前：」開頭、結論接 → 後；⊢ 待裁／待批／問題 寫「背景：」「現況：」＋rec；⊢ 你 寫「背景：」「現況：」。

T2（討論端 plain；渲染細則 plain-flow.formula.md「T2 恆為 md 渲染友善」）
急件提醒（UrgentPendingLine，261029 work 中心）：「仍未回」的舊待裁中有急件（有期限／擋住進度）→ 進度行下加一行「⏰ 急：D{n}.{k} {一句白話} 尚待你回 → 見 `….plain.md`」；不急 → 省略此行，照舊列在「一句話」下或 T 塊
引用某需求／待裁／進度所在＝寫 scroll 指標（ScrollPointerLaw，見下節）；一般路徑一檔只寫一次（RepoRelPathLaw），連結由 LinkLaw 排版生成；審核物格式依 hub-scroll-ledger Feed。
D 塊：T1 ⊢待裁、⊢待批每條一塊（PendingIsDecideLaw D68.5：待批＝要你核可才動＝待裁類、審核式、進 TASKLIST）；標題寫完整編號、缺背景拒寫（PlainIdLaw）；⊢ 你 對照行不產 D 塊。
對話直出（NamedAskLaw，h3 H3-NAMED-ASK）：討論端提到等使用者決定、後面 ≥2 項只有名稱且整段沒有建議 → 擋一次；每項要寫是什麼、選項、建議（判準＝scripts/todo_content.py named_ask_missing）。
T 塊（TodoContentGate）：出現清單／提案／草稿／空格／方案／這 N 個／照…做，塊內卻沒有 ≥2 個清單項或表格列、沒有檔案連結、也沒指向同份白話帶清單的 Q／D 塊 → plain-write 拒寫；指示詞本身所在的項不算清單。

PlainContentGate（φ₁₀，plain-write 機械擋）：標題不截半句（>40 字退到句讀，找不到拒寫）；指路節（只剩看／見／→ 路徑）拒寫、中心討論端須 cp 子卡 plain 內容再補註；同句 ≥20 字重複拒寫；已改＋路徑須說改了什麼（HollowGuard）；要你決定缺背景（PlainIdLaw）；要你做缺內容（TodoContentGate，中心直答 discuss-reply 同）。
ScrollWordLaw：對使用者講卷軸操作一律用 已閱讀（塊內加閱／已閱讀或清空本文）、已展開（點名置頂 1 小時）、已隱藏（拿出卷軸、不算已閱讀、不轉回子卡）；不寫刪除與撤銷展開；兩中心與一般 ACS 同判定（scroll.py ACK／HIDE）。
ItemIdLaw（φ₁）：每塊 ## 標題以穩定編號開頭（Q{i}｜、D{turn}.{k}｜、T{k}｜）＝卷軸單位 item；單位 id＝{acs}/{turn}/{item}，顯示一律 scroll 指標；一句話與討論端補充併成 S 排最前，順序 S → D → T → Q；item 字母 Q／S／D／T＋R／N／I／W（SSOT＝hub_kinds.py ITEM_LETTERS）；### 小節留在所屬單位、編號只用 ## 層、同份不重號；舊 plain 無編號＝整份一單位。
  ItemSplitV2：舊 plain 的 要你決定／要你做 節內粗體編號行各成 D／T、編號 H2 成 Q；既有卷軸以 scroll.py resplit {acs} --apply 換成逐 item 單位（改過未送的節不動）。

T2 變體（同骨架：至少「## 一句話」＋一節「## Q{i}｜{主題}」）
- 討論端直答 turn：只寫①使用者問了但沒推播的答案 ②已推播但仍須先回的話；只轉述推播項目或重複原話者不產檔（DiscussFlowOnlyLaw：turn-write --role discuss --kind ai 判純流程 → result=skipped、user 半步標 ai_skipped；誤判加 --keep）。
- 結案回報 plain：一句話＝哪件交辦已結案＋結果；轉換細則見 text-to-template plain

T2-hub 中心 plain：261112 起兩中心同一份 hub-plain-template（七類 💬 自由格式→🔔 提醒→📣 通知→📌 待辦→⚖️ 待裁→🔧 優化→👀 觀察，依序；TypeFlowLaw 261123；閘＝hub_plain_gate.py；流程＝references/plain-flow.formula.md §〇）。

T4（對話輸出）
適用（φ₈ ChatOut；session-mode on 的開發端／討論端／solo 端，含 hub／prod 版；中心討論端 discuss.direct_out≠false（缺鍵＝true）不適用，改對話白話直出，SSOT＝`hub-acs.formula.md` §七 HubDirectOutLaw）
標頭、分組與指標依 chat-template。
- hook 擋回後只列新寫的檔。
- 舊卷軸來源指標（φ₁）：中心轉寫自子卡的 plain／直答，指標取來源 ACS 的 {來源 acs} | {來源 turn}[| {item}]（與卷軸標頭同值，逐塊去重換行串接；pointer_own 僅除錯、禁進 T4）；中心 T4 輸出前跑 scroll.py pointer-status {中心} {指標…} --ensure：被規則藏著者自動展開、shown=false 者加全形括號原因（原因由腳本給，一般 ACS 不適用）；展開記觀察帳，同卡滿 3 次由中心討論端在 hub plain 開 ⚖️ 待裁（帳本只記案例，規則由使用者點頭；scripts/scroll_want.py）。
- 卷軸指標引用寫法（φ₁）： {acs} | {turn} | {item} 直線版（表格列內寫 \|；全形｜與斜線也認）；檔案清單給使用者點開、其餘 T1／plain 提到的卷軸項目一律改寫指標不寫路徑；說某項目還沒開工的句子同句附其指標；turn-write 跑 pointer_lint，違規回 pointer_warn（只警告）。
- 直出（φ₈）：預設靜默＝只列指標；僅本輪有 h7 注入的 ⟪直出⟫ 行才對話完整輸出（討論端不得自判）。觸發＝①指令語氣點名直出（談論規則不算）②連續追問同一議題或說卷軸看不到（20 分內，.claude/hooks/h7_direct_ask.py 判，起黏後相鄰兩輪續直出，直到換題、閒置逾 20 分或說不用）③明說急（假設語氣不算，免重講續直出，直到說不急）；否定語不觸發。直出內容由 h3 ChatRecordLaw 逐字入檔、不上中心卷軸；/session-hub-chat 恆直出；答案很短（約 300 字內）、無待裁、不需送開發端的直答同樣直接對話回覆（ShortDirectLaw，含滿額標 O 的討論端）。
```

## 二十之一、ScrollPointerLaw

```
指標（φ₁）＝{acs} | {turn} | {item}；顆粒度可只寫 {acs}、{acs} | {turn}；沿用卷軸 uid {acs}/{turn}/{item}；分隔符 |（輸入有無空格、全形｜、\| 與舊 / 皆收，一律正規化回 uid）；turn＝檔名 turn 號（011、011-012）；item＝ItemIdLaw 的 S／D{k}／T{k}／Q{i}（D365.1 的 item＝D1）。
一般 ACS 與 hub 同語法：一般 ACS 指自己，hub 顯示來源 ACS 指標（SrcUid），連結指中心 plain。
寫法：檔案內＝[指標](/{repo 根相對 plain 路徑}#L行)（/ 開頭＝工作區根）；跨 repo＝[指標](.ai-core/{ACS 內相對路徑}#L行)（AiCoreRelLink：禁 file:// 與機器絕對路徑，scroll.write_md／save 機械轉換）；對話只寫指標本身（φ₈）。
自動化（PointerLinkGate，φ₁）：turn-write（各端 ai turn）／plain-write 的 link_pointers 對 item block 內裸寫或反引號指標補 [name](path)——解析到該 turn 任一實檔（develop plain ≻ 其他 plain ≻ ai turn ≻ writer；有 item 補 #L；ACS 依本 repo ≻ 他層／他 repo ≻ archived 找），解析不到拒寫（SESSION_ALLOW_UNLINKED=1 放行）；表格列只認反引號／連結內指標並改 \|；引文行與 code fence 不動；對照行 D264.1 → 看 turn 264 落檔改寫成指標連結。
使用處：T1 ⊢ 你 對照行、T2 引用、卷軸單位標頭、被問某需求／進度在哪時依顆粒度回指標。
NamedWaitGate（φ₁₀）：等你…下一步／指示／決定／裁決／回覆 類句子同一行須帶 scroll 指標或 D{n}.{k}，否則拒寫（turn-write 各端 ai＋plain-write；引文行與 code fence 不檢查）。
```

## 二十一、turn-write 子命令（C5，turn 檔落檔登記腳本化）

```
session_views.py turn-write {[repo:]acs} --role develop|discuss|solo --kind ai|writer [--writer main] --from-file X|- [--ccs C --model M] [--inbox|--no-inbox] [--apply]
```

- 預設 dry-run（印預定路徑與 index），`--apply` 才寫；stdout 第一行＝寫入路徑。
- 取號＝SingleCounterLaw：全 ACS 單一計數線＝SESSIONLIST 全 index ∪ turns/、turns/develop、turns/discuss* 實檔前綴 max+1；全程持 `{acs}/.turn-index.lock`（flock，與 h7 user 半步共用）；O_EXCL 寫檔、占用續遞增。
- 配對（PairLaw，C9）：`--kind ai` 時，同目錄最新的 user/ai 紀錄若為「有提問、未回覆」→ 沿用該號寫 `{n}-ai.md` 並就地補 SESSIONLIST 的 ai 欄；否則取新號。`--new` 強制取新號。
- 檔名：`{a}[-{b}][-{kind}][.plain].md`，`{b}`＝合併範圍終點（如 `001-003-ai.plain.md`）；舊式 `076-078.plain.md`、`078.plain.md` 照收不改名。解析唯一來源＝`aicore_paths.TURN_NAME_RE`（session_views 同義副本）。plain 為附屬檔：不占編號、不登 SESSIONLIST 回覆欄；討論端若需回覆「已補 plain」，該回覆走 turn-write 配對同號，內文指向 plain 路徑。
- 寫入口（WriteEntryLaw，D087.2）：h7 通知輪、h3 孤兒閘的提示只給 turn-write 指令、不顯示編號；禁手寫 turn 檔名或手改 SESSIONLIST。
- 重送併號（ResendMergeLaw，D087.4）：h7 寫 user 半步前，若同目錄最新 entry 為未答 user、距 `updated|created` ≤ 120 秒、新訊息以舊文前 80% 開頭 → 沿用同號覆寫 user 檔，舊文字 append 至 entry `superseded[{text,at}]`、記 `updated`；其餘照常取新號。
- turn_count＝最大編號（非筆數）。
- 目錄：writer＝inbox_dir（split→`turns/discuss`，舊→`turns`）；ai＝develop→`turns/develop`（舊→`turns`）、discuss→`turns/discuss`；solo（r22）→ ai／writer 皆 `turns/solo`（solo ai 不驗 T1、進度行置頂；writer 預設不登 INBOX）。
- 登記：SESSIONLIST（writer→`{index,writer,path,created}`；ai→`{index,user:null,ai,created,role[,ccs,model]}`，配對時就地補 ai 欄）＋`turn_count`/`generated_at`；SESSION.md frontmatter `turn_count`（=最大編號）與 `modified`；INBOX.marker 一行 `ISO\t{writer|role}\t相對路徑`（writer 預設登、ai 預設不登，避免開發端自己的 T1 造成假未消費；`--inbox` 強制）。
- plain-write（turn-write 對稱）：`session_views.py plain-write {[repo:]acs}|{src 檔} --from-file X|- [--turn N] [--title T] [--force] [--claim] [--apply]`——ACSMode 寫 `turns_dir(develop)/{n}-ai.plain.md`（plain 不占號，沿用 ai turn 號；`--turn` 省略＝本窗唯一 plain-claim 佔位，無佔位即代跑 plain-claim）；FileMode 寫 `dir(src)/{stem}.plain.md`（無 acs、無進度行；`--claim` 只建 callback 佔位）；frontmatter（plain-template〈檔頭〉）＋進度行（task_progress）由腳本注入，本文自帶者剝除重注入；本文須含 `## 一句話`；已有實質內容需 `--force`；python 原子寫。機械閘 `.claude/hooks/h24_plain_guard.py`：Bash 重導向／tee／dd／python 直寫 `*.plain.md` 與無 frontmatter（或 ACS turn plain 缺進度行）之 Write／Edit → deny。

## 二十六、卷軸 SCROLL 與 solo 端

### 檔案（ACS 目錄根）
| 檔 | 誰寫 | 內容 |
|---|---|---|
| `SCROLL.json` | 腳本（原子寫） | 正本：`{version=2, acs, taken_by, seq, entries[], consumed_seq, machine_sha, seen_upto, edited, pending_y[], sync{floor, seen[], refs[]}, last_consume}` |
| `SCROLL.md` | 腳本接尾＋使用者直接改 | 由正本渲染；使用者在上面回覆 |
| `SCROLL-edits.ndjson` | 腳本 | Preserve 帳：`{ts, id, event=edit, machine_sha, user_text}`；只記改了未送、且被接尾／rebuild／consume 重寫碰到的單位（含總回覆 id＝`{acs}/_preface`），同 id 同內容不重記；送出不記，且送出時刪掉已送單位的舊紀錄、只留仍在卷軸上的單位（SentPrune，D255.1） |
| `.scroll.lock` | 腳本 | flock：接尾／重產／收走互斥（送出時討論端正在接尾 → 序列化） |
| `.scroll-editing` | Cursor 擴充 | SCROLL.md 有未存內容**或最近 25 秒有按鍵**時存在（0.3.3 ActiveMark，每 5 秒巡、逾 120 秒視為過期）→ 腳本不寫磁碟，改由擴充於 buffer 內接尾；停手且已存才撤標並補寫；0.3.5 RealKey：只有讓 buffer 變未存的變更算按鍵（腳本寫盤後的自動重載、存檔參與者不算，否則每次背景寫盤續 25 秒永不熄）；內容帶 `dirty` |
| `.scroll-save-req` | consume（SendCut） | buffer 未存時 consume 讀檔前寫入；擴充存檔後刪除（腳本等 ≤3 秒，逾時照磁碟判、回 `buffer_saved:false`） |

寫盤防撞（φ₄ φ₅，不靠擴充）：
- QuietGuard：現檔 sha≠machine_sha 且 mtime 在 QUIET_S（20 秒，AICORE_SCROLL_QUIET_S）內＝使用者編輯中 → 背景寫盤延後（mode=deferred, why=quiet），單位維持未渲染，下次 sync／hub-refresh／/session-reply 再接。
- WriteQueue（scroll_queue.py）：未寫進（deferred／conflict）者落 SCROLL-queue.json、背景每 5 秒補寫（answer 先等 60 秒）；成功、無變動或明確失敗才結束（失敗時答案存 ai turn）；回報走 scroll drain --report 或 h7 注入 ⟪scroll-write⟫ 一行轉告，每筆只報一次；consume 送出時寫前衝突只留殘標頭，不排隊。
- AskHide／AskWaitHide：中心卷軸提問塊送出即收起（留 asked_sha＋ask_body＋等答中＋hold_hide）；scroll answer 接上答案才整塊（? 片段＋原文＋答）接尾浮出（狀態已答待閱）；等答塊不論被哪條路翻回，存檔前（scroll_state.settle）一律收回；移出正本時連提問副本（asked_parked_meta）一起停放。狀態衝突見 scroll-state-precedence.md。
- Expand：被行數上限省略的單位用 scroll expand {中心} {acs}[/turn[/item]]… --apply 列入你指定（hub --add）並全量重排，預算中優先（僅次於改過的字／等答／待批）、仍守上限；指定太多時最舊先省略；rebuild --only 不越上限。
- CompareBeforeWrite／GhostGuard：所有寫 SCROLL.md 的路徑寫前再讀一次，與讀檔時不同 → 不覆蓋（md_conflict）；標頭對到已不在正本的單位（含舊式連結、同 uid 第二標頭）＝殘標頭，當切節邊界整塊略過不復活，回傳 ghost[]。

entry（＝單位）＝`{seq, uid, item, group∈{已回覆, 已回報, plain, 待批}, path（repo 根相對）, acs（來源 ACS）, ts, sha（原檔）, body_sha（渲染本文＝單位 machine_sha）, rendered, id?, note?}`。
uid＝`{acs}/{turn}/{item}`（turn＝檔名 turn 號 `011`／`011-012`，非 turn 檔＝檔名去 `.plain.md`；item＝T2 ItemIdLaw 編號 S／D{k}／T{k}／Q{i}；無編號＝省略 item 段；待批＝`{acs}/pending/{D…}`）。
`taken_by`＝接管本 ACS 的中心 ACS 名（null＝一般；永久直到撤管；舊欄 `scroll_target` 讀入即轉）：被接管時本 ACS 照常寫自己的 SCROLL.json，不搬檔、不清空，中心讀子 SCROLL.json 聚合。TakeoverTruthLaw：接管真相＝hub cards（卡欄 `Takeover`／檔頂 `_takeover: all`，判定唯一入口 `sv.taken_by`／`persona_paths.taken_by`），`taken_by` 只是推導快取，`load` 讀入即以真相校正；SESSION.md `hub_managed: true`＝反正規化旗標（hub-ledger lint 雙向核對）。
`consumed_seq`＝已送出單位的 seq 上限（消費指標）；送出單位不留內容（正本＝寫出去的 writer turn）。
檔名可參數化（ScrollName，雙中心各一組）：`scroll … --name NAME` 或環境變數 `AICORE_SCROLL_NAME` → `{NAME}.md`／`{NAME}.json`／`{NAME}-edits.ndjson`（鎖 `.{NAME}.lock`）；預設 `SCROLL`。
JSON 而非 yaml：只給機器的高頻流水用 JSON（同 TASKLIST／CALLBACKS），人會改的（hub-cards 的 References 等）才用 yaml；中心卷軸＝hub-cards（yaml）⊕ 各子 ACS SCROLL.json 聚合，細節交中心 ACS。

### SCROLL.md 節格式

版面正本＝`scroll-template`（一般卡）／`hub-scroll-template`（中心）；同檔單位順序 S → D → T → Q；無編號的檔（如 references 報告，ReportOrder）整檔一單位。

單節免分隔線；新單位恆接尾（AppendLaw：新檔＝現檔位元組＋尾段，腳本自驗 startswith）。
LinkHead＋ChildUid（φ₁）：標頭恆一行 markdown 連結 [{指標}]({連結})，不加前綴、卡名、粗體；同 repo 連結＝/ 開頭 repo 根完整路徑＋#L行（工作區根）；跨 repo＝.ai-core/{ACS 內相對路徑}#L行（AiCoreRelLink，禁 file://）；子卡與中心卷軸同式。
SrcUid：中心轉寫的 plain（writer-callback-{子 acs} 回報 ∪ writer-{他 acs}）單位 uid 顯示來源 ACS 的真實 uid {來源 acs}/{來源 turn}[/{item}]（來源 turn 取回報原檔，順序：來源 ai turn 路徑 ≻ T1 第 N 輪 ≻ N-ai.md ≻ 來源 writer 路徑 ≻ SESSIONLIST 建立時間）；只有中心自建 plain 用中心 uid；撞同一來源 uid 取最新；連結仍指 hub plain；/session-reply 點子卡 uid 先取 hub plain 單位、沒有才取子卡 plain。
中心大卷軸：無卡區首行；版首各卡最新進度為表格（欄位 SSOT＝hub_layout.toc_cols；Turn 欄＝編號純文字；主線層級優先、同層 Priority 0–100 高→低、各卡區同序；進度＝卡綁 Task 的 TASKLIST 完成比；機器列以第三格＝ACS id 認、parse 只剝這種列）；中心自己一列卡名加（中心端）。
writer turn 內單位標頭同式：`[{指標}](/{repo 根相對}#L行)`（writer 落點目錄由 turn-write 定 → 用工作區根連結；他 repo 檔＝絕對路徑）；提問塊在行尾加「　？提問」。中心送出判定以連結目標換回 hub uid。

### 收哪些檔（`scroll sync`，h3 Stop 對 discuss／solo 自動執行）
- develop 目錄的 plain（`{n}-ai.plain.md`、`{a}-{b}.plain.md`；claim 佔位未寫完者下次再收）→ group plain
- `*-writer-callback-*.plain.md`（結案回報 plain）→ 已回報
- `turns/discuss*/`、`turns/solo/` 的 `{n}-ai.md`（內容只有「見已推播」者不收；純流程直答本就不產檔）→ 已回覆（卷軸內部分組名，非對話 T4 標頭）
- writer 檔（已推播／已投遞）一律不收；首次 sync 以使用者最後一則回覆為界（親寫 writer-main ∪ 討論端轉送 writer-{本 ACS}／舊名 writer-discuss，取最後一筆），之後以 floor（回補窗 60 號）＋seen 去重
- plain 對應 T1 中涉 FOS skill 改動的 `⊢ 待裁 D…`（含 skill／contract／hook／L1／L2 等字樣）→ 記入 `pending_y`（首輪不另成節，plain 內已有「要你決定」表）

### 對話框貼 plain 路徑＝點名送出
- 你在對話框行首貼 `.ai-core/sessions/{acs}/turns/{n}-ai.plain.md`（或 `{n}-writer-*` 的 plain、`turns/…`、反引號包住也算），沒下 `/session-reply`，就等於 `/session-reply {acs} {n}`：h7 偵測後讓討論端／solo 端跑 `scroll consume {acs} --paste {本輪 user turn}`。
- PasteId：整行只有 `{acs}/{turn}[/{item}]` 裸編號或 scroll 指標 `{acs} | {turn} | {item}`（有無空格、全形｜皆可；可多行、反引號、前後「？」）同效＝點名該塊；句中夾帶、項目符號列的編號不算。一般 ACS 與 hub 共用。
- 你在路徑下面（或同一行後面）寫的字＝對那個 turn 的回覆，逐字放在 writer turn 最上面；貼路徑＝對整份 plain 一次回覆：那個 turn 沒被逐塊回應的單位＝靜默同意、跟著清空，其他單位不動。
- 一次貼多個路徑＝多個點名；某個路徑在卷軸已無單位（送過了）就略過，底下附的字併進總原話送出；全部對不到＝照一般對話處理。以 `>` 開頭的引文行、句中夾帶的路徑不算。

### 使用者標記（φ₆ Marks；scroll_plan.py／scroll_dismiss.py／scroll_snooze.py）
- 判定只認使用者在塊內加的行（AI 原文沒有的行）的行首字，單位＝item，一般 ACS 與 hub 共用。
- ？（AskMark）：任一行是 ? 或以 ？／? 開頭＝整塊提問，前後字都當原話逐字送出（writer turn 標頭加 ？提問）；標頭後獨立一行 ?＝請講白話補背景、某原文行前加 ?＝請解釋該行（AskExplain）；不記已閱、不算待批 y，由討論端答（答不了轉開發端照樣等答）；回傳 ask[]／waiting[]，帳在 SCROLL.json asked；原樣再送＝仍等答、再改字＝重問、拿掉 ? 或加閱／刪塊＝清；貼 plain 路徑行前後加 ？只限沒下 /session-reply 的 PasteReply；同次混送時有 ？走提問、改過走回覆、清空／標閱已閱、沒改留著。
  答案接回（AskLink）：新接上的 item 標題點名等答單位，或本文逐字含你的 ? 行且只對上一塊 → 接進原塊（答：）、來源 item 藏起（AnswerInBlock）；原塊全文保留、答案只附塊尾（AnswerKeepsOriginal）；答案來源含本 ACS plain／ai turn 與子卡回報副本 {n}-writer-callback-{子}.plain.md（CallbackAnswer），你的回覆／交辦 writer 檔不算。機械點＝scroll_reply.py（記 asked、answer）、scroll_ingest.py（ask_target／auto_answer／answer_owner）；測試 test_scroll_asklink.py、test_scroll.py（asklink）；他卡遇答案沒接回一律轉擁有者卡。
- ％（ExpireMark）：行首 %／％ 後接空白／行尾／中文（%d、50% 不算）＝已過期，後面的字當說明；送出前由 scroll_dismiss.expire_mark 換字，走既有已過期回覆流程（原話轉回子卡、單位送出、UserDismiss 記帳）。
- ＠（SnoozeMark）：行首 @／＠ 後接空白／行尾／時間詞（@name 不算）＝整塊稍後再看：不算回覆、不算已閱、不轉送，送出時拿下並記 state=snoozed＋snooze.until；時間詞認 下午／中午／晚上／早上／明天／3h／30m／2d／18:00 與自然語言（半小時後、下週、下午 3 點半…，可黏寫）；單獨 @＝等該卡標記當下最新 turn 之後有新 turn；認不出 → 先藏 1 小時並回傳 snooze_unparsed[]（含 ask），回覆端須轉告改寫。到期不單獨寫盤，下一個寫盤時機浮出（scroll_state.guard）、點名展開立即回；等答塊與待批不收 @。

### 「@」＝稍後再看（SnoozeMark）
- 比照「？」：卷軸某單位裡你加的任一行（AI 原文沒有的行）以「@」（全形「＠」同義）開頭、且「@」後接空白／行尾／時間詞＝整塊稍後再看（`@name` 這類提及不算；不用「~」、不留相容別名）：**不算回覆、不算已閱、不轉送**，送出時從卷軸拿下、記 `state=snoozed`＋`snooze.until`。
- 時間寫法：`@ 下午`（今天 13:00，已過則明天）、`@ 中午`（12:00）、`@ 晚上`／`@ 今晚`（19:00）、`@ 早上`／`@ 上午`（09:00）、`@ 明天`／`@ 明早`（明天 09:00）、`@ 3h`／`@ 30m`／`@ 2d`（也認「小時／分／天」）、`@ 18:00`；時間後面可接字（`@ 下午在顯示`），也可黏著寫（`@下午`、`@3h`、`@半小時後`）。**自然語言（/T1「@ 半小時後再顯示」被當等新 turn、立刻浮出）**：`@ 半小時後`、`@ 一個半小時`、`@ 兩小時後`、`@ 三十分鐘`、`@ 過 1 小時`、`@ 30 min`、`@ 晚點`（1 小時）、`@ 等一下`（30 分）、`@ 明天下午`、`@ 後天`、`@ 下週`（下週一 09:00）、`@ 下午 3 點半`。單獨 `@`＝等該卡有新 turn 再出現，基準＝**標記當下**該卡最新 turn（中心卡上的子卡回報副本看來源子卡，中心自己長 turn 不叫醒）。`@` 後有字但認不出時間 → **不靜默當等新 turn**：先藏 1 小時，/session-reply 回傳 `snooze_unparsed[]`（含 `ask` 一句），回覆端須轉告你改寫。
- 到期後**不單獨寫盤**：下一個寫盤時機（/session-reply 或回報到達）重新浮出（`scroll_state.guard`）；你點名展開（expand）立即回來。等答（`asked`）塊、待批不收 `@`。
- **塊裡另外寫了字就不延後（SnoozeSaid）**：除「@ 時間」外另起一行寫的字（`?` 提問、`>` 引用、`@某人`、一般文字、第二條認不出時間的 `@ 字`）→ 整塊照提問／回覆逐字送出（含那行「@」），回傳 `snooze_off`（{單位: 你寫的時間}），回覆端須轉告「這塊已送出、沒延後」。只另寫「閱」或「隱藏」、只有多條時間標記、或編輯器只重排了版面（表格補齊欄寬等）→ 照舊延後。整份送出、點名、貼路徑三種送法相同。
- **時間後面同一行接的話（SnoozeNote）**：`@ 明天 先跟小王確認` → 照舊延後、這句不送出；塊再出現時標題下多一行「⏰ 你延後時寫的：@ 明天 先跟小王確認」，多次延後依序累加。回傳 `snooze_note`（{單位: 原字}），回覆端須轉告「這句沒送出，到時會附在塊上」。時間後面整句只是「再顯示」「先不要顯示」「再看」「再提醒我」（及「今天不要」）才不算你的話；其他字、問號、表情符號都算。用 `scroll unit show`／`expand`／`top` 提前叫回，那句也會附上。
- 回傳 `snoozed`（{單位: 規格}）＋`snooze_unparsed`（認不出時間者）。程式：`scripts/scroll_snooze.py`（解析／到期）、`scroll_plan.plan_consume`（判定）、`scroll_state.kept_marks`／`snooze`／`guard`（狀態轉移）。擁有者＝卡 `260101-demo-0e386e`。

### 卷軸單位狀態帳（UnitStateLedger）

- 每單位一欄 state（＋state_why、state_ts、rank）；送出清掉的單位留 sent_book 墓碑 {state: sent, sent_at, h}（上限 4000；擋同來源被重新收進＝SentTomb：出了回溯窗 SYNC_WINDOW 60 號再留 7 天、無回溯邊界送出後 30 天刪，只在寫盤時機順手清；scripts/scroll_tomb.py）；scroll status 回 states 統計。
- 狀態列舉：`pending` 尚未浮出｜`shown` 已呈現｜`hidden_rule` 規則隱藏（`state_why`＝規則標籤，白話原因查 `scroll-hide-cases.ndjson` 各案例 why；規則歸屬查 `scroll-hide-ledger.json` labels）｜`hidden_user` 你隱藏｜`snoozed` 稍後再看｜`edited` 已改未送｜`deleted` 已刪未送｜`asked` 等答｜`sent` 送出已清。
- 轉移表（`scripts/scroll_state.py` 的 `TABLE`，唯一改 `state` 的函式＝`transition()`）：

| from | 允許 to | 限制 |
| --- | --- | --- |
| pending | shown、hidden_rule、hidden_user、snoozed、asked、deleted、sent | — |
| shown | edited、deleted、asked、hidden_user、snoozed、hidden_rule、pending、sent | 不受關係型規則（焦點外、換句話重複、純對照行、純派工、他中心呈現、stale）回溯拿下（ShownSticks）；取代類（重複、DecisionOnce、ReminderOut、InterimOut、RepeatGate——同內容另有等價新版看得到）照退場 |
| edited | shown、deleted、asked、snoozed、hidden_user、sent、pending | 同 shown |
| hidden_rule | pending、shown、hidden_user、snoozed、asked、deleted、sent | — |
| asked | shown、edited、deleted、hidden_rule、snoozed、hidden_user、sent、pending | 畫面＝原文＋你的字＋「答：」區塊（AnswerKeepsOriginal） |
| deleted | shown、edited、sent | — |
| hidden_user | pending、sent | 回 pending 只准你點名展開（reopen） |
| snoozed | pending、sent | 回 pending 只准到期（wake）或你點名展開 |
| sent | pending | 只准你點名展開（ReopenLaw）；其餘一律擋＝已送出不還原 |

- φ₃ 運作：state 唯一真相；規則只呼叫 scroll_state.set_state／hide／unhide／dismiss（內部經 transition），被擋的轉移什麼都不改；omit／hub_dup／dismissed 只是 state 的投影（_project() 寫出），rendered 保留為物理事實，shown／pending／edited／asked 由 settle() 細分；讀取點只准 visible／to_draw／hide_tag／omit_kind／is_deleted／sort_key（test_scroll_state_only.py 掃舊欄位與直寫）；守門 load_guard() 在 scroll_store.load：sent_book 有而你沒點名展開者一律 sent 不還原、稍後再看到期回 pending；排序由 set_rank() 寫 rank，新單位接最後；你明說重設焦點名單（scroll_state.refocus）期間關係型規則可拿下已呈現單位；舊帳（state_version<2）首次載入重算一次。
- 判讀：顯示＝`state ∈ {pending, shown, edited, asked}`；已回覆＝`sent`；靜默同意＝沒改的已讀單位在送出時 `→ sent`；異動＝`edited`／`deleted`／`asked`。
- 擁有者＝卡 `260101-demo-0e386e`；測試＝`tests/test_scroll_state_moment.py`、`tests/test_hub_shown_sticks.py`、`tests/test_scroll_state_only.py`。

### 寫盤時機（WriteMoment）

- φ₄：中心 SCROLL.md 只在三種時機寫，每時機恰一次原子寫（OneWrite：剪已送＋答案接回＋重排疊在記憶體，LandGuard 比對後一次換檔）：
  - reply（scroll consume）：只剪已送單位，剪塊 CAS 立即真寫盤；重排改請求一次 report；剪時你又存檔（CAS 不符）→ 在最新版本上即時剪殘塊（GhostHeal reply_heal）。
  - report（回報到達：子卡 sync＋hub-refresh 新單位、討論端新回覆、AskLink 接回）：連發合併成 SCROLL-queue.json 一筆 hub-moment，每筆把觸發推到現在＋20 秒（AICORE_SCROLL_MOMENT_QUIET_S）、不晚於首筆＋90 秒（AICORE_SCROLL_MOMENT_MAX_S），屆時跑一次全量 resort；編輯中／120 秒安靜期照舊延後，UserFreeze 不擋。
  - user（你明說：expand、hub --resort/--add/--drop/--force、focus --apply、rebuild、answer／ask-clear、snapshots --restore）。
- 其他背景（hub-refresh、sync、render、彙整、佇列補寫、進場刷新）只更新 SCROLL.json，無新單位不請求時機。
- 回覆與回報分開（ReplyExtractFirst，φ₉）：送出第一步回覆原文落 .scroll-outbox/（WAL）並標 sent 存正本，之後轉回子卡、重排、響鈴、prod 同步皆慢處理，失敗不使已送單位浮回（guard 擋）；WAL 殘檔於下次 /session-reply 或寫盤時機前補寫中心 writer turn（原話已寫則不重寫）、補標 sent、刪 WAL（scroll_extract.py）。
- 背景轉送（ReplyRelay＝transactional outbox＋idempotent consumer，φ₉）：剪塊前每個子卡目標先寫待送紀錄 .scroll-outbox/relay/{送出編號}~{n}-route.json（fsync；子卡單位記 routed_pending、轉送前不聚合回來），單一 drainer（scroll relay {中心}，.scroll-outbox.lock 非阻塞）依序：子卡 writer turn＋清子卷軸＋callbacks → 響鈴 → 重排 → prod；紀錄 {key, status∈pending|done|dead, attempts, next_at}；收端冪等（writer turn 末行 <!-- relay:{key}#{段} -->、callbacks 依 writer_turn 去重、響鈴 10 分鐘去重）；中斷由下次 consume／report 請求／scroll relay 補拉；多窗並發以 .scroll-reply-wait 讓位（Preempted 重請求）；失敗退避 10 秒／1 分／5 分（AICORE_SCROLL_RELAY_BACKOFF）後 dead，已送不回滾，中心加未送達單位（附原話與 --retry 指令）；回傳 fast_clear.landed、relay.next（scroll relay {中心} --wait 900 --report --id {送出編號}）；程式 scroll_relay.py、測試 test_scroll_relay.py，直呼 consume() 維持同步轉送。
- 可驗：每時機記 {"event":"moment","op":"reply|report|user","id":…,"lands":N}，scroll_moment.report_counts 統計次數與時機外落地（stray_writes）；程式 scroll_moment.py、scroll_store.py、scroll_queue.enqueue_moment；測試 test_scroll_state_moment.py、test_scroll_reply_land.py、test_scroll_reply_extract.py。

### 別的通道已回／已裁 → 移出（ReplyRef＋DecidedOut；`scroll sync` 與 `scroll consume` 都先跑）

- DecidedOut：`pending_y` 與待批單位的 D 編號經 `session_views.decided_ids`（ReaskGuard／callbacks 共用：`verdict:` 行、writer `> D… y` 原話；silent／clarify 不算）判已裁 → 移出、不再重列；新待批首輪已裁者不記
- ExitOne（scroll_exit）：單位離開帳本只有 `scroll_exit.leave(理由, 執行者, 原話)` 一個出口；理由須在 `REASONS`，執行者須合該理由，記進 `SCROLL-events` 的 sent 事件。AI 代按已閱＝`scroll unit seen --q 原話`（無原話拒絕，超過 5 塊先列清單）；使用者只授權照做＝`scroll unit adopt --q 原話`（塊留著，不算已閱）；`ack` 已拆不再收；刪總帳看過的＝`purge --ledger-seen`
- VoidOut：`verdict: D…=void`（作廢、被他項取代）＝已裁；plain「要你決定」單位（`{turn}/D{k}`＝`D{turn}.{k}`）的編號被作廢 → 該單位也移出（accept／modify 等一般裁決不移 plain 的 D 單位）
- Preserve 優先：你在卷軸上改過未送的單位一律不移（回傳 `preserved[]`）；擴充編輯中延後。回傳 `answered[]`／`decided[]`／`pending_decided[]`

### ReplyEdge（`scroll consume`；/session-reply）

| 情境 | 判定 | 結果 |
|---|---|---|
| SCROLL.md 缺檔、清空，或全文刪除（只剩分隔線／路徑標頭，已讀節本文全刪且無總回覆）（正本仍有節） | 分不出「全看過」與誤刪 | `missing`（`reason`＝absent｜wiped）：依正本重產、正本不清，turn 請使用者確認 |
| 整份未改（現檔 sha＝machine_sha 且從未改過） | 還沒看（推翻 turn 414 Q1） | `unchanged`：全部留在卷軸，不當同意 |
| 節未改（含 LayoutBlind 純排版差異：表格補齊、空白換行、項目重排、項目符號後換行、粗體標籤後換段、連結 `[x](y)`↔反引號路徑、編輯器補的 `\_`／`\*` 跳脫） | 還沒看（大卷軸漏看正常，不得當同意） | 留卷軸，回傳 `unseen`（筆數）；一般 ACS 與 hub 同規則（取代 HubAckGuard） |
| 標頭在、本文清空（原本有內容）／本文只寫或原文後只加 y／閱／已閱／可／同意（ConsentMark；待批只認閱類，y 須當回覆送） | 已看、無意見 | 列入「+ 已閱、無意見」行 |
| 整塊砍掉（標頭 `{acs}/{turn}/{item}` 連本文都不見） | 看過（DeletedOut／DeleteSticks） | 列入已閱、不補回。照舊補回並回傳 `restored[]` 的例外：待批；存回舊畫面時你畫面上還沒有的單位（StaleBase）；剛落地或沒落地成功、你還沒看到的單位（LateLand）。用選擇器點名時，其餘被砍的這次不送也不補；全部標頭都不見＝`missing/wiped` |
| 節有改 | 使用者回覆 | 整節逐字（含保留的 AI 原文）進 writer turn |
| 第一節之前的文字 | 總回覆 | 置於回覆最前 |
| 使用者最後存檔之後才接上的節 | 未讀（每次寫盤記 machine_sha；寫盤時現檔≠machine_sha → 之前的節都算看過） | 不消費，留到下一份卷軸 |
| 選擇器：/session-reply {acs} {turn[/item]}[-{turn[/item]}]（如 389Q1、389Q1-389Q4、389-401；可多個；自然語言 389 到 401 等價；--only 已廢） | 點名＝看過；turn 範圍＝編號介於頭尾；含 item 範圍＝依卷軸順序（S→D→T→Q）連續段 | 只處理點名單位（改＝回覆、未改／閱／刪除＝已閱）；總回覆與未點名單位不動；對不到 → no_match 整批不送；一次點名超過 5 塊且含未改的（編號、範圍、貼編號、貼路徑同）→ `confirm` 整批不送、列 `untouched[]`，使用者確認後同一指令加 `--expect {n}`（只認先列過的那份清單：沒列過、塊數不同或多了別的塊 → 重列不送；NamedConfirm，`scroll_named_confirm.py`）；等答中的塊再點名仍等答 |
| 中心卷軸的選擇器 | `{acs}`＝單位所屬 ACS：中心窗回子卡單位寫 `/session-reply {子 ACS 或 slug} 389Q1`（腳本收 `scroll consume {中心} {子 ACS} 389Q1`，或單一 token `{子 ACS}/389/Q1`） | 不帶子 ACS＝只指中心自己的單位（各 ACS 編號互不相干） |
| 路徑標頭被改壞 | 依節序以「--- 後首行」對回；數量不符 | 對回成功照常；否則併入前一節的回覆 |
| 卷軸本來就空 | — | `empty`：turn 記「卷軸無內容」，不轉送 |
| 已閱口令：任一處一行 270 以下閱（亦 以前／之前，須帶方向詞，不收 ≤ 符號） | 270 以下（含）全看過 | 以下未改單位（含存檔後才接上的）列已閱清掉、之後留卷軸；改過照回覆送；待批不收；口令行不送出；範圍＝同檔、依各單位 turn 號；回傳 ack_upto／ack_cmd／ack_beyond |
| 中心卷軸已閱口令（卡節內，或總回覆區帶前綴 {acs} 270 以下閱） | 只指該卡 turn 編號 | 只清該卡範圍未改單位；不帶前綴＝只作用中心自己的單位 |
| 中心卷軸已讀判定（證據、不看開窗） | 開窗≠看過 | 被接管卡子卷軸未清單位全收；只因中心送出過、使用者回過、已裁三種證據移出 |
| 中心卷軸自動彙整 | 子卡新 plain、中心卷軸停在舊彙整 | 子卡收工同步後 h3 背景跑 scroll.py hub-refresh {子 ACS} --apply；中心進場排入背景彙整一次（不等寫完）；手動 hub 仍可用 |
| 已閱行＋舊單位拆 item（scroll.py resplit {acs} --apply） | 轉回子卡的已閱清單每卡一行 | 連號 A-B、不連號逗號；resplit 原位換成逐 item 單位，改過未送的節不動 |
| 你指定列入中心卷軸 scroll.py hub {中心} --add {acs}[/turn[/item]]（--drop 撤銷） | 不在中心的 ACS／turn 也要看 | 子卷軸有的照收、沒有的依原檔補；預算中最優先（LineCap ②）；送出後不再收回 |
| 中心卷軸行數上限 LineCap（φ₇） | 上限見 hub-acs φ₆（AI_CORE_HUB_MAX_LINES 只能調低，下限 200）；預算＝上限 − 總回覆 − 版首目錄 − 底區 | 分層：①改過未送／等答／待批 ②你指定 ③各卡最新 turn ④待裁 D ⑤其餘；③–⑤依 Priority 加權輪流（每輪每卡 1＋分數÷25）；預算外 omit 不畫、不算已渲染、點名也不算已閱；目錄「未顯示」欄只列省略的輪數與項數；scroll.compose／flush／tail 驗行數超過從尾端省略（你的字、待批、目錄不省略）；改過卷軸接尾會超限 → 改重排（CapResort） |

writer turn＝T3 格式 `⟨main|--verbatim|seg i/n⟩`、原話以 `>` 逐字、**不引用卷軸路徑**；過長分批切多則（MultiTurn，單則約 6000 字：先依節打包，單節超長再依段落切、續塊標「（承上，續）」；段內與程式碼區塊內不切）；`--to-develop` 同時登 INBOX.marker（＝session-send 給開發端），事後補登用 `forward`；`--supplement` 加末段 `+` 行（verdict 等，≤3）。
送出後（Accumulate）：送出單位（回覆＋已閱）從 SCROLL.md 與 SCROLL.json 移除（不記流水、不留內容，只推進 `consumed_seq`）；比你回到的輪次新的未改單位、未讀、選擇器未點名單位留在卷軸；整塊砍掉（DeletedOut）與同卡 turn ≤ 你回到的輪次之未改單位一併當已閱清掉，改了未送的原文原位保留並記 Preserve 帳；未見「D… y」的待批項（PendingY）重列；待批項每輪續列直到明確 y（SkillChangeConsentLaw）。

Preserve（φ₅）：改寫閱讀面前逐單位比 body_sha，改過的原文原位保留（只移位不改字）並記 SCROLL-edits.ndjson；rebuild --discard {id} 才重產該單位。

### 子命令（`session_views.py scroll …`，皆輸出單一 JSON，寫入類預設 dry-run）

```
scroll sync    {acs} --apply                       本輪新檔自動接尾＋移出別的通道已回／已裁單位（h3 Stop 呼叫）
scroll append  {acs} --path P [--group G] --apply  指定檔接尾
scroll render  {acs} --apply                       未渲染節接尾（缺檔則整份重產）＝ /session-scroll-update {acs} render
scroll rebuild {acs} [--only ID]… [--discard ID]… --apply  依正本重產；改過的單位保留＝ /session-scroll-update {acs} rebuild [--only ID] [--discard ID]
scroll tail    {acs} [--mark SEQS]                 Cursor 擴充 buffer 接尾用（readable-autoformat 0.4.0 直呼，scroll-path.txt）
scroll consume {acs} [選擇器…] [--role discuss|solo] [--to-develop] [--supplement S]… [--verbatim-all] --apply
scroll forward {acs} --turn REL --apply            consume 後補登 INBOX
scroll pending {acs} list|add|resolve [--id D --text T --src P] --apply
scroll target  {acs} --set CENTER | --clear --apply  接管登記＝寫該中心 hub 卡欄 Takeover（＋hub_managed、taken_by 快取；別名 takeover）；本 ACS 照寫自己的卷軸，中心聚合讀取
（各子命令皆可加 --name NAME 指定卷軸檔名，預設 SCROLL）
scroll status  {acs}
```

### solo 端

- 進場：`session_views.py solo-enter {[repo:]acs} --apply [--force] [--prod]` → `solo_ccs←self`、`claude_session_ids += self`、state `{role: solo, persistent: true}`、建 `turns/solo/`、consume-mark（solo 是本 ACS 信箱唯一消費者）。
- ExclusiveGate：`develop-enter`／`discuss-enter`／`solo-enter` 共用 `exclusive_gate`——對方登記中且在線（`~/.claude/sessions` 存活 pid）∧ 未帶 `--force` → `result=ExclusiveGate`＋`ask`（模型問一次，y 後加 `--force`）；`--force` 或對方離線 → 清對方登記（solo 進場清 develop_ccs／discuss_ccs／discuss_last；接力端進場清 solo_ccs）。被清的一方 h7 下一輪 `mode_registration_ok` 不成立 → 自動關 mode（做完當輪才停）。
- `/session-mode off`：solo 端讓出 solo_ccs。h3：discuss／solo 收工自動 `scroll sync`；solo 不走 H3-NEXT 交棒閘。

