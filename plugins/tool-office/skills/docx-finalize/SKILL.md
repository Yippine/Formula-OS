---
name: docx-finalize
description: "docx 定稿：{stem}_v{n}→_final（講義版同；去標記、責任底色、同步 PDF，較新版直接覆蓋）；diff Gate 後回寫 md；覆寫前備份"
argument-hint: "<v{n}.docx|md> [--derive 標籤 [--from-md] [--audience AUD]] [--no-resp-colors] [--no-writeback] [--force] [--md PATH] [--apply] [--allow-attention] [--mirror DIR|off]"
user-invocable: true
layer: 5
type: tool
context-cost: medium
destructive: true
blocked-by: []
blocks: []
references: [skills-contract]
related: [docx-revise, note-to-docx, note-from-docx, docx-checkpoint-create, drive-upload]
scope: tool
entry: note-to-note
---

# Docx Finalize
## 定義
> 命名依 OutputNameLaw（note-io-laws L1）：版型標籤層用括號、迭代層 `_v{n}`／`_final` 接其後；舊式 `_pro_v{n}`／`_pro_final` 僅唯讀相容（解析為講義版，不再產生）。

$$\text{DocxFinalize} = \text{Guard}(\texttt{\_v\{n\}}\mid\texttt{（講義版）\_v\{n\}}) \to \text{Clean}(\texttt{\_final.docx}\mid\texttt{（講義版）\_final.docx}) \to \text{RespColors} \to \text{RoundTrip}(\text{docx}\to\text{md}) \to \text{SourceCheck} \to \text{DiffGate} \xrightarrow{\text{user 確認}} \texttt{--apply}（\text{Backup}\to\text{Overwrite}）$$

## 規則
### FORBIDDEN
以下一律禁止：未讓使用者看過 diff 即 `--apply`；覆寫前不備份；修改或刪除 `_v{n}.docx`／`（講義版）_v{n}.docx`（來源版本須可追溯）；以同版或較舊版覆寫既有 final 而不先確認（`--force`；較新版覆蓋屬 FinalFollowLaw 免確認）；final docx 與 pdf 不同步；final 檔名變體與來源不一致；清除非本 skill 標記的使用者螢光筆或格式；以色碼辨識標記（一律字元樣式）；遺失 md frontmatter；對 SourceCheck 警示靜默放行；對無版本 docx 的 md 直接產 final（先 `/docx-revise`）；隱式觸發（僅使用者明說 final 才執行）；自帶雲端上傳邏輯（一律交 drive-upload；工作目錄未經同意不上傳）。

$$\delta(\text{docx-finalize}) = \text{Guard}(\texttt{\_v\{n\}}\mid\texttt{（講義版）\_v\{n\}}\;\text{可追溯}) \to \text{Clean}(\texttt{rStyle}\text{：刪黃（含黃框圖）}\wedge\text{清標記與外框}) \to \text{RespColors}(\text{〔中台〕黃}\wedge\text{〔甲廠〕綠}) \to \text{RoundTrip}(\texttt{pandoc gfm}+\text{frontmatter}) \to \text{DiffGate}(\text{user 確認}) \to \text{Backup} \to \text{Overwrite}(\text{md})；\;\oplus\;\text{Derive}(\texttt{--derive}\;label\;[\texttt{--audience}]\to\texttt{（label）.docx}，\text{鏈外不回寫})\;\oplus\;\text{DriveUpload}(\to\texttt{drive-upload}\;\text{skill})\;\text{GateBeforeOverwrite}\wedge\text{VersionImmutable}$$

## 架構
scripts：finalize.py｜hooks：h29（DriveUpload 比對 watch；關係見流程）。

## Step 1: Guard（前置防呆，輸入必須可追溯到 `{stem}_v{n}.docx` 或 `{stem}（講義版）_v{n}.docx`）
$$\text{FinalName}: \texttt{\{stem\}\_v\{n\}}\to\texttt{\{stem\}\_final.docx}；\;\texttt{\{stem\}（講義版）\_v\{n\}}\to\texttt{\{stem\}（講義版）\_final.docx}（stem 無 CJK 時標籤為 \texttt{␣(handout)}；OutputNameLaw）；\;\text{md／stem 輸入}=\text{取同 stem 跨變體最大}\,n\,\text{那一檔，其變體決定 final 檔名}$$

