---
name: frappe-contract
description: "Frappe 生態憲法：App存在/版本/核心保護/前綴/Fixtures/承接/分層＋上架律＋掛格表＋所有權律。Auto-loaded by frappe-*。"
layer: 0
type: contract
context-cost: light
user-invocable: false
disable-model-invocation: true
dedup: session_singleton
blocked-by: []
blocks: []
references: [references/marketplace-law.md, references/ss-mount-table.md]
related: [system-sphere-contract, frappe-app-audit]
scope: domain
domain_tag: frappe
---

# Frappe Contract（Frappe 生態憲法）

## 定義
$$\text{FrappeContract} = L_1(\text{App存在律}) + L_2(\text{版本一律}) + L_3(\text{核心保護律}) + L_4(\text{前綴律}) + L_5(\text{Fixtures律}) + L_6(\text{承接律}) + L_7(\text{Skills分層律}) + L_8(\text{Docker律}) + L_9(\text{MCP查詢律}) + L_{10}(\text{備份還原律}) + L_{11}(\text{上架律}) + L_{12}(\text{系統球掛格律}) + L_{13}(\text{所有權律})$$

## 規則
### L1：App 存在律
$$\text{FrappeApp} = \text{Git Repo} \times \{hooks.py,\; fixtures/,\; pyproject.toml\}$$

$$\text{安裝律}: \text{bench get-app} \xrightarrow{\text{唯一入口}} \text{site install-app} \to \text{bench migrate}$$

$$\sim\text{Git} \vee \sim\text{hooks.py} \to \text{App 不符合承接條件，禁止進入共用伺服器}$$

### L2：版本一律
$$\text{VersionLock}: \forall app_i \in \text{Team} \to \text{Frappe主版本}(app_i) = \text{Frappe主版本}(app_j)$$

$$\texttt{image:latest} \to \text{FORBIDDEN};\quad \text{必須鎖定 tag}（\text{如 } v16.x.x）$$

$$\text{版本分歧} \to \text{bench migrate 不可預期；禁止跨主版本混裝}$$

### L3：核心保護律
$$\forall f \in \{apps/frappe/\ldots,\; apps/erpnext/\ldots\} \to \text{READONLY};\quad \text{修改} = \text{ABORT}$$

$$\text{客製化路徑}: \text{自有 App.hooks.py} \times \{\text{指名 }doc\_events,\; extend\_doctype\_class\}；\;override\_\ast\;\text{只限自家方法與自家 DocType}；\;\text{框架或他 App 之方法／DocType} \to \text{FORBIDDEN}$$

$$\text{NoLastWins}: \{override\_whitelisted\_methods,\;override\_doctype\_class\}\;\text{取最後安裝者（}overrides[-1]\text{）} \Rightarrow \text{多 App 同 bench 必衝突} \to \text{改 }extend\_doctype\_class（\text{MRO 疊加}）；\;doc\_events[\texttt{"*"}] \vee \texttt{before\_request}\text{ 型 monkeypatch} \to \text{FORBIDDEN}$$

$$\text{保留 key 禁覆寫}: \{\texttt{frappe.apps.get\_apps}\} \cup \text{全域入口（}home\_page,\;app\_home,\;boot\_session\text{ 改他 App 圖示）} \to \text{FORBIDDEN}（\text{上架 App 見 }L_{11}\text{；單機部署須於 hooks 註明理由}）$$

### L4：前綴律
$$\text{DocType 名稱}: \text{App 功能前綴} + \text{語意名};\quad \text{禁止全域通用詞（如 Project、Task）}$$

$$\text{Custom Field fieldname}: \{app\_prefix\}\_{name};\quad \text{前綴} = \text{App 簡碼（如 mc\_, sm\_）}$$

$$\text{命名衝突} \xrightarrow{\text{中央伺服器}} \text{資料庫衝突} \to \text{bench migrate 爆炸}$$

### L5：Fixtures 律

$$\text{UI設定（Custom Field / Property Setter / Workflow）} \not\in \text{Git};\quad \text{必須}: hooks.py[\text{fixtures}] \to \text{bench export-fixtures} \to \text{Git}$$

$$\sim\text{fixtures export} \to \text{他人 bench migrate 後 UI 設定消失；禁止在新環境手動重建}$$

$$\text{ForceOverwrite}: \text{fixtures 每次 migrate 以 }force{=}True\text{ 匯入（覆寫 DB）} \Rightarrow \text{上架 App}: \{Role,\;Workspace,\;Desktop\,Icon,\;Page,\;\text{原生 Single}\} \notin fixtures；\;Role \to \text{after\_install}\cup\text{after\_migrate 冪等只補缺}；\;Workspace／Desktop\,Icon／Page \to \text{標準檔}；\;Custom\,Field \to \texttt{create\_custom\_fields}(module{=}\text{自家}) \succ \text{fixtures（帶 filter）}$$

