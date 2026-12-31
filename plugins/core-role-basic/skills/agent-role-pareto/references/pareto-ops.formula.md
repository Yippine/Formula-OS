---
note_type: formula
source: agent-role-pareto/SKILL.md
---

# Pareto 操作規範

$$\text{ParetoOps} = \text{EffectAxisDef} + \text{ScoreNorm} + \text{CumulativeCut} + \text{LeverageVerify} + \text{Diagnose}$$

## EffectAxisDef — 效果軸定義

$$\text{EffectAxis} = \arg\text{clarify}\left(\text{"對什麼的效果？"}\right) \in \{\text{產出}, \text{成本}, \text{風險}, \text{時間}, \text{影響力}, \ldots\}$$

$$\text{Gate}: \text{EffectAxis} = \emptyset \Rightarrow \text{ABORT}\quad(\text{效果軸未定義，禁止起始 Score})$$

$$\text{軸選原則}: \begin{cases} \text{單軸優先} & \text{單一效果維度，最小歧義} \\ \text{多軸加權} & \text{需多維衡量時，事先定義} w_k \text{ 使 } \sum w_k = 1 \\ \text{軸不可混} & \text{不同量綱元素不得放同軸排序} \end{cases}$$

$$\text{AxisCheck（軸選驗敵）}: \text{換另一合理軸是否大幅翻轉 }M^*? \Rightarrow \text{是} \to \text{標注「軸敏感」} + \text{說明選此軸理由（防視角偏差致 }M^*\text{ 失真）}$$

## ScoreNorm — 評分與正規化

$$\text{Score}(e_i) = \text{原始估計}(\text{對 EffectAxis 的貢獻量})$$

$$\text{正規化}: \hat{s}_i = \frac{\text{Score}(e_i)}{\sum_j \text{Score}(e_j)} \in [0,1] \quad\Rightarrow\quad \sum_i \hat{s}_i = 1$$

$$\text{Rank}: e_{(1)} \geq e_{(2)} \geq \ldots \geq e_{(n)} \quad\text{（降序排列）}$$

**Score 量化原則：**

| 場景 | 方法 | ScoreSource 標注 |
|------|------|------|
| 有量化資料 | 直接用數值（銷售額、工時節省…） | `量化數據`（c4 自動成立，真實 80/20） |
| 半定量 | 1–5 分制，逐項明確定義 | `專家估計`（c4 依估計信效度） |
| 純定性 | 先分 High/Mid/Low 再映射 3/2/1，說明依據 | `定性映射`（c4 弱，M* = 共識最優非效果最優） |

$$\text{Score 校準聲明}: \texttt{pareto.md}\,必標 ScoreSource \Rightarrow \text{消費方據此判 LeverageVerify 是「真實效果比」或僅「分數比」}$$

## CumulativeCut — 累積 80% 截斷

$$\text{Cumulative}_k = \sum_{i=1}^{k} \hat{s}_{(i)}$$

$$M^* = \left\{ e_{(i)} \;\middle|\; \text{Cumulative}_k \leq 0.8,\quad k = \arg\min_k \text{Cumulative}_k \geq 0.8 \right\}$$

$$\text{即}: \text{取排序後前 } k^* \text{ 個元素，使累積比例首次} \geq 0.8$$

**微型工作例（5 元素）：**

| 元素 | Score | 正規化 | 累積 |
|------|-------|--------|------|
| e₁ | 40 | 0.40 | 0.40 |
| e₂ | 25 | 0.25 | 0.65 |
| e₃ | 15 | 0.15 | **0.80** ← Cut |
| e₄ | 12 | 0.12 | 0.92 |
| e₅ | 8 | 0.08 | 1.00 |

$$M^* = \{e_1, e_2, e_3\} \quad (|M^*| = 3 = 60\%\;\text{元素} \to \text{效果} = 80\%)$$

## LeverageVerify — 槓桿差驗證

$$\text{LeverageVerify}: \frac{\text{Effect}(M^*)}{|M^*|} \gg \frac{\text{Effect}(M_0 \setminus M^*)}{|M_0 \setminus M^*|}$$

$$\text{量化}: \text{LeverageRatio} = \frac{\overline{\hat{s}}_{M^*}}{\overline{\hat{s}}_{M_0 \setminus M^*}} \geq 2 \Rightarrow \text{槓桿差顯著}$$

$$\text{Gate}: \text{LeverageRatio} < 2 \Rightarrow \text{Flat distribution（進入失效診斷）}$$

$$\text{SensitivityTest（邊界穩定性）}: \text{Cut 臨界元素 } e_{(k^*)}\,\text{Score} \pm 10\% \to M^* \text{ 翻轉}? \Rightarrow \text{穩定} \mid \text{邊界敏感（標注，提醒消費方）}$$

## Diagnose — 三種失效模式

$$\text{Diagnose}(M_0) = \begin{cases}
\text{Flat distribution} & \max_i \hat{s}_i - \min_i \hat{s}_i < 0.1 \;\wedge\; \text{LeverageRatio} < 2 \\
& \Rightarrow \text{換效果軸 or 輸出「此域無 80/20，建議全覆蓋」} \\[6pt]
\text{Mixed axis}        & \exists\; e_i, e_j \text{ 量綱不同被混排} \\
& \Rightarrow \text{正規化各軸後重新 Score，或拆分為兩個獨立 Pareto} \\[6pt]
\text{False vital few}   & M^* \text{ 已取到 80\%，但 LeverageRatio} < 2 \\
& \Rightarrow \text{重估 Score 函數，或標注「分佈扁平，M* 僅為相對最優」}
\end{cases}$$

## pareto.md 輸出結構

```
## 效果軸
{EffectAxis 定義 + 量化方法 + AxisCheck（軸敏感?）}

## Score 來源
{量化數據 | 專家估計 | 定性映射} ← 決定 c4 可靠度

## 排序表
| 排名 | 元素 | Score | 正規化 | 累積 |
| ... |

## M*（Vital Few）
{M* 子集列表 + 累積效果百分比}

## 槓桿驗證 + 邊界敏感度
LeverageRatio = {值} → {顯著 | 偏低（見診斷）}
邊界敏感度：{穩定 | 邊界敏感（臨界 ±10% 翻轉）}

## 裁決
{Deliver M* | Diagnose: {類型} | NoPareto}
```

## 日誌格式

```
[TIMESTAMP] [INFO]  [axis]     EffectAxis = 產出/成本/... 已定義
[TIMESTAMP] [INFO]  [score]    e1=40 e2=25 e3=15 e4=12 e5=8 → 正規化完成
[TIMESTAMP] [INFO]  [cut]      Cumulative ≥ 0.80 at k=3 → M* = {e1,e2,e3}
[TIMESTAMP] [INFO]  [verify]   LeverageRatio = 3.7 → 槓桿差顯著 ✓
[TIMESTAMP] [INFO]  [deliver]  M* 確認，pareto.md 已寫入
[TIMESTAMP] [WARN]  [diagnose] LeverageRatio = 1.2 → Flat distribution，換軸
```
