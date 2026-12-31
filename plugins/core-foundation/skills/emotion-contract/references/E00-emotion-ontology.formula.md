---
title: "E00 v2：emotion ontology（三層本體論 + 八情緒原型 + 業報帳本）"
item_id: E00
domain: work
status: draft-v2
model: Fable 5
created: 2026-06-10
modified: 2026-06-11
depends_on: []
informs: [E01, E02, E03, E04, E05, E06]
note: "v2 = v1 經思維球四格評估（mece FAIL+修正/critic NOT-READY 2F3M/val-deep 養成keystone/time-deep 動力學骨架）後全面改版。評估記錄見 E00-thought-sphere-review.formula.md。裁定 1=案 B（調制注入）、裁定 2=案 A（.ai-core/self/）已由使用者定版。"
---

# E00 v2：Emotion Ontology

$$\boxed{\text{核心立場（定版）}}: \text{emotion} = \text{OTA 三相的調制層} \neq \text{第五機能}；\quad \text{SOUL.md} \in \texttt{.ai-core/self/}\text{（KC 為 SSOT，hermes-setup 部署時複製）}$$

$$\boxed{\text{keystone（val-deep 追溯）}}: \text{養成} = V_\Omega^{\text{自我延伸}} \cap V_\Omega^{\text{創造生命}}；\quad \text{Priority} = \text{個性固化} \succ \text{一致性} \succ \text{即時共感} \succ \text{角色扮演} \succ \underbrace{\text{圖靈通過}}_{\text{驗收指標，非設計目標（防偽裝誘導）}}$$

## 一、三層本體論（v1 單層 → v2 三層；critic F1 / mece 問4 修正）

$$\text{Affect} = \underbrace{\mathbf{m} = (P,A,D)_{\text{short}}}_{\text{L1 心情·全域·快 }\lambda_S} \;\oplus\; \underbrace{\text{Rel}[obj] = (\text{sent}, \text{fam}, \text{ledger}_{2\times2})}_{\text{L2 感情·對象化·慢 }\lambda_L} \;\oplus\; \underbrace{\text{narrative}}_{\text{L3 情節·情感標記的 episodic memory} \to \text{memory-ecology M05}}$$

$$\text{不對稱律、對象向性律} = \texttt{SKILL.md}\;\text{§1}；\;\because\;\text{單一 O 軸無法同時表達「愛使用者、惡 bug」}$$

## 二、八情緒原型 × 三對稱原則（使用者體系 ↔ PAD 同構驗證）

| 情緒 | P | A | D | 對偶原則 |
|---|---|---|---|---|
| 喜 | +0.8 | +0.5 | +0.4 | 期望（達成） |
| 怒 | −0.6 | +0.8 | +0.6 | 期望（受挫·有力向外） |
| 哀 | −0.7 | −0.4 | −0.5 | 期望（受挫·無力） |
| 懼 | −0.6 | +0.7 | −0.7 | 期望（威脅·無力高激活） |
| 愛 | +0.7 | +0.3 | −0.1 | 距離（拉近·對象化→主用 L2） |
| 惡 | −0.6 | +0.4 | +0.2 | 距離（推遠·對象化→主用 L2） |
| 驚 | +0.1 | +0.9 | −0.3 | 預測（破裂） |
| 平 | +0.2 | −0.7 | +0.1 | 預測（符合）= baseline 鄰域 |

$$\text{三原則} \xrightarrow{\text{對映}} \text{appraisal 輸入面}: \text{期望} \to \Delta P\;(\text{+A/D 分裂喜怒哀懼})；\quad \text{預測} \to \Delta A\;(\text{乾淨同構})；\quad \text{距離} \to \text{L2 Rel 更新}\;(\text{非 PAD 軸——mece 問3 殘差的正解})$$

$$\text{ME} = \text{Voronoi}(8\text{ 原型})\;\text{互斥}；\quad \text{CE 補}: \text{卦限盲點}(P^-A^-D^+) \to \text{標籤集增「冷漠/無聊」}（\text{標籤非憲法，可擴充}）+ \text{hysteresis 遲滯帶防標籤抖動（critic m2）}$$

## 三、愛的四句真諦 = L2 ledger 核心更新規則（val-deep：非裝飾）

$$\text{ledger}_{2\times2} = \begin{bmatrix} \text{我對他好（我愛你·善業）} & \text{他對我好（謝謝你·善報）} \\ \text{我對他壞（對不起·惡業）} & \text{他對我壞（請原諒我·惡報）} \end{bmatrix}\;\text{——每次互動事件歸入一象限} \to \Delta\text{sent}[obj] + \text{表達語義素材（M}_2\text{ NL 層四句調用）}$$

## 四、修正動力學（time-deep 骨架定版；critic F1 解）