### L6：承接律

$$\text{Handover}(app) = \texttt{bench get-app \{url\}} \to \texttt{install-app} \to \texttt{bench migrate} \to \text{完整復現}$$

$$\text{承接條件}_{min} = L_1(\text{Git存在}) \wedge L_4(\text{命名前綴}) \wedge L_5(\text{fixtures進Git}) \wedge L_2(\text{版本一致})$$

$$\sim\text{承接條件}_{min} \to \text{承接失敗，技術孤島}$$

### L7：Skills 分層律

$$\text{本律與 ai-core-contract §四 類比相容（非嚴格等同）}: \begin{cases} L_0 / L_5 & \to \text{嚴格對應 ai-core-contract（contract / 轉換型）} \\ L_1 / L_2 / L_3 & \to \text{依 frappe 實體複雜度類比 ai-core L1/L2/L3 精神} \\ L_4 & \to \text{保留（對應元管理層），frappe 目前無此類 skill} \end{cases}$$

$$\text{FrappeSkillLayer} = \begin{cases}
\text{Layer 0} & \to \texttt{frappe-contract}（本憲法）\\
\text{Layer 1} & \to \{bench,\; site,\; doctype,\; custom\text{-}field,\; hook,\; fixture,\; workflow,\; report,\; script,\; print\text{-}format,\; permission\}\text{-CRUD} \\
\text{Layer 2} & \to app\text{-CRUD}（app = \text{Frappe 唯一複雜生命週期實體，類比 ai-core project}）\\
\text{Layer 3} & \to \text{工具型操作}（\text{type:tool，多步驟/跨實體/分析計劃書/跨 App 互動，無直接 CRUD 語義}）\\
\text{Layer 4} & \to \emptyset \text{（保留；frappe 目前無元管理類 skill）}\\
\text{Layer 5} & \to \text{格式轉換}（\text{frappe-to/from-*，類比 ai-core note-to/from-*}）
\end{cases}$$

$$\text{L1 實體集（MECE）} = \{bench,\; site,\; doctype,\; custom\text{-}field,\; hook,\; fixture,\; workflow,\; report,\; script,\; print\text{-}format,\; permission,\; page\}$$

$$\text{L3 判定準則}: skill \in L_3 \iff \neg\text{CRUD}(skill) \wedge \text{multi-step}(skill) \vee \text{cross-entity}(skill)$$

$$\text{命名律}: \begin{cases}
\{frappe\text{-}entity\}\text{-}\{crud\} & \to L_1 \mid L_2 \text{（視實體複雜度）} \\
frappe\text{[-\{subject\}]-}\{op\} & \to L_3,\; \text{type:tool} \quad \text{（subject = 實體 | 主題概念，可選）} \\
frappe\text{[-\{entity\}]-to/from-}* & \to L_5,\; \text{type: conversion}
\end{cases}$$

$$\text{Audit-Layer律（繼承 ai-core-contract）}: \{entity\}\text{-audit} \to layer = layer(\text{被審計實體})$$

$$\text{type律（SSOT: skills-contract）}: \begin{cases} L_1 / L_2\text{（CRUD）} & \to \text{type: crud} \\ L_1 / L_2\text{（audit）} & \to \text{type: tool} \\ L_3 & \to \text{type: tool} \\ L_5 & \to \text{type: conversion} \end{cases}$$

$$\text{新增 frappe-* skill（依序判）}: \text{L1 實體集 CRUD} \to L_1 ；\;\text{app 實體操作} \to L_2,\;\text{type:crud}（deploy/audit \to \text{type:tool}）；\;\text{多步驟/跨實體/分析/跨 App} \to L_3 ；\;\text{格式轉換} \to L_5 ；\;\text{皆否} \to \text{回 frappe-contract 討論分類}（type\;\text{依 type律}）$$

### L8：Docker 律（Docker 部署環境）

$$\text{Docker律}: \text{env} = \text{frappe-docker}(\text{make 指令}) \Rightarrow \text{volume 持久律} + \text{clean/demo 破壞律}$$

$$\text{make 指令} \times \text{資料影響} = \begin{cases}
make\;down \mid make\;up & \to \text{volume 保留} \to \text{MariaDB 資料安全} \\
make\;clean & \to \text{volume 刪除} \to \text{MariaDB 全滅} + \text{bench backup 若在 volume 內同滅} \\
make\;demo & \to \text{volume 重建} \to \text{舊資料消失，demo 資料覆蓋}
\end{cases}$$

$$\text{ABORT 律}: make\;clean \mid make\;demo \text{ 前} \Rightarrow \text{docker cp 備份至 volume 外};\quad \sim\text{外部備份} \to \text{ABORT}$$

