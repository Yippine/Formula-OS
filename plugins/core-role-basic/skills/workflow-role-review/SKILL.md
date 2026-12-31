---
name: workflow-role-review
description: "Workflow 角色：審核（迭代前半）。簡易／深度分級；research→audit→chain 雙根因→業界最佳實踐＋突破解比較出最佳設計與全盤規劃→分流優化／待裁；不改檔。"
layer: 5
blocked-by: [workflows-contract]
blocks: []
references: [workflows-contract]
related: [task-run, workflow-role-goal, workflow-role-iterate, workflow-role-research, workflow-role-audit, agent-role-chain, workflow-role-complete, entity-mark-review]
type: role
context-cost: medium
user-invocable: true
disable-model-invocation: true
argument-hint: "[-t T] [--depth auto|lite|deep] [--source code|fos|aicore|web|…] [--no-contain] [--front-only] \"症狀、回饋或想改的東西\""
persona: fos
scope: core
---
# Workflow Role: Review（審核＝迭代的前半）
## 定義
$$\text{Name}=\texttt{review}\mid\text{審核}；\;\texttt{review}=\text{一種做法（只出方案不改檔）}\ne\text{階段}；\;\text{階段由使用者裁決推出（work-mode.formula PhaseByVerdictLaw：提案中}\to\text{已核可才實作｜退回}\to\text{改方案），}\texttt{work\_mode }review\text{ 只是卡的預設}；\;\text{review}\ne\text{audit}：\text{audit}=\text{SESE}\parallel(\text{Steelman}\to\text{Critic})\;\text{（完備審查，本 role 的一個節點）}；\;\text{review}=\text{追根因}\oplus\text{出方案}\oplus\text{分流}；\;\text{要自主做到達標}\to\texttt{-w goal}，\neg\text{本 role}$$
## 規則
$$\delta(\text{workflow-role-review})=\text{Frame}\to\text{Tier}(lite\mid deep)\to\text{Scope}(D\Leftarrow\text{catalog／sort／hook-index／Grep}，\text{使用者免交代})\to[\text{Contain}\mid\texttt{--front-only}]\to\text{research}(\text{前例}\oplus[\text{業界}])\to\text{audit}\to\text{chain}(R_{occ}\oplus R_{esc})\to\text{BestDesign}(\text{修補}\mid\text{業界}\mid\text{突破})\to\text{Plan}_{全盤}\to\begin{cases}\text{交回前半成果} & \texttt{--front-only}\\ \text{Route}\to\text{Report}\to\text{note-create} & \text{預設}\end{cases}；\;\neg\text{改定義}$$
## 架構
流程 skill，呼叫 workflows-contract；階段＝`sessions-contract/scripts/phase_ledger.py {acs}`（裁決推階段；develop-enter／discuss-enter 輸出 `phase`，新核可項寫進 next）；可裁性＝`develop-close` ReviewFormGate（`sessions-contract/scripts/sv_phase.py`）
## 流程
## 步驟（Formula）
$$\textbf{Frame}: S \to \{X_0,\;K,\;\text{Def}_?\}\;（\text{同 iterate ①}）$$

