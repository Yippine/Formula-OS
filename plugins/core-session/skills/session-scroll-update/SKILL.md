---
name: session-scroll-update
description: 卷軸入口：任一 ACS 重產（render／rebuild）；中心卷軸帳本查藏顯示已閱採用提問推遲置頂刪除，一鍵重排。
argument-hint: "{acs} render|rebuild [--only ID]… [--discard ID]… ｜ {中心} list|hide|show|expand|snooze|top|untop|seen|adopt|ask|set|purge|apply|rules [選擇器…] [--ledger-seen] [--expect N] [--until 字] [--q 原話] [--history] [--apply]"
layer: 1
ledger_type: scroll-units
user-invocable: true
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract]
related: [session-reply, session-hub-discuss, session-hub-develop, scroll-template, hub-scroll-template, scroll-ledger, text-to-readable]
type: crud
context-cost: light
scope: core
---

# Session Scroll Update（卷軸入口：任一 ACS 重產＋中心卷軸帳本）
## 定義
> 單檔屬性律：中心卷軸（`SCROLL.md`／`SCROLL.json`）是中心 ACS 的屬性 → 操作歸 session 實體，比照 `hub-cards-ledger sort`。
> 卷軸上直接寫的手勢（刪塊、`?` 提問、`@` 稍後再看、`%` 已過期（ExpireMark，全形 `％` 同）、`閱`、`已隱藏`）照舊由 `/session-reply` 收；本 skill 是 AI／中心端的明確入口，兩者走同一套狀態帳轉移（`scroll_state`）。
## 規則
$$R_1:\;\text{先 list 查帳本}\to\text{再動手（--apply）；寫入一律經卷軸引擎}；\;∵\;\text{帳本是真相，直改檔會漂移}；\;\text{執行者：自律＋session_views.py}$$
## 架構
連線：sessions-contract。
## 流程
## 執行

```bash
# 第二個參數是 render｜rebuild → 任一 ACS 卷軸重產
python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" scroll render {acs} --apply
python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" scroll rebuild {acs} [--only {id}]… [--discard {id}]… --apply
# 其餘 → 中心卷軸帳本
python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/session_views.py" scroll unit $ARGUMENTS
```

| 卷軸重產（任一 ACS） | 指令 | 效果 |
|---|---|---|
| 接上缺的單位 | `{acs} render` | 只把還沒渲染的單位接到 `SCROLL.md` 尾端（缺檔／清空則依 `SCROLL.json` 整份重產），不動既有文字 |
| 照正本重來 | `{acs} rebuild` | 依 `SCROLL.json` 重產；**你改過的單位原文保留**（記 `SCROLL-edits.ndjson`），只重產沒動過的 |
| 只重產某單位 | `{acs} rebuild --only {id}` | 只重產該單位（id＝`{acs}`｜`{acs}/{turn}`｜`{acs}/{turn}/{item}` 前綴或 `{acs} \| {turn} \| {item}`，可省略 acs 如 `368/Q1`），其餘一字不動 |
| 丟掉某單位的改動 | `{acs} rebuild --discard {id}` | 改過也依正本重產（隱含 rebuild）；原改動仍在 `SCROLL-edits.ndjson` 可取回 |

版面規格＝`scroll-template`（一般卡）／`hub-scroll-template`（中心）；一般卡卷軸帳本＝`scroll-ledger`；每單位閱讀排版＝`templates-contract/scripts/reflow.py`（`post: [readable]`）。

