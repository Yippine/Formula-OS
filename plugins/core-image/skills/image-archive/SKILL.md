---
name: image-archive
description: "封存 image（md＋原圖成對）至 images/archived/。User-only。"
argument-hint: "[md path | keyword]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [images-contract]
related: [image-read]
type: crud
context-cost: light
destructive: true
scope: core
---
# Image Archive
## 定義
$$\text{ImageArchive} = \text{TargetResolve} \to \text{UserConfirm} \to \text{PairMove} \to \text{LinkRewrite} \to \text{Confirm}$$
## 規則
$$R_1: \text{封存}=\text{md＋原圖成對搬移}（\text{分卷一併}），\neg\text{刪檔}\wedge\neg\text{改圖}；\;\because\;\text{archive}\neq\text{delete，且孤兒原圖令 PairCheck FAIL}（\text{images-contract C3}）；\;\text{自律}$$
$$R_2: \text{搬前須 UserConfirm}；\text{搬後須重寫入邊路徑}；\;\because\;\text{user-only 破壞性操作，且 related／derived\_from 不可斷鏈}；\;\text{自律}$$
## 架構
`images-contract`（C3）；無自有腳本／hook；純流程 skill，呼叫 `image-read` 解析目標、以 `move` 搬主檔、`mv` 搬資產至 `images/archived/{yyMMdd}/`。
## 流程
## Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{image-read}(\text{keyword}) \mid \text{Ask}$$
## Step 2: UserConfirm
```
⚠️  即將封存（archive ≠ delete，原圖一併搬）：
  .ai-core/images/{domain}/references/{stem}.md   {+ references/{stem}/ 分卷}
  .ai-core/images/{domain}/resources/{stem}.{ext} | resources/{stem}/
確認？(y/N)
```
## Step 3: PairMove
先讀 `ai-core-contract/references/entity-write.formula.md`，核對整組目的地未撞名，為主檔建立快照。部分搬移失敗即停止，列出兩側實際路徑。
```bash
D=.ai-core/images/archived/$(date +%y%m%d)/{domain}
mkdir -p "$D/references" "$D/resources" || exit 1
python3 "$E" move ".ai-core/images/{domain}/references/{stem}.md" --to "$D/references/{stem}.md" --base "$base" --apply || exit 1
if [ -d ".ai-core/images/{domain}/references/{stem}" ]; then mv ".ai-core/images/{domain}/references/{stem}" "$D/references/" || exit 1; fi
for r in .ai-core/images/{domain}/resources/{stem}.* ".ai-core/images/{domain}/resources/{stem}"; do [ -e "$r" ] && { mv "$r" "$D/resources/" || exit 1; }; done
```
> 原圖和分卷在 git 內：用 `mv` 即可，`git status` 會顯示為搬移；不刪檔、不改圖（images-contract C3）。
## Step 4: LinkRewrite
`grep -rl "images/{domain}/references/{stem}" .ai-core/{notes,videos,images,audio,tasks,projects}` → 以 `replace` 逐檔改為封存後路徑（related／derived_from 不斷鏈）。
## Step 5: Confirm
```
✅ Image archived
From: .ai-core/images/{domain}/references/{stem}.md（＋原圖）
To:   .ai-core/images/archived/{yyMMdd}/{domain}/
Links rewritten: {N}
```
---
$$\delta(\text{image-archive}) = \text{TargetResolve} \to \text{UserConfirm}(\text{user-only}) \to \text{PairMove}(md+\text{分卷}+\text{原圖或 }\texttt{resources/\{stem\}/} \to \texttt{images/archived/\{yyMMdd\}/\{domain\}/}) \to \text{LinkRewrite} \to \text{Confirm}$$
