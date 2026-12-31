---
name: native-to-memory
description: "遷移 native memory → AI Core；逐條分類（遷移/保留/刪除），危險操作需確認。"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [memory-contract, memory-create]
related: [memory-update, memory-archive, memory-sort]
type: conversion
context-cost: heavy
scope: tool
---
# native-to-memory
## 定義
$$D=\text{整理 native memory：}\text{NativeRead}\to\text{Classify}(\text{Migrate｜Keep｜Delete})\to\text{UserConfirm}\to\texttt{/memory-create}+\text{清理}$$
## 規則
$$R_1:\;\text{AI Core 寫入僅經 }\texttt{/memory-create}\text{，匯入一律帶 persona}；\;∵\;\text{單一寫入口與 PersonaTagLaw}；\;\text{執行者＝memory-create}$$
$$R_2:\;\text{Delete 先更新 MEMORY.md 索引、再 }\texttt{rm}\text{ 實體檔}；\;∵\;\text{避免索引指向不存在的檔案}；\;\text{執行者＝自律}$$
$$R_3:\;\text{執行前必 UserConfirm（}\texttt{--auto}\text{ 才跳過，限排程；用前確保分類邏輯已驗證）}；\;∵\;\text{Delete 為危險操作}；\;\text{執行者＝自律}$$
$$R_4:\;\text{AI Core 已有同主題}\Rightarrow\text{Skip，不重複遷移}；\;∵\;\text{MigrateGuard 讀 index.json 去重}；\;\text{執行者＝自律}$$
$$R_5:\;\text{MEMORY.md}\ge180\text{ 行警戒、}\ge200\text{ 行即截斷，直接讀完整檔清理，不要求使用者手動}；\;∵\;\text{截斷後最新條目對系統不可見}；\;\text{執行者＝自律}$$
## 架構
$$A=\{\texttt{\textasciitilde/.claude/projects/\{key\}/memory/},\ \texttt{memory-create},\ \texttt{persona\_paths.py}\ (\text{hook 腳本}),\ \texttt{index.json}\}；\;\text{無自帶 scripts}$$
## 流程
### 邊界宣告
$$\text{IN} = \underbrace{\text{Read}(\text{native 主檔 + 個別檔})}_{\text{完整掃描}} \to \underbrace{\text{Classify} + \text{Clean}(\text{native})}_{\text{含個別檔，危險操作需確認}} \to \underbrace{\text{Write}(\text{AI Core})}_{\text{僅透過 /memory-create}}$$

$$\text{OUT} = \{\text{AI Core CRUD},\;\text{AI Core 索引重建},\;\text{h5 hook 修改}\} \quad \text{（交給各自對應 skill）}$$
### Step 1: NativeRead
$$\text{NativeRead} = \text{ResolveDir} \to \text{GlobFiles} \to \text{ReadAll}$$

$$\text{ResolveDir} = \$CLAUDE\_PROJECT\_DIR.\text{replace}('/', '-') \to \sim/.claude/projects/\{key\}/memory/$$

> `{key}` 是專案路徑將所有 `/` 換成 `-` 的結果，完全可由環境變數推導，無需使用者介入。
> 例：`{CASTLE_ROOT}` → `-mnt-c-...-{key}`（範例路徑，實際依 `$CLAUDE_PROJECT_DIR` 推導）

