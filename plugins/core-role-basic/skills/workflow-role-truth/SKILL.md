---
name: workflow-role-truth
description: "Workflow 角色：求真螺旋（尋求真理）。定框→調研→結構化→評估→深挖迴圈；深度 d∈[0,1] 自動判級（預設偏省），遇矛盾／前提被推翻／突破才回溯升維，設上限。"
layer: 5
blocked-by: [workflows-contract]
blocks: []
references: [workflows-contract, references/truth-spiral.formula.md]
related: [task-run, workflow-role-research, agent-role-mece, agent-role-sese, agent-role-pareto, workflow-role-audit, agent-role-compare, agent-role-chain, workflow-role-strategy-tree, repo-create, repo-update]
type: role
context-cost: medium
user-invocable: true
disable-model-invocation: true
argument-hint: "[-t T] [--depth 0..1] [-n N] [--min N] [--no-lift] [--scan auto|L0|L1|L2|L3] [--budget B] [--exhaustive] \"題目\""
scope: core
---

# Workflow Role: Truth（求真螺旋）
## 定義
$$\text{Name} = \texttt{truth} \mid \text{求真螺旋（正式名）} \mid \text{尋求真理（口語別名）}；\;\text{交付}=\text{目前最佳答案}\oplus\text{信心分數}，\neg\text{宣稱找到真理}$$
## 規則
> SSOT：`references/truth-spiral.formula.md`（命名、迴圈、收斂、ScanTierLaw、證據分級、記錄檔 schema、綜述格式、§十二 DepthLaw、§十三 LiftLaw）。本檔只放入口、DSL 與 Output Spec。

$$\text{Halt} \Leftarrow (n \ge N_{min}(d) \wedge (n{=}1 \vee \text{Stable}_2) \wedge \Delta < 0.15 \wedge \overline{conf}_{key} \ge \theta(d) \wedge \neg\text{Trigger}) \vee n \ge N_{max}(d) \vee \text{calls} \ge B(d) \vee \text{使用者喊停}；\;\neg\text{收斂} \Rightarrow \text{停機呈報，}\neg\text{自動續跑}$$

$$\text{Depth}: d_0 = f(\text{題型},\text{利害},\text{不確定},\text{已知證據}^{-},\text{廣度}) \in [0,1] \to \{N_{max}{=}1..3,\;B{=}40..180\text{ calls},\;\theta,\;L_{ceil}\}；\;\text{Lift}: \{\text{矛盾},\text{前提推翻},\text{突破}\} \Rightarrow d \mathrel{+}= 0.2/\text{觸發}\;(\le 2\text{ 次},\;n\le4,\;\le 220\text{ calls})$$
## 架構
### 參數
| 旗標 | 預設 | 意義 |
|---|---|---|
| `--depth` | auto | 深度 $d\in[0,1]$ 顯式覆寫；auto＝`scripts/truth_depth.py --json frame` 依題目特徵判（§十二） |
| `-n` | $1+\text{round}(2d)$ | 最多輪數 $N_{max}$ 覆寫（升維可加輪，絕對上限 4） |
| `--min` | $d{<}0.35$ 為 1，否則 2 | 最少輪數 $N_{min}$ 覆寫 |
| `--no-lift` | 關 | 禁自動升維；遇觸發即停機呈報 |
| `--scan` | auto | ScanTierLaw 判級；顯式 L0–L3 覆寫（全部候選 repo 同級） |
| `--budget` | $40+140d$ calls | 子代理呼叫總數上限覆寫，超過即停機呈報 |
| `--exhaustive` | 關 | 第 1 輪 research 跑 16 格（只第 1 輪） |
## 流程
## Pipeline DSL 模板
```python
# task-based（-t T）；ad-hoc 先 task-create truth-{slug} 再進此分支（AdHocScope）
(-t T): task-read({T})
  -> Frame(Q > {T}/references/{item-id}_truth-ledger.md#frame)        # Q0、GoalCard（用途＋掃描問題 SQ＋不關心範圍）、成功判準、H_i(p0)、ScanPlan
  -> truth_depth.py frame(features) > ledger.frame.depth/params        # d0 與輪數／預算／掃碼上限
  -> human-gate(plan-confirm: Q0+GoalCard+H_i+d0+ScanPlan 預估成本)     # 唯一開跑前閘
  -> *( workflow-role-research(--source all, Q_n ⊖ ledger.queries ⊕ counter-queries; subs/queries 依 params(d))
        & ScanTier(ScanPlan_n: L0 repo-create | L1 --deep | L2 repo-update --research 子系統; L1Recipe; ≤3 repo×≤2 子系統/輪)
      -> agent-role-mece & agent-role-sese(對象=原料覆蓋) & agent-role-pareto   # lite(d<0.25)：②③④ 併 main 一步
      -> Grade(A–D; DocDriftCheck; A 級附 repo@sha) > ledger.sources/claims
      -> workflow-role-audit(sese 對象=結論) | agent-role-compare        # 兩強互比才 compare
      -> agent-role-chain | workflow-role-strategy-tree                   # 多方案相剋才 strategy-tree
      -> BestPractice ⊕ Breakthrough(grade=D, 待驗)
      > {T}/references/{item-id}_r{nn}_truth.formula.md
      -> ledger.update -> truth_depth.py lift(d, n, lifts, calls, Trigger_n)   # none | lift(回溯前提＋升維改題) | halt_report
      -> HaltCheck(Δ, conf_key≥θ(d), Stable, n≥N_min(d)),
      until: Halt )
  -> Synthesis(> {T}/references/{item-id}_truth-synthesis.md)
  -> human-gate(report + RescanHint)                                    # 唯一停機閘
```

