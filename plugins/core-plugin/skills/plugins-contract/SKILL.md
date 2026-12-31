---
name: plugins-contract
description: "Entity Contract Layer 0：plugin 實體憲法。Scope四類/雙欄律/私有清單/出口Gate/Monorepo發布律。Auto-loaded by plugin-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [plugin-create, plugin-update]
references: [ai-core-contract, skills-contract, git-hooks-boundary]
related: [plugin-archive, plugin-read]
type: contract
context-cost: heavy
scope: core
---

# Plugins Contract（Entity-Level Constitutional Law）
## 定義
$$\text{PluginsContract} = \text{Schema} + \text{DirLaw} + \text{ScopeLaw} + \text{DualFieldLaw} + \text{PrivatePatternLaw} + \text{SanitizeLaw} + \text{ExitGateLaw} + \text{PersonalIsolationLaw} + \text{SkillClassificationLaw} + \text{MonorepoLaw} + \text{SplitThresholdLaw} + \text{NamingLaw} + \text{VersionLaw}$$
$$\text{NameResolutionLaw（命名解析律）}: \text{發布 repo 具體路徑} \notin \text{contract}；\text{contract 僅以語意佔位}\;\{R_{pub},\; R_{priv}\}\;\text{引用，具體值在 config SSOT 解析}$$
$$\text{config SSOT} = \texttt{.ai-core/config/.env}：\quad R_{pub} = \texttt{\$PLUGIN\_PUBLISH\_ROOT},\quad R_{priv} = \texttt{\$PLUGIN\_PUBLISH\_ROOT\_PERSONAL}$$
$$\text{解析優先級}: \text{args}[\texttt{--target}] \succ \texttt{\$PLUGIN\_PUBLISH\_ROOT(\_PERSONAL)} \succ \text{互動詢問};\quad \text{皆未定義} \to \text{build 中止（不臆測路徑）}$$
$$\text{scope} \to \text{repo mapping}: \{core, tool, domain\} \to R_{pub},\quad personal \to R_{priv}\;(\text{PersonalIsolationLaw 一致)}$$
$$\text{過渡狀態律}: R_{pub}/R_{priv}\;\text{重命名（如 rebrand）} = \text{僅改 config 值，contract 與 skill 不動（語意佔位的設計目的）}$$
$$\text{entity}_{plugin} = \text{封裝}(\text{AI Core 子集}) \to \text{發布（社群/私有安裝）},\quad \text{Ownership} = \text{我},\quad \text{Layer} = 2$$
$$\text{PeerGroup 聲明}: plugin \in \text{專案資源群}\;\{project,\; repo,\; plugin\} \quad \text{（skills-contract PeerGroup SSOT 增列）}$$
$$\Delta_{plugin \setminus project} = \text{成品} = \text{AI Core 自身的可安裝子集（封裝 + 配置），非外部交付物}$$
## 規則
$$R_1: \text{PLUGIN.md}\;\text{欄位／目錄／scope 取值域}=\text{本檔唯一定義}\;\because\;\text{多處各寫一份必漂移}；\text{執行者}=\text{plugin-create／plugin-update 自律}$$
$$R_2: \text{發布路徑}\notin\text{contract}\;\because\;\text{改名只改 config，contract 不動}；\text{執行者}=\text{自律}$$
$$R_3: \text{發布前}\;\text{Sanitize}\to\text{ExitGate}，\text{命中即 ABORT}\;\because\;\text{私有標記外流不可逆}；\text{執行者}=\text{ExitGate 腳本}$$
$$R_4: \text{personal}\;\text{與公開 repo 隔離}\;\because\;\text{私有包混入公開 repo 即外洩}；\text{執行者}=\text{自律}$$
$$R_5: \text{量體／命名／版本}\;\text{依門檻律，超限先拆再發}\;\because\;\text{包過大不可審}；\text{執行者}=\text{plugin-audit}$$
### Schema 律（PLUGIN.md Frontmatter）

