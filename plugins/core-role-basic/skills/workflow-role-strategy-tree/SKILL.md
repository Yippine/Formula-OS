---
name: workflow-role-strategy-tree
description: "Workflow 角色：策略樹遞迴（mece→dual-cycle生剋雙環⊕狀態軸乘侮制化→Branch通關/chain+Lift升維→human-gate）。策略樹、多方案相剋、升維、strategy tree。"
layer: 5
blocked-by: [workflows-contract]
blocks: []
references: [workflows-contract, .ai-core/tasks/260101-demo-427ab9/references/st-workflow-v3-final-spec.formula.md]
related: [task-run, agent-role-mece, agent-role-dual-cycle, agent-role-chain, agent-role-sese, agent-role-steelman, agent-role-critic]
type: role
context-cost: medium
user-invocable: true
disable-model-invocation: true
argument-hint: "[-t T] {決策題 Q}"
scope: core
---
# Workflow Role: strategy-tree（策略樹遞迴拓樸）
## 定義
$$\text{Mission} = \text{多方案相剋的複雜局} \xrightarrow{\text{遞迴升維}} \text{可行動結論} \mid \text{human-gate}\quad\text{（回答「這個局怎麼拆解到底」，非二選一比較——二選一用 agent-role-val-core 加權＋agent-role-steelman⊕agent-role-critic 對抗）}$$

> SSOT：`.ai-core/tasks/260101-demo-427ab9/references/st-workflow-v3-final-spec.formula.md`（本 Pipeline 逐節忠實對應該規格六節，不增不減）。
## 規則
### A2 合規律：task-based / ad-hoc 分支
$$(-t\;T): \text{task-read}(T) \to ST(Q, d{=}0) \to \ldots \to \text{human-gate or deliver}\quad\text{（產物寫 } \texttt{.ai-core/tasks/\{T\}/workflows/} \text{）}$$

$$\sim(-t\;T)\;\text{例外聲明}: \text{本拓樸語意僅適合 task-based}\quad\text{理由} = \begin{cases}
\text{depth\_gate 需可續行（多輪遞迴、跨對話）} \\
\text{潛伏債表 + item-id 版本化（r\{nn\}）需 task 作用域持久化} \\
\text{Ω 兩注入點與 Lift 升維歷程須可追溯（供下一輪 d 沿用）}
\end{cases}$$

> ad-hoc 呼叫時 MUST 先以 `-t T` 建立最小 task 作用域（無 T 不得起始，非設計新分支，僅執行前置）。
## 架構
無腳本／hook；純流程 skill，呼叫 workflows-contract 與〈定義〉的 SSOT 規格。
## 流程
## Pipeline Formula — 一、完整遞迴流程
$$ST(Q, d) = \text{mece}(\Omega_d) \to \text{dual-cycle}(\{S_i\}) \to \text{Branch}(\ldots)$$

$$\Omega\text{ 注入（僅兩處注入點，遞迴層沿用軸系）} = \begin{cases}
\text{root 層 AxisSelect} & \text{✓ 一次性——thought 域} \to \text{思維球 16 格；軟工域} \to \text{系統球 14 role；按 domain 路由} \\
\text{Lift 換域重定 } \Omega & \text{✓ 每次升維至多一次}
\end{cases}$$

$$\text{顯式排除}: \Omega\text{ 重掃} \notin \{\text{每遞迴層} \mid \text{compare 節點} \mid \text{build 級嵌套}\}$$

> root 層首次定 Ω（light 讀軸名+定義 ≈ 2–3k tokens）；遞迴層（$d \geq 1$，未 Lift）沿用既有軸系不重掃——token 成本線性非指數。

## 二、三：DualCycle 與狀態軸
> 前置 MUST：Read `references/dual-cycle-state-axis.formula.md`（四層結構軸 × 三態狀態軸、制化處置、升維時機），再進 Branch。

$$\text{DualCycle} \to \{生,剋,耗,弱\}\times\{\text{平衡剋},乘,侮\}\oplus\text{制化}\{\text{動態平衡},\text{失控},\text{僵持}\}；\;\text{估力每節點一次（定性三態），嚴禁連續數值力量模型}$$

