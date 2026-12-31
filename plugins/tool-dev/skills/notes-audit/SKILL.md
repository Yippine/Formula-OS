---
name: notes-audit
description: "純讀取：notes 健康評分（--check general 七維／complete 完備度 NG／compress／recommend 整合候選 NR／all）→ 報告＋可貼修復指令。寫操作見 note-distill、note-complete。"
argument-hint: |
  scan  [--check general|complete|compress|recommend|all] [--dim A|B|C|D|E|F|G|H] [-n {d} | -t {task} | -p {project} | -s {schedule} | --path {file|dir}]
  score [--check …] [--dim …]
  report [--check …]
  # 預設 --check general；d ∈ notes.json domains（DomainResolve，見 notes-contract/references/domain-resolve.formula.md）；--domain＝-n 長形
user-invocable: true
layer: 1
blocked-by: []
blocks: []
references: [note-distill, note-link, ai-core-contract, notes-contract]
related: [ai-core-audit, note-sort]
type: tool
context-cost: medium
scope: tool
---

# Notes Audit
## 定義
$$\text{AuditMission} = \text{ScopeResolve} \to \text{ScanEngine}(\text{CheckSet}) \to \text{ScoreCalc} \to \text{Report} \to \text{NextAction}(\to note\text{-}distill)$$
## 規則
$$\text{ReadOnly}: \text{audit} \perp \text{write} \quad \text{（純讀；精煉/合併/封存副作用見 note-distill）}$$
$$\text{NoFixLaw}: \neg\texttt{--fix}；\;\text{評分是判官不是動作}\Rightarrow\text{所有修復只輸出可貼上的指令（note-update／note-link／note-distill／note-complete --from-audit）}$$
$$\text{CheckSet}（\texttt{--check}=\texttt{--dim}\text{ 的預設集合別名；}\texttt{--dim}\text{ 給定則以 }\texttt{--dim}\text{ 為準）} = \begin{cases} general & \to \{NA..NF, NH\}\;（\text{預設，現行成本}） \\ complete & \to \{NG\}\;（\text{完備度，SSOT}=\texttt{notes-contract/references/note-completion.formula.md}\text{ §5}） \\ compress & \to \{ND, NA\}\;（\text{過長＋可合併；英文字待壓縮詞定案後同步改}） \\ recommend & \to \{NR\}\;（\text{層 1 整合候選，定義權＝note-to-topics ACS}） \\ all & \to general \cup complete \cup \{NR\} \end{cases}$$
## 架構
連線：note-distill、note-link、ai-core-contract、notes-contract。

## Step 1: ScopeResolve

