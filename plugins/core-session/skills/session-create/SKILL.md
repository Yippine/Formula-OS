---
name: session-create
description: session-create
desc-omitted: grammar
argument-hint: "[slug] [--parent {session-id}] [--delegate]"
layer: 1
user-invocable: true
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract]
related: [session-from-md, session-from-current, session-from-id, session-read, session-update]
type: crud
context-cost: medium
scope: core
---

# Session Create
## 定義
$$\text{SessionCreate} = \text{CurrentResolve}(\text{F1 護欄}) \to \text{MetaGen} \to \text{PathResolve} \to \text{Scaffold} \to \text{ChildrenWriteback} \to \text{CardOpen} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{新建前先 CurrentResolve（F1 護欄），不誤綁他窗；schema 向後相容}；\;∵\;\text{防綁錯 session 與舊欄位斷裂}；\;\text{執行者：自律＋sessions-contract}$$
## 架構
references：`scaffold-templates.md`；連線：sessions-contract。

## DelegateMode（`--delegate`）

依 `sessions-contract/references/card-task-law.formula.md` φ₀ 分流，先 `card_open.py find`，再 `open --level card --title "標題" --item "待辦" --apply` 取代 Step 1–6，接 Confirm（代建未綁定）。免 task 例外依 φ₁–₂ 走 `acs_create.py --no-task "理由"`；有父卡時兩者都帶 `--parent {acs}`（腳本寫雙向）。
$$\text{NoBindLaw}: claude\_session\_ids{=}[\,]\wedge develop\_ccs{=}null\wedge discuss\_ccs{=}[\,]\;\text{（腳本寫入前後斷言，含本窗 CCS 即拒）}；\;\text{綁定只發生於子卡開發端}\;\texttt{develop-enter}\;\text{Claim}；\;\textbf{禁}\;\text{手寫 SESSION.md}\vee\text{代建後在本窗 session-mode on／session-develop 該 ACS}$$

## Step 1: CurrentResolve（F1 護欄）

$$ccs\text{-}id = \text{PrimaryCheck} \mid \text{FallbackCheck}$$
$$\text{PrimaryCheck} = \text{環境地面真相優先}: \begin{cases}
\texttt{\$CLAUDE\_CODE\_SESSION\_ID}\;\text{（首選，session-current Step 2 即此源）} & \to \text{直接採用（確定值，非推測）} \\
\text{scratchpad 路徑 / transcript 路徑含 session id} & \to \text{採用（次選核驗源）}
\end{cases}$$

$$\text{FallbackCheck} = \operatorname{argmax}_{mtime}(\texttt{*.jsonl}) \quad \text{（僅 env 全缺時；不可靠，多 CC 視窗並存時會誤判）}$$
$$\text{FallbackUsed} \to \text{對話顯式提示}: \texttt{"⚠️ 無法從環境地面真相確認 session id，已 fallback 取最新 mtime：\{ccs-id\}。若目前有多個 CC 視窗並存，請確認此 id 是否正確，或手動指定。"}$$

> 比照 session-from-current Step 1 F1 護欄（同一套地面真相優先邏輯）。

## Step 2: MetaGen

$$\text{session-id} = \texttt{\{yyMMdd\}-\{slug\}}\;（\text{IdFormatLaw，SSOT＝sessions-contract §一；不含 hhmmss，同日撞名加}\;\texttt{-2}、\texttt{-3}）$$
$$slug = \text{EnglishKebab}(\text{args}[0] \mid \text{task 的 slug（帶 --task 時預設沿用，同卡同 slug）} \mid \text{主題}) \in \texttt{[a-z0-9]+(-[a-z0-9]+)*}\;（\leq 40\text{ chars}）；\;\text{主題為中文} \to \text{英文意譯（或拼音）}，\text{中文只進}\;title\;\text{與卡名}$$

> AcsIdLaw：ACS id 永遠英文 kebab-case、絕不含中文；卡名（hub-cards `name`）與 `title` 用中文。args[0] 含中文或大寫 → 先轉英文 kebab 再用。機械擋：h28 AcsIdGuard（新建 `.ai-core/sessions/{id}/` 的 id 不合 IdFormatLaw → exit 2 並給建議）。本 Step 為全部 ACS 建立入口（session-from-current／from-id／from-md）的 IDGen 單一來源。

$$\text{AI 生成（寫入 SESSION.md frontmatter，SSOT）}: \begin{cases}
title & \to \text{15 字以內繁中摘要，反映對話核心主題} \\
tags & \to \text{2–5 個 lowercase-kebab 主題標籤}
\end{cases}$$

> **PersonaTag**：SESSION.md 必填 `persona`＝建卡窗的人格（`python3 "$H/persona_paths.py" current`，`$H` 見檔末〈跨包 hook 定位〉）；與卡歸屬哪個中心不同義，歸屬仍看 hub-cards 卡檔；舊檔缺欄讀成 `fos`。`session-from-*` 沿用本 skill 的 scaffold 範本，不另寫。

$$\text{parent} = \text{--parent arg} \mid \text{使用者指定} \mid null$$
$$\text{claude\_session\_ids} = [ccs\text{-}id] \quad \text{（恆綁當前 CCS，不留空；源＝Step 1 CurrentResolve）}$$

> C₆ BindingSchema：`session_id` 為唯一單值定址鍵；`claude_session_ids` 為 list，容納 N:1 多 CC session 續接同一 AIC session（CQRS Projection N:1 拓樸）。

