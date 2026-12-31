---
name: chat-link
description: "關聯 chat View/Bundle → AI Core 實體（task/note/project/repo）。"
argument-hint: "[{view-name|bundle-name} --{entity-type} {entity-name}] [--space {space-alias} --{entity-type} {entity-name}]"
user-invocable: true
layer: 1
type: crud
context-cost: medium
blocked-by: [chats-contract]
blocks: []
references: [chats-contract]
related: [chat-read, chat-sort]
scope: domain
domain_tag: gws
---

# Chat Link
## 定義
$$\text{ChatLink} = \text{SourceResolve} \to \text{TargetResolve} \to \text{EntityLink} \to \text{Dashboard}$$

$$\text{SourceLaw}: \text{chats-contract Law 0（來源＝個人帳號（`$PERSONAL_GMAIL_ACCOUNT`） 的 Google Chat；公司空間已不存在，既有 Pool 歷史唯讀）}$$
## 規則
$$R_1:\;\text{來源＝個人帳號 Google Chat（}\text{chats-contract Law }\text{0）；既有 Pool 歷史唯讀}；\;∵\;\text{公司空間已不存在}；\;\text{執行者}=\text{自律＋chats-contract}$$
$$R_2:\;\text{link 依排列組合律：單向寫 }\text{references，雙向 A+B }\text{各寫 related}；\;∵\;\text{關聯方向一致才可查}；\;\text{執行者}=\text{自律}$$
## 架構
無自有腳本／hook；純流程 skill；契約 chats-contract；資料 .ai-core/chat/（messages Pool／views／bundles）、spaces.json
## Link 排列組合律
$$\text{A link B} = \begin{cases}
\texttt{.md} \to \texttt{.md} & \to references\text{（單向，A 寫）} \mid related\text{（雙向，A+B 各寫）} \\
\texttt{.md} \to \texttt{.jsonl/.json} & \to \text{只能 }references\text{（單向，A 寫）；B 無 frontmatter 不能回寫} \\
\texttt{.jsonl/.json} \to \text{任何} & \to \text{不成立（A 無 frontmatter，無法持有連結）}
\end{cases}$$

$$\Rightarrow \text{chat entity 皆為 JSONL，只能由 AI Core entity .md 的 }references\text{ 單向指向；}related\text{ 不適用於 chat 連結}$$
## Step 1: SourceResolve
$$\text{Source} = \begin{cases}
\{view\text{-}name\} & \to \texttt{views/\{view-name\}.jsonl}（View 對象） \\
\{bundle\text{-}name\} & \to \texttt{bundles/\{bundle-name\}/bundle.jsonl}（Bundle 對象） \\
\text{--space X} & \to spaces.json \to \text{對應 Pool}（Pool 整體關聯） \\
\sim\text{specified} & \to \text{Ask（列出 views/*.jsonl + bundles/*/bundle.jsonl + spaces.json 候選）}
\end{cases}$$
## Step 2: TargetResolve
$$\text{Target}: \text{--\{entity-type\} \{name\}} \to \text{Glob}(\texttt{.ai-core/\{entity-type\}/\{name\}/}) \to \text{驗證存在}$$

$$\sim\text{specified} \to \text{Ask（列出常見 entity-type：task / note / project / repo）}$$

$$\text{範例}: \texttt{bundle-vp-group --task 260101-demo-f46b36},\; \texttt{sender-alice --note daily-0414}$$
## Step 3: EntityLink
$$\text{SourcePath} = \begin{cases}
\text{Source} = \{view\text{-}name\} & \to \texttt{"chat/views/\{view-name\}.jsonl"} \\
\text{Source} = \{bundle\text{-}name\} & \to \texttt{"chat/bundles/\{bundle-name\}/bundle.jsonl"} \\
\text{Source} = \text{--space X} & \to \texttt{"chat/messages/\{spaceId\}-\{displayName\}.jsonl"}
\end{cases}$$

先讀 `ai-core-contract/references/entity-write.formula.md`，只對有檔頭的目標主檔用 `replace` 合併去重。遇 SESSION.md 依 session-link 持卡鎖。保留來源 JSONL 原文。
$$\text{EntityLink}: \text{Write}(\text{target entity frontmatter}.references \ni \text{SourcePath})$$

$$\text{注：JSONL 無 frontmatter，連結永遠單向；entity.md 持有 references，chat 檔案不回寫；related 不適用}$$
## Step 4: Dashboard
$$\text{Dashboard}: \text{Source} + \text{Target} + \text{寫入確認（references 單向）}$$

---

$$\delta(\text{chat-link}) = \text{LinkRule}(\texttt{.md} \to \texttt{.jsonl} = references\text{ 單向}) \to \text{SourceResolve}(\text{view/bundle/pool}) \to \text{TargetResolve}(\text{entity}) \to \text{EntityLink} \to \text{Dashboard}$$
