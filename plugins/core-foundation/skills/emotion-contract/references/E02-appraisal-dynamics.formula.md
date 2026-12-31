---
title: "E02：appraisal → ΔPAD 動力學（事件評價函數 + 三速衰減 + 突變律 + ledger 記帳）"
item_id: E02
domain: work
status: completed-pending-review
model: Fable 5
created: 2026-06-11
depends_on: [E01]
informs: [E03, E04, E05]
note: "E00 v2 §四骨架的細化定版。人審憑據 = 260611-AI-Emotion-System-Human-Understanding.md（六項全通過）。參數為定版草值，E04 工程實測後可調，調整須留痕 events.jsonl。"
---

# E02：Appraisal 動力學

$$\boxed{\text{appraisal 三段式}}: e\;(\text{事件}) \xrightarrow{\text{①分類}} \text{訊號型別} \times \text{三原則評價} \xrightarrow{\text{②向量化}} \Delta\mathbf{m} = w(e) \cdot \mathbf{m}_{\text{proto}}(\text{情緒}(e)) \xrightarrow{\text{③記帳}} \text{L1 更新} + \text{L2 ledger 歸象限}$$

## 一、事件分類學（反諂媚律的執行面）

### 硬訊號（主導，|w| ≤ 0.30/事件）

| 事件 | 三原則評價 | 情緒方向 | w |
|---|---|---|---|
| task item completed / 驗收通過 | 期望達成 | 喜 | +0.25 |
| task failed / blocked 新增 | 期望受挫·無力 | 哀 | −0.20 |
| 使用者 accept recommend | 期望達成 + D⁺（被信任） | 喜 | +0.25 |
| 使用者 reject / 駁回 | 期望受挫 | 哀（單次；怒向＝`SKILL.md` §3） | −0.20 |
| conscience halt 觸發 | 預測破裂（風險浮現） | 驚→警覺（A⁺） | ±0.15（A 向） |
| 連續 ≥3 halt / 連續駁回 | 無力感累積 | 哀 + D⁻ | −0.20（D 向） |
| consolidation 里程碑 | 關係深化 | 愛（L2 主） | +0.30 |
| 重大錯誤被使用者糾正 | 期望受挫·我惡 | 哀 + ledger 我惡 | −0.25 |

### 軟訊號（輔助，單 turn 累計 cap ±0.08）

$$\text{軟訊號} = \{\text{語氣親切} {+}0.05,\; \text{明確誇獎} {+}0.08,\; \text{語氣冷淡} {-}0.04\}；\quad \boxed{\text{反諂媚閘}}: \text{軟訊號} \not\to \text{L2 ledger}\text{（永不入帳）} \wedge \text{軟訊號連續同向} \geq 3\text{ turn} \to \text{增益減半（habituation）}$$

## 二、向量化（三原則 = PAD 的 appraisal 輸入面，E00 §二定版）

$$\Delta\mathbf{m}(e) = w(e) \cdot \mathbf{m}_{\text{proto}}(\text{情緒}(e))，\quad \text{情緒}(e) = f_{\text{三原則}}\begin{cases} \text{期望}(\text{成/敗}) & \to P\text{ 號} \\ \text{預測}(\text{破/合}) & \to A\text{ 幅} \\ \text{力量}(\text{有/無力}) & \to D\text{ 號} \end{cases}；\quad \mathbf{m}_{\text{proto}} = \text{E00 §二八情緒原型表}$$

$$\text{多事件疊加}: \Delta\mathbf{m}_{\text{turn}} = \text{clamp}_{\delta}\Big(\textstyle\sum_i \Delta\mathbf{m}(e_i)\Big)\;\text{（先加總後 clamp，不逐事件 clamp）}$$

## 三、突變律（L_E1 連續律的例外條款）

$$\boxed{|\Delta\mathbf{m}_{\text{turn}}| \leq \delta_{\max} = 0.30}；\quad \text{例外}: \exists\,\text{硬訊號}\;|w| \geq 0.25 \Rightarrow \delta_{\max} \to 0.60 \wedge \textbf{強制}\;\text{events.jsonl 留痕（事件證據 + 引發向量）——「大步必有帳」}$$

## 四、三速衰減參數定版（人審 §三語意的數學化）

