---
role: schema
entity: info
created: 2026-10-28
source: .ai-core/tasks/260101-demo-2b752a/references/i02_draft/info-schema.formula.md（i02 草案，w23 覆核定稿）
---

# Info Schema（infos-contract SSOT）

$$\text{InfoEntity} = \text{一主語實體的原子事實集}，\quad \text{檔} = \text{FrontmatterIdentity} + \text{Body}(\{A\text{-}(C)\text{-}{>}\,B\}_{n})$$

---

## 一、DirLaw

$$\text{路徑} = \texttt{.ai-core/info/\{domain\}/\{slug\}.info.md}，\quad \text{封存} = \texttt{.ai-core/info/archived/\{yyMMdd\}/\{slug\}.info.md}$$

$$\text{DirNaming}: `info`\text{ 為不可數名詞}\to\text{比照 }`memory/`、`schedule/`\text{ 單數目錄；graph-rebuild }`_dir_to_label`\text{ 原樣推得 label }`info`\text{（零程式碼入圖）}；\;`domain`=\text{free-text（FreeMode，無 InfoDomainGate），慣例沿用 note 的 work／life／learning，無明確 domain 用 }`general/`\text{；建檔前先 }`ls .ai-core/info/`\text{ 看既有 domain，優先復用}；\;\text{副檔名 }`.info.md`\text{：arrow 行解析只對 }`.info.md`\text{ 啟用}\;\because\;\text{避免誤抓一般 md 的箭頭}$$

## 二、Frontmatter（純管理身份欄）

```yaml
slug: string        # 必填，英文／拼音 kebab-case，全庫唯一；即本實體在 triple 中的識別字
title: string       # 必填，人類可讀名（可中文）
domain: string      # 選填，free-text
status: active | archived   # 必填
persona: string     # 必填（新檔）：使用者本人內容＝ray；AI 撰寫＝本窗人格（python3 "$H/persona_paths.py" current）；舊檔缺欄讀成 fos，不補（PersonaTagLaw）
created: YYYY-MM-DD # 必填
modified: YYYY-MM-DD # 必填，每次寫入同步
source_ref: string  # 外部匯入／AI 提案必填（不可移除）；多來源以逗號分隔
```

$$\text{FrontmatterLaw}: \text{不設 }`type`\wedge\text{分類寫成事實 }`{slug} -(是)-> 人`；\;\text{內容屬性（生日、薪資、職稱…）}\to\text{一律走 Body，禁入 frontmatter}$$

## 三、Arrow Triple 單軌格式

```
line        ::= triple | continuation | heading | 空行      # 其他任何行＝壞行，解析器報「檔:行」
triple      ::= subject WS "-(" predicate ")->" WS object
continuation ::= "-(" predicate ")->" WS object   # 主語＝上一條完整 triple 的 subject
subject     ::= entity-ref
object      ::= entity-ref | literal
entity-ref  ::= slug | slug "#" tag        # 他檔 slug 或本檔中介節點
literal     ::= 任意非換行文字
predicate   ::= 不含 ")" 的詞組（中英皆可，不設封閉詞表）
```

$$\text{TripleFormat}: \text{半形 }`-(`、`)->`\wedge\text{每行一條}\wedge\text{不折行}$$

$$\text{ContinuationLaw}: \text{單軌與延續是同一 triple 集的兩種寫法，可混用、舊檔不必改}；\;\text{標題後（與壞行後）首行必須是完整 triple}；\;\text{多值}=\text{一值一行，禁逗號串接（}`check`\text{ 對疑似多值、一行兩條出警示）}；\;\text{行首不縮排}\;\because\;\text{省略主語省約 24\% token 且無損（實測）；逗號多值會失真}$$

$$\text{SlugRefLaw}: \text{實體引用一律用 slug（不用 title）}\;\because\;\text{使 grep／圖索引的連接鍵唯一}；\text{人類可讀名只放 frontmatter }`title`\text{ 與一條 }`{slug} -(名稱)-> {顯示名}`\text{（選填）}；\text{被引用的 slug 尚無檔}=\text{合法懸空引用（日後 info-create 補建即接上）}；\text{slug 引用也可帶未確認前綴（}`-> 未確認:{slug}`\text{），反查 regex 須容許此前綴}$$