| 操作 | 指令 | 帳本效果（`scroll_state` 轉移表） |
|---|---|---|
| 查 | `list [選擇器] [--state S] [--history]` | 唯讀：state／原因／卷軸行號／appeared（出現次數）／last_seen；`--history` 附逐單位事件 |
| 隱藏 | `hide 選擇器 --apply` | → hidden_user（同卷軸「已隱藏」） |
| 顯示／展開 | `show｜expand 選擇器 --apply` | 解除隱藏＋你指定展開 1 小時（同 `hub --add`）；LocalExpand 只重算點名單位，其餘沿用現文（約 1 秒） |
| 補收 | `scroll collect {中心} {acs} --turn N[-M]… --apply` | 指定卡的指定 turn 直接收成卷軸單位（帳本＋卷軸），不全卷重排；你改過卷軸時回 deferred＋原因 |
| 置頂／撤銷 | `top｜untop 選擇器 --apply` | 你指定展開／撤銷；置頂排單位區最前；已送出／已過期的也叫回 |
| 狀態總表 | `states` | 每個狀態的進入／離開／保留期／對應指令／你的工作流（未看、改過未送、延後、隱藏、等答、已答待閱、已送出、已過期） |
| 稍後再看 | `snooze 選擇器 --until 字 --apply` | → snoozed（同卷軸「@」；字同 @ 寫法，空＝等該卡新 turn） |
| 已閱 | `seen 選擇器 --q 原話 [--expect N] --apply` | 使用者**明說這幾塊看過了**才用：走 `/session-reply` 同一條 consume → sent、塊離開（改過的字照樣當回覆送出）；無原話拒絕；一次超過 5 塊先回清單（`confirm`），核對後帶 `--expect 塊數`；送出後讀回帳本，沒離開的（如等答中）回 `partial`＋`left[]`，不算已清 |
| 採用 | `adopt 選擇器 --q 原話 --apply` | 使用者**授權照建議做**（「照做」「可以」）：只把授權原話記進事件帳，塊留在卷軸上，不算已閱；要動手另走 `/session-send` |
| 提問 | `ask 選擇器 [--q 原話] --apply` | 同 `/session-reply ? {選擇器}`：塊留卷軸 → asked（空 --q＝講白話補背景） |
| 直接轉移 | `set 選擇器 --state S [--why W] [--reopen] --apply` | 照轉移表；送出只走 `seen`／`/session-reply` |
| 刪看過的 | `purge [選擇器] [--ledger-seen] --apply` | SeenPurge（`scroll_purge`）：移出 `SCROLL.json` 正本、本體不留，只留去重鍵（`sent_book` 墓碑＋`SCROLL-sent` 行雜湊，防同一來源 60 輪內被重新收錄）；不寫 writer、不轉回子卡；只刪不在卷軸上的（點名：規則隱藏／你隱藏／稍後再看；`--ledger-seen`＝hub-scroll 總帳已看過的規則隱藏／你隱藏）；可見、已改、等答、已刪未送（留給 `/session-reply` 當已閱）、待批一律不碰；預設乾跑 |
| 一鍵套用 | `apply --apply` | 重排 → 回讀帳本＋卷軸 → 逐單位 ok／mismatch＋開關現值 |
| 開關帳 | `rules` | 本中心卷軸開關現值、預設、帳本來源（中心設定帳記錄 id／來源原話／生效日）；`para` 欄＝換句話提示門檻（OpenOnly 已退場，I50 #65） |

$$\text{DeleteLaw}: \text{刪}=\text{本體移出正本}\wedge\text{只留最小去重鍵（雜湊＋時間，無內容）}；\;\text{送出（}\texttt{/session-reply}\text{、seen）與 purge 同一條；墓碑保留期}=\text{出回溯窗}+7\text{ 天｜固定 30 天後自動刪（scroll\_tomb）}；\;\neg\text{零鍵真刪：來源 ACS 還在，零鍵＝下次彙整又收回來}$$

$$\text{ExitOne}: \text{單位離開帳本}\iff\texttt{scroll\_exit.leave(理由, 執行者, 原話)}；\;\text{AI 代按已閱（seen）必附使用者原話}；\;\text{授權照做}\ne\text{已閱}\Rightarrow\texttt{adopt}；\;\text{舊名 }\texttt{ack}\text{ 已拆，呼叫只回改用說明}；\;∵\;\text{授權當已閱會誤清未看的塊}；\;\text{執行者}=\texttt{scroll\_exit.py}$$

