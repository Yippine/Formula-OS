---
name: note-import
description: "檔案/目錄→resources+references 同名歸檔（逐字轉錄，非摘要）；容器自動推斷、Gate 恆執行；無容器時照片／錄音／影片分流四實體；金鑰類走 SecretBranch。"
argument-hint: "<src...> [-t/--task {slug}|-p/--project {slug}|-n/--domain {d}]... [--dir-name <name>] [--flat] [--rename old=new]... [--keep-source] [--no-polish] [--fm key=value]... [\"NL\"]"
user-invocable: true
layer: 5
type: conversion
context-cost: medium
blocked-by: []
blocks: []
references: [note-from-pdf, note-from-docx, note-from-pptx, note-from-xlsx, note-from-html, note-from-youtube, note-from-image, note-to-pdf, skills-contract]
related: [note-create, notes-audit]
scope: tool
---

# Note Import

## 定義
$$\delta(\text{note-import}) = \text{Locate}(srcs) \to \text{SecretBranch}(\text{執行時讀}\to config+\text{NoteCarry} \mid \text{留存}\to\text{本機密庫；Gate 僅檔名＋去向}) \oplus \text{NoAiPaths}(\text{逐檔}) \to \text{ContainerInfer}(flag \succ ACS \succ CWD \succ NL \succ DomainResolve) \to \text{MediaRoute}(\text{容器}\to\text{全進容器}\mid notes\to\text{四實體分流，TextDominant}) \to \text{ShapeDetect} \to \text{Stage}(\text{VerbatimTranscribe，嚴禁摘要} \to \text{Polish 收斂，只寫 work}) \to \text{Gate}_{\text{恆・Once}}(\text{tree}+\text{rename}+\text{container}+\text{mv/cp}+\text{StructureDefectWarn}+\text{PDF 判型}+\text{OcrReviewGate}+\text{錯字一行（TypoAutoLaw 自動裁定，不表列）}) \to \text{Commit}(\text{StaleGate}\to\text{實體 apply}\to\text{Move}(\text{MoveRule})+\text{MdAssetCarry}+\text{n2p\_writeback 套錯字}+\text{落 references}) \to \text{PairCheck} \to \text{Link} \to \text{Confirm}$$

## 規則
$$R_1\;\text{GateOnce}: \text{Gate 前零副作用（只寫}\;\{W\}）；\;\text{使用者只停一次（樹與錯字同一次確認）}；\;\text{Gate 後全機械，不再提問}（\text{唯一例外：圖片 OCR 來源，spec §6.5}）$$

$$R_2\;\text{MUST}: \text{Step 1 前讀完}\;\texttt{references/note-import-spec.formula.md}（\text{介面、鐵律、各律全文的 SSOT；本檔只留骨架}）$$

$$R_3\;\text{PersonaTagLaw}: \texttt{persona}=\texttt{ray}（\text{使用者本人內容}）$$

$$R_4\;\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀}) ；\;\text{Kind}=\text{mirror}（\text{逐字轉錄歸檔，非摘要}）$$

## 架構
腳本＝`scripts/ni_assets.py`、`scripts/ni_dispatch.py`、`scripts/ni_inbox.py`、`scripts/ni_locate.py`、`scripts/ni_pair_check.py`、`scripts/ni_plan.py`、`scripts/ni_plan_out.py`、`scripts/ni_selftest.py`、`scripts/ni_sensitivity.py`；契約／依賴＝frontmatter `references`；案例＝`resources/ledgers/cases.ndjson`

### 收集箱小批待核

在含 `.ai-core` 的 repo 根執行。首次量測成功後存為基準，後續沿用同一個待核 JSON 檔。

```bash
NI="${CLAUDE_SKILL_DIR}/scripts/ni_inbox.py"
python3 "$NI" check --capture > baseline.json
python3 "$NI" check --baseline baseline.json
python3 "$NI" plan --baseline baseline.json --domain work --output pending.json  # 預設 --limit 5
```

