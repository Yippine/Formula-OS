---
name: audio-link
description: audio-link
desc-omitted: grammar
argument-hint: "[audio md] [target path...]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [audio-contract]
related: [audio-sort, note-link]
type: crud
context-cost: light
scope: core
---

# Audio Link
## 定義
$$\text{AudioLink} = \text{ModeDetect} \to \text{SourceResolve} \to \text{RelatedFind?} \to \text{CandidateConfirm} \to \text{BiLinkAll} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{BiLink}(A,B)：\text{雙方}\;related\;\text{互寫}；\;derived\_from\;\text{單向，不由本 skill 改寫}；\;∵\;\text{RelationLaw references 語意}；\;\text{執行者}=\text{自律（Step 5）}$$
$$R_2:\;\text{候選須使用者確認（Y／選號／取消）才寫入}；\;modified\;\text{不動}；\;∵\;\text{關聯不是內容修改，也不擅自連}；\;\text{執行者}=\text{自律（Step 4–5）}$$
$$R_3:\;\text{搜尋排除}\;\texttt{archived/},\texttt{\_inbox/},\text{自身},\text{已在 related 者}；\;∵\;\text{避免死連結與重複}；\;\text{執行者}=\text{自律（Step 3）}$$
## 架構
$$\text{無自有腳本／hook；純流程 skill，以}\;\texttt{audio-read}\;\text{解析來源}；\;\text{用}\;\texttt{entity\_fm.py replace}\;\text{改}\;frontmatter\;related；\;\text{律}\to\texttt{audio-contract}$$
## Step 1: ModeDetect
$$\text{Mode} = \begin{cases} \text{auto-discover} & \text{args} = [\text{audio md}] \text{ 或無 args} \\ \text{explicit} & \text{args} = [\text{audio md},\; \text{target}_1, \ldots] \end{cases}$$

## Step 2: SourceResolve
$$\text{Source} = \text{args}[0] \mid \text{audio-read}(\text{keyword}) \mid \text{Ask}$$

## Step 3: RelatedFind（auto-discover）
$$\text{Candidates} = \text{GrepTags} \;\&\; \text{GrepTitle} \;\&\; \text{DerivedFrom 鏈}（\text{母體與兄弟衍生物}）\;\&\; \text{同日 notes}（\text{會議紀錄常與錄音同日}）$$

範圍：`.ai-core/{audio,notes,videos,images}/**/references/*.md` ＋ `tasks/*/TASK.md`、`projects/*/PROJECT.md`；排除 `archived/`、`_inbox/`、自身、雙方均已連結者。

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
$$\text{BiLink}(A, B) = \text{FmUpdate}(A,\, related \mathrel{+}= [[B]]) \times \text{FmUpdate}(B,\, related \mathrel{+}= [[A]])；\;derived\_from\;\text{單向（RelationLaw references 語意），不由本 skill 改寫}$$

草稿保留原 `related` 清單及其他欄位；`modified` 不動（關聯不是內容修改）。

## Step 6: Confirm
```
✅ Audio links created
Source: {source}
Linked ({N}): → {target_1} → {target_2}
```

---

$$\delta(\text{audio-link}) = \text{ModeDetect}(\text{auto}|\text{explicit}) \to \text{SourceResolve} \to \text{RelatedFind}?(\text{derived\_from}\|tags\|title\|\text{同日；跨 audio/notes/videos/images/tasks/projects}) \to \text{CandidateConfirm} \to \text{BiLinkAll}(related) \to \text{Confirm}$$
