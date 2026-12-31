# docx-revise 查表（SKILL.md Step 1／Step 3／Step 3b 強引用）

## §Resolve 輸入情境（Step 1）

| 輸入情境 | 行為 | exit |
|---|---|---|
| md，同 stem 無任何 `_v{n}`／`（講義版）_v{n}` | chain `note-to-docx`（帶 `--template`）產 v1 後結束（不套回饋，`--ops`／`--rebase-md` 忽略） | 0 |
| md，有版本 | 跨變體取最大 n 為基底，產 v{n+1}（變體隨 `--template`／基底） | 0 |
| `_v{n}.docx`／`（講義版）_v{n}.docx` | 以該檔為基底產 v{n+1}（目錄已有更新版本→提示但照辦；`--rebase-md` 的 md 由 `--md` 或 docx 屬性回找） | 0 |
| `_final.docx`／`（講義版）_final.docx` | 中止：定稿不可再 revise，說明下一步 | 2 |
| 其他檔名（非 `_v{n}`／`（講義版）_v{n}`） | 中止：說明改名或先 `/note-to-docx` | 2 |
| 同 stem 同一 n 兩變體並存（既有，或輸出的 n+1 在另一變體已存在） | 中止：請人工確認版本鏈 | 2 |
| `--rebase-md` 與 `--ops` 同給／`--rebase-md` 找不到 md | 中止（互斥／以 `--md` 指定） | 2 |
| 路徑不存在／副檔名非 md、docx | 中止：說明下一步 | 2 |
| 有版本但未給 `--ops` 也未給 `--rebase-md` | 中止：先提供回饋（AI 先轉操作清單給使用者看） | 3 |
| cumulative 但無 `--baseline` 且 `v{n}` 無 `diff_baseline` 記錄 | 中止：列出可選版號，請先選定基底 | 3 |
| `--mode iterative` 與 `--baseline` 同給／`--baseline` 版本不存在或 `b>n`／`--ops` cumulative 新基底 `b∉{n, n-1}` | 中止（`--ops` 換基底請改 `--rebase-md`） | 2 |
| 輸出檔（`_v{n+1}`／`（講義版）_v{n+1}`）已存在 | 中止 | 2 |
| 錨點 0／多重命中、未知 op | 中止且**不寫檔**，列出命中處 | 4 |
| 產出後 verify 失敗（含 rebase 的 Reject／Accept 不符、本輪新增為空） | 檔已產出但回報失敗項 | 5 |
| 鏡像目錄有較新且內容不同的同名 v{n}（使用者手改） | 備份來源到 `archived/pre-pull/`，以手改版為基底，列出手改區塊（`--no-pull` 關閉；`--dry-run` 不拉回只提示） | 0 |
| `--rebase-md` 且手改內容未併回 md | 中止且**不寫檔**，列出會被蓋掉的手改（併回 md 後重跑，或改 `--ops`；`--drop-hand-edits` 才放行） | 7 |

## §Ops 操作表（Step 3）

| op | 必填 | 效果 |
|---|---|---|
| `replace` | anchor, text | **逐字比對**（GranularLaw；CJK 逐字、ASCII 逐詞）：相同字保留原 run 樣式不標，只把有差的舊字標刪除（黃＋刪除線）、緊接插入新字標新；夾在兩處變更間 ≤2 字的相同片段併入變更（避免碎標）。相似度 <0.5、無共同片段、切點落在含 tab／換行的 run 內、紫底待填（FillAttentionLaw，見 SKILL.md Step 2b）或 `"granular": false` → 舊片段整段標刪除＋新片段整段標新。`scope:"paragraph"` ＋ `style` ＝整段換（標題層級異動） |
| `replace_image` | path，及 `image`（內文層第 N 張圖，1 起算）或 `anchor`（圖說文字；取錨點段的前一段或後一段圖片，或錨點段本身） | 舊圖段落 run 標刪除＋黃框 `DocxBoxDeleted`（保留到 final 整段移除）；緊接插入新圖段落，run 標新＋藍框 `DocxBoxNew`（含段落層單行距，同 rebase `box_paragraph`），下一版轉綠框 `DocxBoxPrev`；verify 的 Reject＝舊圖、Accept＝新圖。尺寸：預設沿用原圖寬、依新圖比例算高（高 ≤ 直向可用高×0.9，超過等比縮）；`"keep_size": true` 沿用原寬高。圖片序號只算未刪除、非本輪新增、非表格內的圖；只支援單圖段落；相對 path 先找 cwd 再找 ops 檔目錄。圖說文字要改另用 `replace` |
| `insert_after`／`insert_before` | anchor, text | 新段落標新，沿用錨點段落樣式（`style` 可覆寫，`\n` 分多段；`scope:"table"` 插在整個表格外） |
| `delete` | anchor | 片段標刪除；`scope:"paragraph"` 整段標刪除 |
| `delete_row` | anchor（該列任一格文字） | 整列每格標刪除 |
| `insert_row_after`／`insert_row_before` | anchor, cells[] | 複製錨點列格式插新列，各格標新 |
| `cell_slash` | anchor（該格任一文字） | 該儲存格加左上→右下斜線框線（`tl2br`）＝表格「不適用／不填寫」格；框線非文字不產修訂標記（異動清單仍列）。格內待刪文字另以 `delete` 處理 |

共用：`occurrence`（1 起算，多處命中時指定）、`note`（寫入異動清單的回饋對照）、`keep_attention`（replace 專用，見 FillAttentionLaw）、`granular`（replace 專用，預設 true）。

**verify 圖片檢查**：v{n+1} 扣掉本輪 New 圖後的圖片序列（內容雜湊）須等於 v{n}，標記遷移規則同文字；在 Word 手動換圖會報「圖片未標記差異」→ 改用 `replace_image`。

錨點以文字搜尋，可跨 run、可在表格儲存格內；**搜尋範圍＝v{n} 的未刪除文字**（已標刪除或本輪新增的文字不可作錨點，故 ops 依序套用、同一片段不可被兩條 ops 重複作錨點）。

## §Rebase 比對結果 → 處理（Step 3b）

| 比對結果 | 處理 |
|---|---|
| equal | 不標 |
| 新增區塊 | 該段／該列各格 run 標 `DocxRevNew`（藍） |
| 刪除區塊 | 在新文件對應位置插回舊段落（run 標 `DocxRevDeleted` 黃＋刪除線）；舊表格列在「新表格同欄數」時插回該表格列間，否則以「A ｜ B」段落形式插在**新表格之後** |
| replace 且相似（ratio ≥ 0.5，一對一配對） | 段落／表格逐格做詞級 diff（CJK 逐字、ASCII 逐詞，≤2 字相同夾縫併入變更）：刪掉片段以黃刪 run 插回原位、新增片段切出為藍 run；純空白差異忽略 |
| replace 不相似 | 刪舊＋增新 |
| 圖片 | 縮圖相似視同相同；新圖：run 帶 `DocxRevNew`＋**藍色段落外框**；舊圖插回：run 帶 `DocxRevDeleted`＋**黃色段落外框**（舊橫向圖縮到直向可用寬）。外框＝衍生段落樣式 `DocxBox{New｜Prev｜Deleted}__{原樣式}`（辨識靠樣式 ID，不靠色碼）：下一版（ops 或 rebase 之後的 ops）`New→Prev` 時外框轉綠；docx-finalize Clean 刪 `DocxBoxDeleted` 圖片段落、還原其餘外框 |
| 表頭列 | 與其他列同樣參與比對 |