任一指標比基準增加、原帳本消失或量不到資料 ⇒ exit 4，停止出批。比對 G4 超限及 needs-human 數、發片帳錯誤數、下一題候選中已企劃未發或已講的題數。可用通過的檢查報告更新基準。待核檔放在 `.ai-core` 外，每批 `review` 交使用者確認，後續歸檔依 Step 4 Gate。

## 流程
## Step 1: Locate
$$\text{srcs} = \text{args}\setminus\{\text{flags}\}；\;src\in\{\text{檔案},\text{純檔案目錄（B）},\text{含子目錄的目錄（C）}\}；\;\text{只給檔名}\to\text{spec §1.1}（\texttt{python3 \$\{CLAUDE\_SKILL\_DIR\}/scripts/ni\_locate.py <名稱>}；\text{命中已歸檔容器}\Rightarrow\text{跳過 import}）；\;src\in\texttt{notes/\_inbox/}\Rightarrow\text{待歸檔}$$

## Step 1.5: SecretBranch（Gate 前逐檔分流）
任一檔疑似金鑰 ⇒ 依 spec §7.5 分流：執行時會讀 → config；只留存 → 本機密庫 md；不印正文、單一存放。

## Step 1.6: NoAiPaths（履歷類含個資；與 SecretBranch 並列、逐檔判）
$$\text{IsNoAi}(f)=\texttt{notes-contract/scripts/sensitivity.py}\;\text{is\_no\_ai}（\text{內建}：\text{履歷／身分證／個資／resume／CV／cv\_}；\text{名單}：\texttt{personas/fos/secrets/no-ai-paths.local.json}，\text{gitignored}）$$
$$\text{IsNoAi}(f)\Rightarrow\begin{cases} \text{PDF} & \texttt{NFP\_VISION=0}+\texttt{--vlm none}（\neg\text{VisionPass}\wedge\neg\text{VLM，只本機 L0＋L1}） \\ \text{圖片} & \neg\text{TextDominant}\wedge\neg\text{灰區（haiku 看圖）}\wedge\neg\texttt{--twin}（\texttt{ni\_dispatch}\text{ exit 4}）\to\text{只}\;\texttt{--media-twin}\;\text{登記孿生} \\ \text{輸出 md} & \text{frontmatter}\;\texttt{sensitivity: no-ai}\to\text{下游讀端只回 frontmatter 與路徑（notes-contract L9 NoAiRead）} \\ \text{Gate} & \text{開頭印「🔒 敏感：零 AI（N）」逐檔列路徑＋命中原因；樹內標「🔒敏感：零 AI｜」} \\ \text{Polish} & \text{只用本機腳本層，}\neg\text{派模型看內文；補標點需模型}\Rightarrow\text{略過該檔} \\ \text{任何情況} & \neg\text{AI 型子 skill 處理該檔} \end{cases}；\;\text{執行者}=\texttt{ni\_dispatch}／\texttt{ni\_plan}\;\text{機械強制前四列；末兩列自律}$$

## Step 2: ContainerInfer
$$\text{Container} = \text{flag}(-t/-p/-n) \succ \text{ACS 綁定}(\texttt{SESSION.md}.related\_tasks/related\_projects) \succ \text{CWD 落在 tasks/\{x\}|projects/\{x\} 內} \succ \text{NL 點名} \succ \text{notes}(\text{DomainResolve})；\;\text{多容器信號同時非空}\Rightarrow\text{併入同一 Gate 供選，}\neg\text{另開問句}$$

旗標、落點、DomainCheck 見 spec §3。

## Step 2.5: MediaRoute
依 spec §5.5：綁容器 ⇒ 全進容器；只落 notes ⇒ 逐檔分流四實體。