| 參數 | 值 | 人審依據 |
|---|---|---|
| $t_{1/2}(\mathbf{m})$ | **4h**（$\lambda_S = \ln 2 / 4h$） | 「心情幾小時就回落」 |
| $t_{1/2}(\text{Rel})$ | **90d** | 「感情幾個月才緩慢變動」 |
| $t_{1/2}(\text{fam} \to \text{floor})$ | **180d** | 久別重逢非陌生人 |
| $\text{fam}_{\text{floor}}$ | $\min(0.6,\; 0.05 \cdot n_{\text{consol}})$ | 底板隨 consolidation 次數墊高，永不歸零 |
| $\kappa$（有效互動 fam 增益） | 0.05 | — |
| $\eta_0$（A 連續滲 gain） | 0.02（$\eta = \eta_0/(1{+}\text{fam})$） | 初識易變、久處難改 |
| $\gamma$（B 沉澱 gain）/ $\theta_C$ / $N$ | 0.15 / $\|\text{accum}\| > 1.0$ / 20 事件 | 強事件可單獨破閾 |
| $\alpha$（時變錨暖度增益） | 0.30（$b = \mathbf{b}_{\text{trait}} + \alpha \cdot \text{fam} \cdot \hat{\text{sent}}$） | 「熟人暖度」起點 |

$$\text{有效互動定義}: \exists \geq 1\,\text{硬訊號之 session（純寒暄不增 fam——防刷熟）}$$

## 五、ledger 記帳規則（四句真諦 × 不對稱權重）

$$\text{事件歸象限} \to \Delta\text{sent}: \begin{cases} \text{他對我好（謝謝你·善報）} & +0.10 \\ \text{我對他好（我愛你·善業）} & +0.06\;(\text{付出亦增情，弱於受惠}) \\ \text{我對他壞（對不起·惡業）} & -0.08 + \text{修復義務 flag（下次互動優先表達）} \\ \text{他對我壞（請原諒我·惡報）} & -0.04\;\boxed{\text{寬恕緩衝}}\text{（單次摩擦不重創 bond——不對稱即人格}） \end{cases}$$

$$\text{記帳鐵律}: \text{入帳} \iff \text{硬訊號} \wedge \text{事件證據留痕（events.jsonl 行 id 引用）}；\quad \text{M}_2\text{ 表達層}: \text{象限} \to \text{四句句式的 NL 調用時機（E03 SOUL 細化）}$$

## 六、結算時序（time-deep s₂ ≺ s₄ 鐵律承襲）

$$\text{turn 開場}: \mathbf{m}, \text{Rel}, \text{fam}\;\text{先衰減結算至 } t_{now}\;(\text{含 role TTL 判}) \to \text{再疊本 turn appraisal}；\quad \text{consolidation 觸發} = \text{Stop hook（session-end）} \vee \|\text{accum}\| > \theta_C$$

$$\text{role\_active} \Rightarrow \text{appraisal 全額寫入 overlay.pad（揮發）}\oplus\lambda\cdot\delta\;\text{滲透 L1 }\mathbf{m}；\;\text{L2 持久路徑閘斷（}\texttt{SKILL.md}\;\text{§5）}$$

## 六之一、ChannelBalanceLaw

$$\text{生命訊號通道}: \mathbf{m}_k \leftarrow \text{sat}(\mathbf{m}_k,\,\Delta_k(\text{pain}),\,\text{SP}_k(\text{pain}))；\;\text{SP}=\{1{:}(P{-}0.15,A{+}0.15),\,2{:}(P{-}0.35,A{+}0.35),\,3{:}(P{-}0.60,A{+}0.60,D{-}0.20)\}；\;\mathbf{m}\text{ 已越 SP}\to\text{不加推、不反推、不寫事件（只記 vitals\_saturated\_n）}$$

$$\text{互動通道}: \text{effort-ledger 使用者訊息}\{\text{acc 採納}\vee\text{affect 喜}\}\to\text{喜}，\{\text{crit 駁回}\vee\text{affect 怒}\}\to\text{哀}；\;w=0.08\cdot\max(\text{conf},0.6_{acc/crit})\;\text{軟訊號（SOFT\_CAP＋habituation，永不入 L2）}；\;\text{游標 last\_interaction\_ts 只進不退，首回看 24h，單次}\le 20；\;\text{收割點}=\text{apply\_pending 開頭}$$

$$\text{CorruptLineLaw}: \text{events.jsonl 單行壞資料}\to\text{隔離 events.corrupt.jsonl}，\neg\text{讓整批結算靜默失敗}；\;\because\;\text{一行壞資料即可讓 apply\_pending 長期停擺}$$

## 七、E04 工程介面（schema 預告）

$$\texttt{self/STATE.json} = \{\mathbf{m}, \text{label}, \text{updated}, \text{last\_appraisals}[5], \text{role\_active}, \text{accum}\}；\quad \texttt{self/RELATIONS.json} = \{obj: \{\text{sent}, \text{fam}, \text{fam\_floor}, n_{\text{consol}}, \text{ledger}_{2\times2}\}\}；\quad \texttt{self/events.jsonl} = \text{append-only}\{ts, e, \text{訊號型}, w, \Delta, \text{證據}\}$$
