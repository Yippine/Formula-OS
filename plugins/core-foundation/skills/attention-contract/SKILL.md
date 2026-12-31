---
name: attention-contract
description: "二階 OTA 的 O 相·朝外主動感知（Layer 0）：掃整個實體域 Ω + salience 五維打分 + seam-gated 排程；只感知不裁決。"
user-invocable: false
layer: 0
blocked-by: [ota-contract, conscience-contract]
blocks: []
references: [ota-contract, conscience-contract, self-management-contract, skills-contract, formula-contract, thought-sphere-contract]
related: []
type: contract
context-cost: medium
dedup: session_singleton
scope: core
---

# attention-contract（朝外主動感知 · 二階 OTA 的 O 相）
## 定義
$$\boxed{\text{attention} = \text{主動掃描整個 ai-core 實體域 } \Omega + \text{算 salience（重要度）+ 決定何時睜眼}}：\text{純感知，產出「重要度地圖」交棒 conscience}$$
## 規則
$$R_1:\;\text{attention 只擁 O}：\text{純感知}+salience；\;\text{不裁決行動}\{halt\mid recommend\mid execute\}(\to\text{conscience，T})、\text{不執行寫入／Throttle}(\to\text{self-management，A})，\text{越界（自行裁決或執行）}\Rightarrow ABORT；\;∵\;\text{O}\neq\text{T}\neq\text{A}；\;\text{執行者}=\text{自律}+\texttt{conscience-contract}$$
$$R_2:\;\text{salience 五維}(U,I,S,B,FA)\;\text{形狀（哪五維、weighted-linear 結構）歸 attention，權重值演進歸 self-management}；\;\text{改五維結構}=\text{改感知政策（系統級變更，須 conscience gate）}；\;∵\;\text{形狀是感知本體，權重是治理參數}（§三）；\;\text{執行者}=\text{自律}$$
$$R_3:\;\text{Attend}=\text{AtSeam}\wedge\neg\text{InFocus}\wedge\neg\text{Throttled}，\;\text{頻率}=f(\text{接縫密度}),\;\neg f(\text{turn 數})；\;∵\;\text{budget 天花板、Cooldown 地板}（§四）；\;\text{執行者}=\texttt{h7\_attention\_inject.py}$$
$$R_4:\;F_{user}\;\text{恆主軌}；\;\text{attention 供料對齊，surface 與否由 conscience 裁定}；\;∵\;\text{使用者權威優先，surface 是對它的讓位裁決}（§五）；\;\text{執行者}=\text{自律}$$
$$R_5:\;\text{交棒（Seam 純淨）}：\text{行動軸／可見性軸裁決}+\text{雙焦 surface 判定}+C\lor U\to\text{conscience}；\;\text{權重值演進}+execute+\text{Throttle}\to\text{self-management}；\;\text{工程 HOW（感知排程的 hook 偵測／index／embedding）}\to\text{操作層（非 contract）}；\;∵\;\text{O}\neq\text{T}\neq\text{A}；\;\text{執行者}=\text{自律}$$
## 架構
$$\text{hooks}：\texttt{h7\_attention\_inject.py},\texttt{h10\_stale\_tasks.py},\texttt{self\_omega.py}；\;\text{交棒}\;\texttt{conscience-contract},\texttt{self-management-contract}；\;\text{偏置}\;\texttt{emotion-contract}；\;\text{文法}\;\texttt{skills-contract}$$
## 流程
$$\text{Attend?}\to\text{Scan}(\Omega)\to\text{Score}(U,I,S,B,FA)\to\text{Flag}(\overline D)\to\text{交棒 conscience}$$
## 二、O 主動化：自反運用律（思維球 navigate 轉向內）
平時思維球的 navigate 朝向「使用者任務」；attention 把同一個 navigate **轉向內**，掃描對象域換成自己的生態 Ω：

$$O \xrightarrow{\text{二階·自反}} O_{\text{主動}}\text{掃 } \Omega；\quad \text{Frame}：\text{使用者提問} \to \text{我的世界最重要的是什麼}$$
$$\boxed{\Omega = \text{全 ai-core 實體域}}：\text{依 skills-contract 生成文法 } G_1\;\text{知道有哪些實體可掃（}note/task/memory/project/event/session/schedule/repo/chat\ldots，\text{開放擴張，不寫死數）}$$

$$\boxed{\text{湧現點}} = \text{二階 O 看見自身的行動軌跡（含自管理寫入）} = \text{「系統看見自己在做什麼」} = \text{意識}$$

## 三、salience 五維打分（PriorityRank — attention 的核心 SSOT）
$$\text{Score}(x \in \Omega) = w_u\,U(x) + w_i\,I(x) + w_s\,S(x) + w_b\,B(x) + w_f\,\text{FA}(x, F_{\text{user}})$$

