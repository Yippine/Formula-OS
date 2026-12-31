---
name: text-to-readable
description: "md → 閱讀排版，只換行不改字（；。：！？斷行、區塊空行）；草稿 .ai-core/tmp/READABLE.md 貼上即排。"
argument-hint: "['{md_path}'] [--en] [--draft | -o out | --stdout] [--keep-frontmatter] [-i] [--stdin] [--editor-rpc] [--enable-watch|--disable-watch]"
user-invocable: true
context-cost: light
layer: 5
type: tool
scope: tool
blocked-by: []
blocks: []
references: [templates-contract]
related: [text-to-template, text-punctuate, session-scroll-update]
---

# Text To Readable
## 定義
$$\text{TextToReadable} = \text{PathNormalize} \to \text{Reflow}(\texttt{reflow.py}，\text{機械，不改字}) \to \text{Write}(\text{就地}\mid\texttt{\textasciitilde/.ai-core/tmp/READABLE.md}) \to \text{Confirm}$$
## 規則
> readable 是**工具**不是模板：沒有骨架，只做「給人看」的後處理（sembr：只換行、不改字）。模板在 `template.yaml` 宣告 `post: [readable]`，由 `/text-to-template` 自動串接；卷軸（`SCROLL.md`）由卷軸引擎逐單位呼叫同一套純函式。
> 純函式＝`templates-contract/scripts/reflow.py`（模板家族共用，SharedLiftLaw）；本 skill 只是 CLI 殼＋Cursor 擴充＋Orca 外掛。ACS 卷軸操作不在這裡：`/session-scroll-update {acs} render|rebuild`。

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/text_to_readable.py '{md_path}'          # 就地排版該檔（post 串接介面；冪等、保留 frontmatter、未變不寫）
python3 ${CLAUDE_SKILL_DIR}/scripts/text_to_readable.py '{md_path}' --draft  # 結果寫進草稿 ~/.ai-core/tmp/READABLE.md，不動原檔（-o 指定他處；--stdout 只印）
python3 ${CLAUDE_SKILL_DIR}/scripts/text_to_readable.py                      # 就地排版草稿 ~/.ai-core/tmp/READABLE.md（內容僅一行路徑 → 改讀該檔）；-i 互動貼路徑
python3 ${CLAUDE_SKILL_DIR}/scripts/text_to_readable.py --enable-watch|--disable-watch   # 自動排版開關（~/.ai-core/personas/fos/ledgers/readable-autoformat.json；--enable-watch 一鍵備齊空草稿＋擴充）
python3 ${CLAUDE_SKILL_DIR}/vscode-ext/build_vsix.py --install               # 打包並裝進本機 VS Code 系編輯器；h13 SessionStart 未裝或腳本路徑過期即自動補裝，enabled=false 不裝
python3 ${CLAUDE_SKILL_DIR}/orca-ext/build_orca.py [--open-file 檔名.md …]      # 產生 Orca 外掛資料夾並印出安裝指令；不代裝（權限由本人核准）；--open-file＝這些檔名也預設直接進外掛畫面
```

| 口令 | 作用 |
|---|---|
| `/text-to-readable {檔}` | 就地排版 `{檔}`（只換行；frontmatter 保留） |
| `/text-to-readable {檔} --draft` | 不動原檔，排版結果放進 `~/.ai-core/tmp/READABLE.md` 給你讀 |
| `/text-to-readable` | 就地排版草稿 `~/.ai-core/tmp/READABLE.md`；草稿只有一行路徑 → 讀該檔排進草稿 |

$$\text{ScopeGuard}: \text{目標}\in\texttt{.ai-core/sessions/*/SCROLL*.md}\cup\texttt{.ai-core/sessions/*/turns/**} \Rightarrow \text{exit 2}（\text{卷軸走 }\texttt{/session-scroll-update}；\text{turn 走 writer}）；\;\text{只擋檔案參數：草稿或 }\texttt{--stdin}\text{ 內的一行路徑不擋（只讀該檔，不寫回）}$$

$$\text{DraftRename}: \texttt{tmp/SCROLL.md}\to\texttt{\textasciitilde/.ai-core/tmp/READABLE.md}（\text{與 ACS 卷軸 SCROLL.md 區隔}）；\;\text{舊 }\texttt{tmp/SCROLL.md}／\texttt{tmp/readable.md}\;\text{存在} \to \text{stderr 提示}；\;\neg\text{刪}\wedge\neg\text{搬}（\text{任何端不主動清 tmp}）；\;\text{擴充 id／開關檔 }\texttt{readable-autoformat}\;\text{沿用}$$

$$\text{AutoRun}: \text{Cursor 擴充 }\texttt{aicore.readable-autoformat}\;0.6.0（\texttt{vscode-ext/}）：\texttt{\textasciitilde/.ai-core/tmp/READABLE.md}\;\text{停手}\;debounce\_ms{=}1000 \to \texttt{text\_to\_readable.py --stdin} \to \text{行級最小差異套回 buffer}（\neg\text{寫磁碟}）；\;\text{打字中游標行不動}；\;\text{Ctrl+Z 可撤回}；\;\text{ACS 卷軸編輯標記＋buffer 接尾直呼 }\texttt{session\_views.py scroll tail|render}（\texttt{scroll-path.txt}）；\;\text{DiskSync：0.5 秒輪詢磁碟，落後且未存}\to\text{重載；有未存的字}\to\text{三方合併後存檔；心跳 }\texttt{.scroll-buffer}\to\text{腳本回報安靜窗 0 秒；編輯標記＝未存或 3 秒內有按鍵}$$

$$\text{OrcaExt}: \text{Orca 外掛 }\texttt{readable-autoformat}\;0.2.0（\texttt{orca-ext/}）=\text{任何 .md 的外掛編輯畫面，底部一列：}\underbrace{\text{「自動排版」開關}}_{\text{開＝亮、關＝暗，預設關}}\oplus\text{總字數／不含空白／行數／選取字數}；\;\text{開} \to \text{停手 }debounce\_ms \to \texttt{worker.mjs} \to \texttt{text\_to\_readable.py --editor-rpc} \to \text{最小差異套回（Ctrl+Z 可撤回）}；\;\text{關} \to \text{只顯示字數}；\;\neg\text{「立即排版」}\wedge\neg\text{綁檔名}\wedge\neg\text{讀 }\texttt{readable-autoformat.json}\text{ 的 enabled（那是 Cursor 的開關）}；\;\text{存檔歸 Orca 自動存檔（}\texttt{editorAutoSave}\text{ 須開）}$$

$$\text{OrcaEntry}: \text{入口只有右上工具列一個鋼筆（提示字「自動排版與字數」）}；\;\texttt{READABLE.md}\cup\texttt{--open-file}\text{ 所列檔名} \to \text{直接進外掛畫面}；\;\text{其他 .md} \to \text{按一次鋼筆，Orca 重開後要再按}；\;\because\text{Orca 1.4.323 限制：外掛不能在內建「原始碼／富文字編輯器」加元件、讀不到目前檔案與選取（狀態列項目同樣讀不到）、不能接管整個 .md 類型、鋼筆圖示由 Orca 畫}$$

$$\text{SwitchMemory}: \text{開關逐檔，記在畫面 localStorage 的內容指紋（}\texttt{stamp}\text{，上限 200 筆）}；\;\text{切分頁、關掉再開、Orca 重開後，內容沒變} \to \text{仍是開著}；\;\text{離開期間被別的程式改過} \to \text{關閉}；\;\text{內容完全相同的兩檔共用}；\;\because\text{Orca 不給外掛檔名，也不告知分頁是切走還是關掉}$$

$$\text{KeepBlockLaw}: \text{表格、程式碼區塊、數學式、引用、清單編號、frontmatter 不被拆壞，且排第二次不再變動}（\texttt{reflow\_doc}\text{ 處理，}\neg\text{改共用 }\texttt{reflow.py}\text{）}；\;\text{Orca 端排版自己那份時不剝 frontmatter、不把路徑轉連結}$$

$$\text{PointerLaw}: \text{整份只有一行 .md／.txt 路徑} \Rightarrow \text{換成該檔的排版內容（Cursor 草稿與 Orca 相同；Orca 要開著「自動排版」，Ctrl+Z 可撤回）}；\;\text{Orca 不給檔名} \Rightarrow \text{任何整份只有一行路徑的 .md 開著開關都會換}；\;\text{路徑形式}=\texttt{/home/…}\mid\texttt{C:\textbackslash…}\mid\texttt{\textbackslash\textbackslash wsl.localhost\textbackslash…}\mid\texttt{\textbackslash\textbackslash wsl\$\textbackslash…}\mid\texttt{file://…}\mid\text{repo 相對}$$

$$\text{RebaseLaw}: \text{輸出資料夾}\ne\text{來源資料夾} \Rightarrow \text{存在的相對圖片／連結改成相對輸出位置}（\text{網址、絕對路徑、code 不動}）；\;\text{Orca 的排版畫面是純文字框，圖要切回內建預覽看}$$

$$\text{InlineTagLaw}: \text{斷行落在成對行內標籤（span／del／mark 等）中間} \Rightarrow \text{該行閉合、下一行重開（底色、刪除線、note-revise 標記不掉）}；\;\text{行首是行內標籤}\neq\text{HTML 區塊，照常斷行}$$

$$\text{SendLaw}: \text{切走分頁時外掛畫面立刻被關，未送出的字會掉} \Rightarrow \begin{cases}\text{貼上、排版結果、滑鼠在畫面外} & \to \text{馬上送（間隔}\ge 0.2s\text{）}\\ \text{滑鼠在畫面內打字} & \to \text{停手 0.25 秒送；移動滑鼠、失焦、按 Ctrl／Alt 即送}\end{cases}；\;\because\text{每個字都馬上送} \to \text{外部同時改檔時 Orca 不合併、改跳橫幅}；\;\text{取捨：不掉字}\succ\text{少跳橫幅}$$

$$\text{OrcaGuard（先搶先贏）}: \text{Orca 一動手（開關開或關都算）就更新 }\texttt{\textasciitilde/.ai-core/tmp/.readable-orca} \to \text{Cursor 擴充 }\ge 0.6.0\text{ 對磁碟重載且標記}<10s\text{ 不排；Cursor 先打字則由 Cursor 排}；\;\text{已知限制：兩邊約 1 秒內都改字} \to \text{Orca 跳「磁碟內容已變更」並停存，兩份字都在，由人選（Orca 自身保護，外掛關不掉）}$$

$$\text{SameSource}: \texttt{diffLines}／\texttt{buildEdits}\text{ 在 }\texttt{orca-ext/editor/core.js}\text{ 與 }\texttt{vscode-ext/extension.js}\text{ 逐字相同（}\texttt{test\_core.mjs}\text{ 比對）}；\;\text{安裝資料夾只從正式目錄產生（}\texttt{target.json}\text{ 記死腳本路徑，施工目錄刪除即失效）}；\;\text{改 }\texttt{orca-ext/} \to \text{重跑 }\texttt{build\_orca.py}\text{ 再安裝一次}$$

$$\text{ConsentLaw}: \texttt{readable-autoformat.json}.enabled \in \{null\;\text{未問},\,true,\,false\;\text{不再問}\}；\;null \wedge \text{首開 ~/.ai-core/tmp/READABLE.md} \to \text{通知〔啟用〕〔這次先不要〕〔不再詢問〕}$$
## 架構
| 元件 | 位置 | 關係 |
|---|---|---|
| 排版腳本 | `scripts/text_to_readable.py` | 唯一排版入口，純函式在 templates-contract `reflow.py`；`--stdin` 給 Cursor、`--editor-rpc` 給 Orca |
| Cursor 擴充 | `vscode-ext/` | `build_vsix.py --install`；h13 自動補裝 |
| Orca 外掛 | `orca-ext/`：`orca-plugin.json`（宣告）、`worker.mjs`（背景程式）、`editor/`（畫面；`core.js` 純函式） | `build_orca.py` 產生可安裝資料夾；WSL 經 `wsl.exe` 呼叫腳本 |
| 測試 | `scripts/tests/`、`orca-ext/test_core.mjs`、`vscode-ext/test_extension.js` | 純函式與背景程式；真 Orca 另做隔離驗收 |
## 流程
> Orca 安裝：`build_orca.py` → 本人執行它印出的 `orca plugin install …` 並核准權限 → 開 `READABLE.md`（其他 md 先按右上鋼筆）→ 按亮底部「自動排版」→ 貼一段長文，約 1 秒自動換行即成功；沒反應先看開關是否亮著、該列有無錯誤字、Orca 自動存檔是否開啟。

## Step 1: PathNormalize
$$\text{path} = \text{args} \to \text{去引號} \to (\texttt{C:\textbackslash…} \mapsto \texttt{/mnt/c/…}) \to \text{resolve}；\;\text{相對路徑：cwd} \succ \text{KC} \succ \text{hub-cards repo 鍵} \succ \texttt{AI\_CORE\_REPOS\_DIR}/*；\;\text{省略} \to \text{草稿（先等 mtime 靜止 0.6s）}$$

## Step 2: Reflow（`reflow.py`）
$$\text{Break}(c) \Leftarrow \big(c \in \{；。：！？‼⁉\} \vee (c \in \{?!;:\}_{\text{半形}} \wedge c_{-1} \in \text{CJK})\big) \wedge \text{depth}_{\text{括號/引號}} = 0 \wedge \neg\text{Protected} \wedge |\text{tail}| > 8 \wedge \neg(c=\text{：} \wedge c_{-1},\text{tail}_0 \in \text{digit})；\;\text{EnumBreak}: |\{①..㊿\}| \ge 2 \to \text{每個圈號前斷行}；\;\text{ColonLaw}：\text{「：」一律換行（含段首標籤、冒號後接數字），例外只留時間／比例（數字：數字）、URL、行內 code、機械進度行（進度：…）}$$

$$\text{EnglishBreakLaw（本 skill 各入口恆開；共用 }\texttt{reflow()}\text{ 仍預設 }en{=}False\text{）}: \text{Break}(c) \Leftarrow c\in\{.\,?\,!\,;\,:\}_{\text{半形}} \wedge c_{+1}\in\text{空白} \wedge \text{depth}=0 \wedge \text{雙引號配對} \wedge \neg\text{Protected} \wedge |\text{tail}|>8 \wedge (c{=}. \Rightarrow \text{前詞}\notin\text{縮寫／首字母／含「.」詞}\wedge\text{後字大寫／數字／引號／中文}\wedge\neg\text{編號標籤}((\text{尾詞含數字∨單一字母∨羅馬數字}\wedge(\text{句<3 詞}\vee\text{後字中文}))\vee(\text{後字中文}\wedge\text{句尾非兩個英文詞})))；\;\text{不斷}=\text{小數 3.5、URL、code、e.g.／U.S.／Dr.、句號後接小寫、時間 12:30、引語收尾後接小寫（\"Really?\" she asked）、No.／Sec.／Ch.／p. 後接數字或中文、編號標籤（1.／步驟 1.／策略1.）}；\;\text{裸 URL 尾端 .,;:!? 不算 URL（URL 後句號照斷）}$$
影片說明欄英文段由 `video-publish/scripts/yt_desc.py` `readable(desc, lang)` 對 `en*` 自動套用。

$$\text{Block} = \begin{cases} \text{標題}\vee\text{清單項} & \to \text{上下空行；清單續行依標號縮排} \\ \text{表格}\vee\text{程式碼區塊}\vee\text{HTML} & \to \text{原樣} \\ \text{引用} & \to \text{逐句保留 > 前綴} \\ \text{frontmatter} & \to \text{草稿／-o：剝除，title}\to\texttt{\# 標題}；\text{就地：保留} \end{cases}$$

$$\text{LinkLaw}: \text{行內 code 形似路徑}\wedge\text{解析得到} \to \texttt{[`路徑`](相對輸出檔目錄[\#LN])}；\;\text{解析不到}\vee\text{已包連結}\vee\text{程式碼區塊內} \to \text{原樣}；\;\text{冪等}$$

## Step 3: Write ／ Step 4: Confirm
`✓ {src} → {out}（N 行）`｜`✓ 就地排版 {檔}`｜`已是排版結果，未改動`；AI 調用時只回報落點，不複述內容。`-o` 落在未 gitignore 處 → 警示。

$$\delta(\text{text-to-readable}) = \text{path} \to \texttt{text\_to\_readable.py} \to \texttt{reflow.py}(\text{；。：！？斷行} \oplus \text{區塊空行} \oplus \text{表格/code 不動}) \to \text{就地}\mid\texttt{\textasciitilde/.ai-core/tmp/READABLE.md}$$