$$\text{IntermediateNode}: \text{n-ary 具體化}=`{slug}#{tag}`\wedge\text{tag 不設命名公約}\wedge\text{同檔至少一條以它為 subject 的定義行}；\;\text{Body 可用 }`## 小節`\text{ 標題分組（純排版，解析只看 triple 行）}\wedge\text{非 triple 散文禁入 Body（敘述回 note）}$$

範例：

```
wang-xiaoming -(是)-> 人
-(生日)-> 1990-05-01
-(任職於)-> acme-corp
-(薪資)-> wang-xiaoming#薪資2026
wang-xiaoming#薪資2026 -(月薪)-> 50000 TWD
```

### 3.0 InfoParseLaw（單一解析器）

$$\text{InfoParseLaw}: \forall\;\text{讀 triple 的程式與 skill} \to \text{同一支 }`graph-rebuild/scripts/info_parse.py`\;；\;\text{禁直接 grep }`.info.md`\text{ 的主語}\;\because\;\text{延續行的命中行不含主語，直接 grep 會漏}$$

| 用途 | 子命令（repo 根執行，下稱 `$P`＝解析器路徑） |
|---|---|
| 投影成單軌再 grep | `python3 "$P" triples [檔…] [--unconfirmed]` |
| 反查誰指向某實體 | `python3 "$P" refs {slug}` |
| 關係詞頻率 | `python3 "$P" predicates` |
| 每檔條數／未確認／入度 | `python3 "$P" stats` |
| 寫後驗證（exit 1＝有錯必修） | `python3 "$P" check [檔…]` |

`$P` 定位：core-foundation 包，用 XpkgSh v1 的 `xpkg graph-rebuild scripts/info_parse.py`（各 info skill 末節附函式）。

### 3.1 ConfirmLaw（未確認事實）

$$\text{object 以「未確認」起首} \Leftrightarrow \text{未確認事實}：\begin{cases} \texttt{-> 未確認} & \text{值未知} \\ \texttt{-> 未確認:\{暫值\}} & \text{有暫填值待核} \end{cases}$$

$$\text{ConfirmRule}: \text{AI 禁止把推測值寫成確定值}\wedge\text{使用者確認後由 info-update }`triple-fix`\text{ 去掉前綴}；\;\text{需追蹤的待答問題以中介節點列出}：`{slug} -(待確認)-> {slug}#q{n}`，`{slug}#q{n} -(問題)-> …`、`-(狀態)-> 未確認|已答|定案`；\;\text{機械檢出}=`python3 "$P" triples --unconfirmed`$$

### 3.2 Predicate 治理（三段混合）

$$\text{PredicateGovernance} = \neg\text{封閉詞表} \oplus \text{RecallBeforeWrite} \oplus \text{定期 alias 合併（人工 Gate）}$$

```bash
# RecallBeforeWrite：既有 predicate 頻率（零 LLM）
python3 "$P" predicates
```

語意相近則復用（已有「任職於」不新造「工作於」）。

### 3.3 反向關係

不建反向詞對照表、不自動雙寫；反查用 `refs {slug}`（或圖索引雙向遍歷），只有反向語意獨立時才另寫一條。

### 3.4 ShapeLaw（選配：關係詞宣告）

`.ai-core/info/_shape.info.md`，同一語法，主語寫 `@{關係詞}`；它是規則不是實體：不入圖、不計數、不需 frontmatter。

```
@任職於 -(值型)-> ref
@生日 -(值型)-> date
-(基數)-> 1
@階段 -(值域)-> 草稿 | 上線
```

