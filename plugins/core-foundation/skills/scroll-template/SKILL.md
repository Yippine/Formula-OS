---
name: scroll-template
description: "一般卡 ACS 卷軸 SCROLL.md 版面（item block 串）；只管版面不管內容。中心卷軸見 hub-scroll-template。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, sessions-contract]
related: [text-to-template, hub-scroll-template, plain-template, scroll-ledger, text-to-readable]
type: template
context-cost: light
iteration: converge
scope: core
---

# scroll-template（一般卡卷軸 `SCROLL.md`）
## 定義
> 只管一般卡；中心卷軸（版首兩張表＋item block）在 `hub-scroll-template`。

| 項 | 內容 |
|---|---|
| 對象 | 一般 ACS（`SESSION.md` 無 `hub:` 或為假）的 `.ai-core/sessions/*/SCROLL.md` |
| 讀者 | 使用者（在編輯器裡讀＋逐塊回覆） |
| 定位 | 版面：一串 item block（沒有版首） |
| 目標 | 每塊可獨立回覆、指標不斷 |
| 產生 | 卷軸引擎（`session_views.py scroll render|rebuild`，`render: script`，不經模型）；帳本＝`scroll-ledger` |

**只管版面，不管內容**：不管有幾個 item block，也不管卡片進度表格裡面的實質內容。
## 架構
連線：templates-contract、sessions-contract。
## 流程
## 骨架

```skeleton
[{acs} | {turn} | {item}](/{plain 路徑}#L{行})   ← item pointer

{item content：該單位 plain 區塊，經 readable 排版}

---
（重複 item block）
```

「?」提問塊（自由格式 `qmark`，hub-plain-template〈自由格式〉；中心與一般卡同一形態）：

```
[{acs} | {turn} | {item}](…)

? {你的提問}            ← ? 片段整段保留（``` 圍欄算同一段）
{你留下的 AI 原文}

答：

{答案}
```

送出後腳本自動排成此形態：已逐字送出的夾帶回覆清掉、`答：` 接在塊尾、同一單位不另起；對話直出（`chat`）被浮出時本文只一行指標。
## 規則
1. 第一個 item block 前出現的文字一律視為**使用者總回覆**，由 `/session-reply` 收走；引擎不產生任何區塊前的 AI 文字。
2. `---` 之後每個區塊首行＝item pointer `[{acs} | {turn} | {item}](…)`。
3. 單位標頭新舊三式並存：新 `[{acs} | {turn} | {item}](…)`、前一版 uid 行＋路徑行、舊 `` `uid` ｜ [`路徑`](…) ``。舊檔不批次改寫，下一次 render／rebuild 自然換新。
4. `post: [readable]`：item content 由 `templates-contract/scripts/reflow.py`（text-to-readable 同一套純函式；卷軸引擎以 LocateStub 載入）排版，只換行、不改字。重產入口＝`/session-scroll-update {acs} render|rebuild`。
5. 被中心接管時本卷軸照 `scroll-ledger` 接管交接規格處理（現行：子卡照寫、中心讀聚合）。
6. 卷軸操作對使用者一律用「已閱讀／已展開／已隱藏」（ScrollWordLaw）。

## 機械規則（＝`template.yaml`）

- `when: {hub: false}`（與 `hub-scroll-template` 同 glob 互斥）；新舊三式標頭由 `scroll_model.match_head` 雙認，`tests/test_scroll_real_regress.py` 對全部真卷軸守住；不設逐區塊首行 regex（plain 本文自帶 `---` 與使用者總回覆，必誤報）。

## 反例

- ✗ 一般卡卷軸出現中心版首（`# 各卡最新進度`）
- ✗ item block 首行沒有指標，使用者無法單塊回覆

## 自檢

隨便剪下一個 item block，單看它能不能知道「這塊來自哪張卡、哪一輪、哪一項」並直接回覆？

$$\delta(\text{scroll-template})=\Sigma(\text{pointer}+\text{content})\to\text{readable}；\;\perp\text{內容}；\;\text{中心版}\to\texttt{hub-scroll-template}$$
