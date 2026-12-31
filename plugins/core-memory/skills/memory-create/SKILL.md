---
name: memory-create
description: memory-create
desc-omitted: grammar
argument-hint: [topic]
layer: 1
user-invocable: true
blocked-by: [memory-contract]
blocks: []
references: []
related: [memory-update, memory-read]
type: crud
context-cost: medium
scope: core
---

# Memory Create

## 定義
$$\text{MemoryCreate} = \text{InsightExtract} \to \text{PathResolve} \to \text{FrontmatterGen} \to \text{QuadStateGate} \to \text{Write} \to \text{Confirm}$$

## 規則
> ⚠️ **路徑強制規則**：永遠寫入 `.ai-core/memory/{yyMMdd}/{hhmmss}-{topic}.md`（專案根目錄下）。
> 禁止寫入系統 auto-memory 路徑（`~/.claude/projects/...`），該路徑與本系統無關。

## 架構
先讀 `ai-core-contract/references/entity-write.formula.md`，以下主檔寫入沿用該流程與宿主署名。
### 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。

定義上方的 `xpkg` 函式後，同一個 shell 先跑 `E=$(xpkg ai-core-contract scripts/entity_fm.py) || exit 3`。

## 流程
## Step 1: InsightExtract
從對話中提取：

$$\text{Insight} = \text{key\_decisions} + \text{context} + \text{conclusions} + \text{related\_topics}$$

以 formula 形式表達核心內容（極簡、精確、無冗餘）。

### 提煉五律（mem0 生產實證）
$$\text{五律} = \begin{cases}
\text{時間錨定} & \text{相對時間} \to \text{絕對日期（錨觀察日非今日：「上週」半年後即廢）} \\
\text{Specificity} & \text{專名/數量/限定詞不得泛化（"aerial yoga"} \neq \text{"yoga"）} \\
\text{Transition} & \text{轉變記憶必含 from} \to \text{to} \\
\text{No Meta} & \text{抽內容非動作（記「結論 X」，不記「我們討論了 X」）} \\
\text{防壟斷} & \text{多話題 checklist 掃畢再收筆，寧多勿漏（去重交給召回排序）}
\end{cases}$$

### Append 推翻律
$$\text{矛盾/演進} \Rightarrow \sim\!\text{改舊} \to \text{新記憶}，\text{正文第一段寫明「推翻 [[舊名]]：從 X 改成 Y」（不另設欄位；Archive} \neq \text{Delete）}$$

### Reflection 洞見律（Smallville reflection tree）
$$\text{洞見記憶（⟪reflection-due⟫ 觸發或自發提煉）} = \begin{cases}
\text{證據鏈強制} & \text{相關連結段必列 [[來源記憶/實體]]（"insight because of 1,5,3" 同構；無證據鏈} \to \sim\!\text{洞見）} \\
\text{tags 含 insight} & \text{洞見可再被反思（L1 鉤子行之上長 L2 洞見，depth 下沉律向上延伸）} \\
\text{播種} & \text{落檔後執行 } \texttt{python3 "\$H/depth\_engine.py" insight memory:\{stem\} '["來源id",...]'} \\
\text{收尾} & \text{reflection 段完成後 } \texttt{python3 "\$H/reflection\_state.py" reset}\text{（積分歸零）}
\end{cases}$$

## Step 2: PathResolve
$$\text{Path} = \texttt{.ai-core/memory/\{yyMMdd\}/\{hhmmss\}-\{topic-kebab\}.md}$$

$$\text{topic-kebab}: \text{英文 kebab-case，}\leq 40 \text{ 字元}$$

$$\sim(\text{dir 存在}) \to \texttt{mkdir -p .ai-core/memory/\{yyMMdd\}/}$$

## Step 3: FrontmatterGen
參考 `references/memory-schema.formula.md`。

必填：`created`, `modified`, `tags`, `note_type: memory`, `description`, `importance`（AI 依 memory-contract ImportanceLaw 評分 1–5，SSOT 在此）, `persona`（PersonaTagLaw：使用者本人原話＝`ray`；AI 撰寫＝本窗人格，取 `python3 "$H/persona_paths.py" current`，`$H` 見檔末〈跨包 hook 定位〉）

選填：`about: ray`（記的是關於使用者本人、跨中心適用的事）

選填（情感-記憶通道）：`mood`, `pad`；選填（可見性）：`visibility: public|private`（留空→domain fallback：notes.json domains[].visibility；查無（新 domain／缺 domain）→private；建立後順手一句提示，不阻斷）

$$\text{EmotionSnapshot} = \begin{cases}
\exists\;\texttt{.ai-core/self/STATE.json}\;\wedge\;\text{欄位齊全} & \to mood \leftarrow \text{state.label},\;pad \leftarrow [\text{state.m.P}, \text{state.m.A}, \text{state.m.D}] \\
\sim\exists \vee \text{欄位缺} & \to \text{省略兩欄位（優雅降級，不視為錯誤）}
\end{cases}$$

