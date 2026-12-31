---
name: schedule-create
description: "登記一筆 OS 排程（cron 字串）至本機排程登記簿；非雲端 routines。"
argument-hint: "[slug] [--platform P] [--cron \"m h dom mon dow\"|--every 1h|--event E]"
user-invocable: true
layer: 2
blocked-by: [schedule-contract]
blocks: []
references: [schedule-contract]
related: [schedule-read, schedule-update, schedule-link]
type: crud
context-cost: light
disable-model-invocation: false
scope: core
---
# Schedule Create
## 定義
$$\text{ScheduleCreate} = \text{Resolve} \to \text{TierJudge} \to \text{TimeField} \to \text{Weigh} \to \text{Scaffold}(\text{dry-run}) \to \text{Write} \to \text{Validate} \to \text{StaggerCheck} \to \text{Confirm}$$
## 規則
$$R_1: \text{Write}\Leftarrow\text{必填齊}\wedge\text{dry-run PASS}\wedge\text{SlotLaw 格子無衝突}；\;∵\;\text{先擋再寫，登記簿不收壞資料}；\;\text{schedule.py new／validate}$$
$$R_2: \text{已存在}(\texttt{schedule/\{slug\}.md}) \to \text{改走 schedule-update}$$
$$R_3: \text{StaggerCheck} = \text{FAIL}(\text{SlotLaw}) \to \text{改用建議時段（避 :00／:30）或補 blocked\_by／follows\_from} \to \text{重跑}；\;\text{PASS 才進 sync}；\;catch\_up\;\text{預設開，要補的須有 ledger 或 OS 可查證據}$$
$$R_4: \text{建立} \neq \text{上線}：\text{只寫登記簿；OS 端由 } \texttt{schedule-update} \text{ 的 sync（預設 dry-run）處理}$$
## 架構
`schedule-contract/scripts/schedule.py`（new／validate／sort --check）＋`schedule-contract/references/stagger-law.formula.md` → `.ai-core/schedule/{slug}.md`；後接 `schedule-update --sync`、`schedule-link`
## 流程
## Step 1: Resolve
$$\text{Meta} = \{slug,\; title,\; platform,\; os\_ref,\; command,\; cwd\} \cup \underbrace{\{weight,\; p95,\; llm,\; idempotent,\; catch\_up\_window\}}_{\text{LedgerLaw 必填（window 未給依體量預設）}} \cup \underbrace{\{blocked\_by,\; follows\_from\}}_{\text{先後關係（同 task）}} \leftarrow \text{對話} \mid \text{Ask（一次問完）}$$
## Step 2: TierJudge
$$tier = \begin{cases} global & \text{換一個 repo 此排程仍有意義} \ project & \text{否} \end{cases}$$
## Step 3: TimeField（TimeFieldLaw）
$$\text{牆鐘} \to \texttt{--cron "0 */2 * * *"} \mid \text{相對間隔} \to \texttt{--every 1h} \mid \text{事件} \to \texttt{--platform hook --event SessionStart}$$
## Step 3.5: Weigh（StaggerLaw，數值為試行值）
$$weight = \begin{cases} L & p95 \le 2\,min \wedge \neg llm \\ M & p95 \le 15\,min \vee \text{單輪無工具 LLM} \vee \text{IO／網路密集} \\ H & p95 > 15\,min \vee \text{帶工具 agent} \vee \text{記憶體／GPU 重} \end{cases}；\;llm = \text{含經包裝腳本間接叫 claude}；\;p95\;\text{未實測填保守估計}$$
> **StrongRef**：What＝Weight 判準、15 分鐘格子佔用與先後關係豁免（`blocked_by`／`follows_from`）／When＝本步驟定 weight 與時刻前／**MUST** 讀取 `../schedule-contract/references/stagger-law.formula.md` 套用。
> **PersonaTag**：登記檔 frontmatter 帶 `persona`（PersonaTagLaw：使用者本人內容＝`ray`；AI 撰寫＝本窗人格（`python3 "$H/persona_paths.py" current`，`$H` 見檔末〈跨包 hook 定位〉）；舊檔不補，缺欄讀成 `fos`；排程多為 AI 登記＝本窗人格）。`schedule.py new` 若尚無 `--persona` 旗標，寫入後以 schedule-update 補欄。
## Step 4–6: Scaffold → Write → Validate
```bash
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" new {slug} --title "{title}" --platform {platform} --os-ref "{os_ref}" \
  --cron "{cron}" --command "{command}" --cwd "{cwd}" --weight {L|M|H} --p95 {5min} --idempotent [--catch-up-window 4h|--no-catch-up] [--blocked-by {slug}] [--follows-from {slug}] \
  [--tier project] [--llm] [--sla hard] --dry-run
# 缺必填或格子衝突 → 直接擋並列可用時段（dry-run 也擋）；確認後去掉 --dry-run；ledger 等巢狀欄位用 schedule-update 補
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" validate {slug}
python3 "${CLAUDE_SKILL_DIR}/../schedule-contract/scripts/schedule.py" sort --check [--window HH:MM-HH:MM]   # Step 6.5 StaggerCheck
```
## Step 7: Confirm
```
✅ schedule 已登記：{slug}  [{platform}] {cron|every|event}
路徑：.ai-core/schedule/{slug}.md
→ /schedule-update {slug} --sync   比對 OS 實況（dry-run）
→ /schedule-link {slug} {target}   連 task／bot／heartbeat
```
$$\delta(\text{schedule-create}) = \text{Resolve} \to \text{Tier}(\text{換 repo 測試}) \to \text{TimeField}(cron \oplus every \mid event) \to \text{Weigh}(L \mid M \mid H) \to \texttt{schedule.py new}(\text{必填} \wedge \text{SlotLaw 閘};\;\text{dry-run} \to \text{write}) \to \text{validate} \to \texttt{sort --check} \to \text{Confirm}$$
## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