## Step 3: PathResolve

$$\text{SessionDir} = \texttt{.ai-core/sessions/\{session-id\}/}$$
$$\sim(\text{dir 存在}) \to \texttt{mkdir -p .ai-core/sessions/\{session-id\}/turns/develop/ .ai-core/sessions/\{session-id\}/turns/discuss/}\;\text{（新 ACS 一律 split 版面；TurnsDir 雙相容律，sessions-contract §一）}$$

## Step 4: Scaffold

並行建立三個文件：

> **StrongRef**：What＝SESSION.md 實體 schema 與 SESSIONLIST.json（T1）初始範本／When＝Step 4 Scaffold 建立文件時／**MUST** 讀取 `references/scaffold-templates.md` §Scaffold：SESSION.md 與 SESSIONLIST.json 範本 套用。

> `turns/develop/`、`turns/discuss/`（Step 3 已建）留空，由 session-update AddTurn（依 role 寫 TurnsDir）時填入；`develop_ccs` 由 session-develop 登記、`discuss_ccs` 由 session-discuss 登記（RoleLaw #2 #7），create 恆置 `null`／`[]`，且不把 discuss 側 CCS 放進 `claude_session_ids`。

## Step 5: ChildrenWriteback

$$\exists\; parent \to \begin{cases}
\text{Read}(\texttt{sessions/\{parent\}/SESSION.md}) \\
\text{FmUpdate}(parent/SESSION.md,\; children \mathrel{+}= [\text{new-session-id}]) \\
\text{FmUpdate}(parent/SESSION.md,\; modified = \text{now})
\end{cases}$$

$$\sim(parent) \to \text{跳過}$$

## Step 6: CardOpen（sessions-contract §十八 CardLaw 開卡／綁定補漏）

本窗建好的 ACS 依 CardTaskLaw φ₀ 走 `card_open.py find --acs {session-id}` → `open --level card --acs {session-id} --title "標題"`，已知 task 帶 `--task`。已有他 ACS 不覆蓋，同主題用 `acs_merge.py`。φ₁ 免 task 例外才以 `cards add` 登 ACS。RepoKeyLaw 以 `--repo` 指專案、`--hub` 指中心。

> 先不帶 `--apply` 乾跑確認 patch，再帶 `--apply` 落寫；共編律（最小 patch、寫前比 mtime）與 SecretGate 由 `session_views.py`／h18 機械強制；卡名＝本窗 agent 名稱可解析（`NN | M | 卡 | …`）時取其 Card 欄（使用者常先標好 session name），否則取 title；本窗名稱為 Claude Code 自帶冗長雜亂標題時，AI 依對話主題直接取 4–10 字短名當卡名（或 `session_views.py short-title "{名稱}"`），不照抄（AgentViewsLaw NameHeal）；`A | B` 阻塞語意不由 create 自行判斷。**不再「僅回報 id、不登卡」**。

## Step 7: Confirm

> **StrongRef**：What＝Confirm 輸出範本／When＝Step 7 Confirm 回報時／**MUST** 讀取 `references/scaffold-templates.md` §Confirm 輸出範本 套用。

> **StrongRef**：What＝CardLaw WriteTriggers（開卡／綁定補漏）／When＝建立 ACS 後 CardOpen 時／**MUST** 遵守 `sessions-contract` §十八 CardLaw 並讀 `references/hub-cards.formula.md`。

## 向後相容律（claude_session_id → claude_session_ids 遷移）

$$\text{Read}(SESSION.md): claude\_session\_ids = \begin{cases}
\exists\;\texttt{claude\_session\_ids} & \to \text{直接使用} \\
\exists\;\texttt{claude\_session\_id}\text{（舊 schema，單值）} & \to [\texttt{claude\_session\_id}]\;\text{（讀時正規化為 list，不強制寫回）} \\
\text{皆無} & \to []
\end{cases}$$

> 舊 session 不強制批次遷移；下次 FmUpdate 時 MAY 順手改寫欄位名。

$$\delta(\text{session-create}) = \texttt{--delegate}(\texttt{card\_open.py}：\text{不綁本窗}\wedge\neg\text{手寫} \to \text{CardOpen}) \mid \text{CurrentResolve}(\text{地面真相優先} \succ \operatorname{argmax}_{mtime}\text{，誤判提示}) \to \text{MetaGen}(title \cdot tags \cdot parent \cdot claude\_session\_ids{:}[ccs\text{-}id]) \to \text{PathResolve}(\texttt{turns/develop/}+\texttt{turns/discuss/}) \to \text{Scaffold}(SESSION.md\{develop\_ccs{:}null,\,discuss\_ccs{:}[\,]\} + SESSIONLIST.json(T_1)) \to \text{ChildrenWriteback}(\exists\; parent \to FmUpdate) \to \text{CardOpen}(\texttt{find → open}) \to \text{Confirm}$$

## 跨包 hook 定位（PathLint X3，XpkgLocateLaw §一）

> hooks 在 core-foundation 包，與本 skill 不同包時以 `xpkg.py --kind hooks` 定位（同一 Bash 呼叫先定義 `xpkg`＝XpkgSh v1）：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; H=$(dirname "$(python3 "$(xpkg ai-core-contract scripts/xpkg.py)" --kind hooks aicore_paths.py)") || exit 3`；正文 `$H/X.py` 即該 hook 腳本（KC 平鋪與外掛佈局皆可）。
