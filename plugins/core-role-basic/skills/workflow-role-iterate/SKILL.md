---
name: workflow-role-iterate
description: "Workflow 角色：迭代（根治式自主開發）。自動接 review 前半→read／sort 找真目標→改定義→過去現在未來全套用（公開片凍結）→complete［FOS／影片＋truth］→📣 通知。"
layer: 5
blocked-by: [workflows-contract]
blocks: []
references: [workflows-contract, workflow-role-review]
related: [task-run, workflow-role-goal, workflow-role-review, workflow-role-research, workflow-role-audit, agent-role-chain, workflow-role-complete, workflow-role-refine, workflow-role-truth, entity-mark-iterate, lessons-ledger]
type: role
context-cost: medium
user-invocable: true
disable-model-invocation: true
argument-hint: "[-t T] [--depth auto|lite|deep] [--source code|fos|aicore|web|…] [--no-contain] [--dry-propagate] \"症狀、回饋或優化項\""
persona: fos
scope: core
---
# Workflow Role: Iterate（迭代＝根治式自主開發）
## 定義
> 前身＝rootfix（根治）；根治是迭代的必要條件，不是另一種模式。設計紀錄：`.ai-core/tasks/260101-demo-f97bd4/references/i02-rootfix-design.formula.md`。

$$\text{Name}=\texttt{iterate}\mid\text{迭代}；\;\texttt{iterate}\equiv\text{work\_mode }iterate\equiv\text{🔧 優化 item 的執行器}；\;\text{對仗}：\texttt{review}（\text{審核式，只出方案}）\;\vert\;\texttt{iterate}（\text{迭代式}=\texttt{review}\text{ 前半}\oplus\text{自主實作}\oplus\text{事後人審}）\;\vert\;\texttt{goal}（\text{達標式}=\text{重複 }\texttt{iterate}\text{ 到目標達成}）\;\vert\;\texttt{rsi}（\text{演進式}=\text{以 }\texttt{iterate}\text{ 改能力本身}）；\;\text{本 role 一輪做完就報，}\neg\text{綁執行目標}$$

$$\text{Iterate}(S)=\underbrace{\text{Review}_{前半}(S)}_{\text{自動串接；Tier 簡易／深度；已跑過則重用}}\to\underbrace{\text{Correct}}_{\text{改定義}}\to\underbrace{\text{Target}}_{\text{read／sort 找真目標＋適用對象}}\to\underbrace{\text{Apply}_{過去\cdot現在\cdot未來}}_{\text{全體立即套用}}\to\underbrace{\text{complete}\,[\oplus\text{truth}]}_{\text{對真目標驗收}}\to\underbrace{\text{📣 通知}}_{\text{最終人審}}$$
## 規則
$$\text{ExternalMetricLaw}: \forall\text{ FOS 自身（skill／hook／設定／機制）迭代輪}，\text{開工前寫一個 FOS 無法自行裁定的外部指標（名稱｜來源｜本輪基準值）}\to\text{收尾回查，T1 一行 }\texttt{+ metric: 名稱｜來源｜前→後}；\;\text{結果未到則後值寫「待量｜何時回查」}，\neg\text{以自寫測試通過代替}$$

### EntryLaw（何時能進 iterate）

$$\text{iterate 可開工}\Leftarrow\text{該項階段}=\text{已核可（PhaseByVerdictLaw：使用者回可或回覆中未反對）}\vee\text{卡 }\texttt{work\_mode}=iterate\wedge\text{該項無待批}；\;\text{提案中／退回}\Rightarrow\text{不進 iterate，回 review 改方案}；\;\text{已核可}\Rightarrow\neg\text{再問「要開始嗎」}；\;\text{查}=\texttt{phase\_ledger.py \{acs\}}（\text{develop-enter 的 }\texttt{phase}\text{ 已列新核可項}）$$

## AutoIterateLaw（不卡人審，使用者免重複交代）
$$\text{本 role 被呼叫}\Rightarrow\text{全程自主}：\neg\texttt{⊢ 待裁}\wedge\neg\text{「📌 要你做：審…回 OK」}；\;\text{例外}=\text{不可逆}\vee\text{對外送出}\vee\text{與使用者原話互斥}\to\text{只把該子項拆成一則 ⚖️ 待裁 item，其餘照做，}\neg\text{整條停}$$

