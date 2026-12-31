---
name: plugin-audit
description: "語意層地區/語言假設＋機敏資訊稽核，補 ExitGate 字面 grep 盲區；含 scope 正確性與 Tier3 收錄前 Stage1 檢查。"
argument-hint: [slug | --all]
user-invocable: true
layer: 4
blocked-by: [plugins-contract]
blocks: []
references: []
related: [plugin-create, plugin-update, skill-audit]
type: tool
context-cost: heavy
disable-model-invocation: false
scope: core
---

# Plugin Audit
## 定義
$$\text{PluginAudit} = \text{ScopeResolve} \to \text{Load}(p) \to \text{AuditChecks} \to \text{Score} \to \text{Report}$$
## 規則
$$R_1:\;\text{稽核語意層地區／語言假設與機敏資訊，補字面 grep 之不足，僅報告不修改}；\;∵\;\text{字面 grep 抓不到語意層假設，稽核不得改動受審物}；\;\text{執行者：自律}$$
## 架構
`scripts/plugin_lint.py`＝結構機械檢查（收錄檔存在、版本與範圍欄、跨包重複收錄；先跑它，B1–B4 語意再人判）；無 hook；讀 PLUGIN.md 與 includes 全內容，輸出報告。

## Step 1: ScopeResolve
$$\text{Scope} = \begin{cases} slug & \to \text{Read}(\texttt{.ai-core/plugins/\{slug\}/PLUGIN.md} + \text{includes 全內容}) \\ \texttt{--all} & \to \text{Glob}(\texttt{.ai-core/plugins/*/PLUGIN.md},\; \overline{archived/}) \end{cases}$$

$$\nexists\;\texttt{PLUGIN.md} \to \text{中止} + \text{提示}\;\texttt{plugin-create}$$

## Step 2: AuditChecks（四維度，語意判讀非字面 grep）
$$\text{AuditChecks}(p) = B_1(\text{LocaleLaw}) \wedge B_2(\text{SensitiveSemanticLaw}) \wedge B_3(\text{ScopeAccuracyLaw}) \wedge B_4(\text{Tier3StageOneLaw})$$

$$B_1(\text{LocaleLaw}): \forall s \in \text{includes}(p),\; \text{語意判讀}(s.\text{content}) \to \nexists\;\text{寫死地區/語言假設}\;(\text{繁中專有慣用語}\mid\text{台灣機構/節慶/曆制}\mid\text{硬編碼真實人名做範例}) \quad \text{（ExitGate PrivatePatterns 逐字比對抓不到的語意變體，如「農曆春節」「健保卡」類隱性在地化）}$$

$$B_2(\text{SensitiveSemanticLaw}): \forall s \in \text{includes}(p),\; \text{語意判讀}(s.\text{content}) \to \nexists\;\text{PrivatePatterns 字面清單外的機敏變體}\;(\text{拼音化人名}\mid\text{縮寫/暱稱指代真實個人}\mid\text{可反推真實路徑/組織的間接線索}) \quad \text{（不重跑字面 grep，ExitGate 已負責；本律專責語意層漏網）}$$

$$B_3(\text{ScopeAccuracyLaw}): \text{判定}(p.\text{scope}) \overset{?}{=} \text{PluginsContract.ScopeLaw 判準表推導值} \quad \text{（依 includes 實際內容重新判讀 class vs instance，核對 frontmatter 宣稱值}）$$

$$B_4(\text{Tier3StageOneLaw})\;\text{（僅第三方候選包適用）}: \text{i17 Stage 1 靜態審} = \text{Schema 完整}(p) \wedge \text{ExitGate}(p) = 0 \wedge \text{SemVer 合法}(p.\text{version}) \wedge \text{NamingLaw}(p.\text{slug}) \wedge \text{PublisherPrefixLaw}(p.\text{publisher} \neq \texttt{yippine})$$

## Step 3: Score
$$\text{Score}(p) = \sum_{i=1}^{4} \text{Pass}(B_i) \in [0,4],\quad \text{Grade}(p) = \begin{cases} 4/4 & \to \text{PASS} \\ B_3\;\text{Fail}\;\text{或}\;\geq 1\;\text{WARN} & \to \text{WARN}\;\text{（可安裝，需人工複核）} \\ B_1 \vee B_2\;\text{命中} & \to \text{FAIL}\;\text{（禁 publish，需先 plugin-update 修正）} \end{cases}$$

## Step 4: Report
```
🔍 Plugin Audit: {slug}  (scope={scope} publisher={publisher})

B1 LocaleLaw          [Pass/WARN/FAIL] {命中檔案:行 + 語意說明}
B2 SensitiveSemantic  [Pass/WARN/FAIL] {命中檔案:行 + 語意說明}
B3 ScopeAccuracy      [Pass/Fail]      {宣稱值 vs 推導值，不符時列理由}
B4 Tier3StageOne       [Pass/Fail/N-A] {僅 publisher≠yippine 時檢查}

Grade: {PASS/WARN/FAIL}
→ 修正屬 plugin-update 職責，本 skill 不寫檔
```

**--all 模式**：依 Grade 排序，FAIL 優先顯示。

---

## FORBIDDEN（絕對禁止）
- ❌ 修改任何 PLUGIN.md / SKILL.md / plugin.json / marketplace.json（audit 純讀取，修正屬 `plugin-update`）
- ❌ 執行 publish / build / MarketplaceUpsert（本 skill 不觸碰 BuildPipeline）
- ❌ 越權裁定 Tier 晉升（Tier4→3/Tier3→2 恆 user 主觀裁決，見 i25；本 skill 只出 Stage 1 靜態審結果供裁決參考）

---

## δ(plugin-audit)：Subagent 傳播摘要
$$\delta(\text{plugin-audit}) = \text{ScopeResolve}(slug \mid \texttt{--all}) \to \text{Load}(\text{PLUGIN.md} + \text{includes 全內容}) \to \text{AuditChecks}(B_1\text{LocaleLaw 語意}\wedge B_2\text{SensitiveSemantic 語意}\wedge B_3\text{ScopeAccuracy 判準重推}\wedge B_4\text{Tier3StageOne 僅第三方}) \to \text{Score}[0,4] \to \text{Report}(\text{PASS}\mid\text{WARN}\mid\text{FAIL}) \quad \textbf{FORBIDDEN}(\text{不改檔} \wedge \text{不 publish} \wedge \text{不越權 Tier 判定，晉升恆 user 裁決})$$
