---
name: image-update
description: image-update
desc-omitted: grammar
argument-hint: "[md path | keyword] [--ocr] [--add <file...>] [--move-domain d] [--rename new-stem] [--fm key=value]... [--rev \"<改法>\"]"
layer: 1
user-invocable: true
blocked-by: [images-contract]
blocks: []
references: [images-contract]
related: [image-create, note-from-image]
type: crud
context-cost: medium
scope: core
---
# Image Update
## 定義
$$\text{ImageUpdate} = \text{TargetResolve} \to (\text{Read} \;\&\; \text{Probe}) \to \text{ModeDetect} \to \text{Apply} \to \text{Touch} \to \text{Confirm}$$
## 規則
$$R_1: \text{原圖不可改}（\text{C3}）：\text{點陣圖裁切／去背／修圖}\neq\text{update}\to\text{走 image-create 產新圖並登記 }\texttt{derived\_from}；\;\text{手刻圖（HTML／SVG／.mmd 原始碼產出）改圖}=\text{Revise 產新版檔 }\texttt{\_v\{n+1\}}，\text{舊版檔不動}；\;\because\;\text{原圖是證據，改版不可逆風險為零才免 Gate}；\;\texttt{images-contract}\text{（C1／C2／C3、§十二 FigVersionLaw）}$$
$$R_2: \text{Move／Rename}\Rightarrow\text{同步改寫全部入邊}（\text{related／references／derived\_from}），\neg\text{留斷鏈}；\;\because\;\text{圖譜一致}；\;\text{自律}$$
## 架構
腳本：`image_entity.py probe`、`fig_handdraw.py versions／rev／render`（皆 images-contract，經 XpkgSh `xpkg` 定位）、`note_now.py`（notes-contract，改 `modified`）；無 hook；Revise 版本律 SSOT＝`images-contract` §十二。
## 流程
## Step 1: TargetResolve
$$\text{Target} = \text{args（md 路徑）} \mid \text{image-read}(\text{keyword}) \mid \text{Ask}；\;\text{只給原圖路徑} \to \text{推得同 stem md}；\;\text{Revise 允許文件內手刻圖路徑（非 images 實體，無主檔）}$$
## Step 2: Read & Probe（並行）
Read md；`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; python3 "$(xpkg images-contract scripts/image_entity.py)" probe <resource>`（XpkgSh v1；找不到 → XPKG_MISSING 停）（補 width／height／format／taken_at；GPS 只報有無，不寫 md）。
## Step 3: ModeDetect
$$\text{Mode} = \begin{cases}
\texttt{--fm}\;\vee\;\text{自然語言改欄位} & \to \text{Meta}：\text{frontmatter merge（type／domain／provenance 值域依 images-contract）} \\
\texttt{--ocr}\;\vee\;\text{使用者要圖中文字} & \to \text{OCR}：\text{Read 圖（多模態）逐字抄錄} \to \texttt{\#\# 圖中文字}（\text{mirror，禁改字摘要；先遮罩機敏值}）+ describe{:}\,ocr；\text{覆寫前顯示既有字數，一次確認} \\
\text{使用者要描述畫面} & \to \text{Caption}：\texttt{\#\# 畫面描述}（\text{transform，標示 AI 描述}）+ describe{:}\,caption \\
\texttt{--add}\;files & \to \text{Add}：\text{加入 }\texttt{resources/\{stem\}/}（\text{單張先升級為目錄：}\texttt{\{stem\}.ext} \to \texttt{\{stem\}/\{原檔名\}}）＋\text{主檔映射清單補列（C2）} \\
\texttt{--move-domain}\;d & \to \text{Move}：md\text{＋分卷＋原圖成對搬至新 domain} \\
\texttt{--rename}\;s & \to \text{Rename}：\text{兩側同步改 stem（C1）} \\
\texttt{--rev}\;\vee\;\text{「改這張圖……」（要改畫面內容）} & \to \text{Revise}：\text{手刻圖}\to v_{n+1}（\texttt{images-contract}\;\S\text{十二 FigVersionLaw}）；\;\text{生圖點陣圖}\to\text{GenSlot 停}；\;photo／screenshot\to\text{停（C3）}
\end{cases}$$
### Revise 模式（手刻圖版本迭代；律 SSOT＝`images-contract` §十二，本節只列步驟）
$$\text{Revise} = \text{Kind} \to \text{Rev} \to \text{Edit} \to \text{Render} \to \text{SelfCheck} \to \text{Sync}；\;\text{無 Gate}（\text{不可逆風險為零：舊版保留}），\text{不滿意再說一次即產 }v_{n+2}$$
1. **Kind**：`fig_handdraw.py versions <resource PNG>` exit 0 → 手刻圖續行；exit 3（無原始碼）→ `made_with: image-create`＋`engine: comfyui` 等生圖紀錄 → **GenSlot**：回報「生圖改圖尚未支援，需 image-edit 類模型（如 Qwen-Image-Edit），本機未裝」並停，不以重新生圖冒充；photo／screenshot → 停（實況圖不改）；其餘無原始碼的含字圖 → 提議依現圖重刻原始碼當 v_{n+1}（註明「重刻」），一句確認。
2. **Rev**：`FK=$(xpkg images-contract scripts/fig_handdraw.py)`（xpkg 函式同 Step 2）；`python3 "$FK" rev <PNG|原始碼>` → JSON（`to`＝新原始碼、`png`＝新圖、`version`、`from`）；exit 2（同版並存／目標已存在）→ 列出並停。
3. **Edit**：Read `to`，只改使用者點名之處（字、配色、增刪框、版面），其餘逐字保留。
4. **Render**：`python3 "$FK" render <to>`（`.mmd` 用原產出工具）；Read 新 PNG 目視自檢（溢字、重疊、截斷），有問題修 `to` 重截，仍屬同一版。
5. **Sync**：images 主檔 → frontmatter `resource`／`source` 指向新版、`version`、`revised_from`；正文 `## 版本` 表加一列（版本｜PNG｜原始碼｜衍生自｜改了什麼｜日期；首次改版先補 v1 列）；非 images 實體的文件內圖（`img/src/`、`resources/{stem}/src/`）→ `grep -rl "{舊 PNG 檔名}"` 改引用的 md 連結為新版，回報呼叫端重產指令（`docx-revise … --rebase-md`／`note-to-pdf …`），不自行重產文件。
## Step 4: Apply
先讀 `ai-core-contract/references/entity-write.formula.md`，只對實體主檔取快照，將本次欄位、正文與第 5 步的日期合入同一份草稿。原地更新用 `replace`，搬移或更名先核對整組目的地未撞名，主檔用 `move --input 完整草稿` 成功才搬資產，再驗配對。部分失敗時保留兩側資料並列出待修路徑。
- Move／Rename 後：`grep -rl "{舊路徑}" .ai-core/{notes,videos,images,audio,tasks,projects}` → 逐檔用 `entity_fm.py replace` 更新 `related`／`references`／`derived_from`（禁留斷鏈）。
- 原圖與分卷搬移用 `mv`（不 `git mv` 亦可，commit 時自動偵測）。
## Step 5: Touch
`modified` ← `note_now.py`（locator：XpkgSh v1 `xpkg notes-contract scripts/note_now.py`，函式定義同上；找不到 → XPKG_MISSING 停，缺 core-note）。
## Step 6: Confirm
```
✅ Image updated
File:    {md path}
Mode:    {Meta|OCR|Caption|Add|Move|Rename|Revise v{n}→v{n+1}}
Changed: {欄位或路徑變更}
Links:   {改寫的反向連結數}
```
---
$$\delta(\text{image-update}) = \text{TargetResolve} \to (\text{Read}\,\&\,\text{Probe}) \to \text{Mode}(\text{Meta}|\text{OCR[mirror]}|\text{Caption[transform]}|\text{Add[C2 映射]}|\text{Move}|\text{Rename}|\text{Revise[手刻}\;v_{n+1}\;\text{自原始碼，舊版保留；生圖}\to\text{GenSlot 停]}) \to \text{Apply}(\text{成對搬}+\text{反向連結改寫}) \to \text{Touch}(modified) \to \text{Confirm}$$