| 自動發生（不必下指令） | 時機 |
|---|---|
| 收錄 | `session_views.py scroll sync {acs}`、中心重排 `scroll hub {中心} --apply`（h3 收工背景） |
| 連結 | 中心副本 ↔ 子卡來源 uid（alias）；卡 ↔ 卷軸路徑＝卡欄 `Scroll` |
| 封存 | 送出＝移出正本留墓碑；整卷隨 `/session-archive` |

`hub-scroll.json`（屬性與案例）的六原子、卷軸手勢與狀態轉移對照＝`hub-scroll-ledger`〈卷軸帳本家族六原子〉。

$$\text{選擇器（LooseSel）}: \{acs\}\;|\;\{acs\}/\{turn\}\;|\;\{acs\}/\{turn\}/\{item\}\;|\;\{acs\}/A\text{-}B；\;\text{分隔}\in\{\texttt{/},\texttt{|}\}，\text{兩旁空格可有可無，可混用}（\texttt{a / 414 | Q1}\equiv\texttt{a/414/Q1}）$$
$$\text{LedgerFirstLaw}: \text{撤／藏／再顯示／已閱／採用／提問／稍後再看／置頂}：\text{先}\;\texttt{list}\;\text{查帳本（state／原因／卷軸行號／事件歷史）}\to\text{動手（--apply）}\to\text{回報只認}\;\texttt{result=ok}\wedge\forall\,\text{unit.ok}；\;\text{否則照}\;\texttt{why}\;\text{處理（exit 2）}；\;\texttt{deferred｜rejected｜partial}\to\text{同輪回讀}\;\texttt{list 選擇器}\;\text{與 SCROLL.md 該單位行號，不符}\to\text{照}\;\texttt{eta\_s／why}\;\text{重下或寫明原因，}\neg\text{寫「已調整」}；\;\texttt{hub --drop}\;\text{只撤你指定展開、不藏塊（沒點到回 missing）}；\;\neg\text{憑 grep 卷軸文字判斷}$$
$$\text{ApplyOneShot}: \text{中心兩端改完帳本（狀態或 hubs 設定）}\to\texttt{apply --apply}\;（\text{重排＋回讀＋逐單位回報一次完成}）；\;\texttt{deferred}=\text{你正在編輯卷軸，停手後下一次寫盤落地}$$
$$\text{UnitEventLog}: \texttt{\{中心 ACS\}/SCROLL-events.ndjson}\;\text{append-only 為真相（轉移／落地／送出／展開，含時間、原因、觸發操作）}；\;\text{appeared}／\text{last\_seen}=\text{推導 view}；\;\text{超過 512KB 或 30 天}\to\text{舊的摺成每單位一列 rollup}$$

卷軸開關各中心一份，放在 `.ai-core/personas/hub-{中心}/ledgers/hub-settings.yaml` 的 `values.scroll`。新址不存在時沿用 `.ai-core/config/hubs/{中心}.json` 的 `scroll`。`scroll_pref` 共用這套讀法。`formgate`、`reply_ref` 缺欄時分別沿用 `SCROLL_FORMGATE`、`AICORE_SCROLL_REPLY_REF`，未設環境變數時預設開、關。

- 改一般開關用 `session_views.py hub-pref add --hub H --key scroll.K --value V --rule 說明 --source "acs:turn 原話" --since 生效日`。`rules` 若列 `no_ledger_record`，用 `hub-pref` 補記來源。
- 切換 `scroll.home.live` 用 `hub_ledgers.py H home-live on|off --apply`，由指令檢查未送出的文字。
- 比較兩份 profile 可執行 `python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/dual_lint.py" --profiles personal work`。可帶 `--json` 或以 `--profile-root` 指定資料根目錄。設定值不同時照常列出並成功結束。

$$\delta(\text{session-scroll-update}) = \texttt{scroll unit \{中心\} op} \to \text{scroll\_state 轉移（單一入口）} \to \text{重排} \to \text{回讀驗證} \to \text{Report(result, units[])}$$
