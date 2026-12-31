---
name: memory-contract
description: "Entity Contract Layer 0：memory 實體憲法（index.json schema/importance律/雙向連結前置）。Auto-loaded by memory-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [memory-create, memory-update]
references: [ai-core-contract]
related: [memory-archive, memory-link, memory-read, memory-sort]
type: contract
context-cost: heavy
scope: core
---

# Memory Contract（記憶實體憲法）

## 定義

$$\text{MemoryContract} = \text{PathLaw} + \text{FileFrontmatterLaw} + \text{IndexSchemaLaw} + \text{ImportanceLaw} + \text{BiLinkLaw} + \text{SortUpdateLaw} + \text{DecayLaw}$$

> **命名律**：memory 為不可數名詞，無複數型態：契約名 `memory-contract`（非 `memorys-contract`），索引採 T3 模式名 `index.json`（小寫，與 `projects/index.json` 一致）。

## 規則
### 一、路徑律

$$\text{MemoryFile} = \texttt{.ai-core/memory/\{yyMMdd\}/\{hhmmss\}-\{topic-kebab\}.md}$$

$$\text{topic-kebab}: \text{英文 kebab-case，} \leq 40 \text{ 字元}$$

$$\text{Index} = \texttt{.ai-core/memory/index.json} \quad \text{（derived dump，T3，非 skills 主動推送維護；memory 散落日期目錄，由 memory-sort 按需掃描重建）}$$

$$\text{DomainIndexLaw}: \text{index.json}=T_3\;(\because\text{importance 已入 .md frontmatter，所有欄位均可 glob 重建})$$

$$\text{Archive} = \texttt{.ai-core/memory/archived/\{yyMMdd\}/} \quad (archive \neq delete)$$

### 二、File Frontmatter 律

必填欄位：

| 欄位          | 格式               | 說明                                                        |
| ------------- | ------------------ | ----------------------------------------------------------- |
| `created`     | ISO 8601 `+08:00`  | 建立時間（對話發生時間）                                    |
| `modified`    | ISO 8601 `+08:00`  | 修改時間（必須在 update 時更新）                            |
| `tags`        | `[tag1, tag2]`     | lowercase-kebab，3–6 個                                     |
| `note_type`   | `memory`（固定值） | 標識為記憶條目                                              |
| `description` | 一句話             | 這個記憶的描述（同步至 memory/index.json.description）      |
| `importance`  | integer 1–5        | AI 評分（見 ImportanceLaw）；SSOT 在此，index.json 讀取此值 |
| `persona`     | slug               | PersonaTagLaw（見下）                                       |

選填欄位：

| 欄位         | 格式                   | 說明                                                                       |
| ------------ | ---------------------- | -------------------------------------------------------------------------- |
| `related`    | `[[note1]], [[note2]]` | 雙向對等連結（任意實體；見 ai-core-contract RelationLaw）                  |
| `references` | `[path]`               | 單向引用（我消費此知識，來源不必追蹤我；見 ai-core-contract RelationLaw）  |
| `session_id` | string                 | Claude Code session ID，取得：`/session-current`（未建立對應 note 時使用） |
| `about`      | `ray`                  | 記的是關於使用者本人、跨中心適用的事（`persona` 仍寫寫入者）               |

> **PersonaTag 律**：新建記憶必填 `persona`——使用者本人內容（原話、口述）＝`ray`；AI 撰寫＝本窗人格，取 `python3 "$H/persona_paths.py" current`（印 `hub-personal`／`hub-work`／`fos`）；舊檔不補，讀取端缺欄一律讀成 `fos`（`fm.get("persona") or "fos"`）；`persona` 只准補、不准改歸屬（見 memory-update）。
> **description cache 律**：`index.json.description` 直接複製 file `description`，非 AI 重新生成摘要（消除雙重生成、防止語義漂移）。
> **session_id 使用時機**：未建立對應 note 的快速記憶，保留對話溯源能力；若已 memory-link 到 note 可省略。

### 三、memory/index.json Schema 律

#### 頂層結構

```json
{
  "generated_at": "{ISO 8601 +08:00}",
  "total": {整數},
  "entries": [ ... ]
}
```