```yaml
name: "" # plugin 顯示名（如 Core 包）
slug: "" # kebab-case，唯一識別符，= 目錄名 = marketplace entry name
description: "" # 一句話描述
version: "" # 顯式 SemVer（MAJOR.MINOR.PATCH），禁用 commit SHA 模式
scope: "" # core | tool | domain | personal（見 ScopeLaw）
domain_tag: "" # scope=domain 時必填；單數單值，對應唯一 plugin 包；其餘 scope 為 ""
includes: [] # skill-name 陣列（封裝範圍 SSOT，支援顯式列舉）
excludes: [] # skill-name 陣列（顯式排除，優先級 > includes）
repo: "" # 發布 repo（R_pub | R_priv，具體名由 config/env 解析，見 NameResolutionLaw）
publisher: "yippine" # 發布者命名空間（optional，預設 yippine）；多 publisher 匯流時作 marketplace namespace/slug 前綴依據
marketplace_entry: false # 是否列入公開 marketplace.json（personal 恆 false，見 PersonalIsolationLaw）
created: "" # ISO 8601
modified: "" # ISO 8601
tier: "" # "3" | "2"（i32：Tier3=候選/觀察中，Tier2=已轉正；核心自建包無第三方晉升語意者可留空）
indexed_at: "" # ISO 8601（首次收錄日；無則沿用 created）
observe_started_at: "" # ISO 8601 | ""（進入 Tier3→Tier2 觀察期起算日；未進入觀察期恆 ""）
references: [] # 單向引用（RelationLaw）
related: [] # 雙向對等連結（RelationLaw）
```

$$\text{欄位存在律}: \forall f \in \text{Frontmatter},\; f\;\text{永遠存在，空時} = \{\text{""} \mid [] \mid false\}$$
$$\text{同質律（Homogeneity）}: \forall s \in \text{includes}(p),\quad scope(s) = scope(p)\;\wedge\;(scope = domain \Rightarrow domain\_tag(s) = domain\_tag(p))$$
$$\text{AssetScope 演進律}: \text{Phase 1 includes 限 skills}；\text{hooks/output-styles/agents 資產納入為後續演進}$$


### DirLaw 律（目錄結構）

```
.ai-core/plugins/{slug}/
├── PLUGIN.md         ← 固定名稱，formula 格式（plugin 實體 SSOT）
└── references/       ← 按需建（發布紀錄、changelog 草稿等 *.formula.md）
```

$$\text{Archive 律}: plugin\text{-}archive \to \texttt{.ai-core/plugins/archived/\{slug\}/},\quad \text{Archive} \neq \text{Delete}$$
$$\text{DomainIndexLaw}: \text{無 T2 域索引；per-entity 目錄可 glob 枚舉（對齊 repo/project）}$$


### ScopeLaw 律（四類邊界，skill 級與 plugin 級共用取值域）

$$scope \in \{core,\; tool,\; domain,\; personal\} \quad \text{（封閉枚舉，MECE）}$$

| scope | 定義 | 判準（一句話） |
|-------|------|--------------|
| `core` | 操作對象是 AI Core 自身實體與生態（contracts、實體 CRUD、roles、元管理） | 拿掉它，OTA／實體生態即不完整 |
| `tool` | 操作對象在 AI Core 之外，不綁任何具名技術棧或服務 | 任何人任何環境，裝上即用 |
| `domain` | 綁定具名外部技術棧（**class**，如 frappe/gws/hermes） | 拿掉該技術棧，skill 即無意義；換一家公司仍可用 |
| `personal` | 綁定具體實例（**instance**：特定人、組織、流程） | 換一個人／一家公司，skill 原樣不可用 |

$$\boxed{\text{domain} \perp \text{personal 切分軸} = \text{class vs instance}}: \text{「換一家公司，此 skill 原樣可用嗎？」可用} \to domain，\text{不可用} \to personal$$


### DualFieldLaw 律（skill frontmatter 雙欄分類）

$$\forall s \in \text{Skills},\quad \text{frontmatter}(s) \mathrel{+}= \begin{cases} scope & \text{必填，封閉枚舉（可出包，零洩漏）} \\ domain\_tag & scope = domain \Rightarrow \text{必填；單數單值，對應唯一 plugin 包；禁複數 tags 語意} \end{cases}$$
$$\text{出包規則}: \begin{cases} scope & \text{恆隨包發布（抽象枚舉無個人資訊）} \\ domain\_tag \in \text{公開棧名} & \text{隨包發布（選擇性安裝依據）} \\ domain\_tag \in \text{PrivatePatterns} & \to \textbf{整 skill 恆 exclude}\text{（非僅刪欄位）} \end{cases}$$
$$\text{SSOT 律}: \text{per-skill 分類 SSOT} = \text{frontmatter}.scope\;\text{欄位（唯一權威來源）}$$


