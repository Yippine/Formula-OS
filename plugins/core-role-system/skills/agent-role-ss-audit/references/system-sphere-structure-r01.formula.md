---
title: "I1 — ss-contract 結構裁定研究報告（r01）"
task: 260101-demo-c9eae6
item: I1
round: r01
role: workflow-role-research
date: 2026-07-02
inputs:
  - workflows/I1_mat-standards.md   # 公理源（SWEBOK v4 / ISO 12207 / DORA / SRE）content-verified
  - workflows/I1_mat-ecc.md         # 驗證集（affaan-m/ECC --deep）content-verified
status: ai-verdict-satisfied · 待 user-verdict
---

# I1 — 系統球（SS）維度結構裁定

$$X = \text{「SS 的 meta 軸結構該是什麼？」}\qquad \text{Frame check：}\underbrace{\text{思/做 seam}}_{\text{鏈 C 裁決}} \Rightarrow \text{SS 格必須是「做-格」（產出/操作產物）而非「看-格」（TS 已覆蓋認知）}$$

## 一、雙假說 chain 對決

### H₁：SS = CFDS（實質軸）× SDLC（階段軸）

$$\text{chain}(H_1): \begin{cases}
\text{階段軸} & ✅\;\text{強支持：四公理源在 PHASES 上高度收斂（10 階段時間序）；ECC 11 資產聚類逐一對齊（mat-ecc §一）} \\
\text{CFDS 為第二軸} & ❌\;\text{公理源的第二軸實據是「橫切關注點」（安全/品質/組態/量測/知識/管理，四源一致，mat-standards §5.2）；}\\
& \quad\text{無任何一源以 Code/Files/Data/State 組織其知識體系} \\
\text{CFDS 真實地位} & \to \text{降格為「格內操作對象單位」：任一（階段×關注）格的動作最終落在 code/files/data/state 四類產物上}\\
& \quad\text{（類比 TS 每格有基本單位）；維度不變性仍成立，但屬微觀層非 meta 軸}
\end{cases}$$

### H₂：SS = TS 四維工程具身（space→架構、time→生命週期、rel→耦合、val→品質）× 操作深度

$$\text{chain}(H_2): \begin{cases}
\text{seam 違反} & ❌\;\text{此結構的格子回答「如何理解工程物」＝認知格——TS 本就統攝一切認知（}\varphi(d,a)\text{ 對任何 X 含工程）；}\\
& \quad\text{照此建 SS = 建第二顆認知球，違反 思/做 邊界（SS 存在理由即消失）} \\
\text{整段 SDLC 塌縮} & ❌\;\text{四源主軸（階段）在 H₂ 中被塞進 time 一維，與證據權重嚴重不符} \\
\text{操作深度失義} & ❌\;\text{廣深精簡是認知掃描模式；「部署的簡」無工程語義} \\
\text{殘餘價值} & ✅\;\text{作為 TS↔SS 接縫導航鏡：rel↔耦合內聚、val↔品質橫切、space↔架構、time↔階段——}\\
& \quad\text{供 navigate 判斷「該派 TS 格還是 SS 格」，不作 SS 本體結構}
\end{cases}$$

### H₃（證據湧現的勝出結構）：SS = 階段軸 × 橫切關注軸（有向球面）

$$\boxed{SS = \underbrace{P_{10}}_{\text{階段軸（時間偏序）}} \times \underbrace{C_6}_{\text{橫切關注軸（正交恆貫）}}\;+\;\underbrace{\text{CFDS}}_{\text{格內產物單位}}\;+\;\underbrace{\text{特化件}}_{\text{技術棧/系統型態掛格下}}\;+\;\underbrace{\text{學習迴路}}_{\text{meta·OTA 非軸}}}$$

$$P_{10} = \text{需求} \to \text{架構} \to \text{設計} \to \text{實作} \to \text{整合} \to \text{驗證} \to \text{部署} \to \text{維運} \to \text{演進} \to \text{退役}$$

$$C_6 = \{\text{安全},\;\text{品質},\;\text{組態/版本},\;\text{量測/成本},\;\text{文件/知識},\;\text{管理/效期}\}$$

**裁定依據（五準則逐項）**：
1. **維度不變性（定律②）**：P₁₀ 對任何系統型態不變（mat-ecc §四：Web/嵌入式/分散式/ML 差異僅權重與器械，不改序）；C₆ 為四源一致的恆貫關注。技術棧不具不變性 → 特化件（ECC 的語言軸教訓）。
2. **MECE 完備（對公理源）**：P₁₀ ∪ C₆ 完整吸收 SWEBOK 18 KA、ISO 12207 30 processes、DORA 24 capabilities、SRE 7 domains（mat-standards §5.1-5.2 映射表零殘留；Computing/Math/Engineering Foundations 三 KA 屬前置知識非生命週期，排除合法）。
3. **實證覆蓋（對驗證集）**：ECC 11 聚類 = P₁₀ 的 1-10 + C(安全)；ECC 學習迴路 = meta。**結構預測力**：ECC 四弱區（IaC/事故應變/混沌壓測/release mgmt）恰為矩陣中（部署·維運×組態/量測/管理）的空格——結構先於樣本預測缺格，如週期表預測未知元素。
4. **勿預設對稱（定律③）**：SS ≠ D×A 鏡像。兩處本質不對稱——①SS 主軸**有序**（時間偏序，TS 格可任意序掃描；PhaseReady-Gate 即此偏序的既有具身）→ SS 是**有向球面**；②SS 無「廣深精簡」，第二軸是關注面不是掃描深度。
5. **Pareto**：automation-depth（手動→輔助→自動化→自主）經評估**不設為第三軸**（10×6×4=240 格爆炸）；降為**格屬性**（每格標註當前/目標自動化等級），恰承載「必要 human-gate、其餘全自動」的建置目標。

