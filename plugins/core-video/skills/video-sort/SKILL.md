---
name: video-sort
description: "選題型 sort（委派 agent-role-pareto）：現況 × 素材庫壓力 × 系列進度 → 下一支該拍什麼"
argument-hint: "[--matrix]（--matrix 退回通用二維象限顯示，不跑 pareto）"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [videos-contract]
related: [video-plan, task-sort, note-sort, note-prereq]
type: crud
context-cost: light
scope: tool
---
# Video Sort（特例：選題委派 pareto role）
## 定義
$$\text{VideoSort} = \text{InputAssemble} \to \underbrace{\text{Dispatch}(agent\text{-}role\text{-}pareto)}_{\textbf{特例：判斷邏輯不在本 skill}} \to \text{選題裁定輸出}$$
> **特例聲明**：一般 sort=顯示用二維象限；本 skill 為選題型 sort，判斷邏輯**恆委派 agent-role-pareto**，本 def 只定義輸入面與輸出格式，禁止自行發明判斷規則。
## 規則
$$R_1:\;\text{判斷邏輯恆委派}\;agent\text{-}role\text{-}pareto，\text{本 skill 只定義輸入面與輸出格式}；\;∵\;\text{選題邏輯固化單點，免每次口述與自行發明規則}；\;\text{執行者}=\text{自律（Step 2）}$$
$$R_2:\;t\;\text{移出可拍集合}\Leftarrow ch(t)\in\{ai\text{-}brain,mind\text{-}science\}\wedge\exists\,\text{prereq 檔}\wedge\text{depth}(t)>0\wedge\exists\,\text{前備未發布}，\text{改列其根原子主題}；\;∵\;\text{未鋪前備的題拍出來觀眾接不上}；\;\text{執行者}=\text{自律（SSOT}=\texttt{notes-contract/references/note-prereq.formula.md §5 OrderLaw}，篩選非判斷）$$
$$R_3:\;\text{輸出首行}=\texttt{video\_slate.py level}\;\text{原樣，紅燈（庫存}<7\text{ 天）偏向最快進 ready 的題}；\;∵\;\text{帳本是出片順序與狀態權威}；\;\text{執行者}=\texttt{video\_slate.py}$$
$$R_4:\;\text{路徑一律經}\;\texttt{video\_paths.py}\;\text{取得，不自行拼}\;\texttt{.ai-core/videos/...}；\;∵\;\text{新舊版面並存，單一入口才不漏片}；\;\text{執行者}=\texttt{video\_paths.py}$$
## 架構
`videos-contract/scripts/video_slate.py`（level）、`video_paths.py`（scan／resolve）｜本目錄 `scripts/video_migrate_layout.py`（預設 dry-run）、`scripts/video_paths.py`（相容 shim）｜委派 `agent-role-pareto`｜下游 `video-plan`
## Step 0: SlateLevel（開頭先印水位）
```bash
python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_slate.py level   # ⟪發片水位⟫ 庫存 N 部＝N 天 🔴／🟡／🟢｜兩週還差 n 部｜分頻道（有/兩週配額）
```
- 輸出第一行原樣放在 Output 最上方；🔴（< 7 天）→ 裁定偏向「今天就能開工、最快進 ready」的題，🟡 排下一批，🟢 照常（SSOT＝videos-contract SlateLaw）；slate 裡 stage∈idea 且前備已發布者優先進候選。
## Step 1: InputAssemble（三面輸入）
$$\text{Input} = \begin{cases}
\text{videos 現況} & \texttt{videos-contract/scripts/video\_paths.py scan --json}（\text{新舊版面皆列}） \to \text{逐支讀主檔} \to \{status, track, series, episode, publish\_urls\} \\
\text{素材庫壓力} & \text{高價值未轉影片素材：i1 領域矩陣 Top5 對照 notes/tasks/memory 近期新增（成果落地/裁決完成者優先）} \\
\text{系列進度} & \forall\,series: \text{最新 episode 與間隔} \to \text{續集壓力}
\end{cases}$$
## PathResolve（videos 路徑單一入口，EntityLayoutLaw）
- SSOT 規則：`videos-contract`（實體憲法）＋`ai-core-contract/references/entity-layout-law.formula.md`（四實體通則）。新版面＝`videos/{channel}/references/{slug}.md`（主檔，原 VIDEO.md）＋`videos/{channel}/resources/{slug}/`（製作檔與成品）；舊版面 `videos/{slug}/VIDEO.md` 遷移前相容。
- 解析：`python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_paths.py {list|resolve <slug|製作目錄>|new <slug> --channel c|domains|probe|scan} [--json]`；Python 端 `sys.path` 指 `videos-contract/scripts` 後 `import video_paths`；不自行拼 `.ai-core/videos/...`。本目錄 `scripts/video_paths.py` 為相容 shim。
- 遷移：`python3 ${CLAUDE_SKILL_DIR}/scripts/video_migrate_layout.py`（預設 dry-run；`--apply` 才 git mv；有未 commit 改動的片跳過）。`videos/glossary.csv` 為實體根層共用檔，留原位。
## Step 2: Dispatch pareto
$$\text{以 Input 三面為證據，pareto 裁定四選一}: \{\text{新系列開場} \mid \text{系列續集} \mid \text{吸睛短片} \mid \text{已發布長片切精華二次利用}\}$$
## Step 3: Output
```
✅ Video sort（pareto 選題）

⟪發片水位⟫ {video_slate.py level 一行}
進行中: {n} 支（{slugs+status}）   已發布: {n}
裁定:   {四選一} → 建議主題「{topic}」（track: {long|short}, series: {s|新}）
理由:   {pareto 三行內}
Next:   /video-plan {source} --track {t} [--series {s}]
```
$$\texttt{--matrix} \to \text{退回通用顯示：} \{status\} \times \{track\} \text{ 二維象限，不跑 pareto}$$
$$\delta(\text{video-sort}) = \text{SlateLevel}(\texttt{video\_slate.py level}：🔴<7\le🟡<14\le🟢) \to \text{InputAssemble}(\text{videos 現況} + \text{素材壓力} + \text{系列進度}) \to \text{前備約束}(\text{未鋪前備的題移出、改列根原子}) \to \textbf{恆委派}\,agent\text{-}role\text{-}pareto(\text{四選一：新系列}|\text{續集}|\text{短片}|\text{切精華}) \to \text{選題輸出}(\to \texttt{video-plan})；\texttt{--matrix}=\text{通用象限退化模式}$$