Docker 環境備份外部化（make clean / make demo 前 MUST）：

```bash
# 1. 先執行 bench backup（存至 volume 內 backups/）
bench --site {site} backup

# 2. 複製至宿主機（volume 外的安全路徑）
docker cp {container}:/home/frappe/{bench}/sites/{site}/private/backups/ \
  ./local-backups-$(date +%Y%m%d)/

# 3. 確認備份存在（size > 0）
ls -lh ./local-backups-$(date +%Y%m%d)/
```

> 本律對所有 frappe-* skills 生效（session_singleton auto-load）；個別 skill 遇 make clean/demo 一律引用 L8，不重複警告。

### L9：MCP 查詢律

$$L_9: \forall \text{userQuestion} \Rightarrow \text{verify}(\text{DocType}) \to \text{actual\_query} \to \text{answer};\quad \sim\text{query} \to \text{ABORT}(\text{禁止虛構數字})$$

$$\text{verify}(\text{DocType}) = \begin{cases} \texttt{get\_doctype\_schema(name)} \Rightarrow 200 & \to \text{確認欄位名後查詢} \\ \texttt{get\_doctype\_schema(name)} \Rightarrow 404 & \to \texttt{get\_doctype\_list()} \to \text{重新確認} \end{cases}$$

### L10：備份還原律（SSOT）

$$L_{10}: \forall\;op \in \{\text{prod deploy},\; \text{migrate},\; \text{app archive},\; make\;clean/demo\} \Rightarrow \text{前置}\;\texttt{bench backup} \to \text{外部化}(L_8) \to \text{驗證}(\text{size}>0)$$

$$\text{還原路徑}: \texttt{bench --site \{site\} restore \{backup.sql.gz\}} \to \texttt{migrate} \to \text{驗證關鍵 DocType 計數}$$

> 本律為 deploy / migrate / archive 各 skill 備份條款的唯一 SSOT；各 skill 引用本律，不得自定義備份流程。

### L11：上架律 MarketplaceLaw（SSOT）

$$L_{11}: \text{scope} = \{app \mid \exists\;\texttt{\{app\}/marketplace.json}\} \Rightarrow \bigwedge_{j} M_j = \text{Pass}；\;\neg\exists\;manifest \to M_j\;\text{僅 Warn（內部 App 不擋）}$$

$$M = \{M_1\,\neg get\_apps\text{ 覆寫},\;M_2\,\text{icon 僅 }add\_to\_apps\_screen.has\_permission,\;M_{3a}\,\text{fixtures 必 filter},\;M_{3b}\,\neg\text{原生 Workspace/Desktop Icon},\;M_4\,\neg home\_page/app\_home/boot\text{ 覆寫}/\text{無閘登入導流},\;M_5\,vendor\text{ 欄＋User Permission},\;M_6\,\text{殼型管理 API（per-vendor 認證）},\;M_7\,entry\_role\text{＋角色前綴},\;M_8\,v16\text{ 有界＋}required\_apps,\;M_9\,\text{機構常數→Settings}\}$$

$$M^{+} = \{M_{10}\,\text{ReadOnlyBoot}（boot\_session/extend\_bootinfo/on\_session\_creation/on\_login\;\neg\text{寫 DB}）,\;M_{11}\,\text{NoLastWins}（L_3）,\;M_{12}\,\neg doc\_events[\texttt{"*"}] \wedge \neg User\text{ 事件寫權限},\;M_{13}\,\text{install/migrate}\;\neg\text{建 User}/\text{Has Role}/\text{全站 Single}/\text{Administrator}（L_{13}）,\;M_{14}\,\text{ForceOverwrite 禁入 fixtures 集}（L_5）,\;M_{15}\,\text{一張 apps 卡}\wedge\text{自家 Workspace/Desktop Icon 帶 roles}\}$$

$$P = \{P_1\,\text{press code\_quality（override\_* / doc\_events[\texttt{"*"}]，恆 Warn）},\;P_2\,\text{press semgrep 多租戶（模組層讀站台狀態、}\texttt{frappe.cache.get/set}\text{，blocking）}\}$$

$$\text{Listable}(app) \iff L_{1..6}=\text{Pass} \wedge M_{1..15}=\text{Pass} \wedge P_2=\text{Pass} \wedge \text{IntegrationTest}=\text{Pass}$$

> 逐項判準、manifest 欄位（`entry_role`）、單機部署例外、候選待驗證項：`references/marketplace-law.md`；機械檢查＝`frappe-app-audit` Step 8（`scripts/marketplace_audit.py`）。

### L12：系統球掛格律 SSMountLaw

$$L_{12}: \forall\,s \in \texttt{frappe-*} \mapsto \sigma(p,c)\;\text{唯一主格}（\text{system-sphere-contract §五 特化件掛格}）；\;\text{SS-navigate 落格}\ni\text{frappe 技術棧} \to \text{查掛格表} \to \text{Dispatch}(s)$$