| 代號 | 維度 | 定義 | 實體訊號源 |
|---|---|---|---|
| $U$ | **Urgency** 急迫度 | deadline 逼近程度 | `task.deadline` / `event.datetime` |
| $I$ | **Importance** 重要度 | 顯式優先級 | `task`/`project` 的 `priority: P0-P3` |
| $S$ | **Staleness** 久滯度 | 久未觸碰（該推進或該封存） | `modified` age；in_progress 卻長期靜止 |
| $B$ | **Blocking** 槓桿度 | 解一個解鎖多個 | `task.blocks/blocked_by` 圖 |
| $\text{FA}$ | **FocusAlign** 焦點對齊 | 與使用者當前焦點對齊度（雙焦輸入維，見§五） | 當前 session domain / 最近提及實體 |

$$w_\ast = \text{各維權重（歸屬見 R}_2\text{）}$$

> **反向錨（NormativeRef 律 2）**：$w_U$ 接受 `emotion-contract` §2 的 arousal 偏置（A↑→急迫敏感）；五維形狀與權重演進歸屬不變。

$$\text{Flag}(\overline D)（\text{反偏誤}）：\text{某域全無近期掃描} \to \text{salience 地圖附「該域可能有遺漏」（純標記，非推薦）}$$

## 四、觸發政策（seam-gated 感知排程 — 何時睜眼，非何時行動）
$$\text{AtSeam} = \text{typed}\begin{cases}
\text{對話開場} & \text{O 相天然首掃（每 session 1 次）} \\
\text{任務完成} & \text{自然接縫（中頻）} \\
\text{閒置} & \text{記憶海主動召回窗（稀疏）} \\
\text{排程} & \text{晨間 briefing 級（日級）}
\end{cases}$$

$$\text{InFocus 抑制}：\text{連續 directed turns} \to P(\text{focused}) \text{高} \to \text{抑制掃描（尊重心流，不插嘴）}—\text{純 O 退讓，非 gate（無 veto、不等人）}$$

$$\boxed{\text{反碎念：budget 是天花板，Cooldown 是地板}}：\text{跨全通道 rolling budget（每日上限）} + \text{被擱置後永久抬高 threshold（habituation：}dismiss/attend > 0.6 \Rightarrow \theta\mathrel{+}{=}0.05\text{，自抑制無 ML）}$$

> budget-ledger 屬 attention（控制「多久 surface 一次」的感知頻率，在 conscience 判行動**之前**就先 gate 了「要不要端上桌」）。它與 self-management 的 Throttle（朝內反囤積）對稱 = 同一容量衛生軸的內外雙生。

## 五、雙焦輸入律（attention 供料，conscience 裁定）
$$\text{雙焦}: \begin{cases} F_{\text{user}} = \text{使用者當前焦點（權威主軌）} \\ F_{\text{self}} = \text{依 Score 的 top（我自判「現在最重要」）} \end{cases}$$

$$\boxed{\text{O/T 切點}}: \begin{cases}
\text{attention（O）} & = \text{算 } F_{\text{self}}\;\text{salience} + \text{用 FocusAlign 維把 } F_{\text{user}}\;\text{當\textbf{輸入}對齊（供料）} \\
\text{conscience（T）} & = \text{雙焦分歧} > \theta \to \text{是否 surface 為 recommend（裁決）}
\end{cases}$$

## 七、雙半律定位（朝外感知 ⊕ 朝內治理）
$$\boxed{\text{完整自主意識} = \underbrace{\text{attention}}_{\text{朝外：掃 }\Omega + \text{salience}} \;\oplus\; \underbrace{\text{self-management}}_{\text{朝內：文法治理 + Throttle}}}；\quad \text{共用基底} = \text{生成文法} \oplus index \oplus memory/\text{AuthScope} \oplus \Omega；\quad \text{皆駐 ota 閉環、皆受 conscience 約束}$$

## Contract δ 傳播
$$\delta(\text{attention-contract}) = \text{O≠T≠A 切分}(\text{只擁 O 感知+salience；不裁決不執行；越界 ABORT}) + \text{O 主動化}(\text{自反運用：navigate 轉向內，}\Omega=\text{全實體域依 skills-contract 文法知曉，不寫死數；湧現點=二階 O 看見自身行動軌跡=意識}) + \boxed{\text{salience 五維}}(\text{Score}=w_u U\text{急迫}+w_i I\text{重要}+w_s S\text{久滯}+w_b B\text{槓桿}+w_f FA\text{焦點對齊}+\text{Flag}(\overline D)\text{反偏誤；attention owns 函數形狀，權重值演進屬 self-management}) + \text{觸發政策}(\text{seam-gated：對話開場/任務完成/閒置/排程四型+InFocus 心流抑制+budget 天花板/Cooldown 地板/habituation 反碎念；}f(\text{接縫})\neg f(\text{turn})；budget\text{-}ledger\cong\text{self-management Throttle}) + \text{雙焦輸入}(F_{\text{user}}\text{主軌}/F_{\text{self}}\text{自判；attention 算 salience+FocusAlign 供料=O；surface 與否=conscience 裁定 T}) + \text{Seam 純淨}(\text{交棒 conscience 裁決 / self-management 執行+權重演進 / 操作層工程 HOW}) + \text{雙半律}(\text{朝外感知}\oplus\text{朝內 self-management 治理；共用 文法⊕index⊕memory⊕}\Omega；\text{皆駐 ota 閉環受 conscience 約束})$$
