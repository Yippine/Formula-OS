---
name: session-from-current
description: "零摩擦進場：抓當下 CC session 建/綁 AIC session，預設全量回填歷史對話"
compatibility: "Claude Code only"
argument-hint: "[slug]"
user-invocable: true
layer: 5
blocked-by: [sessions-contract]
blocks: []
references: [session-current]
related: [session-create, session-from-id, session-from-md]
type: conversion
context-cost: medium
scope: core
---

# Session From Current
## 定義
$$\text{SessionFromCurrent} = \text{CurrentResolve}(\text{F1 護欄}) \to \text{Scaffold} \to \text{Bind} \to \text{ForkDetect} \to \text{Backfill} \to \text{Confirm}$$
## 規則
$$R_1:\;\text{以當下 CC session 建／綁 AIC session，全量回填且標 mirror_upto，F1 護欄不過則止}；\;∵\;\text{回填範圍與標記不一致會使鏡像重複或遺漏}；\;\text{執行者：自律}$$
## 架構
無腳本；寫 SESSION.md 與 turns/；關聯 session-from-id、session-link。

> **語意糖衣律**：= create（骨架+綁定）+ 全量回填 的複合。

## Step 1: CurrentResolve（F1 護欄）
$$ccs\text{-}id = \text{PrimaryCheck} \mid \text{FallbackCheck}$$

$$\text{PrimaryCheck} = \text{環境地面真相優先}: \begin{cases}
\texttt{\$CLAUDE\_CODE\_SESSION\_ID}\;\text{（首選，session-current Step 2 即此源）} & \to \text{直接採用（確定值，非推測）} \\
\text{scratchpad 路徑 / transcript 路徑含 session id} & \to \text{採用（次選核驗源）}
\end{cases}$$

$$\text{FallbackCheck} = \operatorname{argmax}_{mtime}(\texttt{*.jsonl}) \quad \text{（僅 env 全缺時；不可靠，多 CC 視窗並存時會誤判）}$$

$$\text{FallbackUsed} \to \text{對話顯式提示}: \texttt{"⚠️ 無法從環境地面真相確認 session id，已 fallback 取最新 mtime：\{ccs-id\}。若目前有多個 CC 視窗並存，請確認此 id 是否正確，或手動指定。"}$$

> 依 sessions-contract §九 BindingLaw PoC 警示：`session-current` 已改以 `$CLAUDE_CODE_SESSION_ID` 為確定源，argmax(mtime) 僅為 env 缺失時之 fallback。本步驟與其同源，直接委派 session-current 即可。

## Step 2: Scaffold
> **設計理由**：本步驟**比照複製** session-create 的 scaffold 邏輯（非委派呼叫）——該步驟過短，複製成本低於跨 skill 呼叫開銷；與全量回填委派 session-from-id 的取捨不同（後者為完整 parse 管線，重複實作成本高）。

$$slug = \text{EnglishKebab}(\text{args 中非 flag 之首項} \mid \text{AI 依當前對話主題生成})\;（\text{session-create MetaGen AcsIdLaw＋IdFormatLaw：}\texttt{\{yyMMdd\}-\{slug\}}，\text{只准 [a-z0-9-]，中文主題意譯成英文，h28 擋}）$$

$$\text{比照 session-create}: \text{IDGen} \to \text{mkdir}(\texttt{turns/develop/}+\texttt{turns/discuss/}) \to \text{Write}(SESSION.md\{develop\_ccs{:}null,\,discuss\_ccs{:}[\,]\} + SESSIONLIST.json,\; turn\_count{:}0)$$

## Step 3: Bind
$$\text{FmUpdate}(SESSION.md,\; claude\_session\_ids = [ccs\text{-}id])$$

$$\text{FmUpdate}(SESSION.md,\; modified = \text{now})$$

## Step 4: ForkDetect
$$\text{ExistingAcs} = \{s \in \text{Glob}(\texttt{.ai-core/sessions/*/SESSION.md}) \mid ccs\text{-}id \in s.claude\_session\_ids,\; s \neq \text{本次新建 session-id}\}$$

$$\exists\;\text{ExistingAcs} \to \text{對話提示（不阻擋）}: \texttt{"此 CCS 已有 ACS \{ids\}，本次另建新檔（fork）；可用 --parent 標血緣"}$$

$$\sim\exists\;\text{ExistingAcs} \to \text{跳過}$$

## Step 5: Backfill
$$\to \text{委派}\;\texttt{session-from-id}(ccs\text{-}id,\; \texttt{--acs}\;\{\text{本次新建 session-id}\}) \quad \text{（全量 JsonlExtract 回填，內部呼叫邏輯，不重複實作）}$$

$$\text{MirrorMark}: \text{回填後}\;\text{FmUpdate}(SESSION.md,\;mirror\_upto = \max\{n\mid\text{回填 turn}\})；\;\text{回填 turn}=\text{原對話 NL}，\neg T1 \to \texttt{template\_lint}\;\text{t1-develop-turn 免檢}（\texttt{formula-contract}\;\text{RefineLaw}）$$

## Step 6: Confirm
Confirm 輸出格式：MUST 遵循 `session-from-md/references/session-confirm-template.md`（欄位定義 + 格式範例），並附加：

```
✅ 已綁定 CC session：{ccs-id}
全量回填：{n} turns

→ 可用 /session-mode on 開啟自動同步
→ 之後要補進度：/session-update（預設補齊缺漏 turn）
```

## 邊界

$$\text{禁}=\{\text{ACS id 含中文或大寫（AcsIdLaw；中文主題只進}\;title\;\text{與卡名，h28 擋）},\;\text{無護欄直接信任}\;\texttt{session-current}\;\operatorname{argmax}_{mtime}\;（∵\;\text{多視窗會誤判，須交叉驗證}）,\;\text{重做 JsonlExtract 全量 parse（一律委派}\;\texttt{session-from-id}）,\;\text{把 binding 當成已開始自動同步（binding 只是狀態，同步仍需每輪顯式呼叫}\;\texttt{session-update}；\;\text{sessions-contract §十三 ModeWindowLaw：SessionMode}=\text{binding}\perp\text{同步事件）},\;\text{偵測到既有 ACS 綁定就阻擋（fork 是合法模型，只提示）}\}$$

$$\delta(\text{session-from-current}) = \text{CurrentResolve}(\text{地面真相優先} \succ \operatorname{argmax}_{mtime}\text{，誤判提示}) \to \text{Scaffold}(\text{比照 session-create}) \to \text{Bind}(claude\_session\_ids{:}[ccs\text{-}id]) \to \text{ForkDetect}(\exists\;\text{既有 ACS} \to \text{提示不阻擋}) \to \text{Backfill}(\text{委派 session-from-id 全量回填}) \to \text{Confirm}$$