```
python3 ${CLAUDE_SKILL_DIR}/scripts/finalize.py <v{n}.docx|md|stem> [--no-resp-colors] [--no-writeback] [--force] [--md PATH]
```

| 輸入情境 | 行為 | exit |
|---|---|---|
| `_v{n}.docx`／`（講義版）_v{n}.docx` | 以該檔為來源（非最新版→提示；另一變體 final 已存在→提示） | 0 |
| md／stem，找得到版本檔 | 自動取跨變體最大 n（搜尋同 revise：同目錄、`references/`→`resources/`） | 0 |
| 同 stem 同一 n 兩變體並存 | 中止：人工確認版本鏈 | 2 |
| md／stem，**找不到任何 `_v{n}`／`（講義版）_v{n}`** | 中止：「尚無版本 docx，請先 /docx-revise 產生 v1」 | 2 |
| 只有 v1 且從未 revise（無 `revised_from`） | 允許，但提示「v1 直接 final＝無修訂」 | 0 |
| `_final.docx`／`（講義版）_final.docx` | 中止：已是定稿，說明下一步（重做須指定 `_v{n}`／`（講義版）_v{n}` ＋ `--force`） | 2 |
| 非版號檔名／路徑不存在／副檔名不符 | 中止並說明 | 2 |
| 目標 final 已存在且其 `finalized_from` 比來源舊（v{m}＜v{n}） | **FinalFollowLaw：直接覆蓋**（final 隨最新版號變化，不備份、免 `--force`） | 0 |
| 目標 final 已存在且來自同版或更新版／讀不到 `finalized_from` | 中止（除非 `--force`） | 2 |
| `--apply` 但無已審閱候選檔／md 自候選後被改 | 中止，須重跑 dry-run 重審 | 3 |
| Clean 後仍有注意標記（紫底） | 列出並中止（`--allow-attention` 放行） | 6 |
| 其他錯誤（缺 docx-revise 共用函式庫、pandoc 回寫轉換失敗〔此時 final 已產出〕等） | 中止並說明 | 1 |

## Step 2: Clean（`scripts/finalize.py`）
$$\texttt{cp}\;\texttt{\{stem\}[（講義版）]\_v\{n\}.docx} \to \texttt{\{stem\}[（講義版）]\_final.docx}；\;\texttt{\_v\{n\}}\;\text{保留不動}；\;\text{custom property}\;\texttt{finalized\_from=v\{n\}}（+\texttt{finalized\_at},\;\texttt{version=final}）$$

$$\text{Clean}（\text{依字元樣式辨識，與色碼／主題無關}）: \texttt{DocxRevDeleted}\;\text{run}\to\text{刪除}；\;\text{整段／整列皆刪除}\to\text{整段／整列移除（儲存格保留一空段；}\texttt{DocxRevDeleted}\text{ 圖片段落連同黃外框整段移除）}；\;\text{圖片段落外框}\;\texttt{DocxBoxNew/Prev}\to\text{還原原段落樣式}；\;\texttt{DocxRevPrev/New}\;\text{內容保留、還原原字元樣式並清}\;\texttt{shd}；\;\texttt{DocxRevX\_\_DocxAttention}／\texttt{DocxBox*\_\_DocxAttentionPara}\to\text{還原為原注意樣式}；\;\text{使用者自己的螢光筆／格式不動}$$

$$\text{TableTailLaw}: \text{Clean 後 body 以表格收尾}\to\text{補空段落}；\;\text{表後空段落}\to\text{1pt 行高、0 段距（防溢出成空白頁，免手動補救）}$$

$$\text{AttentionGate}（Clean 之後）: \texttt{DocxAttention}\,run\;\cup\;\texttt{DocxAttentionPara}\,\text{段落}\;\text{殘留}\Rightarrow \text{警示並逐條列出（字元／整段＋文字摘要）}，\;\textbf{exit 6、不產 final}；\;\texttt{--allow-attention}\to\text{放行並保留紫底於 final；}\;\text{絕不靜默移除}（\text{定稿應已處理完所有需注意／替換填寫項}）$$

