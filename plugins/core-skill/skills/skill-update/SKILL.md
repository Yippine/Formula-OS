---
name: skill-update
description: skill-update
desc-omitted: grammar
argument-hint: [skill-name]
layer: 4
blocked-by: [skill-audit, skills-contract]
blocks: []
references: []
related: [skill-create, skill-archive]
type: crud
context-cost: medium
user-invocable: true
disable-model-invocation: false
scope: core
---

# Skill Update
## 定義
$$\text{SkillUpdate} = \text{FosRoute} \to \text{TargetResolve} \to (\text{Read}\;\&\;\text{Stat}) \to \text{ModeDetect} \to \text{MergeWrite} \xrightarrow{\text{auto}} \text{skill-audit} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{座位與 FosRoute 先過再改；改後 AutoAudit，不繞過 FOS 第一手來源}；\;∵\;\text{防直改安裝副本}；\;\text{執行者：自律＋skill-audit}$$
## 架構
scripts：`fos_route.py`、`tests`；references：`fos-route.formula.md`。

## Step −1: SeatGate
$$\text{SeatGate}: \text{本窗 session-mode role}=discuss\;（\text{一般／hub／prod 討論端}） \to \textbf{不執行}，\text{改}\;\texttt{session-send}\;\text{給本卡開發端（使用者原話逐字＋查到的事實）}；\;\text{只有開發端（含 hub／prod 開發端，hub 開發端仍委派子卡實作）可寫 FOS 第一手來源}；\;\text{機械擋}=\texttt{h35\_handoff\_write\_guard.py}\;\text{SeatGuard}$$
## Step 0: FosRoute（開發機判斷 → 三分流）

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/fos_route.py {name} --json   # 純讀：dev／owner／route／edit_path
```
$$\text{route} \in \{(a)\;\text{包}\wedge\text{開發機} \to \text{改 SSOT}\to\text{測試}\to\text{fos\_build --dry-run}\to\text{--publish}\to\text{update-installed},\;\; (b)\;\text{包}\wedge\neg\text{開發機} \to \text{禁改 plugin cache，複製到 repo 改},\;\; (c)\;\text{repo 自有} \to \text{照舊}\}；\;\text{Step 2 的 Read／Step 4 的 Write 一律以 edit\_path 為根}$$
> 細則（RoundScope 非本輪列示、ReleaseLock、SymlinkRegistryAlign、FORBIDDEN）見 `references/fos-route.formula.md`。(a) 於 Step 6 Confirm 後接續 Release＋Deploy，回報加列 commit／版本／tag／非本輪變更／部署 repo。

## Step 1: TargetResolve
$$\text{Target} = \text{args}[0] \mid \text{skill-read}(\text{keyword}) \mid \text{Ask}$$
## Step 2: 讀取（並行）
$$\text{Read}(\texttt{\{edit\_path\}/SKILL.md})\;\&\;\text{Glob}(\texttt{\{edit\_path\}/references/})$$
## Step 3: ModeDetect
$$\text{Mode} = \text{content} \mid \text{frontmatter} \mid \text{both}$$
- "修改 Formula", "補充內容" → `content`
- "更新 description", "補 argument-hint", "修改 layer" → `frontmatter`
- 無明確指定 → 詢問使用者

## Step 4: MergeWrite
$$\text{ReviewFirst}=\texttt{skill-def-template}\;R_5：\text{新需求}\in S(\phi_i)\to\text{只記 cases}；\;\notin\to\text{先判}\;\langle D,R,A,P\rangle\;\text{哪格錯再改該格},\neg\text{加條}；\;\text{寫後}\;\texttt{refine\_lint.py gate --changed}\;rs\;\text{不得升}$$
$$\text{DrapScope}(s)=\begin{cases}s\;\text{已四段} & \to\text{寫後仍四段}\wedge|R|\le7\\ s\;\text{未遷} & \to\text{整檔遷移非必要；小改照常；新寫／改寫的規則}=\$\$R_i:\phi\$\$\;\text{併入既有段（非列表／❌／散文律條），新段落依}\;\langle D,R,A,P\rangle\;\text{命名}\end{cases}；\;\text{守門}=\texttt{h43}\;\text{DRAP（Write／Edit 當下）}+rs\;\text{棘輪（git commit）}$$
### Frontmatter 更新（`frontmatter` | `both` mode）
$$\text{可更新欄位}: \{description,\; argument\text{-}hint,\; layer,\; type,\; user\text{-}invocable,\; disable\text{-}model\text{-}invocation\}$$
$$\text{禁止修改}: name \quad \text{（破壞目錄路徑與 Claude Code 索引）}$$
使用 `Edit` 工具整塊替換 `---...---` 區塊：$\text{Merge}=\text{原有欄位保留}+\text{修改指定欄位}$（無 modified 時間戳）。
### Content 更新（`content` | `both` mode）

使用 `Edit` 工具精準替換，保留未修改部分。

## Step 5: AutoAudit（自動鏈，非提示）
$$\text{DomainAudit}: \begin{cases}
\text{name} \sim workflow\text{-}role\text{-}* & \to \text{skill-audit} + \textbf{自動執行}\;\text{workflow-audit}\{\text{role}\} \\
\text{name} \sim agent\text{-}role\text{-}* & \to \text{skill-audit} + \textbf{自動執行}\;\text{agent-audit}\{\text{role}\} \\
\text{其他} & \to \text{skill-audit 僅}
\end{cases}$$
$$\text{Post-update Chain} = \text{MergeWrite} \xrightarrow{\text{auto}} \text{skill-audit}(\text{target}) \to \text{DomainAudit?} \xrightarrow{\text{pass}} \text{Confirm} \mid \xrightarrow{\text{fail}} \text{AuditIssues} \to \text{OfferFix}$$
> 不是提示使用者手動跑 skill-audit，而是 MergeWrite 完成後立即執行，audit 結果內嵌於 Confirm 輸出。
$$\text{IterateFirst（SSOT＝skills-contract IterateFirstLaw）}: \text{Confirm 後}\to\text{回到觸發本次更新的使用者需求，依新版實作}\to\text{對齊原需求}\xrightarrow{\text{不符}}\text{再進本 skill}；\;\text{update＋audit 在實作之前，非全部做完才補}$$
## Step 6: Confirm

```
✅ Skill updated + Audit

Skill:  {name}
Mode:   {content | frontmatter | both}
Added:  {新增或修改的欄位/內容摘要}
Kept:   {保留的欄位清單}

Audit:  {Score}/10  {✅/⚠️/❌}
{若有問題：列出違反項 + inline 修正建議}
```

---
$$\delta(\text{skill-update}) = \text{FosRoute}(\text{fos\_route.py}: (a)\,\text{SSOT}\to\text{publish}\to\text{deploy} \mid (b)\,\neg\text{cache}\to\text{repo 複本} \mid (c)\,\text{照舊}) \to \text{TargetResolve} \to \text{ModeDetect}(\text{content} \mid \text{frontmatter}) \to \text{MergeWrite} \xrightarrow{\text{auto}} \text{skill-audit}(\text{inline}) \to \text{DomainAudit}(workflow\text{-}role\text{-}* \mid agent\text{-}role\text{-}*) \to \text{Confirm} \xrightarrow{(a)} \text{Release}(\texttt{--dry-run}\to\text{RoundScope}\to\texttt{--publish}) \to \text{Deploy}$$