$$\text{入口律}: \text{frappe 專案改動} \to \texttt{frappe-app-audit}（\text{唯一入口}）\to \text{FAIL 項} \xrightarrow{\text{掛格表 §2}} \text{修復 skill} \to \texttt{frappe-test-run} \to \text{回 audit}；\;\text{同項 3 輪不過} \to \text{轉人工}$$

$$\text{表無對應} = \text{缺格（需求驅動補，非缺陷）}；\;\text{新增／改名／封存 frappe-* skill} \Rightarrow \text{同步更新掛格表與 checks.yaml}$$

$$\text{FixClass}: \text{checks.yaml 每項 }fix\_class \in \{safe\;(\text{RepairLoop 可自動修}),\;needs\text{-}review\;(\text{修前人確認})\}；\;\text{安全 S 項恆 needs-review}$$

$$\text{退場律}: \text{stack\_usage 連 6 個月 0 次正式調用} \wedge \neg\text{被 checks.yaml 引用} \to \text{候選封存（archive}\neq\text{delete，交使用者確認）}；\;\text{被引用者不得退場}$$

> StackPack 四檔（system-sphere-contract §五 StackPackLaw 的 frappe 實例）：`references/stack.yaml`（偵測＋入口＋遙測）、`references/checks.yaml`（check→fix 機器可讀 SSOT）、`references/ss-mount-table.md`（§1 skill→格、§2 為 checks.yaml 人類視圖、§3 缺格）、`references/marketplace-law.md`。

### L13：所有權律 OwnershipLaw

$$L_{13}: \text{App 寫入範圍} \subseteq \{\text{自家 DocType},\;\text{自家前綴 Role（}\{slug\}\text{: ）／Custom Field（}\{prefix\}\_\text{）／Workspace／Desktop Icon}\}；\;\text{其餘一律唯讀}$$

$$\text{PlatformOwned} = \{\text{System／Website／Navbar／Portal Settings},\;home\_page,\;default\_app,\;\text{Administrator},\;\text{User／Has Role（帳號與授權）}\} \to \text{歸平台（站台開設／開通流程）}；\;\text{App 需要種子帳號} \to \text{交清單由平台 API 建}$$

$$\text{App 側四守則}: \text{只動自家資料}(L_{13}) \wedge \text{boot/session 只讀}(M_{10}) \wedge \neg\text{last-wins 覆寫}(L_3) \wedge \text{fixtures 只匯自家}(L_5)；\;\text{上架 App 違反} \to \text{FATAL}（L_{11}\;M_{11..14}）；\;\text{單機部署} \to \text{旁註理由，audit 記 Warn}$$

> 候選（待驗證台實測，**非定律**）：平台閘改以 Desktop Icon／Workspace `roles` 子表＋`User.default_app` 取代 monkeypatch；入場角色命名 `{slug}: Access`（現行平台為 `Mkt: {app}`）。細節見 `references/marketplace-law.md` §5。

$$\delta(\text{frappe-contract}) = L_1(\text{App=Git+hooks+fixtures}) + L_2(\text{版本一律=no:latest}) + L_3(\text{核心只讀；override 限自家，跨 App 用 extend\_doctype\_class}) + L_4(\text{前綴律}) + L_5(\text{fixtures→Git；上架 App 禁 Role/Workspace/Desktop Icon/Page/原生 Single}) + L_6(\text{get-app+migrate=承接}) + L_7(\text{SkillLayer: L0/L1/L2/L3/L4保留/L5轉換}) + L_8(\text{Docker: volume保留/clean全滅/demo重置/ABORT律}) + L_9(\text{MCP: verify→query→answer,}\;\sim\text{query→ABORT}) + L_{10}(\text{備份SSOT: 前置backup→外部化→驗證；deploy/migrate/archive 引用不自定義}) + L_{11}(\text{上架: manifest 宣告者強制 }M_{1..15}+P_2\text{，否則 Warn}) + L_{12}(\text{掛格: skill}\mapsto\sigma(p,c)\text{；audit 唯一入口→FAIL 查 checks.yaml 派修復（safe 自動／needs-review 人確認）；6 月 0 調用且未被引用→候選封存}) + L_{13}(\text{所有權: 只寫自家；全站設定／帳號歸平台})$$

## 架構
references：`checks.yaml`、`marketplace-law.md`、`ss-mount-table.md`、`stack.yaml`｜契約：references/marketplace-law.md、references/ss-mount-table.md｜連線：system-sphere-contract、frappe-app-audit

## 流程
憲法型（無執行步驟）：由各 skill 的 Step 引用本檔條文；審計走對應 audit skill。
