# strategy-tree 雙環、狀態軸與邊界細則

> 由 `workflow-role-strategy-tree/SKILL.md` 抽出（節號沿用原編號）；進 DualCycle 節點前 Read 本檔。

## 二、DualCycle（機制 2，四層結構軸 × 三態狀態軸 ⊕ 制化）
$$\text{DualCycle}(\{S_i\}) = M_{N\times N}^{(+,-)} \to \underbrace{\text{生環}}_{\text{組合/借力鏈}} + \underbrace{\text{剋環}}_{\text{對抗+遞移性檢驗}} + \underbrace{\text{耗層}}_{\text{資源承接}} + \underbrace{\text{通關候選}}_{\text{生路徑繞過剋邊}}$$

$$\text{分類} = \underbrace{\text{結構軸}\{生,剋,耗,弱\}}_{\text{距離決定，靜態骨架}} \times \underbrace{\text{狀態軸}\{\text{平衡剋},乘,侮\}}_{\text{力量對比，僅標注★★★剋邊}} \oplus \underbrace{\text{制化系統指標}\{\text{動態平衡},\text{失控},\text{僵持}\}}_{\text{系統級一行摘要}}$$

$$\text{估力律}: \text{每節點一次（定性三態）；嚴禁連續數值力量模型}$$

$$\text{全序成立}（\text{dual-cycle 守門後遞移性檢驗通過}） \to \text{ts-decision 加權合法}\quad\text{（compare 不接入——見六）}$$

> DualCycle 執行細節（剋二型：壓制剋/互斥剋、U 未知態）委派 `agent-role-dual-cycle`，本 role 不重複定義。

## 三、狀態軸三條升維時機規則（對 Branch 之實質影響）
$$\text{StateAxisRule}(\text{剋邊狀態}) = \begin{cases}
\text{平衡剋} & \to \text{對抗如結構所示；通關優先，通關失敗才升維} \\
\textbf{乘}\;(\text{我方被乘}) & \to \text{被壓垮，時間不站在我方}\;\Rightarrow\;\textbf{跳過通關斟酌，直接升維（或退出）} \\
\textbf{侮}\;(\text{我方持結構剋}) & \to \text{紙面剋、實際力量對比翻轉}\;\Rightarrow\;\textbf{依賴任何結構剋邊前必查力量對比（防虛假信心）}
\end{cases}$$

$$\text{制化：動態平衡}\to\text{正常遞迴（照結構走）；失控／僵持之處置見 SKILL〈四、Branch〉}$$

## 六、顯式邊界（不接入項）
$$\text{Boundary} = \begin{cases}
\text{compare} & \text{❌ 不接——dual-cycle 的 } M_{N\times N} \text{ 是 compare 的 N 維推廣（compare = dual-cycle } N{=}2 \text{ 退化特例）；兩強決選走 ts-decision} \\
\text{思維球/系統球全 workflow（ts-build/ss-build 級）} & \text{❌ 不嵌套——「建球」非「用球」；每遞迴層跑 16 格 deep = } 16 \times d \text{ 指數爆炸} \\
\text{通關（同維生路徑）／加碼（同維資源碾壓）} & \text{❌ 不入 Lift——同層換招非換要素層}
\end{cases}$$
