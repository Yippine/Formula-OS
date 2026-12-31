---
name: plain-template
description: "一般 ACS 白話（plain）骨架：讀者＝非技術使用者；口語教學式、補技術與經驗壁壘，不受精煉約束。"
user-invocable: false
layer: 5
blocked-by: []
blocks: []
references: [templates-contract, sessions-contract, turn-template]
related: [text-to-template, hub-plain-template]
type: template
context-cost: medium
iteration: eternal
scope: core
---

# plain-template（一般白話，T2）
## 定義
| 項 | 內容 |
|---|---|
| 對象 | 一般 ACS 白話檔 `turns/develop/{n}-ai.plain.md`（含討論端直答、結案回報；中心 ACS 改用 `hub-plain-template`） |
| 讀者 | 不熟現況、沒讀過前幾輪的使用者（DecisionContextLaw） |
| 定位 | 教學式翻譯（Diátaxis explanation）：講「為什麼、有哪些路、為何選這條」 |
| 目標 | 看完能自己複述「之前怎樣、現在怎樣、為什麼這樣選」 |
| 寫入 | `session_views.py plain-write`（注入檔頭與進度行、PlainContentGate；h24 擋手寫） |
## 規則
> **不精煉、不壓字數**：守恆律 T2 ⊇ T1（T1 全部事實＋必要背景）；formula-contract 精煉律、law_lint、T1 行式精煉都**不約束** plain。T1 簡短 ≠ plain 簡短。
## 架構
連線：templates-contract、sessions-contract、turn-template；事故與原話＝`resources/ledgers/cases.ndjson`。
## 流程
## 骨架

```skeleton
{檔頭：plain-write 注入}
{進度行：plain-write 注入}
## 一句話
**{本輪結果，一句}**

## Q{turn}.{i}｜📣 通知：{主題白話}          ← 已完成、已有結果
<!-- t1: Q{i} -->
- **背景**：{之前做過什麼、當初遇到什麼問題、為什麼現在要處理}
- **之前**：{改之前是什麼樣子}
- **結果**：{現在變成什麼樣子；對你有什麼差別}
{需要時：方案比較——有哪幾種做法、選了哪個、為什麼這個比較好（≥3 筆用表格）}

## Q{turn}.{i}｜❓ 問題：{主題白話}          ← 來自 T1 的 ⊢ 問題
- **背景**／**現況**／**建議**

## D{turn}.{k}｜⚠️ 要你決定：{問題，獨立可讀}   ← 來自 T1 的 ⊢ 待裁與 ⊢ 待批（待批也是 D 塊＝待裁類、審核式，D68.5）
- **背景**：…  - **現況**：…（新寫必填，舊塊選填）
- **建議**：{案}（選了會怎樣）
- **備選**：{案}（選了會怎樣）

## T{turn}.{k}｜📌 要你做：{動作}          ← 來自 T1 的 ⊢ 你（只有你能親手做的事；⊢ 待批不放這裡）
- **背景**：…（含期限；不做會怎樣）  - **現況**：…  - **建議**：{具體動作}
- **內容**：{可審內容本身，逐項列}

## 討論端補充（只有查到 T1 有誤、遺漏，或與你已回覆的裁決衝突時；附依據路徑）
```

## 寫法規則（口語、教小學生式）

0. **純進度不成 item**（ProgressOnly）：只有「還在跑／已派／已推播／等回報／已開研究／已轉給誰」或重述你的提問、需求，沒有結果（評估、調研、開發、完工、待裁）也沒有要你動作的段落，整段不寫（不寫成 `## Q｜S｜N` item，也不寫在 item 外：中心卷軸只畫 item，item 外的字看不到）；寫了中心卷軸也判「進度」不顯示。FOS 日常小版本 release／deploy 的完成或卡住（含只因他窗也在開發）同樣不寫；大版本、功能升級、卡在重大問題／臭蟲才寫。結果到了再寫成新的一輪（舊塊自動標已取代）。
1. **結論先講**（BLUF）：第一句先講結果，背景放後面支撐。
2. **技術壁壘**：技術名詞第一次出現 → 先寫名詞，緊接一句白話解釋（＋最多一句比喻）；之後直接用。例：「`plain-write`（把白話存成檔案的小程式）」。禁止以名稱解釋名稱。
3. **經驗壁壘必補**：之前做過什麼 → 當初遇到什麼問題 → 有哪些方案 → 為什麼選這個。T1 沒寫的回原檔或前幾輪補；補不到寫「開發端沒說明」。
4. **口語**：像當面講給人聽；一句只講一件事；段落可以多，不刪事實。
5. **公式轉口語**：可保留原式，但一定加白話旁白；禁止只寫編號／條號代稱。
6. **立場只放在「建議」與「為什麼選這個」**：背景段只講事實。
7. **三種來源同一骨架**（不另立模板）：
   - 開發端 turn 的翻譯（主要來源）；
   - 討論端直答：使用者問、討論端自己就能答的事；純流程句（「已推播 X」）不產檔（DiscussFlowOnly）；
   - 結案回報：別張卡回報的翻譯（一般 ACS 收到 `--callback` 時）。三者只差來源與對話分組（已回覆／已回報）。