## Step 3: ShapeDetect
$$\text{Shape} = \begin{cases} \text{單檔} & \to \text{ExtLaw 直判} \\ \text{目錄純檔案} & \to \text{攤平（無 --dir-name 時）} \\ \text{目錄含子目錄} & \to \text{保留結構（等同 --dir-name=目錄名）} \\ \text{--flat} & \to \text{強制攤平，前綴律命名} \\ \text{--dir-name \{n\}} & \to \text{整個來源視為一塊，兩側落 \{n\}/} \end{cases}$$

## Step 3.5: Stage（Gate 前；只寫 `{W}`＝`$CLAUDE_JOB_DIR/tmp/note-import/{stem}`；`--no-polish`／xlsx・csv・pptx／圖片略過）
把將落 references 的 md 組在 `{W}/stage/{stem}.md`（md／txt＝frontmatter＋正文逐字；pdf／docx／html＝Step 6 的 `ni_dispatch.py` 逐字轉錄；pdf／docx 圖加 `--assets-dir {W}/stage/{stem} --final-out <最終 md>`，Commit 時 mv 進 `{C}/resources/{sub}/`；pdf 另加 `--sidecar {W}/sidecar.json --vlm-cache {W}/vlm-cache` 供驗收重跑），在暫存副本上把補標點跑到收斂、錯字候選累積到 `typos.pending.json`。指令序與收斂判準見 spec §6.5。

**PDF 路線 B 接線**：`ni_dispatch` stderr 出現「VisionPass 待做」⇒ 孿生產出後、Gate 前執行 note-from-pdf **VisionPass**（孿生＝`{W}/stage/{stem}.md`、sidecar＝`{W}/stage/{stem}/{stem}.ocr.json`、片段＝`{W}/vision/`；步驟、提示詞與 `twin_splice.py` 例外範圍的 SSOT 在 note-from-pdf SKILL Step 2.5，此處只引用）。

## Step 4: Gate（恆執行，無 -y 略過）
Gate 前先跑 `note-from-pdf/scripts/verify_twin.py <pdf> <stage md> --sidecar`，TextLayerGate 敗即中止。計畫樹（純輸出，不寫檔）：`python3 ${CLAUDE_SKILL_DIR}/scripts/ni_plan.py <src...> [flags]`。NL 描述先翻成旗標（旗標仍是 SSOT），翻譯結果與樹一併進本 Gate。

| Gate 顯示 | 內容 |
|---|---|
| 樹 | resources/ 與 references/ 前後兩棵並排；改名標 `→`；容器推斷結果；mv/cp 標記與來源行（spec §5 MoveDisplay）；`-n` 附 `domain=X ← 依據：…`（spec §3） |
| `Polish:` 一行 | spec §6.5 |
| 錯字一行 | `錯字：自動改 N 筆／保留原字 M 筆`；保留者記 frontmatter `typos_unsure`；Gate 前已由 `n2p_typoauto.py` 自動裁定（TypoAutoLaw），不表列 |
| PDF 判型摘要行 | `ni_dispatch` stderr：`PDF 判型：image a／hybrid b／text c；OCR：{engines}（N 秒）；ocr_review M 筆`，降級原因同列 |
| OcrReviewGate（M > 0） | 表格：#｜頁｜上下文｜VLM 讀｜OCR 讀｜建議；來源＝孿生 frontmatter `ocr_review`／sidecar；與樹同一次確認（notes-contract L8 OcrReviewGate⊥TypoGate） |
| StructureDefectLaw 警告一行 | Step 3.5 `n2p_scan` 印出 QAGluePreflight WARN 時；**不編輯來源** |

使用者一次回覆核可樹後才執行；錯字不需看，若主動指明某字要改／不改，照辦並重跑 typoauto 後 Apply。

**四區（MediaRoute 未綁容器時）**：`ni_plan.py <src...> -n {d} --plan-out $CLAUDE_JOB_DIR/tmp/note-import/plan.json` 一次印 notes 樹＋images／audio／videos 三區＋灰區＋末行 StaleLaw 預告（樣板 spec §5.5，皆由腳本印出）。