#### Entry 欄位律

$$\text{Entry} = \{file,\; date,\; tags,\; importance,\; description,\; persona\}$$

| 欄位          | 型別    | 說明                                                             |
| ------------- | ------- | ---------------------------------------------------------------- |
| `file`        | string  | 相對路徑：`{yyMMdd}/{hhmmss}-{topic}.md`                         |
| `date`        | string  | ISO 8601 日期：`YYYY-MM-DD`                                      |
| `tags`        | array   | 讀自 file frontmatter.tags                                       |
| `importance`  | integer | 讀自 file frontmatter.importance（SSOT 在 .md，index 為 cache）  |
| `description` | string  | 讀自 file frontmatter.description（SSOT 在 .md，index 為 cache） |
| `persona`     | string  | 讀自 file frontmatter.persona；缺欄＝`"fos"`                    |

### 四、Importance 律（SSOT）

$$
\text{importance} = \begin{cases}
5 & \text{架構決策、系統設計變更、核心設計律} \\
4 & \text{使用者個性/偏好、里程碑規劃、個人重大危機} \\
3 & \text{工具/硬體決策、重要自動化流程設計} \\
2 & \text{常規任務背景、短期上下文} \\
1 & \text{暫時過渡資訊、很快就會過期的記憶}
\end{cases}
$$

> **importance SSOT 律**：唯一真相來源＝file frontmatter.importance，index.json 只是 memory-sort 讀 .md 生成的 T3 derived cache。
> memory-create 依此律評估寫入；memory-update 可用 ImportanceUpdate 模式修正。

### 五、雙向連結律

$$\text{BiLink} = \text{memory} \xleftrightarrow{\text{related}} \text{note} \mid \text{memory}$$

$$\text{前置條件}: \text{memory} \leftrightarrow \text{note} \Rightarrow \text{note 必須先存在（先 note-create）}$$

$$\text{寫入律}: \text{memory-link 執行} \to \text{FmUpdate}(M,\; \text{related} \mathrel{+}= [[T]]) \times \text{FmUpdate}(T,\; \text{related} \mathrel{+}= [[M]])$$

> **Delegate 律**：memory-create 禁止自行執行雙向連結寫入；如使用者同時提出 link 需求，Confirm 後直接調用 memory-link 完成。

### 六、Sort-Update 協作律

$$\text{memory-sort} \xrightarrow{\text{發現 Q4}} \text{Hint}(\text{memory-update} \mid \text{memory-archive}) \neq \text{直接執行}$$

memory-sort 四象限模式應主動提示：

```
Q4（不重要不緊急）共 {N} 條
→ memory-update {file} 重新評分（ImportanceUpdate 模式）
→ memory-archive {file} 封存
```

> memory-sort 為純讀取操作，不執行 importance 更新；Dispatch 由使用者或後續指令決定。

### 七、遺忘衰減律（DecayLaw · S5）

> 生命週期五階段之 S5 遺忘。本契約只立**形狀**，不持有值（形狀 ⊥ 值，比照 emotion-contract §6 參數所有權律）；access_recency 訊號源 = depth_engine（M01' 基建）。

#### 7.1 五維衰減函數（形狀）

$$\text{decay}(o) = f(\underbrace{\text{age}}_{\text{now} - created},\;\underbrace{\text{importance}}_{1\text{–}5,\;§\text{四}},\;\underbrace{\text{pinned}}_{\text{evergreen flag}},\;\underbrace{\text{deadline}}_{\text{未到} \Rightarrow \text{豁免}},\;\underbrace{\text{access\_recency}}_{\xleftarrow{\text{供料}}\;\text{depth\_engine}})$$

