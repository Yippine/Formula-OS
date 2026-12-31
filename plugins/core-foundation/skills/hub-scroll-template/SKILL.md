---
name: hub-scroll-template
description: "中心卷軸 SCROLL.md 版面（版首兩張表＋item block）；只管版面不管內容。一般卡卷軸見 scroll-template。"
user-invocable: false
persona: fos
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, sessions-contract, scroll-template]
related: [text-to-template, hub-plain-template, hub-scroll-ledger, scroll-ledger, text-to-readable]
type: template
context-cost: light
iteration: converge
scope: core
---

# hub-scroll-template（中心卷軸 `SCROLL.md`）

## 定義
| 項 | 內容 |
|---|---|
| 對象 | 中心 ACS（`SESSION.md` 的 `hub:` 為真，含 `hub_temp`）的 `SCROLL.md` |
| 讀者 | 使用者（在編輯器裡讀＋逐塊回覆；時間很少、同時看很多卡） |
| 定位 | 版面：版首（兩張表）＋item block |
| 目標 | 每塊可獨立回覆、指標不斷；一眼看到各卡進度 |
| 產生 | 卷軸引擎（`session_views.py scroll hub {中心}`＝聚合；`scroll render|rebuild {中心 ACS}`；`render: script`，不經模型） |

**只管版面，不管內容**（幾個 item block、卡片進度表裡寫什麼都不歸本檔）。

## 架構
契約：templates-contract、sessions-contract、scroll-template｜連線：text-to-template、hub-plain-template、hub-scroll-ledger、scroll-ledger、text-to-readable

## 骨架
```skeleton
# 各卡最新進度            ← 第一個非空行，前面不得有任何文字

## 精力（小時）
{表}

## 卡片
{表}

---

[{acs} | {turn} | {item}](/{plain 路徑}#L{行})   ← item pointer

{item content：該單位 plain 區塊，經 readable 排版}

---
（重複 item block）
```

塊內行首符號（你加的行）：`?`＝提問（下方 qmark 形態）、`@`＝稍後再看、`%`（全形 `％`）＝此 item 已過期（等同寫「已過期」，送出照已過期回覆轉回子卡；ExpireMark）。重複的塊只留一塊顯示，其餘帳本記「已重複」，和已送出／已過期一樣保留期滿移出帳本（DupExpire）。

「?」提問塊：形態與一般卡相同，正本＝`scroll-template`〈骨架〉；中心差別只有同 turn 內排在結構類之前（hub-plain-template〈自由格式〉）。

## 中心專屬區塊（引擎行為，版面須容納）
- **待補 plain 指標**（NeedPlainLaw，`hub_need_plain.py`）：子卡該輪沒有白話檔 → 中心不貼 ai 原文，只放一行「⏳ 待補 plain」整輪指標並請子卡討論端補；補好後下次彙整自動換成正式單位。
- **中心直答置頂（預設關）**（FreshChatPin，`hub_fresh_chat.py`）：對話直出預設不置頂；環境變數 `AI_CORE_HUB_CHAT_PIN_S`＝秒數才讓最新一則直答上卷軸置頂該時長。
- **單位排序**（ThreeTier）：順序正本＝`sessions-contract/references/scroll-query-invariants.md`〈顯示與寫盤細則〉；版面除護欄外無其他分區（待裁不另置頂、新到不置頂）。

## 首頁檔與搜尋檔（`SCROLL-HOME.md`、`SCROLL-SEARCH.md`）
由 `hub_ledgers.py {中心} home｜find` 產生（規則＝`hub-scroll-ledger`〈首頁〉），不套上面的版首兩表，也不歸本模板的 `rules` 檢查（故圍欄不標 skeleton）；兩檔塊格式相同：

```text
# 首頁

> 12/29 09:48:31 更新，帳上待看 N 項，缺白話 M 項。

---

## {acs}｜[{item id}](/{TASKLIST 路徑})｜{類別}：{標題}

- **背景**：…

- **現況**：…

- **建議**：…
```

搜尋檔用「# 搜尋：{關鍵字}」，頂端列命中數或零命中建議。完成項用背景／問題／結果。塊間用 `---` 分隔，最後一塊直接到檔尾。
更新時間是這一版的識別，留著才分得出你看的是哪一版；刪了字照送，但不推進狀態。寫在 `---` 與標題之間的字給下面那塊。第一塊前的字給中心，檔尾的字給最後一塊。整塊消失會補回，截斷不算看過。

| 寫法 | 用途 |
|---|---|
| 字 | 回覆 |
| 閱或只留標題 | 看過，也收起提問 |
| `?` | 看不懂或提問。標題後首行單寫留全文，段前單寫留下一段，接原句或直接加在原句前留該句，接自己的問題留全文。下方列「您問」和「回答」 |
| `@` | 稍後再看，可接時間或理由 |
| `%` | 過期不處理 |

## 規則
1. 版首前出現的文字一律視為**使用者回覆**，由 `/session-reply` 收走；引擎不再產生或保留任何版首前的 AI 文字（中心 SCROLL 前面有字＝重產時保留了使用者寫在最上方的回覆草稿）。
2. 兩表之間只允許表格與 `##` 標題；`---` 之後每個區塊首行＝item pointer `[{acs} | {turn} | {item}](…)`。
3. 單位標頭新舊並存：同 `scroll-template` 規則 3（`scroll_model.match_head` 雙認）；版首白名單（`LEAD_RE`）不新增行型。
4. `post: [readable]`：item content 由 `templates-contract/scripts/reflow.py` 排版，只換行、不改字。重產入口＝`/session-scroll-update {中心 ACS} render|rebuild`；單位狀態（顯示／隱藏／置頂）歸 `hub-scroll-ledger`＋`scroll unit`。
5. 卷軸操作對使用者一律用「已閱讀／已展開／已隱藏」（ScrollWordLaw）。

## 機械規則（＝`template.yaml`）
- `head_re: ^# 各卡最新進度$`；`when: {hub: true}`，與 `scroll-template`（`when: {hub: false}`）同 glob 互斥（UniquenessLaw）。

## 反例
- ✗ 中心卷軸第一行是「好的，以下是……」（版首前有 AI 文字）
- ✗ item block 首行沒有指標，使用者無法單塊回覆
- ✗ 子卡沒白話卻把 ai 原文整段貼上中心卷軸（應只放「⏳ 待補 plain」指標）

## 流程
### 自檢

隨便剪下一個 item block，單看它能不能知道「這塊來自哪張卡、哪一輪、哪一項」並直接回覆？版首兩張表是否在第一個非空行之後？

$$\delta(\text{hub-scroll-template})=\text{版首（兩表）}\oplus\Sigma(\text{pointer}+\text{content})\oplus\{\text{待補 plain 指標},\text{直答置頂（預設關）}\}\to\text{readable}；\;\perp\text{內容}$$
