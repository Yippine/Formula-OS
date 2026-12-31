---
name: resources-mirror
description: "resources 檔最新版鏡像到桌面副本（任何副檔名）：每份文件只留最新版、手改保護與拉回、路由對外資料夾；docx 家族產出自動呼叫"
argument-hint: "<檔案>... [--mirror DIR|off] | --desktop <檔案>... [--new-dir 子目錄] | --sync <TASK 目錄> [--glob PAT] [--mirror DIR]"
type: tool
context-cost: light
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: []
related: [note-to-docx, docx-revise, docx-finalize, docx-checkpoint-create]
scope: tool
persona: fos
---
# Resources Mirror
## 定義
$$\text{ResourcesMirror}(f) = \text{ResolveDir} \to \begin{cases}\text{Routes} & \to \text{RouteCopy} \\ \neg\text{Routes} & \to \text{FlatCopy} \to \text{DedupeOld}\end{cases} \to \text{Report}$$
## 規則
$$R_1:\;\text{預設不鏡像}；\;\text{失敗只}\;\texttt{[mirror]}\;\text{警告，不影響產出與 exit}；\;∵\;\text{鏡像是附屬動作}；\;\texttt{resources\_mirror.py}$$
$$R_2:\;\text{鏡像目錄內同 key 的其他副本刪除}（\text{同 stem 不同副檔名如 docx／pdf 互不影響}）；\;\text{來源目錄各版一律不動}；\;∵\;\text{副本只呈現最新}；\;\texttt{resources\_mirror.py}$$
$$R_3:\;\text{鏡像內舊副本與來源同名檔內容不同}（\text{或來源已無此檔}）=\text{使用者手改}\Rightarrow\text{保留只警告}；\;∵\;\text{不覆蓋使用者手改}；\;\texttt{resources\_mirror.py}$$
$$R_4:\;\text{路由模式只鏡像命中者（doc＋accept＋副檔名同 to）}；\;∵\;\text{對外資料夾固定檔名}；\;\texttt{resources\_mirror.py}$$
$$R_5:\;\texttt{--desktop}\Rightarrow\text{先就地更新既有副本，}\neg\text{另開資料夾}；\;∵\;\text{避免桌面重複副本}；\;\texttt{resources\_mirror.py}$$
## 架構
$$\texttt{scripts/resources\_mirror.py}\;\&\;\texttt{scripts/smoke\_test.py}；\;\text{呼叫端 note-to-docx／docx-revise／docx-finalize}；\;\text{無 hook}$$
## 流程
腳本：`${CLAUDE_SKILL_DIR}/scripts/resources_mirror.py`（可 import：`mirror(out, flag)`／`pull(src, flag)`／`resolve_dir`／`add_arg`／`sync`）。
## ResolveDir（先命中者為準；預設不鏡像）
$$\text{dir} = \texttt{--mirror DIR}\;\succ\;\text{env}\;\texttt{RESOURCES\_MIRROR\_DIR}\;\succ\;\text{產出檔往上最近}\;\texttt{TASK.md}\;\text{front matter}\;\texttt{resources\_mirror:}；\;\texttt{off}\to\text{關閉}$$

寫法：`{desktop}/子資料夾`（Windows 真桌面，含 OneDrive 重導向；powershell 失效時退回 `/mnt/c/Users/` 下唯一使用者桌面）｜`{desk}/子資料夾`（假桌面 `AI_CORE_DESK_DIR`）｜`C:\...`（WSL 自動轉換）｜POSIX 絕對路徑｜`~/...`；目錄不存在自動建立。task 設定後，該 task 之後新產的檔自動納入（docx 家族）。
## DocKey · DedupeOld
$$\text{key}(f) = (\text{stem},\,\text{副檔名})；\;\text{.docx}\to\texttt{docx\_style.doc\_kind}\;（\text{跨 default／講義版、}v_n／final、衍生標籤）；\;\text{其他}\to\texttt{\{stem\}\_v\{n\}}\mid\texttt{\{stem\}\_final}\;[\texttt{（標籤）}]；\;\text{無版號}\to\text{同名覆蓋}$$

- MirrorPullLaw（`pull`）：產新版前，鏡像目錄同名檔較新且內容不同 → 來源備份到 `archived/pre-pull/` 後以手改版為基底（docx-revise 使用）。
- Office 檔偵測 `~$` 暫存檔＝檔案開著 → 明講原因並提示 `resources_mirror.py <檔>` 補鏡像。
## RouteLaw（對外資料夾）
TASK.md 另設 `resources_mirror_routes: references/x.yaml`：

```yaml
routes:
  - {doc: stem, accept: [衍生標籤|final|version], to: 子目錄/中文檔名（審閱版）.docx}
```

命中路由（$R_4$）者以固定檔名覆蓋；含修訂標記的 docx 不進路由目的地；未命中只提示。`to` 檔名須帶衍生後綴，同文件多種衍生版各一條路由，禁省略致互蓋。
## DesktopCopy（桌面副本）
$$\texttt{--desktop f [--new-dir N]}：\text{在真桌面＋假桌面（兩層內）找同一份文件的既有副本（無版號比同檔名、有版號比 doc key）} \to \begin{cases}\text{有} & \to \text{就地更新每個既有副本所在資料夾（同資料夾舊版移除、手改保護照舊）} \\ \text{無} & \to \text{真桌面}/N/\;\text{新放}\end{cases}；\;\text{印出副本路徑}$$

note-to-pdf DesktopCopyLaw 走此模式（禁手動 cp）；tool-note 內以 `note-to-docx/scripts/mirror_locate.py` 印出本腳本路徑。
## Sync（全量）
$$\texttt{--sync TASK}：\begin{cases}\text{有路由} & \to \text{每條規則挑 resources 內最新乾淨符合檔；目的子目錄內路由外同副檔名檔只提示不刪} \\ \text{無路由} & \to \text{resources/（略過 archived/）每份文件鏡像最新版；}\texttt{--glob '*.pdf'}\;\text{可限縮}\end{cases}$$
## Callers
note-to-docx（`md_to_docx.py`）／docx-revise／docx-finalize 產出成功後呼叫 `mirror()`；跨包定位＝env `RESOURCES_MIRROR_SKILL` ＞ 同層兄弟 ＞ plugin cache `tool-dev/<最高版>` ＞ FOS 開發佈局；未裝 tool-dev → 替身只警告不鏡像（不擋產出）。

冒煙：`python3 ${CLAUDE_SKILL_DIR}/scripts/smoke_test.py`（暫存目錄，不碰桌面）。

$$\delta(\text{resources-mirror}) = \text{ResolveDir}(\texttt{--mirror}\succ\text{env}\succ\texttt{TASK.md}；\text{預設不鏡像}) \to \text{key}=(\text{stem},\text{ext}) \to \text{Flat}(\text{只留最新}\wedge\text{手改保護}) \mid \text{Route}(\text{ext 相同}\wedge\neg\text{修訂標記}) \to \text{Pull}(\text{較新手改}\to\text{備份後當基底}) \mid \text{Desktop}(\text{既有副本就地更新}\succ\text{真桌面新子目錄})；\;\text{失敗只警告}$$
