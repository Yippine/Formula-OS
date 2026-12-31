---
name: item-repeat-score
description: "中心卷軸重複評分：ACS→turn→item 三層篩選（禁全量海比），回 0–100 與重複對象；重複已看不上卷軸、重複未看只留最新。"
argument-hint: "{中心} UID --text-file F"
layer: 1
user-invocable: true
blocked-by: [sessions-contract]
blocks: []
references: [sessions-contract]
related: [hub-scroll-ledger, session-scroll-update]
type: tool
context-cost: light
iteration: eternal
scope: core
---
# item-repeat-score（三層重複）
## 定義
$$\text{Repeat}(x)=\underbrace{\text{同 ACS 的帳列}}_{\text{層 1}}\to\underbrace{turn<x.turn\wedge\text{近 20 輪}}_{\text{層 2}}\to\underbrace{\text{標題同}=100\,|\,\text{行覆蓋}\ge.9=95\,|\,\text{3-gram}\ge.45=100\times\text{重合度}}_{\text{層 3（item\_dup 判準）}}；\;\text{門檻 60（只靠 3-gram 須重合}\ge.6\text{）}$$
## 規則
$$R_1: \text{重複判定三層依序：同 ACS 帳列}\to\text{近 20 輪}\to\text{標題／行覆蓋／3-gram，門檻 60}\;\because\;\text{低成本層先擋，避免高階比對}\;[\text{hub\_score.py}]；\quad R_2: \text{推導類取代只藏未畫塊、已畫塊只加註}\;\because\;\text{去留由使用者決定，可復原}\;[\text{scroll\_visible/scroll\_select}]$$
## 架構 hub_score.py repeat；scroll_select；scroll_visible；scroll_query；item_dup
## 流程
- 比對前去掉類別標籤（只比主題）；卷軸重排時 `scroll_select` 對每個未看候選自動算並記帳（node＝select.repeat）。跨卡同題目前不比（層 1 只看同 ACS），列後置。以下為文字三層分數之外的取代（正本＝所列函式；以下除 PinTwinOne、TwinCenterRep 外均屬推導類，一律依 R₂：未畫的藏、可復原，已畫的不拿下只加註）。
- **AskOnce**：同卡「要你做／待裁」（T／D）換句話重列＝標題同題（數字相同且雙連字 Dice ≥ .55）∨ 同一份交付檔且 Dice ≥ .3 → `scroll_visible._ask_once` 只留最新（`R5:ask_once:{最新}`），寫入端 `item_dup` ChildAskOnce 同一把尺在 plain-write 擋下。**NoticeOnce**（擴到通知類，子卡 Q＝中心 N 同類）：same_ask ∧（較新則明確回指舊輪 `卡 | n`／n-ai 連結 ∨ 同一份交付檔）→ 舊塊 `R5:ask_once:`。
- **NoticeSupersede**：通知／摘要類（Q／S／N）跨輪，同卡更新的交付輪（延續輪、只有認領佔位的輪都不算）→ `scroll_query.notice_superseded` 記 `R2:已取代`；不另擴 AskOnce。
- **SupersedeMark**：NoticeSupersede／AskOnce 取代的舊塊已畫 → 標題下加「⤷ 已被 `{承接輪}` 取代」（`scroll_visible._derived_sup`→`superseded_by`），看得出舊塊、去留仍由你。**名實相符**兩條件皆須：① 承接輪確實帶到該塊（NoticeSupersede 走 `scroll_query.carried`：明確回指／同指令／同標題；AskOnce 走同一件重列）② 承接輪有單位選上或已畫（`scroll_carrier_mark.drop_unseen`）；「同卡有較新輪」只決定退場≠取代，不符→不標、舊塊照留。**MarkKeep**：`scroll_query.mark_superseded` 只清舊版整數註記、保留 v2 字串註記；`⤷ 已被 … 取代` 行列入 `scroll_parse.LAYOUT_SKIP_RE`，不算你的字。
- **PinTwinOne**：你點名展開（show／top／expand）子卡原塊，且其中心轉寫版（來源指標同 acs／輪／項，不要求 N／Q 字母相同）也在卷軸上 → 中心版讓位（`R5:pin_twin:{子卡 uid}`，標「點名版代表」，可復原、不標已過期），同一則只留一份。**TwinCenterRep**：兩份都被點名（整輪 show 同時點中子卡 Q 與中心 N）→ 中心版代表、子卡原塊讓位；僅子卡 top 且中心非 top 才留子卡。兩律在全量重排與 LocalExpand 快路徑同一判定（`hub_expand_fast._fate` 回傳讓位單位）。
```bash
python3 "${CLAUDE_SKILL_DIR}/../sessions-contract/scripts/hub_score.py" {中心} repeat {UID} --text-file {本文檔}
```
$$\delta(\text{item-repeat-score})=\text{ACS}\to\text{turn}\to\text{item}\to(\text{分數},\text{repeat\_of})$$