$$\textbf{Scope（DefTargetLaw：自找定義對象，使用者免交代）}: S\;(\text{症狀}\vee\text{回饋}\vee\text{新功能需求})\to D=\{d\mid d\;\text{承載、產生或約束 }S\text{ 所涉行為}\}；\;d\in\{\text{skill},\text{contract},\text{template},\text{hook},\text{腳本預設值},\text{設定檔},\text{帳本律}\}；\;D\Leftarrow\text{fos-catalog}\cup\text{trigger-map}\cup\texttt{skill-sort}\cup\texttt{hooks/hook-index.json}\cup\text{Grep}(S\text{ 關鍵詞、指令名、檔名})\;(\ge2\text{ 來源，lite 亦然})；\;\text{每個 }d\text{ 標 }\{\text{主}（\text{要改}）,\text{連帶}（\text{引用或依賴，需對齊}）,\text{排除}（\text{一句理由}）\}；\;\text{報告 \#scope 三類都列（空類寫「無＋理由」，沒有連帶也要寫）}\oplus\text{一行「查找來源」}（\ge2\text{ 種＋各自沒查到的範圍}）；\;D=\varnothing\Rightarrow\text{未完成}；\;\text{Def}_?\in D\text{ 但 }D\text{ 不只 }\text{Def}_?$$

$$\textbf{Tier（DepthTierLaw，省 token）}: \texttt{--depth auto}\;(\text{預設})\to\begin{cases}deep & \text{跨 skill／跨包}\vee\text{FOS 核心律或 \#arch}\vee\text{同節點第 2 次出事（LocateLaw）}\vee\text{影片內容}\vee\text{使用者說「深度／全盤」}\\ lite & \text{其餘（單一物件、可逆、局部）}\end{cases}；\;\text{判不準}\to deep$$

$$\begin{array}{c|c|c}\text{節點} & lite & deep\\\hline \text{research} & \text{本地前例}\;(\texttt{--source code,fos,aicore}) & \text{本地前例}\oplus\text{業界最佳實踐}\;(\texttt{--source web,code,fos,aicore}) \\ \text{audit} & \text{SESE 單輪} & \text{SESE}\parallel\text{Steelman}\to\text{Critic} \\ \text{BestDesign} & \text{候選}\ge2 & \text{候選}\ge3\;(\text{含突破解}) \\ \text{預算} & \le30\text{ calls} & \le120\text{ calls（StageCapLaw 分段）}\end{array}$$

$$\textbf{Contain}（\text{只在 }\texttt{--front-only}\text{（iterate 呼叫）時跑；完整 review 先審後做，止血也列入方案；}\texttt{--no-contain}\text{ 跳過}）: X_0\;\text{數次工具呼叫內可修且可逆}\to\text{先修手上那份}；\;\text{唯一允許的改動，不動定義層}$$

$$\textbf{research（恆跑，深淺依 Tier）}: \texttt{workflow-role-research}(\text{lite}：\text{本地前例｜deep}：\oplus\;\text{業界最佳實踐、權威標準、成熟開源做法})；\;\text{產出}=\{\text{前例},\text{業界做法},\text{反例}\}，\text{供 BestDesign 比較}$$

$$\textbf{audit}: \texttt{workflow-role-audit}(\text{對象}=\text{Def}_?\;\text{非}\;X_0)$$

$$\textbf{chain（雙根因，8D D4）}: \texttt{agent-role-chain}\to R_{occ}\;(\text{為什麼會發生，5 Why 落到一個檔／一條律／一個預設值})\oplus R_{esc}\;(\text{為什麼沒被攔到})；\;\text{停在「疏忽／特例」}\Rightarrow\text{未到底}$$

$$\textbf{BestDesign（最佳設計）}: \text{候選}=\{\text{就地修補},\;\text{業界最佳實踐},\;\text{突破解（改結構讓問題不可能發生）}\}\to\text{評分}(\text{根治度},\text{防錯階層},\text{成本},\text{副作用},\text{可逆})\to\text{選一並寫理由}；\;\text{只有一案}\vee\text{未比業界做法（deep）}\Rightarrow\text{未完成}$$

$$\textbf{Plan（全盤規劃）}: \forall\,d\in D_{主}\cup D_{連帶}：\text{四段掃描}=\{\text{定義},\text{規則},\text{架構},\text{流程}\}\text{ 各寫「改／不改＋一句」}；\;\forall\,\text{修正案 }p：\{\text{改哪個定義檔},\;\text{防錯階層}（\text{消除}\succ\text{自動}\succ\text{偵測}\succ\text{律}）,\;\text{四層掃描}(\text{架構}/\text{流程}/\text{規則}/\text{定義}\text{ 各自受何影響}),\;\text{連帶 skill／帳本／hook},\;\text{適用對象預估（過去 Live／Frozen、現在進行中、未來生成路徑）},\;\text{未來閘}\}$$

$$\textbf{Route（FOS 分流）}: p\mapsto\begin{cases}\text{⚖️ 待批}\;(\text{提案中}) & \text{預設：可逆小項也一樣只「列入方案」，}\neg\text{自動派 iterate；使用者回可（或回覆中未反對）＝已核可}\to\text{直接 }\texttt{-w iterate}\text{，不再問要不要開始}\\ \text{🔧 優化}\;(iterate) & \text{僅限使用者已預先授權免審（原話明說「你直接做」，或卡 }\texttt{work\_mode}=iterate\text{ 且本項無待批）}\end{cases}$$

$$\textbf{Report（使用者看得懂就能裁，不靠追問）}: \text{報告開頭 }\texttt{\#\# 目標}（\text{使用者的終極目標／目的，白話一段}）；\;\forall\text{待批}：\{\text{是什麼},\text{為何要你決定},\text{rec},\text{理由},\text{例子}\}；\;\text{結尾 }\texttt{\#\# 你可能會追問的}（\text{先列先答}）；\;\text{機械閘}=\texttt{develop-close}\text{ ReviewFormGate（待批／待裁的 rec／理由／例子任一無內容，或引用的 review 報告讀不到／缺「目標」「追問」標題 → 拒寫 T1）}$$

$$\texttt{--front-only}: \text{由 iterate 呼叫時跑到 Plan，交回 \#scope \#roots \#design \#plan，跳過 Route／Report／note-create 與 item 產出}$$

## Pipeline DSL 模板
```python
(-t T): task-read({T})
  -> Frame(S > #frame)
  -> Tier(--depth auto > #tier: lite | deep)
  -> Scope(fos-catalog | trigger-map | skill-sort | hook-index | Grep > #scope: D 主／連帶／排除)  # DefTargetLaw
  -> (--front-only ? Contain(X0))                             # 完整 review 不先修；--no-contain 跳過
  -> workflow-role-research(lite: code,fos,aicore | deep: +web > agents/research.md)[sub]
  -> workflow-role-audit(Def? > agents/audit.md)[sub]         # lite: SESE 單輪
  -> agent-role-chain(< agents/audit.md > #roots)             # main
  -> BestDesign(候選 ≥2|≥3 > #design)
  -> Plan(四層＋三時態適用對象 > #plan)
  -> (--front-only)
  -> 交回(#scope #roots #design #plan)
   | (Route(> #route: ⚖️ 待批（預設）| 🔧 優化（已預先授權）)
      -> Report(## 目標 + 待批五要素 + ## 你可能會追問的)
      -> note-create({T}/references/{item-id}_review.md))
```

## 範例
```bash
/task-run -w review "審片回饋：轉場字幕斷句"        # 只出根因＋方案，可自主者標優化
/task-run -t my-task -w review --source fos "hub 規則互相衝突"
```

## Output Spec
```
content output（role 自寫）:
  --front-only：交回 #scope #roots #design #plan
  預設：
    tasks/{T}/references/{item-id}_review.md   #frame #tier #scope #roots #design #plan #route
    T1：🔧 優化 item 走 Q 行；⚖️ 待裁 走 ⊢ 待裁（各附 rec＋理由＋例子）
tracking files（由 task-run 管理，role MUST NOT 寫入）:
  workflows/{item-id}_review.{def.md, log}
```

## Completion Gate
$$\texttt{--front-only}:\quad\text{done}\Leftarrow\text{\#scope 符合 DefTargetLaw}\wedge\text{\#roots 有非空的 }R_{occ}\text{ 與 }R_{esc}\wedge\text{\#design 候選數達 Tier 下限且有選定理由}\wedge\text{\#plan 對 }D_{主}\cup D_{連帶}\text{ 四段與三時態已掃}$$

**預設（完整 review）**

$$\text{done}\Leftarrow D\ne\varnothing\wedge R_{occ}\ne\varnothing\wedge R_{esc}\ne\varnothing\wedge\text{\#design 候選數達 Tier 下限且有選定理由}\wedge\text{\#plan 對 }D_{主}\cup D_{連帶}\text{ 四段與三時態已掃}\wedge\forall p:\text{已分流}\wedge\text{報告已落}\wedge\neg\text{定義檔被改}\wedge\text{報告有「目標」「你可能會追問的」段}\wedge\forall\text{待批含 rec＋理由＋例子}；\;\text{完成}\ne\text{已核可：交出報告只進「提案中」，使用者裁決才轉階段}$$

---