### PrivatePatternLaw 律（私有標記清單）

$$\text{PrivatePatterns} = \texttt{.ai-core/plugins/private-patterns.md} \quad \text{（人名/公司/客戶/私有 repo/絕對路徑前綴等 grep patterns）}$$
$$\text{隔離律}: \text{PrivatePatterns} \notin \text{任何 plugin 包} \;\wedge\; \notin \text{任何公開 repo} \quad \text{（恆屬 excludes，清單本身即個人資料）}$$
$$\text{消費方}: \{\text{plugin-create（SanitizeLaw）},\; \text{ExitGate（掃描）},\; \text{skill-create（新 skill personal 偵測輔助）}\}$$


### SanitizeLaw 律（動態清洗，無實體層標記）

$$\text{plugin-create 封裝} = \text{scope 過濾}(\text{includes} \setminus \text{excludes}) \to \text{動態清洗}(\text{PrivatePatterns 命中處}) \to \text{ExitGate}$$
$$\text{無痕律}: \text{清洗標記}（⚙/📎/📁\text{ 類）} \notin \text{skill frontmatter} \;\wedge\; \notin \text{分類表} \quad \text{（標記本身形成可挖掘個人歷程，恆禁）}$$
$$\text{references 清洗}: \text{plugin-create 對 includes 內每個 skill 的 references/ 全量掃描，命中} \to \text{逐檔裁決（清洗 } \mid \text{ exclude 該檔）}$$


### ExitGateLaw 律（出口掃描 Gate，結構性 ABORT）

$$\text{ExitGate}: \text{封裝產物全量}\;\xrightarrow{\text{grep}(\text{PrivatePatterns})}\;\begin{cases} \text{命中} = 0 & \to \text{放行（可 publish）} \\ \text{命中} > 0 & \to \textbf{ABORT} + \text{逐條回報命中位置（禁止 publish）} \end{cases}$$
$$\text{掃描範圍} \supseteq \{\text{SKILL.md},\; \text{references/},\; \text{scripts/},\; \text{resources/},\; \texttt{plugin.json},\; \texttt{marketplace.json}\} \quad \text{（marketplace 條目亦驗，見 PersonalIsolationLaw）}$$
$$\text{結構優先律}: \text{安全由 ExitGate（結構）承擔，非由清洗邏輯自覺（語言 MUST）承擔}$$


### PersonalIsolationLaw 律（personal plugin 隔離與安裝）

$$\text{硬性排除}: \forall e \in \texttt{marketplace.json}(R_{pub}),\quad scope(e) \neq personal \quad \text{（ExitGate 驗證項）}$$
$$\text{合法安裝方式}(scope = personal) = \begin{cases} \text{private git repo marketplace} & R_{priv}\;\text{自帶 marketplace.json，}\texttt{/plugin marketplace add}\;\text{私有 repo} \\ \text{local path} & \text{本機路徑直接安裝} \end{cases}$$
$$\text{私有性歸屬律}: \text{私有性由 repo visibility（private）承擔，非由安裝機制承擔；兩種方式皆合法}$$
$$R_{pub} = \text{公開發布 repo}（visibility{=}public），\quad R_{priv} = \text{私有發布 repo}（visibility{=}private）；\text{具體名見 NameResolutionLaw}$$
$$\text{裸名慣例}: \text{personal 包名} = \text{身分裸名（人=\{個人 id\}、組織=\{組織名\}）}；\textbf{禁通用詞}\;(\texttt{private}/\texttt{personal}\;\text{類})\text{——多身分擴展下第二身分即撞名；身分名天然唯一。私包恆不上架公開 marketplace，無「望名知義」需求，業界對應=dotfiles 慣例（非 npm private scope，彼為 registry 權限軸）}$$


### SkillClassificationLaw 律（skill scope 分類的永恆規則）

$$\forall s \in \text{Skills},\;\text{skill-create} \mathrel{+}= \begin{cases} scope\;\text{必填 Gate} & \text{無 scope 不得建檔（DualFieldLaw）} \\ \text{PrivatePatterns 輔助偵測} & \text{命中} \to \text{提示 personal 候選} \\ \textbf{personal 判定恆人工確認} & \text{AI 不得自行定 personal（AskUser Gate）；core/tool/domain 三類 AI 自信分類} \end{cases}$$