$$\text{人審}=\text{收尾一則 📣 通知（背景／之前／結果）}；\;\text{使用者回「不對」}\to\text{再跑一次 iterate（帶回饋）}；\;\neg\text{轉 ⚖️ 待裁請你審閱（TypeFlowLaw v2）}$$
**ItemAcceptLaw（有 ACS 的執行項）** 開工前用 `tasklist_io.py` 在 item 的 `note` 保留原文並標「指令驗收」或「需人判＋原因」。能判的部分先用 `item_check.py set {acs} {id} --cmd "指令" --apply` 設定並確認成功，剩下需人看的部分用 `--look` 指明。全靠人判時在同項寫 1–3 條可觀察的完成條件。分類靠自律。

$$\text{已設指令}\Rightarrow\text{收尾 }\texttt{item\_check.py run \{acs\} \{id\} --apply}\text{（看 }status／held\text{，不只看離開碼），📣 整張卡一行}=\texttt{digest \{acs\}}\text{（落檔後再 }\texttt{--apply --items}\text{ 記已報）}\text{；沒過者單獨通知}；\;\text{剩審美或好不好用}\to\texttt{--look}\text{ 只寫那一點}；\;\text{分級與轉法 SSOT}=\texttt{ai-core-contract/references/human-review.formula.md}$$
## 架構
無腳本／hook；純流程 skill，呼叫 workflows-contract、workflow-role-review
## 流程
## 九步（Formula）
$$\textbf{① Frame}: S \to \{X_0\;(\text{觸發物件}),\;K\;(\text{物件類型}),\;\text{Def}_?\;(\text{疑似出問題的定義層})\}；\;\text{定義層}=\{\text{架構},\text{流程},\text{規則},\text{定義}\}\ni\{\text{skill},\text{template},\text{帳本律},\text{hook},\text{腳本預設值},\text{設定檔}\}$$