$$\text{Notes} = \begin{cases} \texttt{-n \{d\}} & \to \text{Glob}(\texttt{.ai-core/notes/\{d\}/references/*.md}) \\ \texttt{-t}\mid\texttt{-p}\mid\texttt{-s} & \to \text{Glob}(\text{該容器}\;\texttt{references/*.md})\;（\text{flag-registry 全域語意}） \\ \texttt{--path} & \to \text{該檔}\mid\text{該目錄下 *.md} \\ \text{無} & \to \text{全部 domain} \end{cases}\;\cap\;\overline{archived/}$$
$$\textbf{枚舉獨立律（vs note-sort，MECE+SESE）}: \text{audit 自行 Glob 原始路徑作計算輸入，與 }note\text{-}sort\text{ }\textbf{互補非依賴}。\begin{cases} note\text{-}sort & \text{展示型：Group}\to\text{Display（給人看的分組列表，輕量）} \\ notes\text{-}audit & \text{分析型：枚舉}\to\text{各維度計算}\to\text{ActionPlan（需原始路徑，非展示輸出）} \end{cases}；\;\text{職責 MECE：展示 } \perp \text{ 健康分析；audit 單入口 }\{scan,score,report\}\text{、單出口 ActionPlan，SESE 成立}$$
$$\text{SubCmd} = \begin{cases}
\texttt{scan [--dim D]} & \to \text{ScanEngine}(D \in \{A..H\}；\text{未給}\to\text{CheckSet}) \\
\texttt{score [--dim D]} & \to \text{ScoreCalc}(D) \to \text{RankList（最不健康在前）} \\
\texttt{report} & \to \text{ScanEngine}(\text{CheckSet}) \to \text{FullReport} + \text{合併/精煉候選清單}
\end{cases}$$

$$\text{ScanState} = \texttt{.ai-core/notes/.notes-scan.state.json} = \{scan\_id,\; snapshot\_hash,\; scanned[],\; pending[]\}$$
$$\text{Scale律}: |\text{Notes}| > 200 \to \text{BatchIter}_{50}（hash 漂移則警告）$$

## Step 2: ScanEngine（逐篇八維度 NA–NH＝general 七維＋complete NG；NR 以群為單位，只由 `--check recommend|all` 觸發、無 `--dim` 代號）

$$\textbf{NA — 重複/可合併（Redundancy）}: NA(n) = 0.6 \times \mathbb{1}[\text{CitationKey}(n)=\text{CitationKey}(n')] + 0.4 \times \min\!\Big(\tfrac{\#\{n': \text{CosineSim}(n,n')>0.85\}}{2},1\Big)$$
$$\text{合併分級}: \text{Sim}>0.85 \vee \text{同 source slug} \to \textbf{合併候選}；\;0.70{-}0.85 \to \text{僅建連結（note-link）}$$
$$\textbf{NB — 孤兒節點（Orphan）}: NB(n) = 0.6 \times \mathbb{1}[\text{inbound}(n)=0] + 0.4 \times \mathbb{1}[\text{outbound}(n)=0]\quad(\text{先建 inbound-link map})$$
$$\textbf{NC — 斷連結 / 三件套斷裂（Linkage）}: NC(n) = 0.5 \times \tfrac{\#\text{broken }[[\cdot]]/\text{path}}{\max(\text{links},1)} + 0.5 \times \mathbb{1}[\text{broken}(n)]$$
$$\text{broken}(n) \Leftrightarrow \big(\exists\,\texttt{resources/\{stem\}.*} \wedge \nexists\,\texttt{references/\{stem\}.md}\big) \vee \big(\exists\,\text{frontmatter}.\{resource,source\}\text{ 路徑} \wedge \nexists\,\text{該路徑}\big)$$

> **不變量**：`resources/` 每個檔案 MUST 有同名 `references/` twin；反向不成立——md-sourced 的 `references/` md **可以合法無 resource**，不算斷裂。NC 只罰「resource 無 twin」與「宣告路徑不存在」兩型，「references 無 resource」不罰。
>
> **MediaBinaryLaw 豁免**：影音二進位不進 git，他機缺檔屬合法 ⇒ md 的 `resource_status ∈ {refetch, backup-only}` 或帶 `source_url`／`backup` 時，「宣告路徑不存在」不算斷裂（Info 可回復）；`resource_status: local` 而無 `source_url`／`backup` 且缺檔 ⇒ Warn（唯一副本不在本機），不計 NC。SSOT：`ai-core-contract/references/entity-layout-law.formula.md` §4；機械實作同 `note-import/scripts/ni_pair_check.py`。

$$\textbf{ND — 過長 / 未壓縮（Bloat）}: ND(n) = 0.7 \times \min\!\big(\tfrac{\text{body\_chars}(n)-4000}{8000},1\big) + 0.3 \times \mathbb{1}[\nexists\,\text{executive summary 置頂（L4 未達）}]$$
$$\textbf{NE — 缺後設（Metadata）}: NE(n) = 0.4\,\mathbb{1}[\text{tags}=\varnothing] + 0.3\,\mathbb{1}[\nexists\,\text{frontmatter}] + 0.3\,\mathbb{1}[\text{title 缺失} \vee \text{created 缺失}]$$
$$\textbf{NF — 過時（Staleness）}: NF(n) = 0.6 \times \mathbb{1}[\text{git\_days}(n)>180 \wedge \text{inbound}(n)=0] + 0.4 \times \mathbb{1}[\text{內容引用已物化/已封存實體}]$$
$$\textbf{NG — 完備度（Completeness；僅 }\texttt{--check complete|all}\textbf{）}: NG(n) = \text{離不動點距離}\;（\text{公式 SSOT}=\texttt{notes-contract/references/note-completion.formula.md}\text{ §5；理論}=\texttt{ai-core-contract/references/chaos-completion-theory.formula.md}）$$
$$\textbf{NR — 整合候選（Recommend，僅 }\texttt{--check recommend|all}\textbf{；以群為單位）}: \text{群 }g=\text{成形原子（level}\ge whole\text{；level 未普及前 NG 代理分}\le 0.5\text{）連結成群}\;|g|\ge 3\;\wedge\;\text{來源未被 topics.md 收成主題}；\;NR(g)=0.5\min(\tfrac{|g|}{10},1)+0.3\min(\overline{\text{outbound}}(g),1)+0.2\,\mathbb{1}[\text{全可公開}]；\;\text{不拍類（命相／他人／客戶／金鑰）排除}；\;\text{SSOT}=\texttt{.ai-core/tasks/260101-demo-925e9f/references/i01\_r01\_note-to-topics-design.formula.md}\text{ §9}$$
$$\textbf{NH — Domain 分類（Classification，不重用 NG）}: NH(n) = 0.5 \times \mathbb{1}[\text{該 note 內容同時合乎} \geq 2\text{ domain scope（重疊）}] + 0.5 \times \mathbb{1}[\text{該 note 內容不合乎任一 domain scope（缺口）}]$$
$$R(n) = 0.27\,NA + 0.18\,NB + 0.18\,NC + 0.13\,ND + 0.09\,NE + 0.05\,NF + 0.10\,NH\;（general）；\;R_G(n)=NG(n)\;（complete，獨立排名，不併入 R）；\;compress\to\text{只排 ND、NA 子分}；\;recommend\to NR\text{ 群排名}；\;all\to R\text{、}R_G\text{、}NR\text{ 三張表}$$

### NH 子檢查（domain 語料庫層級，dry-run only）

$$\text{NHCorpus} = \text{MECE}(\text{抽樣 note} \times \text{notes.json domains}) + \text{SESE}(\text{每 domain scope 是否已定義且互不重疊}) + \text{Flat}(\text{depth}(\texttt{.ai-core/notes/*}) = 1) + \text{NamingCheck}(\text{naming.pattern})$$
$$\text{MECE} = \begin{cases} \text{重疊率} = \tfrac{\#\{n: \text{fits} \geq 2\}}{|\text{抽樣}|} \\ \text{缺口率} = \tfrac{\#\{n: \text{fits} = 0\}}{|\text{抽樣}|} \end{cases}$$
$$\text{SESE} = \forall d \in \text{domains}: \exists\,d.\text{scope} \wedge \forall d' \neq d: d.\text{scope} \cap d'.\text{scope} = \varnothing \;\text{（缺 scope 或重疊 → 標出）}$$
$$\text{Flat} = \text{depth}(\texttt{\{domain\}/references/*}) > 1（\text{即}\;\texttt{\{domain\}/references/}\;\text{下出現子資料夾}） \to \text{視為巢狀，提出攤平建議（不動檔）}$$

> **NH 原則**：domain＝主題軸（subject axis）專用；provenance（來源，如「匯入的 Obsidian vault」）是另一條軸，**MUST NOT** 晉升為新 domain——以 frontmatter `source:` 或 archive 表達來源，不開新目錄。

$$\text{NamingCheck} = \text{naming.pattern} \neq null \to \forall d.\text{name}: \text{Match}(\text{pattern}) \;?\; Pass : \text{標出}$$
$$\text{Output（dry-run only，不動任何檔）} = \{\text{建議新增 domain}[],\;\text{建議合併 domain 對}[],\;\text{建議搬移 note} \to \text{domain}[]\}$$
$$\text{TriggerBanner}: |\text{domains}| \geq 5 \vee \text{重疊率} > \text{門檻}(=0.15) \to \text{報告最上方顯示 ⚠️ NH 提醒（domain 已多，建議收斂/合併）}$$

> SSOT：`~/.ai-core/personas/fos/ledgers/notes.json` + `notes-contract/references/domain-resolve.formula.md`。真的要搬/合併/新增 → 走 Gate（note-update / notes.json 編輯），本維度僅輸出建議。

## Step 3: ScoreCalc

$$\text{RankList} = \text{sort}_{\downarrow R}(\text{Notes}),\quad \text{Severity} = \begin{cases} R \geq 0.6 & \textbf{🔴 High} \\ 0.3 \leq R < 0.6 & \textbf{🟡 Mid} \\ R < 0.3 & \textbf{🟢 OK} \end{cases}$$

## Step 4: Report

$$\text{FullReport} = \text{維度摘要}(\text{CheckSet}) + \text{RankList(top-N)} + \text{ActionPlan}$$
$$\text{ActionPlan} = \begin{cases}
\text{合併候選群}(NA) & \to \texttt{note-distill merge \{cluster\}} \\
\text{過長未壓縮}(ND) & \to \texttt{note-distill compress \{note\}} \\
\text{孤兒}(NB) & \to \texttt{note-link \{note\}} \mid \texttt{note-archive} \\
\text{斷連結/三件套}(NC) & \to \text{回報修復路徑} \\
\text{缺後設}(NE) & \to \texttt{note-update \{note\}} \\
\text{過時}(NF) & \to \texttt{note-archive \{note\}} \\
\text{domain 分類}(NH) & \to \text{NHCorpus dry-run 建議（新增/合併/搬移，需 Gate 才落地）} \\
\text{未完備}(NG) & \to \texttt{note-complete --from-audit \{report\}}\;（\text{分化／補完；note-complete 未建前標「待建」}） \\
\text{整合候選}(NR) & \to \texttt{note-to-topics --force}\;（\text{note-to-topics 未建前標「尚未建」}）
\end{cases}$$

## Step 5: NextAction

$$\text{NextAction}: \text{audit} \to \text{建議 } note\text{-}distill；\textbf{禁止}\text{ 本 skill 執行任何寫操作（ReadOnly 律）}$$
$$\delta(\text{notes-audit}) = \text{ScopeResolve}(\texttt{scan}|\texttt{score}|\texttt{report};\,\texttt{-n}|\texttt{-t}|\texttt{-p}|\texttt{-s}|\texttt{--path}?;\,\texttt{--check}=general) \to \text{ScanEngine}(\text{CheckSet}) \to \text{ScoreCalc}(R;\;R_G=NG\text{ 獨立}) \to \text{Report}(\text{ActionPlan} + \text{NHCorpus dry-run}) \to \text{NextAction}(\to note\text{-}distill,\;\text{ReadOnly})$$