$$\text{contract 只定義永恆規則，不記過去事件}$$


### MonorepoLaw 律（發布結構）

```
{R_pub}/                              ← 公開 monorepo（單一 marketplace）
├── .claude-plugin/marketplace.json   ← entries 與 .ai-core/plugins/ 實體一一對應，source: "./plugins/{slug}"
└── plugins/
    ├── core/          ← scope=core
    ├── tool/          ← scope=tool（成長時包內建子目錄，不拆新包）
    └── {domain_tag}/  ← scope=domain，每個 domain_tag 一包

{R_priv}/                             ← 私有 repo（scope=personal）
```

$$\text{粒度律}: \text{plugin 切分單位} = \text{使用者安裝決策單位（scope/域）},\quad \text{禁按子域拆包（子分類於包內子目錄解決）}$$
$$\text{動態擴充律}: \text{plugin 集合} = f(\texttt{.ai-core/plugins/}\;\text{實體})；\text{新增 } domain\_tag \to \text{新包自動納入，本 contract 不記快照數字，不因 skill 增減而修改}$$
$$\text{選擇性安裝}: \texttt{/plugin marketplace add \{owner\}/\{R\_pub\}} \to \texttt{/plugin install \{slug\}@\{marketplace\}}$$


### SplitThresholdLaw 律（量體門檻）

$$\text{包量體} = \begin{cases} \text{異質內容} \leq 20 & \text{超過} \to \textbf{必拆}\text{（聚合桶禁令：core/tool 舊帳即此律翻案）} \\ \text{同型家族} \leq 25 & \text{（CRUD/同文法家族容忍上限）} \\ \leq 7 & \to \sim\!\text{細拆（過細增安裝決策成本）} \end{cases}$$
$$\text{官方硬約束前提}: \text{無巢狀（marketplace} \to \text{plugin 恆扁平兩層）} \wedge \text{安裝粒度}=\text{整包} \Rightarrow \text{精細控制唯一手段}=\text{拆包}$$


### NamingLaw 律（包命名）

$$\text{包名} = \{\text{大類}\}\text{-}\{\text{小類}\} \mid \text{外部生態域裸名（如 frappe-*/gws 域）}；\text{kebab-case 兩段以內（深層 a-b-c-d 禁）}$$
$$\boxed{\text{操作對象軸}}: \text{小類命名恆取「操作對象」非「動作類型」}\;(\text{tool-note}\;\checkmark \succ \text{tool-convert}\;\times；\text{frappe-\{app,feature,site\}}\;\checkmark \succ \text{frappe-\{app,build,ops\}}\;\times)\text{——與 core-\{entity\} 同構，包歸屬可從 skill 名文法推導，免查表}$$
$$\text{PublisherPrefixLaw}: \text{多 publisher 匯流時 slug 以}\;\texttt{\{publisher\}-}\;\text{前綴防撞名}\;\text{——僅適用 marketplace 匯流層，本地 skills 開發不加前綴}$$


### VersionLaw 律（版本管理）

$$version = \text{顯式 SemVer}\;(\texttt{plugin.json} + \texttt{PLUGIN.md}\;\text{同步}),\quad \text{禁 commit SHA 隱式版本（對外發布專業度）}$$
$$\text{AutoVersionLaw → VersionLedgerLaw（SSOT＝formula-os-release }\texttt{scripts/fos\_version.py}\text{）}: \text{有實質變更} \to \text{級別}=\max(\text{版本帳本未消化項},\;0.x\text{ 破壞相容 commit}\to Y,\;\texttt{--bump}) \to \begin{cases} \text{預設（修正／細節要求）} & \to Z{+}1 \\ \text{帳本 minor（使用者願景／構想落地＝新能力或行為改變）} & \to Y{+}1,\,Z{=}0 \\ \text{使用者裁決（帳本 verdict=user 或 }\texttt{--bump major}\text{）} & \to X{+}1 \\ \text{新增／移除 skill} & \to \text{只提示「Y 候選」，AI 判斷是否補帳} \\ \text{無異動} & \to \text{version 不變（冪等）} \end{cases}；\;\text{帳本}\;\texttt{.ai-core/plugins/\{slug\}/references/version-ledger.ndjson}\;\text{只追加，發布後追加 release 列消化}；\;X\;\text{永不由 AI 自升}$$


### GitHooksBoundaryLaw 律