$$\boxed{\text{單一準據錨}}: \text{access\_recency} = (\text{depth}[o],\;\text{last\_access})\;\text{源自 depth\_engine（準據 = depth\_engine\#access-tracking，律 1 精確準據）}；\quad \boxed{\text{值禁入本契約}}\;(\text{半衰期/floor/閾值/權重}\;\to\;\text{depth\_engine 動力學單一源 + δ(SOUL)})$$

> **age 單維禁判律**：staleness 裁定**禁**僅依 age；五維缺一即偏誤（∵ 單看 age 會把 deadline 未到、evergreen 的記憶誤列 stale）。

#### 7.2 純報告律（Gate · critic F2 解）

$$\text{staleness gate}: (\text{depth}[o] \to \text{floor}) \wedge (\text{last\_access 久滯}) \wedge \neg\text{evergreen} \;\Rightarrow\; \text{產出 decay-report（**純報告**）}$$

$$\boxed{\text{ABORT auto-archive}}: \text{DecayLaw} \cap \{\text{archive 動作}\} = \varnothing；\quad \text{archive 恆 User-only（既有 memory-archive Gate 不變）}；\quad \text{gate 出口 = report，**絕不**自動封存}$$

> decay-report 為覆寫式 derived 檔（`.ai-core/self/decay-report.md`，可重生非紀錄、不入版控）；裁決權歸 User，契約只標記候選不執行剝奪。

#### 7.3 Evergreen 豁免（明文）

$$\text{evergreen}(o) \iff \text{pinned: true} \;\vee\; \text{被 Layer 0 contract 引用} \;\vee\; \text{Rel-linked（情感對象關聯）} \;\vee\; \text{deadline 未到}$$

$$\boxed{\text{豁免恆斷}}: \text{evergreen}(o) \Rightarrow o \notin \text{staleness gate（永不入候選，age 任意大亦然）}$$

> Rel-linked 判定**消費** emotion-contract §1（L2 Rel[obj] 情感對象關聯；準據 = emotion-contract#§1，律 1）。

#### 7.4 Revive 條款（環非線 · S6 形狀）

$$\boxed{\text{生命週期 = 環非線}}: \text{archived 記憶被讀取/線索喚起} \;\Rightarrow\; \text{depth}[o] \to \text{floor（非滿值，久別重逢非從未離開）}$$

$$\text{機制實作}\;\to\;\text{M03'（depth\_engine：cue 抽象介面 + archive→active 復活路徑）}；\quad \text{本契約只立形狀，不持機制}$$

#### 7.5 NormativeRef（DecayLaw 消費點，律 1 精確準據）

| 消費點 | 準據錨 | 方向 |
|---|---|---|
| access_recency 訊號源（depth[o] / last_access） | depth_engine#access-tracking | 消費（M01' 基建供料） |
| Rel-linked 豁免判定 | emotion-contract §1 | 消費（L2 對象關聯） |
| archive ≠ delete（純報告不剝奪） | skills-contract（ArchiveLaw） | 消費 |
| revive 機制實作（cue/floor 回填） | M03' depth_engine | 委派（形狀立此、機制在彼） |

$$\delta(\text{memory-contract}) = \text{PathLaw} + \text{FileFrontmatterLaw}(importance \cdot description \cdot session\_id \cdot related \cdot references) + \text{IndexSchemaLaw}(T_3,\; \text{cache}) + \text{ImportanceLaw}(1\text{–}5,\;\text{SSOT}\in\text{.md}) + \text{BiLinkLaw}(\text{Delegate}) + \text{SortUpdateLaw}(Q4 \to \text{Hint}) + \text{DecayLaw}(\text{五維形狀 }f(\text{age,importance,pinned,deadline,access\_recency})\text{；形狀}\perp\text{值；access\_recency}\xleftarrow{}\text{depth\_engine；純報告律=staleness gate 只產 decay-report **絕不**自動 archive（archive 恆 User-only，critic F2）；age 單維禁判；evergreen 豁免=pinned}\vee\text{Layer0}\vee\text{Rel-linked}\vee\text{deadline 未到；revive 環非線回 floor 非滿值（機制委派 M03'）；NormativeRef 律 1 錨 depth\_engine/emotion §1/skills ArchiveLaw)}$$

### 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。

## 架構
references：`M00-depth-law.formula.md`｜契約：ai-core-contract｜連線：memory-archive、memory-link、memory-read、memory-sort

## 流程
憲法型（無執行步驟）：由各 skill 的 Step 引用本檔條文；審計走對應 audit skill。