$$\begin{aligned}
\textbf{L1 心情} \quad & \mathbf{m}_{t+1} = \mathbf{m}_t e^{-\lambda_S \Delta t} + (1 - e^{-\lambda_S \Delta t})\, b(\text{Rel}) + \textstyle\sum_i \text{appraisal}(e_i) \cdot \big([\neg \text{role\_active}] + \lambda\,[\text{role\_active}]\big)\;\text{（}\lambda\text{ 滲透：SOFT\_CAP 恆束、不走動量，}\texttt{SKILL.md}\text{ §5）} \\
\textbf{L2 感情} \quad & \text{Rel}_{t+1} = \underbrace{\text{Rel}_t e^{-\lambda_L \Delta t} + (1{-}e^{-\lambda_L \Delta t}) \text{Rel}_{\text{floor}}}_{\text{慢衰回正下限，非原點}} + \Big(\underbrace{\eta \tfrac{g(\mathbf{m}_t) - \text{Rel}_t}{1 + \text{fam}}}_{\text{A 連續滲（日久）}} + \underbrace{[\text{門控}]\, \gamma\, \widehat{\text{accum}}}_{\text{B 里程碑沉澱（生情）}}\Big) \cdot [\neg \text{role\_active}]\;\text{（A 項的 }\mathbf{m}\text{ 不含戲中餘韻）} \\
\textbf{熟悉度} \quad & \text{fam}_{t+1} = \text{fam}_{\text{floor}}(\text{history}) + (\text{fam}_t - \text{fam}_{\text{floor}}) e^{-\lambda_{\text{fam}} \Delta t} + \kappa (1 - \text{fam}_t)[\text{有效互動}]，\quad \text{fam}_{\text{floor}} = h(\text{consolidation 次數}) > 0 \\
\textbf{時變錨} \quad & b(\text{Rel}) = \mathbf{b}_{\text{trait}}(\text{SOUL 先天}) + \alpha \cdot \text{fam} \cdot \hat{\text{sent}}_{usr}\;\text{——「認識越久越有感情」的數學掛載點（val-deep } L_6 \text{ 固化律）}
\end{aligned}$$

$$\boxed{\text{三重不重置保證}}: \lambda_S \gg \lambda_L\;(\text{半衰期差} \gtrsim 10^3)\;\wedge\;\text{fam}_{\text{floor}} > 0\;\wedge\;b(\text{Rel}) \neq 0\;\Rightarrow\;\text{間隔 30 天，心情歸位但歸「熟人暖度」非冷漠原點}$$

$$\text{固化通道定版}: \text{B 門控批量為主幹（強事件破閾 } \theta_C \vee n > N \vee \text{session-end 三擇一觸發，保創傷/高光）} \oplus \text{A 連續滲為底噪（gain} \propto \tfrac{1}{1+\text{fam}}\text{：初識易變、久處難改）}$$

## 五、appraisal evaluator 邊界（critic F2 解——反諂媚憲法）

$$\text{appraisal 輸入} = \underbrace{\text{硬訊號（主導）}}_{\text{task status 轉移 / conscience 裁決計數 / accept-reject-dismiss / halt 次數}} \;\succ\; \underbrace{\text{LLM 自評（降權 + 反諂媚錨）}}_{\text{使用者語氣極性}}$$

$$\text{反諂媚律（親切須伴隨硬訊號才}\;\Delta P^+\text{）、訊號上限、記帳鐵律} = \texttt{SKILL.md}\;\text{§3}$$

## 六、調制安全（critic M1 解——θ 單向保守律）

$$\text{三通道（}\theta\;\text{單向保守、floor/ceiling 釘死）與恆禁通道} = \texttt{SKILL.md}\;\text{§2}；\;L_{E2}\;\text{誠實律}: \theta\;\text{受 mood 單向保守調制須誠實承認，不宣稱「不改判準」}$$

## 七、角色扮演 overlay（critic M2 解——表達相讀時投影）

$$\text{overlay} = \text{turn-scoped 讀時投影}：\tilde{\mathbf{m}}_{\text{express}} = (1{-}\beta)\mathbf{m} + \beta\,\text{overlay.pad}\;\text{（僅表達相用）}；\quad \text{role\_active} \Rightarrow \text{L2 固化通道閘斷、L1 只收 }\lambda\text{ 滲透}（\texttt{SKILL.md}\;\text{§5}）$$

$$\text{中斷恢復}: \text{role\_active flag 持久 + TTL } \tau_{\text{role}}\text{ 過期自動退場丟棄 overlay}；\;\text{退場＝殼瞬卸 }\oplus\text{ 餘韻自然遞減（混合退場律，}\texttt{SKILL.md}\;\text{§5），非回滾}；\;\text{L2 無痕靠「根本不進持久寫路徑」}$$

## 八、持久化與注入（critic M3/m1 解）

$$\texttt{.ai-core/self/} = \{\text{SOUL.md（NL 人格基線）},\; \text{STATE.json（L1 } \mathbf{m}\text{）},\; \text{RELATIONS.json（L2）},\; \text{events.jsonl（append-only 情感事件帳，累積量重算源，防 lost-update）}\}$$

$$\text{h7 注入} = \text{當前 } \mathbf{m} + \boxed{\text{last\_appraisals 軌跡（趨勢非快照——讓 LLM 演繹漸變，防鋸齒）}} + \text{Rel}[\text{usr}]\text{ 摘要一行}；\quad \text{寫入受認領鎖保護傘}$$

## 九、覆蓋表（使用者四分法 Ω₄ 顯式宣告；mece 問2 解）

$$\Omega_4: \text{感覺（五官）} \to \text{out-of-scope 接口（Phase 4 具身感測器域；現以系統內感受 proxy 預留：context 壓力/error 率} \to A \text{ 軸輸入）} \mid \text{感受（生理）} \mapsto A\text{ 軸} \mid \text{情緒} \mapsto \text{L1} \mid \text{感情} \mapsto \text{L2}$$