$$\text{ShapeLaw}: \text{值型}\in\{ref,date,int,text\}，\;\text{值域以 }`|`\text{ 分隔}，\;\text{基數}=\text{每主語上限}；\;\text{未宣告的關係詞照舊自由（}\neg\text{封閉詞表）}；\;\text{未確認值不驗}；\;\text{無連字號的 slug（如 }`alice`\text{）在建檔前要靠 }ref\text{ 宣告才會成邊}；\;\text{懸空引用}=\text{警示}\neg\text{錯誤}$$

## 四、邊界

| 判準 | note | info | graph.db／graph-query | code-graph-query |
|---|---|---|---|---|
| 承載 | 敘述、研究、洞察（what/why/how） | 屬性／關係原子事實（who/which/where） | 衍生索引，可丟可重建 | 程式碼符號索引 |
| SSOT | `.md` 本體 | `.info.md` 本體 | 非 SSOT | 非 SSOT |
| 拆成 `A-(C)->B` | 會破壞論述 | 本來就是離散事實 | — | — |

- 同一主題可 note＋info 並存：note 保留敘事，info 承載結構化欄位；info `source_ref` 指回 note，note 不必回寫（被動遷移，不批次回溯，有人要查才順手建）。
- **SourceStays**：抽成 info 後**不刪、不縮寫**來源敘述；含原因（因為…）、條件（若…則…、除非）、否定（不是、不再）、語氣保留的句子留在 note，不硬拆成 triple，也不為否定新造「不是／不再」關係詞。∵ triple 只裝得下肯定的二元事實，拆了會丟失且看不出丟了什麼。
- 不建獨立 profile 實體：子題事實多時拆檔，以 `{slug} -(履歷)-> {slug}-resume` 相連。
- creator-profile（頻道風格 config）不併入 info。
- **TimeSplit**：info＝目前狀態與靜態屬性；要回溯「某時點是什麼」→ append-only 事件帳（ledgers 實體，一行一事件）；有序清單、由腳本擁有的狀態機 → 留 YAML／JSON。∵ info 是無序事實集，順序與時點都得另外具體化，成本高。

## 五、TripleIndexLaw（graph-rebuild schema v6）

$$\text{節點}=\text{檔}=\text{實體}（`{slug}#{tag}`\text{ 併回所屬檔}），\quad \text{邊}=\text{受詞是實體引用的 triple}：type=\text{關係詞},\;properties=\{subject,object,unconfirmed?\}$$

$$\text{受詞是引用} \Leftrightarrow \text{已有該 slug 的未封存檔}\vee\text{形狀宣告 }ref\vee\text{小寫含連字號 slug（未建檔→unresolved，補建後自動接上）}；\;\text{形狀宣告非 }ref\text{ 者不成邊}$$

- 關係／多跳 → `graph-query neighbors {slug} [--depth 2] [--type 關係詞]`；兩實體間路徑 → `graph-query path`。
- 屬性（字面值）不成邊 → 一律用解析器 `triples`；圖不可用（exit 1∨3）時關係也退回 `triples`＋`refs`。
- 封存檔不當引用目標：封存後引用變懸空，之後在任何 domain 重建同 slug 即自動接上。
- 壞行：重建時印「檔:行＋原因」（不印原文）並略過該行，`check` 才擋。

## 六、硬約束與 ScaleGate

$$\text{HardConstraints} = \{\text{Archive}\neq\text{Delete},\; source\_ref\;\text{不可移除},\; \text{MergePreviewGate}(\text{AI 提案不可靜默寫入}),\; \text{INFERRED 邊須 confidence}+\text{Gate},\; \text{首版零 LLM 抽取}\}$$

$$\text{ScaleGate} = edges>5\text{萬}\to\text{關注} \mid >50\text{萬}\to\text{抽測延遲} \mid p95>1s\to\text{建議遷移} \mid \text{hub 度}>1000\to\text{警示}（\text{只提示，不自動切後端}）$$

## 七、SecretHygiene

info 為 git 追蹤目錄：金鑰／密碼／token 禁入 info（走本機密庫）；個人敏感數字（薪資等）只轉錄來源 note 既有內容，不擴寫。
