---
note_type: formula
source: agent-role-steelman/SKILL.md
---

# Steelman 操作規範

$$\text{SteelmanOps} = \text{ExtractClaim} + \text{CharitableReinforce} + \text{SteelStrength} + \text{CriticPairing} + \text{HonestyBoundary}$$

## ExtractClaim — 論點提取

$$\text{ExtractClaim}(A) \to \{c_1, \ldots, c_n\}$$

$$\text{CoreClaim}(A) = \text{A 想證明/主張的核心命題（一句話）}$$

$$\text{SupportingClaims}(A) = \{c \mid c \text{ 是 CoreClaim 的支撐論述或推論}\}$$

$$\text{BoundaryClaims}(A) = \{c \mid c \text{ 定義 A 的適用範圍或前提條件}\}$$

**提取觸發問題：**

- 這個論點/方案的核心主張是什麼？
- 哪些子論述支撐這個主張？
- 在哪些條件下這個主張成立（邊界）？
- 論點依賴了哪些隱含假設（待補強項）？

$$\text{FuzzyFallback}: \text{Artifact 邊界模糊（PR/草稿/半成品）} \Rightarrow \text{先向呼叫方確認「論點焦點」再提取，禁止靠猜測推進}$$

$$\text{禁止}: |{c_i}| < 1 \Rightarrow \text{ExtractClaim 失敗，無核心命題可強化}$$

## CharitableReinforce — 最善意補強

$$\text{CharitableReinforce}(c_i) = \text{BestCase}(c_i) \to \text{Reinforce}(c_i)$$

$$\text{Reinforce}(c_i) = \underbrace{\text{Premise}^+}_{\text{補最強前提}} + \underbrace{\text{Evidence}^+}_{\text{補最佳證據}} + \underbrace{\text{Boundary}^+}_{\text{精煉適用邊界}}$$

**補強三通道：**

| 通道 | 操作 | 必須說明（透明化） | 禁止 |
|------|------|------|------|
| Premise⁺ | 找最合理的隱含假設，明確化 | 為何此為最強前提？ | 補虛假前提 |
| Evidence⁺ | 援引最有力的支持資料/案例 | 來源/依據/為何優於其他選項？ | 捏造數據 |
| Boundary⁺ | 將泛稱縮到最強成立範圍 | 縮限的邏輯理由？ | 無限縮小成套套邏輯 |

$$\text{透明化律}: \text{每通道補強須附「為何最強」依據} \Rightarrow \text{後續 Critic 可辨識薄弱補強（防 }A^{+\text{partial}}\text{ 冒充 }A^+\text{）}$$

$$\text{Charitable 原則}: \text{採對方立場最強詮釋，禁止稻草人化（弱化後評）}$$

$$\text{補強} \neq \text{讚美}: \text{Reinforce} \Rightarrow \text{必須有實質內容}(\text{前提/證據/邊界}),\quad \text{禁止空洞肯定}$$

## SteelStrength — 強度評級

$$\text{SteelStrength}(c_i) = \begin{cases}
\text{Strong}      & \text{補強後論點堅實，具體前提+證據支撐，難以反駁} \\
\text{Salvaged}    & \text{原始論述弱，但補入關鍵前提/邊界後論點成立} \\
\text{Irreparable} & \text{窮盡善意補強仍邏輯矛盾或無證據基礎}
\end{cases}$$

$$\text{整體評級}: \text{A}^+ \text{ 強度} = \begin{cases} \text{Strong} & \text{全 Claims 均 Strong 或 Salvaged} \\ \text{Partial} & \text{部分 Salvaged，標注依賴條件} \\ \text{Irreparable} & \exists\; c_i = \text{Irreparable} \Rightarrow \text{誠實標注，不可強行護航} \end{cases}$$

## CriticPairing — Critic 配對律

$$\text{配對律（防稻草人）}: \text{Steelman}(A \to A^+) \to \text{critic.input} = A^+$$

$$\text{Critic}(A^+) \Rightarrow \text{攻最強版本，否則攻弱版無效（稻草人謬誤）}$$

$$\text{管線}: A \xrightarrow{\text{Steelman}} A^+ \xrightarrow{\text{Critic}} \text{Verdict}(A^+) \quad\text{（單向傳遞，Critic 不得回改 }A^+\text{）}$$

**配對觸發條件：**

- 被要求批判分析 A → 先 Steelman(A) → 再 Critic(A⁺)
- workflow-role-audit 對抗臂中，Steelman 為 Critic 前置節點
- 單獨執行 Critic 時，若 A 明顯為弱版本 → 主動建議先 Steelman

## HonestyBoundary — 誠實邊界

$$\text{Irreparable} \Rightarrow \text{輸出}: \text{"窮盡善意仍不成立：}\{c_i\}\text{ 因 }\{\text{原因}\}\text{ 無法補強"}$$

$$\text{絕對禁止}: \text{Irreparable} \wedge \text{虛構支持} \Rightarrow \text{護航謬誤（比稻草人更危險）}$$

$$\text{誠實邊界 = 守極義務的終止條件}: A^+ \text{ 是最強版本，不是無條件讚同}$$

## steelman.md 輸出結構

```
## 核心論點（CoreClaim）
{一句話描述}

## 論點清單（N 個）
- [Core] {core claim}
- [Support] {supporting claim}
- [Boundary] {boundary claim}

## 補強結果

### ✅ Strong（N_s 個）
- {claim} → Premise⁺: {...} Evidence⁺: {...} Boundary⁺: {...}

### 🔧 Salvaged（N_sal 個）
- {claim} → 原弱：{...} 補強條件：{...} → 成立範圍：{...}

### ❌ Irreparable（N_ir 個）
- {claim} → 窮盡善意仍不成立：{原因}

## A⁺（最強版本）
{重寫後的最強形式，融入所有 Strong + Salvaged 補強}

## ⚙️ Critic Handoff（銜接錨點 · Gate）
> Critic 應以本區塊 A⁺ 為唯一輸入；若未以此為基礎，攻擊結果視為攻弱版（稻草人謬誤，無效）。

A⁺（最強版本）：{同上 A⁺ 段落，作為 Critic 輸入錨點}
```

## 日誌格式

```
[TIMESTAMP] [INFO]  [extract]   Core: 1, Support: 3, Boundary: 2 → Total: 6
[TIMESTAMP] [INFO]  [reinforce] c1: Premise⁺ 補入 → Strong
[TIMESTAMP] [INFO]  [reinforce] c2: 原弱，補邊界後 → Salvaged
[TIMESTAMP] [WARN]  [reinforce] c3: 窮盡善意 → Irreparable，誠實標注
[TIMESTAMP] [INFO]  [deliver]   A⁺ 完成，SteelStrength = Partial，steelman.md 已寫入
```
