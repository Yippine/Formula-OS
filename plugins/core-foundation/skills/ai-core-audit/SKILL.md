---
name: ai-core-audit
description: "唯讀健檢 FOS 生態：fos_health 健康總分（帳本／中心／模板／角色／套件紅黃燈）＋complete_score 完備分（斷鏈／接線／測試覆蓋）。"
argument-hint: "[health|complete] [--only 代號…] [--list [N]] [--json]"
user-invocable: true
layer: 0
blocked-by: []
blocks: []
references: [ai-core-contract, skills-contract]
related: [ai-core-update, skill-audit, skills-consistency]
type: tool
context-cost: medium
scope: core
---

# AI Core Audit
## 定義
$$\text{AuditMission} = \{\texttt{fos\_health.py},\;\texttt{complete\_score.py}\} \to \text{SCORE}_{\downarrow} \oplus \text{紅黃明細} \to \text{NextAction}$$
## 規則
$$R_1:\;\text{audit} \perp \text{write，只讀不寫}；\;\because\;\text{副作用歸 ai-core-update 與各實體 skill}；\;\text{執行者}=\text{自律}$$
$$R_2:\;\text{檢查壞掉（逾時、當掉、輸出讀不懂）} \neq \text{通過}：\text{先修檢查再談分數}；\;\text{執行者}=\texttt{fos\_health.py}（+25）$$
$$R_3:\;\text{分數含使用者層資料} \Rightarrow \text{只與同一台機器的前次比}；\;\text{執行者}=\text{自律}$$
$$R_4\;(\text{SpecBaselineLaw}): \text{健檢／驗收排程與機制} \to \text{先找定案規格（task／def.md／裁決 turn）逐項比對}；\;\text{兩套機制並存（新設計檔已在、舊 cron 仍跑）＝切換未完成訊號} \neq \text{垃圾或 PASS}$$
## 架構
| 腳本 | 查什麼 | 計分（末行 `SCORE:`，越低越好） |
|---|---|---|
| `scripts/fos_health.py` | 並行跑帳本、中心設定、模板、角色、套件等檢查；清單＝檔內 `CHECKS`，加檢查＝登記一列 | 紅 1、黃 0.25、檢查壞掉 25 |
| `scripts/complete_score.py` | 斷鏈、hook 接線、六原子、trigger-map 指向、測試覆蓋；豁免＝`references/complete-exempt.json`、底線＝`references/complete-floor.json` | 依檔頭權重 |

當執行目標判準時，鎖定要一併用 `--file` 鎖住豁免檔與底線檔。單一 skill 的品質歸 `skill-audit`，描述預算歸 `skills-context-budget`，長度精煉歸 `distill-audit`。
## 流程
1. **Run**：未指定→兩支都跑；`health`／`complete`→只跑該支。
```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/fos_health.py" --list
python3 "${CLAUDE_SKILL_DIR}/scripts/complete_score.py"
```
2. **Report**：先給兩個 `SCORE`，再列壞掉的檢查、紅項、黃項；帳本閘 `G*` 有紅燈→首行警示「先停新增人格帳本，回頭修約束」。
3. **NextAction**：依紅項所屬轉對應 skill（描述→`/ai-core-update fix desc`；帳本→`ledger-update`／`ledger-archive`；模板、角色、套件→各自的 `*-audit`）。

$$\delta(\text{ai-core-audit}) = \text{Run}(\texttt{fos\_health} \parallel \texttt{complete\_score}) \to \text{Report}(\text{SCORE};\,\text{壞掉}>\text{紅}>\text{黃}) \to \text{NextAction}$$