$$\textbf{②–⑤ Review 前半（AutoChainLaw）}: \text{iterate 恆自動串接}\;\texttt{workflow-role-review}(S,\;\texttt{--front-only},\;\texttt{--depth}\;\text{透傳})\;\text{的 Tier→Contain→research→audit→chain→BestDesign→Plan}_{全盤}；\;\text{使用者免另下 review}；\;\text{ReuseLaw}：\exists\;\text{同對象 review 報告}\wedge\text{其後定義層未再變動}\to\text{直接取 \#roots \#design \#plan，}\neg\text{重跑}；\;\text{報告缺 \#scope}\to\text{只補跑 Scope＋Plan 四段，其餘照取}$$

$$\textbf{⑥ Correct}: \forall\,d\in D_{主}（\text{review Scope 產出，DefTargetLaw}）：\text{照 \#design 選定案改其四段（定義／規則／架構／流程，\#plan 標「改」者）}；\;d\in D_{連帶}\to\text{只對齊引用}；\;d\text{ 帶 iteration 欄}\to\text{經 }\texttt{skill-update}\to\texttt{skill-audit}\;(\text{IterateFirstLaw})；\;R_{occ}\text{ 所在 SSOT 必在 }D_{主}（\text{FOS 走 FosRoute；自家帳本／模板直改}）；\;\text{防錯階層}=\text{消除（改預設／改結構）}\succ\text{自動化}\succ\text{偵測（lint／hook／test）}\succ\text{律文}；\;\text{LocateLaw}：\text{同節點反覆出事}\to\text{改架構，}\neg\text{加規則}；\;\text{改前掃衝突律（同主題舊律）}\to\text{合併或標推翻，}\neg\text{並存兩套}；\;\text{LiveEditLaw}：\text{要改的 skill／腳本正被背景鏈使用（}\texttt{chain\_guard.py}\text{ 有活鏈）}\to\text{在 worktree 改完再整批換入，}\neg\text{原地改}$$

$$\textbf{⑦ Target（TargetLaw：找真目標＋適用對象）}: \underbrace{G=\text{真目標}}_{\text{使用者要的結果，非症狀}}\Leftarrow\texttt{task-read}\cup\texttt{task-sort}\cup\texttt{project-read}\cup\texttt{session-read}(\text{使用者原話})\cup\texttt{memory-read}\cup\texttt{note-read}\;(\text{依 }K\text{ 選，}\ge2\text{ 來源})；\;I=\{o\mid o\;\text{由 Def 產生或依賴 Def}\}\Leftarrow\texttt{\{K\}-sort}\cup\text{帳本}\cup\text{Grep}；\;G\text{ 與 }S\text{ 字面不同}\to\text{以 }G\text{ 為驗收基準並寫入通知}$$

$$\textbf{⑧ Apply（ThreeTenseLaw：過去・現在・未來全體立即套用）}: \forall o\in I：\begin{cases}\textbf{過去}\;(\text{已存在}) & \text{Live}\to\text{套用（重產或修補）}；\;\text{Frozen}\to\text{只列不改}\\ \textbf{現在}\;(\text{進行中：佇列、背景鏈、未完成 item}) & \text{未開跑}\to\text{以新定義重排}；\;\text{跑到一半}\to\text{跑完立刻補套}\vee\text{成本低則重啟}\\ \textbf{未來}\;(\text{生成路徑 Gen}(K)) & \text{必經新定義}\wedge\text{修 }R_{esc}\wedge\text{回歸證據（測試案例}\vee\text{乾跑新樣本）}；\;\text{只改文件、生成路徑沒變}\Rightarrow\text{未完成}\end{cases}$$

$$\text{Frozen}=\text{對外不可撤}：\text{YT 已公開影片}\vee\text{已寄出／交付他人}\vee\text{封存}；\;\text{使用者已定案}\notin\text{Frozen}（\text{溯及過往，通知註明}）；\;\text{狀態未明}：\text{可逆}\to\text{套用並標註}，\text{不可逆}\to\text{只列}；\;\texttt{--dry-propagate}\to\text{只列}$$

$$\text{VideoAirLaw（影片特例，判定 SSOT＝videos-contract 發片狀態律）}: \begin{cases}\text{YT 公開} & \to\text{Frozen：嚴禁重渲、換片，只准改封面說明欄}\\ \text{YT 排程未公開} & \to ETA(\text{重渲}+\text{上傳}+\text{驗收})+\text{緩衝}\le t_{公開}\;?\;\text{替換}:\text{Frozen（壓線＝白工，不換）}\\ \text{未上傳} & \to\text{Live}\end{cases}$$

$$\textbf{⑨ Goal（GoalLaw）}: \text{目標}=\texttt{complete}(G)\;[\oplus\;\text{truth}]；\;\texttt{workflow-role-complete}(G\;\text{對照}\;\text{Def}'\cup\text{Live 抽樣}\cup\text{新樣本})\;\text{恆跑}；\;\text{TruthNeed}(X)\to\texttt{workflow-role-truth}(\texttt{--depth}\le0.3,\;\texttt{-n 1},\;\texttt{--no-lift},\;\texttt{--budget 40})\;\text{只驗核心主張}$$

$$\text{TruthNeed}(X)=\begin{cases}\top & \text{FOS 優化（skill、hook、設定、機制，任何定義層改動）}\vee\text{影片本身（內容}\to\text{驗知識主張；形式}\to\text{驗 video-audit 閘全過）}\\ \bot & \text{一般項目}\vee\text{非 FOS 的機械修 bug}\end{cases}；\;\text{判不準}\to\texttt{truth\_depth.py frame}\;d\ge0.35\Rightarrow\top$$

> 影片在 formula def／完整逐字稿階段先跑 audit 到 complete｜接近 truth 再交審，屬發片流程，SSOT 在 video-audit／發片卡，本 role 只在影片為 iterate 對象時引用其閘。

$$\text{truth}_{lite}\ne\text{真求真}：\text{單輪、不升維、預算上限 40 calls，只出「核心主張證據等級 A–D＋信心」}；\;\text{影片的前備原子主題順序}\Leftarrow\text{video-audit BarrierGate}\oplus\texttt{note-prereq}\oplus\text{發片帳本順序閘（已有，不在此重驗）}；\;\text{缺口}\to\text{回 ⑥（}\le2\text{ 圈，再不過停機呈報）}$$

## Pipeline DSL 模板
```python
(-t T): task-read({T})
  -> ItemAcceptLaw(有 ACS 的執行項先登記驗收方式，已有者沿用)
  -> workflow-role-review(S, --front-only, --depth auto)  # AutoChainLaw；ReuseLaw 已有報告即跳過
  -> Correct(∀ d ∈ #scope 主: 四段照 #plan; 連帶只對齊; skill-update→skill-audit; FosRoute | 自家直改; 衝突舊律合併; 活鏈用 worktree)
  -> Target(task-read|task-sort|project-read|session-read|memory-read > G; {K}-sort|帳本|Grep > I)[sub]
  -> *(Apply(過去 Live | 現在 進行中), until: 全套用)   # 可分批 [sub]；Frozen／VideoAirLaw 只列
  -> Prevent(未來 Gen(K); R_esc; test | lint | hook | 樣本乾跑)
  -> workflow-role-complete(G 對照 Def' ∪ Live 抽樣 ∪ 新樣本)[sub]
  -> (TruthNeed ? workflow-role-truth(--depth ≤0.3 -n 1 --no-lift --budget 40, 核心主張)[sub])
  -> (高槓桿缺口 ? 回 Correct, ≤2 圈)
  -> note-create({T}/references/{item-id}_iterate.md)
  -> (已設指令 ? item_check.py run {acs} {id} --apply，核對 status／held : 核對完成條件)
  -> T1 Q 行（中心白話＝📣 通知：背景／之前／結果）
  -> lessons-ledger(R_occ, R_esc)
```

> NodeModel：Target 海量列舉＝haiku；Apply／complete＝[sub] sonnet；chain 與 Frozen 判定恆留 main；各 [sub] 守 StageCapLaw。

## 範例
```bash
/task-run -w iterate "審片：字幕在轉場處斷句錯"         # 自動根治＋回溯未發布影片＋新片生效
/task-run -t my-task -w iterate --mode code,fos "plain 每次都漏進度行"
/task-run -w iterate --dry-propagate "報告封面格式不一致"
```

## Output Spec
```
content output（role 自寫）:
  tasks/{T}/references/{item-id}_iterate.md
    #frame #tier #roots #design #plan（取自 review 或本輪）
    #metric     FOS 每輪外部指標與 T1 同列（ExternalMetricLaw）
    #target     真目標 G（來源）＋適用對象 I
    #scope      D 主／連帶／排除（取自 review）
    #fix        改了哪些定義檔（路徑＋四段各改了什麼）
    #apply      過去 Live 已套用 n／Frozen 只列 m（含影片公開／排程判定）／現在進行中 p／未明 k（逐項）
    #prevent    新閘／測試／樣本路徑
    #verify     complete(G) 結論［＋truth 核心主張等級］
tracking files（由 task-run 管理，role MUST NOT 寫入）:
  workflows/{item-id}_iterate.{def.md, log}
```

## Completion Gate
$$\text{done}\Leftarrow R_{occ}\ne\varnothing\wedge R_{esc}\ne\varnothing\wedge\text{\#design 已選定}\wedge\forall d\in D_{主}:\text{四段已照 \#plan 改}\wedge\forall d\in D_{連帶}:\text{引用已對齊}\wedge G\ne\varnothing\wedge\forall o\in I:\{\text{過去 Live 已套用},\;\text{現在進行中已重排／補套},\;\text{Frozen 已列}\}\wedge\text{未來 Gen 有回歸證據}\wedge\text{complete}(G)\text{ 無高槓桿缺口}\wedge(\neg\text{TruthNeed}\vee\text{truth 核心主張}\ge B\text{ 級})\wedge(\text{FOS 自身}\Rightarrow\text{ExternalMetricLaw 已履行（\#metric＋T1）})\wedge\text{📣 通知已出}$$

---

$$\delta(\text{workflow-role-iterate})=\text{Review}_{前半}(\text{AutoChain},\,\text{Tier},\,\text{ReuseLaw})\to\text{Correct}(\forall d\in D_{主}\text{ 四段}；\text{消除}\succ\text{自動}\succ\text{偵測}\succ\text{律}；\text{活鏈 worktree})\to\text{Target}(G\Leftarrow\text{read／sort},\;I)\to\text{Apply}(\text{過去}\cdot\text{現在}\cdot\text{未來}；\text{Frozen＝公開片／對外}；\text{排程片限時可換})\to\text{Goal}(\text{complete}(G)\oplus[\text{truth}\Leftarrow\text{FOS}\vee\text{影片}],\le2)\to\text{📣 通知}；\;\text{AutoIterateLaw}(\neg\text{卡人審，例外拆待裁})；\;\text{DefTargetLaw}(\text{使用者只講需求，相關 skills／設定由 Scope 自找})$$

