---
name: image-link
description: image-link
desc-omitted: grammar
argument-hint: "[image md] [target path...]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [images-contract]
related: [image-sort, note-link, audio-link]
type: crud
context-cost: light
scope: core
---
# Image Link
## 定義
$$\text{ImageLink} = \text{ModeDetect} \to \text{SourceResolve} \to \text{RelatedFind?} \to \text{CandidateConfirm} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1: \text{BiLink}(A,B)\Rightarrow related\;\text{雙向寫入}\wedge derived\_from\;\text{單向不改}\wedge modified\;\text{不動}；\;\because\;\text{單向 related 令反查圖譜不對稱}；\;\text{自律}$$
## 架構
無自有腳本／hook；純流程 skill，呼叫 `image-read` 解析來源，以 replace 改 frontmatter `related:`。
## 流程
## Step 1: ModeDetect
$$\text{Mode} = \begin{cases} \text{auto-discover} & \text{args} = [\text{image md}] \text{ 或無 args} \\ \text{explicit} & \text{args} = [\text{image md},\; \text{target}_1, \ldots] \end{cases}$$
## Step 2: SourceResolve
$$\text{Source} = \text{args}[0] \mid \text{image-read}(\text{keyword}) \mid \text{Ask}$$
## Step 3: RelatedFind（auto-discover）
$$\text{Candidates} = \text{GrepTags} \;\&\; \text{GrepTitle} \;\&\; \text{DerivedFrom 鏈}（\text{來源影片、diagram 的來源 md、design 用在哪}）\;\&\; \text{同日}（taken\_at\;\text{同日之 events／notes／videos}）$$
範圍：`.ai-core/{images,notes,videos,audio}/**/references/*.md` ＋ `tasks/*/TASK.md`、`projects/*/PROJECT.md`、`calendar/**/*.md`；排除 `archived/`、`_inbox/`、自身、雙方均已連結者。
$$\text{Rank} = \text{derived\_from 直系} > \text{tag 重疊數} > \text{標題關鍵字} > \text{同日}$$
## Step 4: CandidateConfirm
```
Found {N} related for: {source}
1. [✓] {path}  why: derived_from
2. [✓] {path}  tags: {…}
3. [ ] {path}  same-day
Link all? (Y) / Select (1,2...) / Cancel (n)
```
## Step 5: BiLinkAll
先讀 `ai-core-contract/references/entity-write.formula.md`，逐端取快照、合併去重，以 `replace` 補寫缺邊，回讀兩端才算完成。
$$\text{BiLink}(A, B) = \text{FmUpdate}(A,\, related \mathrel{+}= [[B]]) \times \text{FmUpdate}(B,\, related \mathrel{+}= [[A]])；\;derived\_from\;\text{單向，不由本 skill 改寫}$$
以 replace 逐檔更新 frontmatter `related:`；`modified` 不動。
## Step 6: Confirm
```
✅ Image links created
Source: {source}
Linked ({N}): → {target_1} → {target_2}
```
---
$$\delta(\text{image-link}) = \text{ModeDetect}(\text{auto}|\text{explicit}) \to \text{SourceResolve} \to \text{RelatedFind}?(\text{derived\_from}\|tags\|title\|\text{同日；跨 images/notes/videos/audio/tasks/projects/events}) \to \text{CandidateConfirm} \to \text{BiLinkAll}(related) \to \text{Confirm}$$