> NodeModelLaw：本 workflow 各節點模型由下表定，優先於模型帳本預設、低於使用者原話指定；派子代理照寫 `ModelFit: {模型}｜{類別}｜…`（h31 驗）。
>
> | 節點 | 執行處 | 模型帳本類別 |
> |---|---|---|
> | Frame、human-gate、HaltCheck、Synthesis、strategy-tree 判斷 | main | （主窗本身） |
> | research 每輪蒐證、ScanTier 掃碼 | [sub] | research → `pick research`（外家走 `agy-delegate`） |
> | 海量網頁／原始碼閱讀抽取 | [sub] | bulk-read → haiku |
> | audit｜compare（照清單比對） | [sub] | review → `pick review`（外家走 `agy-delegate`） |
> | 兩強方案相剋需取捨、矛盾證據裁決（LiftLaw contradiction 觸發才派） | [sub] 或 main | synthesis → opus |
>
> 深度 $d$ 只改輪數、寬度、掃碼上限，不改節點模型；每個 [sub] 守 StageCapLaw（≤60 calls／150k），$B(d)$ 跨 sub 分配。

> 分界：單次全景、無迴圈無收斂判定 → `-w research`；需收斂判定或可能升維 → truth（小題 $d{<}0.25$ 自動走單輪 lite，不必先手動降級）。
>
> 編排：外層迴圈恆在 main；research 由 main 直派（[sub] 巢狀上限 3 層）；strategy-tree 判斷節點恆留 main；不嵌套 ts-build／ss-build。

## 範例
```bash
/task-run -w truth "開源專案調研的自動判級掃描 SOP 如何設計"
/task-run -t my-task -w truth --depth 0.8 "選 A 或 B 當向量資料庫"
/task-run -w truth --scan L2 "frappe/frappe 的 hook 載入順序"
```

## PhaseReady Gate
$$\text{PhaseReady}(\text{Round}_1) \Leftrightarrow \text{Ledger.frame} \neq \varnothing \wedge \text{plan-confirm} = \top；\;\text{PhaseReady}(\text{Round}_{n+1}) \Leftrightarrow \text{r}\{n\}\text{ 輪次檔已落} \wedge \text{ledger.rounds}[n]\text{ 已寫}$$

## Output Spec
```
content output（role 自寫）:
  .ai-core/tasks/{T}/references/{item-id}_truth-ledger.md          # 跨輪記錄（schema 見 formula §八）
  .ai-core/tasks/{T}/references/{item-id}_r{nn}_truth.formula.md   # 每輪
  .ai-core/tasks/{T}/references/{item-id}_truth-synthesis.md       # 終稿（formula §九格式）
tracking files（由 task-run 管理，role MUST NOT 寫入）:
  .ai-core/tasks/{T}/workflows/{item-id}_truth.{def.md, log}
```

## Completion Gate
$$\text{completion\_gate}: \text{synthesis 已落} \wedge \text{停機原因} \in \{\text{收斂}, N_{max}, \text{budget}, \text{lift 觸頂}, \text{喊停}\} \Rightarrow done$$

## 適用情境
$$\text{Use When}: \text{需反覆調研直到結論穩定的開放問題（業界最佳實踐、選型、機制設計）}；\;\text{單次全景} \to \text{research}；\;\text{單一決策局} \to \text{strategy-tree}；\;\text{二選一} \to \text{ts-decision}$$

---

$$\delta(\text{workflow-role-truth}) = \text{Frame}(Q, \text{GoalCard}, H, \text{ScanPlan}, d_0) \to \text{gate}_{plan} \to *\big(\text{research}\oplus\text{ScanTier}(L0..L3,\;\text{L1Recipe},\;\text{Freshness},\;\text{Budget}) \to \text{mece}\&\text{sese}_{cov}\&\text{pareto} \to \text{Grade}_{A..D} \to \text{audit}\mid\text{compare} \to \text{chain}\mid\text{strategy-tree} \to \text{BP}\oplus\text{BT}_{D} \to \text{Ledger} \to \text{Lift}(\text{矛盾}|\text{前提}|\text{突破};\le2),\;until{:}\;\text{Halt}(N(d), B(d), \Delta{<}0.15, conf{\ge}\theta(d))\big) \to \text{Synthesis} \to \text{gate}_{report}(\text{RescanHint})$$