$$\text{GlobFiles} = \text{Glob}(\texttt{\{native-dir\}/MEMORY.md}) + \text{Glob}(\texttt{\{native-dir\}/*.md} \setminus \texttt{MEMORY.md})$$

$$\text{ReadAll} = \text{Read}(\text{MEMORY.md 索引}) + \text{Read}(\text{每個個別記憶檔})$$
### Step 2: LineCountCheck（R_5）
$$\text{LineCountCheck} = \text{CountLines}(\text{MEMORY.md}) \to \text{Alert} \to \text{GrowthEstimate}$$

$$\text{Alert} = \begin{cases}
\text{lines} < 180   & \to \text{正常，顯示行數供參考} \\
180 \leq \text{lines} < 200 & \to \text{⚠️ 接近截斷（180+ 行）建議優先清理} \\
\text{lines} \geq 200 & \to \text{🚨 截斷已發生！最新條目已對系統不可見，立即清理；直接告知「截斷已發生，正讀取完整檔案繼續清理」}
\end{cases}$$

$$\text{GrowthEstimate} = \frac{\text{currentLines}}{\Delta t(\text{最舊條目建立至今，天})} \to \text{rate（行/天）} \to \text{NextCleanupEst} = \frac{180 - \text{currentLines}}{\text{rate}}\text{（天）}$$

> 顯示為「預計約 {days} 天後達警戒線（rate 行/天）」，始終以天為單位，無歧義。

### Step 3: ClassifyEach
$$\text{ClassifyEach}(entry) = \begin{cases}
\text{Migrate（遷移）} & importance \geq 3 \wedge (\text{跨 session 決策} \vee \text{洞察} \vee \text{設計原則} \vee \text{里程碑}) \\
\text{Keep（保留）}    & \text{user profile} \vee \text{active feedback} \vee \text{當前 project 狀態摘要} \\
\text{Delete（刪除）}  & \text{AI Core 已有同主題} \vee \text{已過期} \vee \text{無持久化價值}
\end{cases}$$

| 類型 | 典型內容 | 後續動作 |
|------|---------|---------|
| Migrate | 技術決策、重要洞察、設計原則、里程碑 | → `/memory-create` 寫入 AI Core |
| Keep | 使用者身份、偏好、進行中的專案狀態 | 原地保留，不動 |
| Delete | AI Core 已有、已過期、對話前載入無用的細節 | 刪除檔案 + 更新 MEMORY.md |

$$\text{MigrateGuard}(entry)\;(R_4) = \text{讀取 AI Core index.json} \to \begin{cases}
\exists\;\text{同主題 memory} & \to \text{Skip（顯示「已存在，跳過」）} \\
\sim\!\exists & \to \text{加入 Migrate 清單}
\end{cases}$$
### Step 4: PresentList
```
📋 分類結果（共 N 條）

Migrate（遷移至 AI Core）[N 條]：
  - {檔案名} — {摘要} [importance: {n}]

Keep（原地保留）[N 條]：
  - {檔案名} — {摘要}

Delete（刪除）[N 條]：
  - {檔案名} — {摘要} [原因: {已過期/重複/無價值}]

MEMORY.md 目前：{N} 行 ｜ 預計約 {days} 天後達警戒線（{rate} 行/天）
```
### Step 5: UserConfirm（R_3）
$$\text{UserConfirm} = \text{PresentList} \to \text{等待確認} \to \begin{cases}
\text{確認（或 --auto）} & \to \text{Execute} \\
\text{修改分類} & \to \text{重新 PresentList} \\
\text{取消} & \to \text{中止（不執行任何操作）}
\end{cases}$$

### Step 6: Execute
$$\text{Execute} = \text{ExecuteMigrate} \to \text{ExecuteDelete} \quad \text{（Keep 條目不動）}$$

$$\text{ExecuteMigrate} = \forall\; e \in \text{Migrate}:\; \texttt{/memory-create}(e) \to \text{記錄成功/失敗}$$

> **PersonaTag**：匯入的記憶一律帶 `persona`——由執行窗人格推得（`python3 "$H/persona_paths.py" current`；原生記憶內容出自使用者本人原話者＝`ray`）；經 memory-create FrontmatterGen 統一寫入。

$$\text{ExecuteDelete} = \forall\; e \in \text{Delete}: \text{Edit}(\text{MEMORY.md},\;\text{remove entry}) \to \text{Bash}(\texttt{rm }\{e.\text{path}\})$$

### Step 7: Report
$$\text{ShowKeepDetail} = (\text{Migrate} = 0) \wedge (\text{Delete} = 0) \quad \text{（否則 Keep 只顯示數量）}$$

```
✅ native-to-memory 執行完成

Migrate：{N} 條 → AI Core
  ✓ {topic} [importance: {n}]
  ✗ {topic} — 失敗原因（若有）

Delete： {M} 條
  - {檔案名} [原因]

Keep：   {K} 條（不動）{若 Migrate=0 且 Delete=0，列出明細}

MEMORY.md：{before} 行 → {after} 行
預測：預計約 {days} 天後達警戒線（{rate} 行/天）
```

---

$$\delta(\text{native-to-memory}) = \text{ResolveDir}(\$CLAUDE\_PROJECT\_DIR \to \text{key}) \to \text{LineCountCheck}(180/200 + \text{GrowthEst}) \to \text{ClassifyEach}(\text{Migrate}\mid\text{Keep}\mid\text{Delete}) \to \text{UserConfirm}(\texttt{--auto?}) \to \text{Execute}(\texttt{/memory-create} + \text{rm+index}) \to \text{Report}(\text{ShowKeepDetail}=\text{Migrate}=\text{Delete}=0)$$
### 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）
> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
