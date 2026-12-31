---
name: video-link
description: video-link
desc-omitted: grammar
argument-hint: "[video md|slug] [target path...]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [videos-contract]
related: [video-read, note-link, audio-link, image-link]
type: crud
context-cost: light
scope: tool
---
# Video Link
## 定義
$$\text{VideoLink} = \text{ModeDetect} \to \text{SourceResolve} \to \text{RelatedFind?} \to \text{CandidateConfirm} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{BiLink}(A,B)\Leftrightarrow A.related\ni B\wedge B.related\ni A；\;derived\_from／source\;\text{單向不由本 skill 改寫}；\;∵\;\text{單向連結＝圖斷邊，來源鏈屬建檔時語意}；\;\text{執行者}=\text{自律（Step 5）}$$
$$R_2:\;\text{Candidates}\cap(\texttt{archived/}\cup\texttt{\_inbox/}\cup self\cup source.related)=\varnothing；\;\text{寫入前必經 CandidateConfirm}；\;∵\;\text{歸檔非知識節點、未確認寫入汙染 related}；\;\text{執行者}=\text{自律}$$
$$R_3:\;\text{路徑一律經}\;\texttt{video\_paths.py resolve}，\;modified\;\text{不動}；\;∵\;\text{路徑 SSOT 在 videos-contract，關聯非內容修改}；\;\text{執行者}=\text{自律}$$
## 架構
`videos-contract/scripts/video_paths.py`（resolve）｜呼叫 `video-read`（keyword 解析）｜以 `entity_fm.py replace` 更新 frontmatter `related:`｜同族 `note-link`／`audio-link`／`image-link`
## 流程
## Step 1: ModeDetect
$$\text{Mode} = \begin{cases} \text{auto-discover} & \text{args} = [\text{video}] \text{ 或無 args} \\ \text{explicit} & \text{args} = [\text{video},\; \text{target}_1, \ldots] \end{cases}$$
## Step 2: SourceResolve
$$\text{Source} = \texttt{video\_paths.py resolve}(\text{args}[0])（\texttt{\$\{CLAUDE\_SKILL\_DIR\}/../videos-contract/scripts}）\mid \text{video-read}(\text{keyword}) \mid \text{Ask}$$
## Step 3: RelatedFind（auto-discover）
$$\text{Candidates} = \text{主檔 }source\text{／}derived\_from\text{ 鏈} \;\&\; \text{同 series} \;\&\; \text{GrepTags} \;\&\; \text{GrepTitle} \;\&\; \text{抽音／抽幀衍生物}（derived\_from \ni \text{本片}）$$
範圍：`.ai-core/{videos,notes,images,audio}/**/references/*.md` ＋ `tasks/*/TASK.md`、`projects/*/PROJECT.md`、`calendar/**/*.md`；排除 `archived/`、`_inbox/`、自身、雙方均已連結者。
$$\text{Rank} = \text{直系 source／derived\_from} > \text{同 series} > \text{tag 重疊數} > \text{標題關鍵字}$$
## Step 4: CandidateConfirm
```
Found {N} related for: {slug}
1. [✓] {path}  why: source（企劃來源筆記）
2. [✓] {path}  why: derived_from（抽出音軌）
3. [ ] {path}  tags: {…}
Link all? (Y) / Select (1,2...) / Cancel (n)
```
## Step 5: BiLinkAll
先讀 `ai-core-contract/references/entity-write.formula.md`，逐端取快照、合併去重，以 `replace` 補寫缺邊，回讀兩端才算完成。
$$\text{BiLink}(A, B) = \text{FmUpdate}(A,\, related \mathrel{+}= [[B]]) \times \text{FmUpdate}(B,\, related \mathrel{+}= [[A]])$$
草稿保留原 `related` 清單及其他欄位（路徑寫 repo 根相對 `.ai-core/...`）；`modified` 不動（R_3）。
## Step 6: Confirm
```
✅ Video links created
Source: .ai-core/videos/{channel}/references/{slug}.md
Linked ({N}): → {target_1} → {target_2}
```
---
$$\delta(\text{video-link}) = \text{ModeDetect} \to \text{SourceResolve}(\texttt{video\_paths.py resolve}) \to \text{RelatedFind}?(source/derived\_from\|series\|tags\|title) \to \text{CandidateConfirm} \to \text{BiLinkAll}(related) \to \text{Confirm}$$