## 二、thought-sphere deep 16 格掃描（X = SS 結構裁定）

| φ(d,a) | 掃描所得 | Provenance |
|---|---|---|
| S廣 | 解空間分類：單軸清單/雙軸矩陣/三軸張量/圖結構四型；證據收斂雙軸矩陣 | structure-only |
| S深 | 拆解 P₁₀×C₆ 至格：60 格，每格=「做-動作+CFDS 產物+驗收條件」 | structure-only |
| S精 | 核心 20%：實作/驗證/部署/維運 × 品質/安全 ≈ 8 格承載多數工程價值（DORA 四鍵全落此區） | content-verified(DORA) |
| S簡 | 一句話：SS = 生命週期 × 恆貫關注的有向矩陣 | structure-only |
| T廣 | 結構演化因果：瀑布(純序)→敏捷(迭代)→DevOps(左右移)→AI 原生(ECC 學習迴路)——階段序不滅，回饋弧增密 | content-verified(四源) |
| T深 | 回饋弧：postmortem→需求、監控→演進、驗證→設計；SS 偏序容許回邊，主流向不可逆 | content-verified(SRE) |
| T精 | Telos：SS 為何存在＝讓 AI 沿格導航「做」而不遺漏——與 TS 之於「想」同構的目的 | structure-only |
| T簡 | 生命週期一言：生→長→穩→變→終 | structure-only |
| E廣 | 端點窮舉：SS 觸 TS(seam)/task-run(PhaseReady)/frappe-* skills(既有 SS 格實例!)/repos 生態 | structure-only |
| E深 | Critic 自攻：「60 格是否過度工程？」→ 缺格≠缺陷律承接（role 需求驅動建，contract 只鎖結構）；「橫切 6 項會否重疊？」→ 見 Flag ① | structure-only |
| E精 | 關鍵接縫：TS/SS 派發判準 = 產出是理解(TS)還是產物(SS)；H₂ 殘餘價值供此格 | structure-only |
| E簡 | 關係一言：TS 想、SS 做、OTA 轉 | structure-only |
| V廣 | 受影響者：AI Core 全 role 生態（frappe 家族可回填 SS 格）、未來自動化開發管線 | structure-only |
| V深 | 價值鏈根：結構→導航→不遺漏→品質可預測（非 model 升級依賴，導航增益論） | structure-only |
| V精 | SESE 審計：簡(一句可述)✅ 效(預測 ECC 缺格)✅ 系(P⊥C 正交)✅ 全(四源零殘留)✅ | content-verified(映射表) |
| V簡 | 最小驗證假說 H：任取一工程資產應唯一落格 → 抽測 ECC gateguard(實作×品質)、canary-watch(維運×量測)、opensource-sanitizer(部署×安全) 皆唯一落格 ✅ | content-verified(ECC) |

## 三、Ψ 合成（湧現理解）

1. **SS 與 TS 的真差異不在維度數，在「序」**：TS 是無向球（格任意掃），SS 是**有向球**（格有偏序依賴）。AI Core 的 PhaseReady-Gate 早已具身此性質——SS 結構是把既有工程直覺升為憲法。
2. **CFDS 沒有被否定，被放對位置**：從「軸」降為「格內產物單位」——每格動作最終落在 code/files/data/state，恰如 TS 格各有基本單位。原 task 假設「二維 CFDS×SDLC」半對：二維對、第二軸錯。
3. **ECC 的最大貢獻不是內容而是反例**：它證明「實戰採樣組織法（階段×技術棧）」的第二軸會過時，逼出「橫切關注」這個不變第二軸。
4. **退役格必須保留**：僅 ISO 12207 顯式命名、ECC 全缺——但 AI Core 自身的 archive≠delete 律就是退役格的活實證，結構完備性 ≻ 樣本流行度。

## 四、Flag(D̄)——未定向探針（反偏誤律，交後續 round/user）

- ① C₆ 內部 MECE 待精煉：文件/知識 與 量測/成本 可能可再壓（pareto 候選 C₄）——I2 前需一輪收斂。
- ② automation-depth 已裁為格屬性，但若日後「自主等級」成為建 role 的主分軸，允許升軸重審（記錄於此防沉默翻案）。
- ③ 多智能體時代 SDLC 可能新增「編排/評估」原生階段（ECC 學習迴路暗示生命週期本身在演化）——留待 SS 上線後以真實缺格檢驗。
- ④ 退役格工程內容最薄（四源僅一源），content-fill 屬 Type2 待取證。

## 五、對 I2-I5 的銜接建議

$$\text{ss-contract 骨架} = P_{10} \times C_6 + \text{CFDS 格內單位} + \text{特化件掛格律} + \text{有向偏序律（PhaseReady 對齊）} + \text{automation 格屬性}$$

- I2 ss-research/ss-audit：前向=格內容 research（Type2 格走取證），後向=資產落格審計（唯一落格性 = 審計判準，見 V簡 抽測法）。
- I4 各維度 agent-role：**需求驅動建格**（缺格≠缺陷律沿用），首波建 S精 錨定的 8 高槓桿格。
- frappe-* 既有 61 個 skills 可直接回填 SS 格（E廣 發現）——I4 前先做一輪「既有資產落格盤點」可省大量重建。

---
ai-verdict: satisfied（五準則全過、16 格零空缺、Flag 4 探針誠實暴露）
user-verdict: satisfied（細節見 cases.ndjson，law＝UserVerdict）
