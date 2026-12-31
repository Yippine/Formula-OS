---
name: chats-contract
description: "Entity Contract for chat：Pool/View/Bundle 三層律+NDJSON Schema+GC規則。Auto-loaded by chat-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
type: contract
context-cost: light
dedup: session_singleton
blocked-by: [ai-core-contract]
blocks: []
references: []
related: [chat-update, chat-read, chat-bundle-create, chat-sort, chat-archive, chat-link]
scope: domain
domain_tag: gws
---

# Chats Contract
## 定義
$$\text{ChatEntity} = \text{Pool}(\text{SSOT, append-only}) + \text{View}(\text{transient}) + \text{Bundle}(\text{transient staging}) + \text{Metadata}(users + spaces + update\text{-}state)$$

## 規則
## Law 0: 資料來源律（SourceLaw）
$$\text{Source} = \text{Google Chat}(\text{個人帳號（`$PERSONAL_GMAIL_ACCOUNT`，AI Core config }\texttt{.ai-core/config/.env}\text{ 定義，skill 不寫死）：同仁改用個人 Chat 後之 DM／空間}) \;\text{via}\; \texttt{gws}(\text{現行登入，專案＝`gws auth status` 的 project_id}) \wedge \text{需 chat.* scope}$$

$$\text{GwsRouteLaw}：\text{AI 即席讀 Chat／Drive／Gmail／Calendar}\to\text{官方 }\texttt{gwscli}；\text{確定性腳本（chat-update 全量同步）與 gwscli 缺口（依 message\_id 取單則、原生附件）}\to\texttt{gws}；\text{SSOT＝}\texttt{chats-contract/references/gwscli-route.formula.md}$$