> MUST 讀取 `references/git-hooks-boundary.formula.md`（版本分歧/職責分工完整判準）於：涉及 git hooks 佈建或 formula-os-mount／device-setup／formula-os-deploy 三者 hooks 職責邊界判斷時。

$$\text{Formula-OS 不管理 git 層 hooks}（\texttt{core.hooksPath}/\texttt{.git/hooks}/\texttt{hook.*}\;\text{設定式），屬機器佈建範疇；需要時優先 repo 本地，機器級跨 repo 需求才用全域入口；Git} < 2.54 \;\text{鏈式轉呼叫既有入口不得覆蓋，}\geq 2.54\;\text{優先原生}\;\texttt{hook.<name>.command}\;\text{多值 key（本機 2.43，現階段僅鏈式）}$$


### ObservationPeriodLaw 律（Tier3→Tier2 觀察期）

$$\text{觀察期} = tier{=}3 \wedge observe\_started\_at \neq "" \to \text{心跳週期採樣}(\texttt{plugin\_observe.py}) \to \text{append}\;\texttt{.ai-core/plugins/\{slug\}/OBSERVE.jsonl} \to (now - observe\_started\_at) \geq 90d \Rightarrow \text{recommend（不自動轉正，恆人工裁決）}$$
$$\text{零候選律}: \nexists\;\text{候選}(tier{=}3 \wedge observe\_started\_at \neq "") \to \text{靜默跳過，不報錯}$$
$$\text{不可觀測指標排除律}: \text{外部安裝量/下載量/star 數} \notin \text{採樣指標}\quad\text{（KC 單機環境無中心化 telemetry，不得假裝可觀測）}$$
$$\text{採樣維度} = \{\text{plugin-audit B1-B4 結構性快照},\;\text{SecretHygiene/gitleaks},\;\text{維護活躍度}(\text{僅本地可追蹤 repo，餘標 N/A 不計分母})\}$$
$$\text{觸發載體} = \texttt{heartbeat\_gate.py}\;\text{第 6 條 due 判準}\;plugin\_observe\_due() \to \text{歸入既有 dream mode（非新 mode）}$$
## 架構
本檔為 Layer 0 契約，無腳本；被 plugin-create／plugin-update／plugin-audit 載入；ExitGate 腳本與 plugin_observe hook 為機械執行端，config 值取自 `.ai-core/config/.env`。
## 流程
plugin-* 動手前載入本契約 → 依 R_1 驗欄位與目錄 → 發布前走 R_3 Sanitize／ExitGate → 依 R_4／R_5 選 repo 與版本。
## δ(PluginsContract)：Subagent 傳播摘要

$$\delta(\text{PluginsContract}) = \text{Schema}(18\;\text{fields，含 } tier/indexed\_at/observe\_started\_at,\;\text{同質律} + publisher\;\text{命名空間}) + \text{Scope}(4\;\text{類 MECE},\;domain \perp personal = \text{class vs instance}) + \text{DualField}(scope\;\text{必填} + domain\_tag\;\text{單值}) + \text{PrivatePatterns}(\texttt{.ai-core/plugins/private-patterns.md}\;\text{恆不出包}) + \text{Sanitize}(\text{動態清洗無痕}) + \text{ExitGate}(\text{grep} = 0 \to \text{放行} \mid > 0 \to \text{ABORT}) + \text{PersonalIsolation}(\text{公開 marketplace} \not\ni personal,\;\text{安裝} = \text{private repo} \mid \text{local path}) + \text{SkillClassification}(\text{新增} = \text{skill-create Gate} + personal\;\text{恆人審};\;\text{存量回填屬歷史，歸 task}) + \text{Monorepo}(R_{pub}\;\text{monorepo} + R_{priv};\;\text{動態擴充}) + \text{SplitThreshold}(\text{異質} \leq 20\;\text{必拆} \mid \text{同型} \leq 25 \mid \leq 7\;\sim\text{細拆}) + \text{Naming}(\{\text{大類}\}\text{-}\{\text{小類}\} \mid \text{域裸名；操作對象軸；personal=身分裸名禁通用詞；多publisher匯流}\;\texttt{\{publisher\}-}\;\text{前綴防撞名}) + \text{NameResolution}(R_{pub}/R_{priv}\;\text{具體名} \notin \text{contract，config/env 解析}) + \text{Version}(\text{顯式 SemVer})$$