8. **保留原有閘**：PlainContentGate ①–⑥、ItemIdLaw（`## Q{turn}.{i}｜`、`## D{turn}.{k}｜`、`## T{turn}.{k}｜` 穩定編號；Q 的 {i}＝T1 同號 Q 行；輪補滿 3 位，例 `## Q081.2｜`，FullIdLaw D083.1，plain-write 自動補）、PointerLaw、SourceLinkLaw、TurnRefLinkGate、md 渲染友善、FullPathInline、AutoDecideMark／RelayMark／HandoffMark 一行標記。
   - 轉寫 T1 的 Q 行時，在塊標題下一行註明原題號，例如第三題寫 `<!-- t1: Q3 -->`。省略其他題、改寫標題或改列待辦時都保留原題號，每題只標一次。沒有原題號的項目不加，也不用 T1 已有的題號。沒標而題號唯一時，中心當作同號那題。重號、重排、註記破損或標了 T1 沒有的題號，plain-write 會擋（`question_map.gate`）。
9. 📣／❓ 標籤是新寫法；沒標籤的舊 plain 照舊有效（`## Q{i}｜` 一律當通知、`**結論**` 當結果）。
10. **每塊自帶內容**（BlockSelfContainedLaw）：中心卷軸逐塊顯示，同份白話的其他塊使用者看不到；Q／D／T 塊寫「上面六項／上述／下列／見下方／以上 N 項」時，被指的內容要在本塊逐項列出（≥2 項或表格，背景／建議欄位行不算）或附內容所在檔連結（太長才附檔，且仍列項目名）；「看 Q5 清單」也不算。plain-write 機械擋（`todo_content.plain_sibling_ref`）。
11. **D／T 塊背景要能單獨裁決**（AtomBlockLaw）：子卡的 D／T 會原樣搬上中心卷軸、使用者一次只看一塊——**背景**寫來龍去脈（從哪來、使用者原話或需求、牽涉規則的白話說明，至少兩句，不只丟編號或檔名），**建議**附理由；中心 plain-write 以 `hub_atom.py` 機械擋。

## 檔頭

每份白話檔最上面 `---` 包起來的資料，給程式和搜尋用；卷軸排版時剝掉，使用者看不到。**由 `plain-write` 自動填，AI 不手寫。**

| 欄位 | 值 | 說明 |
|---|---|---|
| `title` | 本輪一句話結果（≤40 字） | notes 同名欄位 |
| `domain` | work／life／learning／spirit | 取 SESSION.md；缺則省略 |
| `tags` | `["plain", …SESSION.md tags]` | |
| `status` | `published` | 寫完即定稿 |
| `created` | notes-contract `note_now.py` 產生的 ISO 時間 | 禁寫死時區 |
| `kind` | `plain` | |
| `author` | 寫作端 | |
| `audience` | `user` | |
| `source` | 來源 turn 路徑陣列（repo 根相對） | |
| `acs` | ACS id | 檔案模式省略 |

本文第一行＝進度行（plain-claim 的 `progress`，null 省略），再接 `## 一句話`。

## 覆蓋律 CoverLaw
$$\text{CoverLaw}:\forall\,t\in\text{ai turns}:\;|plain(t)|\le1；\;plain(t)\ne\emptyset\Rightarrow\neg\text{重寫}；\;plain(t)=\emptyset\wedge t\in\text{最近 20 輪}\Rightarrow\text{補}；\;t\notin\text{最近 20 輪}\Rightarrow\text{不追}$$
- 「不回溯」＝**不重翻已經有白話的輪**；「回補」＝**補最近 20 輪內還沒有白話的輪**；兩者不衝突。
- FORBIDDEN（IterateNoReviewAsk／ChildAskOnce）：❌ iterate 卡寫「📌 要你做：審…／看…回 OK」（照建議直接做，只報結果；要你做只留親手動作）；❌ 把前 5 輪已列、你沒回的同一件 T／D 換句話重列（沒回＝沉默即同意）。plain-write 機械擋（`todo_content.iterate_check`、`item_dup` ChildAskOnce），SSOT＝`ai-core-contract/references/work-mode.formula.md`。
- 本律是流程律，SSOT＝`sessions-contract/references/plain-flow.formula.md`（Backfill 與「不回溯」兩句皆依本節解讀）。

## 機械規則（＝`template.yaml`）

- `need_all_re`：`## 一句話`；`forbid_re`：HTML 色字（`<span style>`、`<font>`）。
- `need_field`：D 塊必含 `**背景**`、`**建議**`。T 塊內容由 plain-write TodoContentGate 擋（依指示詞判），模板不重複。
- `when: {hub: false}`；`supersedes: [t2-plain]`。

## 反例

- ✗ 「已依 D1654.1 收斂三支 skill。」（只寫編號、沒背景、沒說之前怎樣）
- ✗ 「改用 LocateStub。」（名詞沒解釋；沒說之前怎麼做、為什麼要改）
- ✗ 為了短把 T1 的事實刪掉（違反守恆律）
- ✗ 替影片送審件（極簡 formula def、帳本 review 總表、長版 formula）另產白話檔：送審件本身就是給使用者的唯一格式（videos-contract R7）

## 自檢

念給不懂技術的人聽，他能不能自己講出「之前怎樣、現在怎樣、為什麼這樣選」？
$$\delta(\text{plain-template})=\text{BLUF}\to\text{名詞先出現再解釋}\to\text{經驗脈絡（之前}\to\text{問題}\to\text{方案}\to\text{為何選）}\times\text{守恆 }T2\supseteq T1\times\neg\text{精煉}\times\text{CoverLaw}$$