$$\text{公司 Workspace 空間} = \text{已不存在} \Rightarrow \text{既有 Pool}(\texttt{messages/*.jsonl}) = \text{歷史唯讀資料，不刪、不覆寫}$$

$$\text{gws chat *} \to 403\;\text{insufficient scopes} \Rightarrow \text{停止該 space 同步} + \text{提示使用者跑 }\texttt{gws auth login --scopes \{現行 scope\},chat.spaces.readonly,chat.messages.readonly,chat.memberships.readonly}\text{（預設 login 不含 chat scope）}；\;\neg\,\text{AI 自跑 login}$$

$$\text{個人帳號可見範圍} = \text{依官方前置條件（Chat API 需 Workspace 帳號）待使用者加 scope 後實測一次確認}$$

## Law 1: 存在律

$$\text{chat} \in \texttt{.ai-core/chat/} \Rightarrow \text{Entity}(\text{by 目錄律})$$

$$
\text{Root} = \texttt{.ai-core/chat/}: \begin{cases}
\texttt{messages/\{spaceId\}-\{displayName\}.jsonl} & \text{Pool・永久・SSOT（chat-update 寫）} \\
\texttt{views/\{view-slug\}.jsonl} & \text{View・暫存・GC=刪除（chat-read 寫；命名見 Law 8）} \\
\texttt{bundles/\{view-slug\}-\{n:02d\}-\{content-slug\}/bundle.jsonl} & \text{Bundle・暫存 staging（chat-bundle-create 寫；命名見 Law 8）} \\
\texttt{users.json} & \text{userId 對照表} \\
\texttt{spaces.json} & \text{spaceId 對照表（含 spaceType）} \\
\texttt{.update-state.json} & \text{同步游標}
\end{cases}
$$

$$\text{DM 律}: spaceType = \texttt{"DIRECT\_MESSAGE"} \Rightarrow displayName = \text{對方姓名（chat-update 建立 spaces.json 時 resolve；不得存 "(DM)"）}$$

$$\text{格式律}: \texttt{.jsonl} = \text{append-only 記錄列表（多筆記錄）};\quad \texttt{.json} = \text{單一結構化文件（Metadata）}$$

$$\text{注：chat/ 除 bundles/\{slug\}/ 的暫存 .md 外不含 .md 檔案}$$

## 架構：Law 2: 三層律

$$\text{Pool}: \text{永久} \cdot \text{append-only} \cdot \text{raw IDs} \cdot \text{message.name = unique key（去重守衛）}$$

$$\text{View}: \text{resolved 名稱} \cdot \text{篩選衍生} \cdot \text{暫存（全部 bundle dispatch 後 GC）} \cdot \text{可從 Pool 重建}$$

$$\text{Bundle}: \text{語意切割衍生} \cdot \text{暫存 staging}；\;bundle.jsonl \xrightarrow{mv} \texttt{\{task\}/resources/} \wedge \xrightarrow{\text{convert}} \texttt{\{task\}/references/\{slug\}.md}\text{（主檔必建，.md 為 AI Core 主檔律；命名見 Law 8）}$$

$$\text{GC 律}: \forall\; v_i \in \texttt{views/},\; \text{本 session 從 }v_i\text{ 衍生的所有 bundle 均已 dispatch}\wedge v_i\notin\text{pinned} \to v_i\text{ 刪除（漏刪者由 Law 4 兜底）}$$

$$\text{多 session 律}: \text{各 session 各自管理自己指定的 view；跨 session view 互不干涉}$$

## Law 3: Pool Schema 律（NDJSON，每行一 JSON）

$$\text{Required}: \{name,\; spaceId,\; threadId,\; createTime,\; senderId,\; text\}$$

$$\text{Optional}: \{isThreadReply,\; quotedMessageName,\; mentionedUserIds[\;],\; attachments[\;]\}$$

$$\text{去重律}: message.name \Rightarrow \text{unique key} \Rightarrow \text{append 前先查重，已存在則 skip（冪等）}$$

$$\text{Thread 律}: \text{同} threadId \Rightarrow \text{同串};\; isThreadReply = true \Rightarrow \text{回覆};\; quotedMessageName \neq null \Rightarrow \text{引用}$$

## 流程：Law 4: View GC 律（chat-archive 執行）

$$\text{BundleDispatched}(v) = \begin{cases}
\text{Glob}(\texttt{bundles/\{view-slug\}-*/bundle.jsonl}) \neq \emptyset & \to \text{pending（有未 dispatch bundle）} \\
\text{Glob}(\texttt{bundles/\{view-slug\}-*/bundle.jsonl}) = \emptyset \;\wedge\; \text{Glob}(\texttt{.ai-core/tasks/*/resources/\{view-slug\}-*.jsonl}) \neq \emptyset & \to \text{dispatched} \\
\text{Glob}(\texttt{bundles/\{view-slug\}-*/bundle.jsonl}) = \emptyset \;\wedge\; \text{Glob}(\texttt{.ai-core/tasks/*/resources/\{view-slug\}-*.jsonl}) = \emptyset & \to \text{never-bundled}
\end{cases}$$

$$\text{GC} = \forall v \in \texttt{views/*.jsonl}: \begin{cases}
v \in \text{pinned} & \to \text{Never GC} \\
v \in \text{auto-named} \wedge age(v) > 7\text{d}: \\
\quad \text{never-bundled} & \to \text{⚠️ 提示：尚未切 bundle，建議先執行 /chat-bundle-create \{slug\}，不刪除} \\
\quad \text{pending} & \to \text{不刪除（尚有 pending bundle）} \\
\quad \text{dispatched} & \to \text{刪除}
\end{cases}$$

$$\text{auto-named} = \text{檔名含分類片段}(\texttt{sender\text{-}*},\;\texttt{mention\text{-}*},\;\texttt{date\text{-}*},\;\texttt{query\text{-}*},\;\ldots)$$

$$\text{pinned} = \text{檔名僅含字母、數字、\texttt{-}（無分類片段）} \Rightarrow \text{使用者命名，永不 GC}$$

$$\text{自動觸發}: \text{chat-update 完成} \to \text{呼叫 chat-archive GC}$$

## Law 5: Metadata Schema 律

$$\text{users.json}: \texttt{"users/\{userId\}"} \to \{name,\; email,\; aliases[\;],\; relations[\;],\; note\}$$

$$\text{spaces.json}: \texttt{"spaces/\{spaceId\}"} \to \{displayName,\; spaceType,\; lastActiveTime,\; aliases[\;]\}$$

$$\texttt{.update\text{-}state.json}: \texttt{"\{spaceId\}"} \to \{lastSyncTime:\text{ISO 8601 UTC},\; errors[\;]\}\quad\text{（純 operational state，無 metadata）}$$

## Law 6: 解析律（所有篩選參數統一入口）

$$\text{--sender X} \to users.json:\; aliases \cup relations \cup name \cup email \to senderId$$

$$
\text{--mention X}: \begin{cases}
X = \texttt{me} & \to users.json:\; note = \texttt{"self"} \to userId \\
X = \text{其他} & \to users.json:\; aliases \cup name \ni X \to userId
\end{cases} \Rightarrow \text{篩 } mentionedUserIds \ni userId
$$

$$\text{--space X} \to spaces.json:\; aliases \cup displayName \cup spaceId \to \text{模糊匹配}$$

## Law 7: Link 律（A link B 排列組合）

$$\text{A link B} = \begin{cases}
\texttt{.md} \to \texttt{.md} & \to references\text{（單向，A 寫）} \mid related\text{（雙向，A+B 各寫）} \\
\texttt{.md} \to \texttt{.jsonl/.json} & \to \text{只能 }references\text{（單向，A 寫）；B 無 frontmatter 不能回寫} \\
\texttt{.jsonl/.json} \to \text{任何} & \to \text{不成立（A 無 frontmatter，無法持有連結）}
\end{cases}$$

$$\Rightarrow \text{chat/ 的 Pool／View／Metadata 全為 JSONL/JSON，任何連結僅能由 AI Core entity .md 的 }references\text{ 單向持有；}related\text{ 不適用}$$

## Law 8: 命名律（三層 SSOT）

$$\text{Pool 命名}: \texttt{messages/\{spaceId\}-\{displayName\}.jsonl}\quad\text{（固定，chat-update 建立）}$$

$$\text{View slug 格式}: \texttt{\{param1\}\text{-}\{value1\}[\text{-}\{param2\}\text{-}\{value2\}\ldots]}\quad\text{（params 依出現順序組合；見下表）}$$

$$\text{View params}: \begin{cases}
\texttt{sender-\{name\}} & \text{發話者篩選} \\
\texttt{mention-\{name|me\}} & \text{被標註者篩選} \\
\texttt{space-\{alias\}} & \text{空間篩選} \\
\texttt{date-\{MMDD|MMDD-MMDD|YYMMDD-YYMMDD\}} & \text{日期篩選（單天或範圍）} \\
\texttt{time-\{hhmm|hhmm-hhmm\}} & \text{時間篩選（配合 date）} \\
\texttt{query-\{keyword\}} & \text{關鍵字篩選}
\end{cases}$$

$$\text{View slug 範例}: \texttt{sender-alice-date-0401-0414},\; \texttt{mention-me-date-0401},\; \texttt{query-innovation-date-250106-250112}$$

$$\text{Bundle 命名}: \texttt{\{view-slug\}-\{n:02d\}-\{content-slug\}/bundle.jsonl}\quad\text{（view-slug 完整保留；content-slug = 語意 kebab-case，最多 5 token）}$$

$$\text{Bundle dispatch 命名}: \texttt{\{task\}/resources/\{view-slug\}-\{n:02d\}-\{content-slug\}.jsonl}$$

$$\text{Bundle 主檔命名}: \texttt{\{task\}/references/\{view-slug\}-\{n:02d\}-\{content-slug\}.md}\quad\text{（同名映射律：同 resources/ 同檔名，副檔名改 .md）}$$

$$\text{同名映射律執行}: \texttt{chat-bundle-create --dispatch}\;\{bundle\text{-}slug\}\;\{-t\;\{slug\}\}\;\text{為唯一合規路徑；禁止 ad-hoc 手動命名 MD}$$

## 邊界律

$$\text{chat-update} \neq \text{chat-sync} \quad (\text{sync} \in \text{AI Core} = \text{跨專案同步};\; update = \text{遠端 pull 更新本地})$$

$$\text{chat-create} \to \text{廢棄}\quad (\text{AI Core 建立訊息} \neq \text{Google Chat 發訊，語意衝突})$$

$$\text{Pool 邊界}: \text{唯 chat-update 可寫；chat-read / chat-sort / chat-link 只讀}$$

---

$$\delta(\text{chats-contract}) = \text{Pool}(\text{永久}\cdot\text{SSOT}) + \text{View}(\text{暫存}\cdot\text{GC=delete per session}) + \text{Bundle}(\text{暫存 staging}\cdot mv\to\texttt{\{task\}/resources/}) + \text{Laws}(\text{去重}\cdot\text{GC}\cdot\text{解析}\cdot\text{Link}\cdot\text{邊界}) + \text{Metadata}(users\cdot spaces\cdot update\text{-}state)$$
