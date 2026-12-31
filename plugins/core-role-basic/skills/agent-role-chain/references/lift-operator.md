# LiftOperator（升維算子目錄）

$$\text{定位}: \text{Step 3 Reframe}(\text{鏈斷上升一層}) \xrightarrow{\text{方向不明}} \text{LiftOperator} = \{\text{五個可操作方向}\} + \text{LiftVerify}(\text{判準表})$$

Reframe 只說「上升一層」，不說往哪升——本目錄補上**可操作的方向目錄**＋**升維成立與否的驗證判準**。

---

## 一、五方向（MECE by construction：軸＝賽局定義的構成要素分解，非文獻聚類）

$$\text{判準}: \text{前提住哪個要素，就往那個要素升}$$

| 方向 | 要素軸 | 判別問句（前提定位） | 學術錨 |
|---|---|---|---|
| **player** | 誰在玩 | 引入/移除/重組參與者（結盟、外包、退出、抬裁判）能否使前提失效？ | 聯盟賽局 |
| **cog** | 以為在玩什麼 | 對手的解是否建立在其主觀認知假設上？ | hypergame／reflexive control |
| **meta** | 怎麼回應 | 對對手的回應規則再取策略，能否反制？ | Howard 元賽局 |
| **rule** | 按什麼規則玩 | 同容器內改寫規則，能否使舊局過時？ | Watzlawick 二階改變 |
| **super** | 在什麼容器裡玩 | 移到更大系統，能否使問題載體消失？ | TRIZ 超系統躍遷 |

### 邊界宣告：Lift 排除項

$$\text{通關（同維生路徑）} \cup \text{加碼（同維資源碾壓）} \notin \text{Lift}$$

- 通關（見 `agent-role-dual-cycle`）與加碼皆屬**同層換招**，非「換要素層」，勿混淆。

### 誠實標註

$$\text{五方向之「五」與五行之「五」純屬巧合非結構}——\text{賽局要素分解} \neq \text{循環圖分解，勿過度解讀}$$

---

## 二、LiftVerify（升維驗證機制）

$$\text{LiftVerify Gate} = \underbrace{V_1 \to V_2 \to V_3 \to V_4}_{\text{閘門（任一敗＝退回）}} \xrightarrow{\text{全過後}} \underbrace{V_5}_{\text{分類器（不擋，只分級＋登債）}}$$

### V1-V4：四問判準（任一答不出＝升維不成立，退回選別的方向或通關）

$$\begin{cases} V_1 & \text{新維度存在可操作的解？（非空想維度）} \\ V_2 & \text{舊剋的前提在新維度確實失效？（拆的是真前提，存在性檢查）} \\ V_3 & \text{新維度不引入更強的新剋？（升維可能遇到新捕食者）} \\ V_4 & \text{升維成本 < 同維硬扛成本？（Pareto 閘）} \end{cases}$$

**可證偽條件**：宣稱者必須附「什麼證據會證明此升維失敗」（Popper）——四問通過後仍須附此條件，否則升維宣稱不成立。

### V5：復活條件分類器（StructuralKillTest，V1-V4 全過後跑一次，不擋只分級）

$$V_5 = \text{枚舉「舊剋重新成立需要什麼發生」} \to \begin{cases} \text{復活需逆轉維度躍遷本身} & \to \textbf{結構性消滅} \to \text{舊枝剪除} \\ \text{復活只需參數變動（法規更新／對手複製繞法）} & \to \textbf{暫時繞開} \to \text{舊枝轉休眠 + 潛伏債登記（復活條件 + 監看觸發器）} \\ \text{無法判定} & \to \text{保守視同暫時繞開} \end{cases}$$

**關鍵設計**：暫時繞開 ≠ 失敗——戰術繞道常是 Pareto 正解（買時間），V5 不擋行進，只分級：結構性消滅＝真降維打擊、樹瘦身；暫時繞開＝允許前進但登記潛伏債，舊枝標休眠非刪除。

---

## 三、風險三級加碼表（複用既有 roles，零新建，ModelTier 精神）

| 級 | 情境 | 驗證組合 |
|---|---|---|
| 低 | 可逆、單枝內部 | 四問自答 ＋ 可證偽條件 |
| 中 | 影響多枝 | ＋ `steelman`（先強化）→ `critic`（紅隊攻擊升維宣稱） |
| 高 | 不可逆／root 級 | ＋ `workflow-role-research --source web`（外查先例可行性）＋ 思維球 lean 掃描（新 Ω 全貌 sanity check） |

---

## 四、LiftTrajectory（升維軌跡律，v3.1 增補 260713）

$$\text{每次 Lift 記錄}\,(d,\; \text{方向},\; \text{被拆前提}) \to \text{輪次產物「升維軌跡表」}\qquad\text{消費規則}: \text{同方向連續}\times 3 \to \text{回溯覆核前三次 LiftVerify 記錄（逐一確認 } V_1 \text{ 新維真有解}/V_2 \text{ 舊前提真失效）}$$

- 方向選擇判準恆為「前提住哪個要素」（§一），軌跡僅 sanity check 非驅動——螺旋方向由各層前提位置自然決定，禁止慣性延伸。
- **歷史禁止事前介入方向判斷**：處置=覆核既有驗證記錄，**非強制換方向**——連三同向的「合理（前提本就同向）」與「逃避（問題沒動過）」外觀一致，唯覆核 V1/V2 紮實度可分辨。

---

$$\delta(\text{LiftOperator}) = \text{Fail}(c_i) \xrightarrow{\text{定位前提要素}} \text{選方向}\{player, cog, meta, rule, super\} \to \text{LiftVerify}(V_1..V_4) \to \begin{cases} \text{任一敗} & \to \text{退回（選別方向或通關）} \\ \text{全過} & \to V_5(\text{分類}) \to \{\text{剪枝} \mid \text{休眠+潛伏債}\} \end{cases} + \text{LiftTrajectory}(d,\text{方向},\text{前提})$$
