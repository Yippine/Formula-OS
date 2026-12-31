# Domain Resolve（note domain 分類 SSOT）

> 來源：note domain 分類統一（原出處見 cases）。被引用者：note-create、note-distill、notes-audit、note-from-monologue、note-from-notion、note-from-{docx,html,images,pdf,pptx,xlsx,youtube}、task-archive、schedule-archive。取代各 skill 內寫死的 domain 清單。

## 設定檔

$$\text{ConfigPath} = \texttt{\~/.ai-core/personas/fos/ledgers/notes.json}$$

$$\text{Config} = \begin{cases}
\exists & \to \{mode \in \{whitelist, free\},\; domains: [\{name, scope, visibility?\}],\; naming: \{pattern\}\} \\
\nexists & \to \textbf{free 模式（fallback）}: domains = \text{現有 } \texttt{.ai-core/notes/\{name\}/}\;\text{目錄清單，逐一無 scope}
\end{cases}$$

## DomainResolve 程序

$$\text{DomainResolve}(x) = \text{ReuseFirst}(x) \to \begin{cases}
\text{命中既有 domain scope} & \to \text{放入該 domain（不新增）} \\
\text{都不合} \wedge mode = whitelist & \to \text{Gate 提案新增} \to \text{使用者同意才寫入 notes.json} \\
\text{都不合} \wedge mode = free & \to \text{自增長：新 domain 須附一行 scope 描述} \\
\end{cases}$$

$$\text{naming.pattern} \neq null \Rightarrow \text{新 domain 名稱須符合 pattern，否則拒絕並提示正確格式}$$

## 分類三約束

$$\textbf{MUST NOT}: \text{以來源建 domain（imports／evernote／obsidian／archive-vault…）}；\;\text{來源一律寫 frontmatter}\;\texttt{source:}\;\text{或走封存——domain 只分主題}$$

$$\text{SystemDirLaw}: \text{SystemDir}(d) \iff d = \texttt{archived} \vee d \sim \texttt{\^{}\_}\;（\texttt{\_inbox} \text{ 等 } \texttt{\_} \text{ 前綴目錄）}\Rightarrow d \notin \text{domain}，\notin \text{Whitelist}，\text{不觸發 SourceDomainCheck}；\;\text{範圍}=\forall\,e \in \{\texttt{notes},\texttt{images},\texttt{videos},\texttt{audio}\}:\texttt{.ai-core/\{e\}/\_*/}；\;\because\text{前綴表生命週期階段、不表主題}\Rightarrow\texttt{\_inbox/\{來源\}/}\text{ 以來源分目錄合法}$$

- 實作 SSOT：`notes-contract/scripts/note_inbox.py`（`is_system_dir()`／`inbox_dir()`）；note-read／note-sort 預設略過，`--inbox` 才只看收集箱。

### free 模式「對得上」比對基準（確定性、依序、首個命中即止）

$$\text{Whitelist}_{free} = \{\text{目錄名}\;d \mid d \in \texttt{.ai-core/notes/*/},\;\neg\text{SystemDir}(d)\;(\texttt{archived}\,\vee\,\texttt{\_*})\}\;；\;\text{Match}(x, d) = \text{Exact}(\text{slug}(x)=d) \succ \text{Fold}(\text{casefold}\,\wedge\,\text{去 }\texttt{-\_}\text{空白}\,\wedge\,\text{去序號前綴 }\texttt{\^{}\textbackslash d+-}) \succ \text{Alias}(x \in d.\text{aliases}，\text{有 notes.json 才有}) \succ \text{Evidence}$$

- Exact／Fold／Alias 為機械比對，命中 ⇒ 直接放入該 domain。
- 全未命中 ⇒ Evidence 層：取各 domain 既有 references 標題抽樣（每個 ≤ 3 篇）＋ tags 與新內容比對，由 AI 判斷；判斷不出 ⇒ **Gate 警告**「未命中既有 domain」並提案新增（free 自增長須附一行 scope）。

### 分類判斷證據格式（AI 判斷必留痕）

$$\text{GateLine} = \texttt{domain=\{X\} ← 依據：\{tags｜title 關鍵字｜路徑\}}\;（\text{至少一項；多項以 ｜ 分隔}）；\;\text{無證據行}\Rightarrow\neg\text{自動落 domain}\wedge\text{走 Gate}$$

範例：`domain=work ← 依據：tags=[客戶,合約]｜title 含「報價」`。

### 重疊合併優先序

$$\text{重疊}(d_1,d_2) \Rightarrow \text{列證據（兩者 scope 句＋各 3 篇重疊標題）} \to \text{方向} = \text{筆記數多者吸收少者} \succ \text{（平手）名稱較短／序號較小者} \succ \text{（仍平手）Gate 問使用者}；\;\text{合併只是建議（dry-run），落地恆經 Gate}$$

### 來源型 domain 正式檢查（SourceDomainCheck）

$$\text{SourceDomainCheck}(name) = \text{name} \sim \texttt{(?i)(import|imports|evernote|obsidian|notion|onenote|vault|archive|inbox|dump|clipper|from-)}\;\vee\;\text{name 為某匯入工具／平台名} \Rightarrow \text{Gate 警告}\;\text{並建議：改放主題 domain，來源寫 frontmatter}\;\texttt{source:}\;\text{或走封存}$$

- 呼叫點：note-create／note-import（`-n`）之 DomainGate、notes-audit NH（既有 domain 掃描）。命中＝警告，不自動改名／搬檔。

## VisibilityFallback（note／memory 共用）

$$\text{Visibility}(x) = \begin{cases} x.visibility \neq \varnothing & \to \text{原值} \\ \exists\,d \in domains: d.name = x.domain \wedge d.visibility & \to d.visibility \\ \text{否則（新 domain／缺 domain／無 notes.json）} & \to \texttt{private}\;\text{（安全預設：寧可不公開）} \end{cases}$$

> memory 以日期為目錄、不按 domain 分資料夾；`domain` 只是選填標籤，與 notes 共用同一份 domain 清單（不另立），僅供可見性判斷與檢索。

## 使用方式（消費端 skill）

$$\forall\;s \in \{\text{note-create},\;\text{note-distill},\;\text{notes-audit},\;\text{note-from-*},\;\text{task-archive}\}: \text{DomainSelect}(s) = \text{Read}(\text{ConfigPath}) \to \text{DomainResolve}(x)\quad\text{（不得寫死 domain 列舉）}$$

## 四實體共用 domain（EntityLayoutLaw）

$$\text{DomainScope} = \{\texttt{notes},\;\texttt{images},\;\texttt{videos},\;\texttt{audio}\}\;：\text{同一份 domains 清單、同一套 DomainResolve}；\;\text{路徑}=\texttt{.ai-core/\{entity\}/\{domain\}/\{references,resources\}/}$$

- domain＝主題；「自拍／旅遊／短影片／教學影片」這類可多選的類別寫 frontmatter `type`／`tags`，不開子目錄。四實體目錄、frontmatter 欄位與 MediaBinaryLaw 全文見 `ai-core-contract/references/entity-layout-law.formula.md`（SSOT）。
