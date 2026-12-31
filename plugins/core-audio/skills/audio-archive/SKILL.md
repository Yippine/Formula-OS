---
name: audio-archive
description: "封存 audio（md＋原檔成對）至 audio/archived/。User-only。"
argument-hint: "[md path | keyword]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [audio-contract]
related: [audio-read]
type: crud
context-cost: light
destructive: true
scope: core
---

# Audio Archive
## 定義
$$\text{AudioArchive} = \text{TargetResolve} \to \text{UserConfirm} \to \text{PairMove} \to \text{LinkRewrite} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{archive}\neq\text{delete}：md+\text{原檔}（+\texttt{resources/\{stem\}/}）\text{成對}\;mv\;\to\texttt{audio/archived/\{yyMMdd\}/\{domain\}/}；\;∵\;\text{可逆且 md 與原檔不分家}；\;\text{執行者}=\text{自律（Step 3）}$$
$$R_2:\;\text{PairMove}\Leftarrow\text{user}=y；\;∵\;\text{user-only，移動前必確認}；\;\text{執行者}=\text{自律（Step 2）}$$
$$R_3:\;\text{封存後}\;grep\;\text{改寫所有引用為新路徑}；\;∵\;\text{related 不斷鏈}；\;\text{執行者}=\text{自律（Step 4）}$$
## 架構
$$\text{無自有腳本／hook；純流程 skill，以}\;\texttt{audio-read}\;\text{解析目標}；\;\text{用}\;move/mv/grep/replace；\;\text{律}\to\texttt{audio-contract}$$
## Step 1: TargetResolve
$$\text{Target} = \text{args} \mid \text{audio-read}(\text{keyword}) \mid \text{Ask}$$

## Step 2: UserConfirm
```
⚠️  即將封存（archive ≠ delete，原檔一併搬）：
  .ai-core/audio/{domain}/references/{stem}.md
  .ai-core/audio/{domain}/resources/{stem}.{ext}  {+ resources/{stem}/}
確認？(y/N)
```

## Step 3: PairMove
先讀 `ai-core-contract/references/entity-write.formula.md`，核對整組目的地未撞名，為主檔建立快照。部分搬移失敗即停止，列出兩側實際路徑。
```bash
D=.ai-core/audio/archived/$(date +%y%m%d)/{domain}
mkdir -p "$D/references" "$D/resources" || exit 1
python3 "$E" move ".ai-core/audio/{domain}/references/{stem}.md" --to "$D/references/{stem}.md" --base "$base" --apply || exit 1
if [ -e ".ai-core/audio/{domain}/resources/{stem}.{ext}" ]; then mv ".ai-core/audio/{domain}/resources/{stem}.{ext}" "$D/resources/" || exit 1; fi
if [ -d ".ai-core/audio/{domain}/resources/{stem}" ]; then mv ".ai-core/audio/{domain}/resources/{stem}" "$D/resources/" || exit 1; fi
```

> `resource_status` 不變；原檔不在本機（refetch／backup-only）時只搬 md，屬合法。

## Step 4: LinkRewrite
`grep -rl "audio/{domain}/references/{stem}" .ai-core/{notes,videos,images,audio,tasks,projects}` → 以 `replace` 逐檔改為封存後路徑（related 不斷鏈）。

## Step 5: Confirm
```
✅ Audio archived
From: .ai-core/audio/{domain}/references/{stem}.md（＋原檔）
To:   .ai-core/audio/archived/{yyMMdd}/{domain}/
Links rewritten: {N}
```

---

$$\delta(\text{audio-archive}) = \text{TargetResolve} \to \text{UserConfirm}(\text{user-only}) \to \text{PairMove}(md+\text{原檔}+\texttt{resources/\{stem\}/} \to \texttt{audio/archived/\{yyMMdd\}/\{domain\}/}) \to \text{LinkRewrite} \to \text{Confirm}$$