$$\text{FinalPdfLaw}: \text{產出 final 後} \to \texttt{word\_render.py --update-fields}（\text{Word 更新目錄／頁碼；Clean 不刷新 TOC 快取，舊目錄項會殘留黃底刪除線}）\to \text{轉}\;\texttt{\{final\}.pdf}\;\text{同置覆蓋}；\;\texttt{--no-pdf}\;\text{關}；\;\text{失敗只警告不擋 final}$$

## Step 3: RespColors（責任標註底色；已裁定，final 時不需再聲明）
$$\texttt{--resp-colors}（\text{預設開}）：\text{〔中台〕}\to\text{黃}\;\texttt{FFFF00}；\;\text{〔甲廠〕}\to\text{綠}\;\texttt{00FF00}；\;\text{〔雙方〕}\to\text{不上色}；\;\texttt{--no-resp-colors}\;\text{關閉}$$

標記範圍＝**標籤本身（含〔〕）**，run 層級 `w:shd`；跨 run 的標籤會先切割。不擴到整格／整句：同格可同時含多個責任標籤（如「〔甲廠〕通知、〔雙方〕協調上線」），整格上色會誤歸屬，且句子邊界無法確定性判斷。於 Clean **之後**執行（final 已無修訂標記，黃／綠僅代表責任歸屬）。

## Step 4: RoundTrip + SourceCheck + DiffGate（預設 dry-run，不動 md）
$$\text{RoundTrip}: \texttt{pandoc -t gfm --wrap=none}；\;\text{保留原 md 的 YAML frontmatter（僅更新}\;\texttt{updated}）；\;\text{產出}\;\texttt{\{stem\}\_final.md.candidate}\;+\;\texttt{.md.diff}（\text{unified diff，與}\;\texttt{.md.candidate.json}\;\text{同置於 docx 目錄}）$$

$$\text{SourceCheck}: \texttt{sha256}(\text{原 md}) \neq \texttt{source\_md\_sha256}（v_1\;\text{記錄}）\Rightarrow \text{警示：v1 後 md 被改過，回寫將蓋掉該改動}；\;\text{md 來源：}\texttt{source\_md\_rel\_docx}\to\texttt{source\_md}\to\texttt{--md}$$

$$\text{DiffGate（MUST）}: \text{AI 必須先把 diff 給使用者看（含往返失真：v1 已合併的換行、合併儲存格、圖片連結、表格重排）} \xrightarrow{\text{user 確認}} \texttt{finalize.py <同上> --apply}$$

`--apply`：僅在「已 dry-run 且 md sha256 與候選檔產生時相同」才執行；先備份 `{md}.bak`（已存在則加時間戳）再覆寫；未確認則僅留 `_final.docx`，md 不動。`--no-writeback` 只產 `_final.docx`。交付前以 Word 實機驗收（`note-to-docx/scripts/word_render.py <final.docx> --check`；圖片可見、無孤頭表頭、頁尾完整），LibreOffice 僅後備。

## Step 5: Derive（版本鏈外衍生輸出；使用者指定對外副本時）

$$\text{Derive}(src{=}\texttt{\_v\{n\}}\mid\texttt{\_final},\,label) \to \texttt{\{src 檔名\}（\{label\}）.docx}；\;\begin{cases}\text{預設} & \to \text{Clean}(src) \\ \texttt{--from-md} & \to \text{md 重轉} \\ \texttt{--audience}\;AUD & \to \text{md 重轉}+\text{AudienceLaw（note-to-docx §受眾版標記）}\end{cases} \to \text{RespColors（--no-resp-colors 關）} \to \text{Mirror}$$

不回寫 md、不動版本鏈（結尾非 `_v{n}`／`_final` → 版號推算不計）；常用標籤：審閱版（去標記＋責任底色）、乾淨版（`--no-resp-colors`）、{受眾}審閱版（`--audience`）。

---

**Mirror**：final 產出後複製到最新版鏡像目錄並刪同文件舊副本（v{n} 副本一併移除，只留 final）；設定與防呆 SSOT＝`resources-mirror`。

**DriveUpload**：final 產出後呼叫同包 `drive-upload` skill 的 `deliver_files`（命中登記 watch 且此內容未處理過 → 個人目錄自動上傳、工作目錄印 `⟪upload-remind⟫` 提醒一次）；登記表、命名律、分級與上傳政策 SSOT＝`/drive-upload`，本 skill 不另述。