$$\text{FlashbulbLaw}: |\,\text{state.m.A} - b_{trait.A}\,| \geq 0.25 \;(b_{trait.A}=-0.20) \;\Rightarrow\; importance \mathrel{+}= 1\;(\text{cap}\,5)$$

> mood／pad 來源＝本窗人格的 mood 快照（P4 前仍讀 STATE.json）。讀取 STATE.json 為**唯讀**操作，memory-create 絕不寫入該檔案。

## Step 4: QuadStateGate（mem0 四態決策前置）
$$\text{QuadStateGate} = \text{Search}(\texttt{MEMORY.md}\;\text{index} + memory\text{-}read(\text{關鍵字})) \to \begin{cases}
\text{NOOP} & \text{已涵蓋} \vee \text{repo 已記載（code/git/CLAUDE.md 可導出）} \to \sim\!\text{建，回報不建原因} \\
\text{UPDATE} & \text{既有記憶部分涵蓋，只補充、沒有推翻} \to \text{導向}\;memory\text{-}update(\text{該檔}),\;\text{中止本流程} \\
\text{CONFLICT} & \text{與既有記憶矛盾，或舊則已過時} \to \text{不改舊檔，繼續 Step 5（Append 推翻律）} \\
\text{ADD} & \text{全新事實} \to \text{繼續 Step 5}
\end{cases}$$

$$\text{四態閘}\;\because\text{防記憶無限堆積}；\;\text{mem0 之 DELETE} \mapsto \text{CONFLICT 另寫新記憶（不刪除、不改舊檔，Append 推翻律）}$$

## Step 5: Write（formula 形式優先）
將完整檔頭和正文寫到私有暫存草稿 `$draft`，用 `python3 "$E" create "$path" --input "$draft" --apply` 原子建立並記錄 `writer_host`、`writer_session`、`writer_at`。目標已存在或無法署名就停，保留原檔。

```markdown
---
{ frontmatter }
---

{有推翻舊則才寫：推翻 [[舊名]]：從 X 改成 Y}

## 核心公式

$$\text{主題} = \text{要素1} + \text{要素2}$$

## 關鍵決策

- 決策 1：...
- 決策 2：...

## 相關連結

- [[相關筆記]] — {關聯說明}
```

## Step 6: Confirm
```
✅ Memory created

Path:        .ai-core/memory/{yyMMdd}/{hhmmss}-{topic}.md
Topic:       {topic}
Tags:        {tags}
Importance:  {1–5}（SSOT in frontmatter）

→ 若使用者同時提出 link 需求 → 自動調用 memory-link
→ 若未提出 → 建議使用 memory-link 建立雙向連結
→ 需要更新 memory/index.json → 呼叫 memory-sort
```

$$\delta(\text{memory-create}) = \text{InsightExtract}(\text{五律：時間錨定/Specificity/from} \to \text{to/No Meta/防壟斷}) \to \text{PathResolve} \to \text{FrontmatterGen}(description + importance) \to \text{QuadStateGate}(NOOP \mid UPDATE \to memory\text{-}update \mid CONFLICT \mid ADD \to \text{繼續}) \to \text{Write}(\texttt{.ai-core/memory/},\;\text{矛盾} \Rightarrow \text{另寫新則，首段寫明推翻對象}) \to \text{Confirm}(\text{Delegate?})$$

<!-- inject:core -->
Write: entity_fm.py create，僅新建，重名停下。
Path: `.ai-core/memory/{yyMMdd}/{hhmmss}-{topic-kebab}.md`（禁止寫系統 auto-memory 路徑 `~/.claude/projects/...`）
FrontmatterGen: `note_type=memory`, `importance=1-5`（AI 依重要性評分）；選填 `mood`/`pad`（唯讀取自 .ai-core/self/STATE.json，缺檔/缺欄位則省略）；選填 `visibility: public|private`（留空→domain fallback，順手提示不阻斷）；FlashbulbLaw：|A-(-0.20)|≥0.25 → importance+1（cap 5）
Write: formula 形式優先；核心公式 + 關鍵決策段為必要結構
提煉五律: 相對時間→絕對日期（錨觀察日）；專名不泛化；轉變記 from→to；抽內容非動作；多話題掃畢寧多勿漏
QuadStateGate: Search(MEMORY.md index + memory-read 關鍵字) → NOOP(已涵蓋/repo 已記載 → 回報不建) | UPDATE(部分涵蓋，只補充、沒有推翻 → 導向 memory-update 該檔) | CONFLICT(矛盾或舊則過時 → 不改舊檔，繼續 Write 新記憶) | ADD(全新事實 → 繼續 Write)
矛盾/演進: 不改舊 → 新記憶，正文第一段寫明推翻 [[舊名]]、從 X 改成 Y
Reflection 洞見律: 證據鏈強制（相關連結列 [[來源]]）+ tags 含 insight + depth_engine.py insight 播種 + reflection_state.py reset 收尾
<!-- /inject -->