## 四、Branch 完整規則
```
Branch:
  制化 = 失控           -> 優先處置失控源（升維或引入新解）
  制化 = 僵持           -> 主動升維打破
  無剋 ∧ 有優解         -> sese 審計 -> deliver
  有剋：
    先查狀態軸 ——
      乘（我方被乘）    -> 跳過通關，直接升維 或 退出
      侮（我方持結構剋） -> 用剋前先查力量對比（結構優勢可能失效）
    平衡剋 ->
      通關候選（dual-cycle 生路徑）同維化解 -> 優先，成功則 deliver
      通關無解 ->
        chain(拆前提)
        -> Lift(五方向：player/cog/meta/rule/super，見 agent-role-chain/references/lift-operator.md)
        -> LiftVerify V1-V4 閘門（任一敗 -> 退回，改選方向或通關）
        -> 全過 -> V5 分類器
             結構性消滅 -> 舊枝剪除
             暫時繞開   -> 舊枝轉休眠 + 潛伏債登記（復活條件 + 監看觸發器）
        -> LayerClosure(d)  # 層閉合閘：層 d 每條剋邊須有終態{通關|反剋|休眠+債|平衡接受}，∃未結案 -> 禁止遞迴
        -> ST(Q', d+1)   # 遞迴升維，Ω 於此重定（至多一次/lift）；記錄 LiftTrajectory(d,方向,被拆前提)
  d >= depth_gate -> human-gate（連同潛伏債表一併回報）
```

$$\text{LayerClosure 律（v3.1）}: \text{升維資格} = \text{全層剋邊結案（非全部反剋——通關/休眠亦合法終態），禁止帶病升維}\qquad \text{LiftTrajectory 律（v3.1）}: \text{同方向連續}\times 3 \to \text{回溯覆核前三次 LiftVerify（}V_1/V_2\text{），非強制換方向；歷史禁止事前介入方向判斷}$$

$$\text{全序成立時}: \text{ts-decision 加權合法（僅限 dual-cycle 守門後，遞移性檢驗通過）}$$

## 五、depth human-gate
$$\text{human-gate}(d \geq depth\_gate) = \text{budget/複雜度保險} \oplus \text{潛伏債表}(\text{舊枝休眠清單：復活條件 + 監看觸發器})$$

> 深度閘＝ComplexityGuard 精神的落實：防止無上限遞迴失控；潛伏債表與深度閘一併回報，不獨立成另一個 gate。

## 六、顯式邊界（不接入項）
$$\text{不接入}: \{\text{compare},\;\text{ts-build／ss-build 級建球},\;\text{通關／加碼入 Lift}\}\quad\text{（理由見 }\texttt{references/dual-cycle-state-axis.formula.md}\text{ 六）}$$

## task-run 整合
$$\text{task-run 消費}: \text{trigger}（\text{使用者提出多方案相剋的複雜決策題}） \wedge \text{completion\_gate}（\text{下）}$$

$$\text{判斷節點恆留 main session（i07 裁決：判斷節點永不自動化派工）}: \{\text{mece}, \text{dual-cycle}, \text{Branch 分派}, \text{Lift 方向選擇}, \text{LiftVerify}, \text{V5 分類器}\} \subseteq \text{main}$$

$$\text{機械節點可派工}: \{\text{單一 } S_i \text{ 展開}, \text{潛伏債表格式化}\} \to [sub]\;\text{可選（本輪未強制，不擴大範疇）}$$

> 派出去的 `[sub]` 一律宣告輸出：`[sub](單一 S_i 展開) > .ai-core/tasks/{T}/agents/{item-id}_{S_i}.md`；潛伏債表同式，main 讀檔後才進 Branch。

## Output Spec
```
content output:  .ai-core/tasks/{T}/references/{item-id}_r{nn}_strategy-tree.formula.md
intermediate（role 自寫）: {T}/agents/{item-id}_dual-cycle.md（由 agent-role-dual-cycle 寫入）
tracking files（task-run 管理，role MUST NOT 寫入）: {T}/workflows/{item-id}_strategy-tree.{def.md,log}
```

## Completion Gate
$$\text{completion\_gate}: \text{deliver}（\text{無剋+優解，sese 審計過}） \vee \text{human-gate}（d \geq depth\_gate，\text{含潛伏債表}）\Rightarrow done$$

## 適用情境
$$\text{Use When}: \text{多方案相剋、需遞迴升維的複雜局}\qquad\text{「二選一」} \to \text{agent-role-val-core＋steelman⊕critic（非本 role）}$$

---

$$\delta(\text{workflow-role-strategy-tree}) = \text{mece}(\Omega_0) \to \text{dual-cycle}(M_{N\times N} \to \{生,剋,耗,弱\}\times\{\text{平衡},乘,侮\}\oplus\text{制化}) \to \text{Branch}\begin{cases}\text{通關} \to deliver \\ \text{chain+Lift+LiftVerify} \to ST(Q',d{+}1) \\ d{\geq}depth\_gate \to \text{human-gate}(+\text{潛伏債表})\end{cases}$$