入口 skill（note-from-*）凡會搬動或改名原檔，都走本 Gate（不另確認、不加旗標）。

## Step 5: Move
$$\text{MoveRule（spec §5）}: \text{第一容器} \Rightarrow mv；\;\text{其餘容器} \Rightarrow cp；\;\texttt{--keep-source} \Rightarrow \text{全 cp}$$

$$\text{ModeSovereigntyLaw}: \texttt{--keep-source} \Leftarrow \text{使用者原話（旗標}\vee\text{「複製／保留原檔」）}；\;\text{派工 prompt}\vee[sub]\vee\text{AI 推斷}\;\textbf{禁}\;\text{降級 mv→cp}；\;\text{委派 [sub] 時 prompt 明寫「第一容器用 mv，不用 cp」且要求附 }\texttt{ni\_pair\_check.py --moved}\text{ 輸出（來源仍在＝exit 1，未完成）}；\;[sub]\;\textbf{禁}\;\text{自我核可 Gate}\to\text{Commit 前回交 main 呈使用者}（\text{通則見 ai-core-contract §十 AuthorityOrderLaw}）$$

**StaleGate**：Commit 第一步 `M=$(python3 ${CLAUDE_SKILL_DIR}/scripts/ni_dispatch.py --locate ai-core-contract scripts/media_plan.py) && python3 "$M" check --plan {P}`（跨包定位，缺 core-foundation 新版 exit 3）→ exit 4 ⇒ **不動任何檔**，照輸出明講哪個檔變了（改動／搬走／新增），重跑 ni_plan 出新 Gate。通過後依序：①實體項 `media_plan.py apply --plan {P} --imported-by note-import [--set i.field=v]…`（Gate 改值以 `--set` 回寫；journal＝計畫同目錄 `apply-journal.jsonl`，`revert --journal` 還原）→ ②notes 側照 Step 5–6.5 Commit（先實體後 notes：apply 會再驗一次全部來源）→ ③錄音 voice／podcast 接 audio-create Step 7 補逐字稿。

## Step 6: Dispatch_ext → VerbatimTranscribe
$$\text{ext}=\texttt{md}\Rightarrow\text{ExtLaw（spec §2）}+\text{MdAssetCarryLaw（spec §6.1）}；\;\text{ext}\neq\texttt{md}\Rightarrow\texttt{ni\_dispatch.py}\;\text{依 spec §6 分派表自動鏈 note-from-\{ext\} 腳本}（\text{圖片 exit 2＝AI OCR}）；\;\neg\{\text{摘要},\text{改寫},\text{刪減},\text{重排}\}$$

$$\text{AssetPrecheck}: \text{落點撞名}\vee\text{斷連結}\xrightarrow{\texttt{ni\_assets.py}\;\text{寫入前}}\text{exit }1\wedge\text{整批不搬、不改寫}$$

## Step 6.5: Polish Commit（`--no-polish` 略過）
跑 spec §6.5 指令區塊「Gate 核可後」段（Apply → 複掃 targets=0 → cp 落 references）；細則與圖片 OCR 例外同節。已於 Stage 轉錄者不重轉；writeback 中止 ⇒ 以逐字版落 references 並回報原因。

## Step 7: PairCheck
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/ni_pair_check.py <container-dir> --moved <原始來源路徑...>   # 使用者指定 --keep-source 時省略 --moved
```

判準見 spec §7。MediaRoute 有實體項時另跑 `ni_pair_check.py --plan {P}`（PairCheck′ 跨 images／audio／videos：原檔＋主檔皆在位）。

## Step 8: Link → Confirm
frontmatter `related` 回鏈 resources 路徑（若有）。輸出：

```
✅ note-import 完成

Container: {容器}
{resources/... ↔ references/... 對照列表}
Mode: {mv|cp per 容器}
PairCheck: {Pass|N 缺}
```
