---
name: image-create
description: "配圖分流先行（含字手刻／實況截圖／意象本機 ComfyUI；Gemini 禁用）＋給檔即登記。Trigger: 生圖, 畫圖, 配圖, 存照片"
argument-hint: "<自然語言需求> [--engine comfyui|auto] [--ar 16:9] [--seed N] [--n 3] | <image-file|dir...> [-n/--domain d] [--type T] [--keep-source] [--rename old=new]"
user-invocable: true
layer: 4
blocked-by: []
blocks: []
references: [images-contract, prompt-conventions.md, templates/README.md, ../styles-contract/references/style-templates.md, t4-self-portrait.md, character-refine.md]
related: [note-to-blog, cast-look-ledger, env-setup, video-clip, video-plan, note-to-canvas, image-read, image-update, image-link, note-from-image]
type: tool
context-cost: medium
scope: tool
entry: note-to-image
iteration: eternal
iterate-keywords: [修圖, 定稿, 人物, 主持人, 角色, 髮型, 穿搭, 褲子, 鞋子, 臉]
---

# Image Create（規格 v1.6）
## 定義
任何想要一張圖的 AI 直接呼叫本 skill：給檔案就登記，給自然語言就先分流再產圖。案例與來源：`resources/ledgers/cases.ndjson`。

$$\text{ImageCreate} = \text{SourceDetect}\begin{cases}\text{參數為圖檔／目錄} & \to \text{Register（軸R）} \\ \text{自然語言} & \to \text{Parse} \to \text{Route}(R_2) \to \text{產圖（五步流程）}\end{cases}$$
## 規則
$$R_1\,(\text{GeminiBan，禁止反轉}):\;\text{Gemini 付費 API 全面禁用：任何路由、降級、`--engine` （含 `--engine gemini`）一律不呼叫 `gemini_generate.py`、不讀 `GEMINI_API_KEY`；恢復須使用者明確親口同意}；\;∵\;\text{實測 8 次約 US$0.37 即計費}；\;\text{執行者}=\text{自律（Gate 計費）}$$
$$R_2\,(\text{入口第一步 Route}):\;\text{依 `images-contract` §十 FigureRouteLaw 分流}\begin{cases}R1\;\text{含字資訊圖} & \to\text{手刻線（軸1 figure 列）} \\ R2\;\text{實況圖} & \to\text{不生成，停下請使用者提供真截圖／照片}\to\text{軸R} \\ R3\;\text{無字意象圖} & \to\text{手刻}\succ\text{本機 ComfyUI（軸1）}\succ\text{外部手動線}\;(R_6)\end{cases}；\;∵\;\text{判定 SSOT 單一，本檔不複述判定表}；\;\text{執行者}=\text{自律}$$
$$R_3\,(\text{登記不改圖}):\;\text{Gate 恆執行一次確認，原檔只 `mv`／`cp`，來源指紋變了就拒套用（`apply` exit 4）}；\;∵\;\text{核可後被動過的來源不得照舊計畫硬做}；\;\text{執行者}=\text{`image_entity.py plan｜apply`}$$
$$R_4\,(\text{授權／計費}):\;\text{logo／商標用途 halt；不可商用模型恆不進攤牌（白名單見軸1）；禁呼叫任何會計費的生圖 API，新增雲端線前須確認不綁卡、超額只擋不扣款}；\;∵\;\text{計費與授權誤踩不可逆}；\;\text{執行者}=\text{自律}$$
$$R_5\,(\text{環境}):\;\text{ComfyUI 線照「環境 Gate」：留顯存、過資源閘、批後卸模型、只關本輪自啟的 server}；\;∵\;\text{生圖吃滿顯存曾致 Windows 當機}；\;\text{執行者}=\text{resgate 租約｜自律}$$
$$R_6\,(\text{文字與降級}):\;\text{成品出現文字、數字、仿真介面或品質不佳（人判）}\to\text{能手刻就退回手刻，否則走外部手動線}；\;∵\;\text{生圖模型出字必錯，文字交排版層}；\;\text{執行者}=\text{自律}$$
$$R_7\,(\text{影片素材線}):\;\text{照該節與 `references/` 兩份工法}；\;∵\;\text{角色長相是使用者審美資產，須讀寫外型審美帳}；\;\text{執行者}=\text{`cast-look-ledger`｜自律}$$

- **外部手動線**（非 API）：寫中文四欄生圖 Prompt（用途／畫面／風格／禁止，禁止須含「文字」）交使用者貼到外部模型（如 ChatGPT 圖片生成）。
- **部落格文章配圖**：橫直各一版，規格、出圖與檢查照 `note-to-blog`（`references/blog-article.formula.md` §8 VerticalPairLaw；直版 1080×1920、內容在中央 4:5、重排不縮放）。
## 架構
`scripts/{comfyui_generate,t4_qedit,t4_wan_flf}.py`（`scripts/gemini_generate.py` 停用，保留僅供歷史參照、不得執行）＋ `references/{prompt-conventions,t4-self-portrait,character-refine}.md`＋`templates/*.api.json`；跨包 `images-contract`（`image_entity.py`、`fig_handdraw.py`）、`self-management-contract/resgate.py`、`cast-look-ledger`、`styles-contract`。
## 流程
## 軸R：Register 分支（給檔案就登記）
> 律 SSOT＝`images-contract`（路徑、frontmatter、type 五值、Boundary、Safety），本節不複述。比照 audio-create：create＝登記＋生成兩入口，不改名。

1. **SourceDetect**：
   - 登記：本機圖檔（ext ∈ ImageExts）；目錄（＝一組，一份主檔，C2 BundleMap）；`images/_inbox/{來源}/` 內檔（恆 mv）。
   - 文字為主（文件翻拍、白板、投影片照）→ 轉 `note-from-image`（BoundaryLaw；`image_entity.py classify-text` 判定：檔名→本機文字偵測→灰區才 Read 看圖，i02 §4.4）。
   - 影片檔 → STOP，屬 videos；網址 → STOP 回報 gap（無 image-from-{來源}）。
2. **Probe**：`xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; python3 "$(xpkg images-contract scripts/image_entity.py)" probe <file|dir>`（XpkgSh v1：images-contract 屬 core-image 包；找不到 → XPKG_MISSING 停） → width／height／format／`taken_at`／camera；`has_gps` 只提示，**不寫座標**。
3. **Classify**：
   - `type`＝`--type` ＞ 內容推斷（相機 EXIF→photo；螢幕尺寸無 EXIF→screenshot；需要時 Read 圖判斷），判不出走 FuzzyRule 並於 Gate 標「推斷」。
   - `domain`＝`-n` ＞ DomainResolve（他人臉為主→private domain）；`content_provenance` 依 ProvenanceLaw。
   - `stem`＝`{yyMMdd 取 taken_at}-{basename kebab}`；同 domain 同 stem 已存在 → STOP 建議 `--rename`。
4. **Gate（恆執行，一次確認）**：
```
🖼 image-create 登記計畫
  {src} ──mv|cp──▶ .ai-core/images/{domain}/resources/{stem}.{ext}｜{stem}/（{N} 張）
  新建            ▶ .ai-core/images/{domain}/references/{stem}.md
  type={type}（推斷|指定）  domain={domain} ← 依據：…  provenance={…}  taken_at={…}
確認？(Y/n，可改 type／domain／stem)
核可後若你在執行前改動、搬走或新增這些檔案，系統會停下並重新出計畫，不會照舊計畫硬做。
```
   計畫由 `image_entity.py plan <src...> [-n D] [--type T] [--keep-source] [--rename a=b] --out $CLAUDE_JOB_DIR/tmp/image-create/plan.json` 機械產出（**零檔案變動**；i02 P2，引擎＝ai-core-contract `media_plan.py`，與 note-import 共用）；被 note-import 呼叫時一律先 plan、併入其四區 Gate，不另出畫面。MoveRule：預設 `mv`；`--keep-source` → `cp`；來源在他 `.ai-core` 實體 → `cp`＋`derived_from`。
5. **Commit**：
   - `image_entity.py apply --plan {P} [--set i.type=…]…`：先驗來源指紋（變了 exit 4 拒套用並指名檔案→重出計畫），再 mv／cp 原檔（**不改圖**，C3）＋建主檔骨架＋journal（`revert --journal` 可還原）。
   - 先讀 `ai-core-contract/references/entity-write.formula.md`，對 apply 已建的主檔骨架用 `replace`。frontmatter 依 FrontmatterLaw，`created` 由 `note_now.py` 產生，locator 同 image-update Step 5；正文依 TypeLaw 表，一組時列「檔案 → 說明」映射。
   - `image_entity.py scan --domain {domain}` 驗 PairCheck。screenshot 要 OCR 時接 `image-update --ocr`（先遮罩）。
6. **Confirm**：列 md／原檔路徑＋Next：`image-link`（接 notes／videos／events）｜`image-update --ocr`｜手刻圖改圖 `image-update --rev "改法"`（產 `_v2`，舊版保留；生圖點陣圖改圖尚未支援）。
## 軸0：--engine 強制指定
| 值 | 線路 | 典型情境 |
|---|---|---|
| `auto`（預設） | 先過 Route，R3 再進本機 ComfyUI 路由表（白名單制） | 不確定用哪條時 |
| `comfyui` | 跳過路由猜測，直取 `comfyui_generate.py`（template 庫） | 個人：{user}形象/角色 LoRA/背景，本機直控一致性 |
| ~~`gemini`~~ | ⛔ halt 並回報禁用（R1 GeminiBan） | — |
## 軸1：用途→模型路由表（授權白名單制）
| 用途 | 主線 | 備援 | prompt 慣例 |
|---|---|---|---|
| figure（R1：架構圖/資訊圖/流程/比較/畫面示意） | **手刻線**，見下 | Mermaid | — |
| avatar（動漫角色） | `references/templates/avatar.api.json`（Illustrious ± 角色 LoRA） | 外部手動線 | NL / tag |
| illustration（手繪／故事／人物／一般插畫，無文字；預設） | `references/templates/zimage.api.json`（Z-Image Turbo） | 動漫角色走 avatar；外部手動線 | NL，恆加 `no text, no letters` |
| card（tag 系插畫，須明確要求） | `references/templates/card.api.json` | 外部手動線 | tag |
| deck（簡報配圖，無文字） | `references/templates/deck.api.json`（固定 style prompt v0） | 外部手動線 | NL / tag |

- **手刻線**：模型手刻 HTML／SVG，Playwright 轉 PNG。工具＝`images-contract` §十一 FigureKit：`fig_handdraw.py` 以軸R 步驟 2 的 `xpkg images-contract scripts/fig_handdraw.py` 定位；`--ar 16:9`→`preset='deck'`，否則 `report`；畫面示意用 `fig_mock.css`。
  - 登記 type=diagram：原始碼 `resources/{stem}/src/{stem}.html`、PNG `resources/{stem}/{stem}.png`，主檔 `source` 欄與正文都記原始碼路徑；改圖走 `image-update --rev`（FigVersionLaw §十二）。
- **本機白名單**：Illustrious-XL / SDXL 1.0 / Qwen-Image / FLUX.1-schnell / Z-Image。🚩 禁用 FLUX.1-dev、Kontext dev、NoobAI 基底（含混合，Nova Anime XL 實查否決）。
- **雲端生圖都未納入**：免費線（HF／Pollinations 等）待 `260101-demo-a8b7ab` 調研確認符合 R4 後才可加；Imagen 4.0 API 曾實作後回滾（計費端點＋名詞誤會，免費層＋本機已足）。
## 軸2：prompt 兩套慣例
SSOT = `references/prompt-conventions.md`（NL 系無負向 vs tag 系含負向模板；deck 文字剝除律）。
## 軸3：參數
- `--n`＝一次生成幾張（預設 3，同一 prompt 的變體供挑選；只要 1 張請於需求中明說或指定 `--n 1`）。
- 解析度用途預設：avatar 1:1、card 3:2 橫、deck 16:9；進階旗標 `--ar --seed --size`。
## 五步流程
1. **Parse＋Route**：自然語言 → {用途, 風格, 一致性需求?, 參考圖?}（用途不明 → 依內容推斷後在攤牌行標注）→ 依規則 R2 分流；手刻線跳過步驟 2–3，直接產 PNG＋登記。
2. **攤牌（一行式）**：`推薦 {模型}（{理由}）｜生成 {n} 張（同一 prompt 的變體，預設 3）｜{解析度}｜prompt: {正向草稿}｜neg: {負向}（tag 線才有）`
3. **[human-gate]**：整包 Y 或逐項改（AskUserQuestion 或對話）
4. **Generate**：`scripts/comfyui_generate.py --template {name} --positive … --out {output}/`，自動存 `prompt.txt`（全文）＋ `workflow.api.json`（拖回 UI 即還原節點圖）
   - **落點**（SSOT：`ai-core-contract/references/entity-layout-law.formula.md` EntityLayoutLaw）：`{output}` 預設＝`.ai-core/images/{domain}/resources/{yyMMdd}-{slug}/`，domain 依 notes.json 共用清單 DomainResolve；使用者指定 `--out`（例：deck／video 素材目錄）則照指定、不建主檔。
   - **主檔**：依 `ai-core-contract/references/entity-write.formula.md` 用 `create` 建 `.ai-core/images/{domain}/references/{yyMMdd}-{slug}.md`。frontmatter：`title`、`domain`、`type`（images-contract TypeLaw，生圖多為 `illustration`）、`made_with: image-create`、`tags`、`content_provenance: self_made`、`engine`／`template`／`checkpoint`／`seed`、`created`；正文一行用途＋原檔相對路徑。
   - 成對檢查：`note-import/scripts/ni_pair_check.py .ai-core/images/{domain} --bundle`
5. **降級**：成品不合格照 R6。server 沒起，comfyui_generate 會自動拉起（`comfyui_autostart.py`：恆加 `--reserve-vram 2.5`、先 `resgate wait --vram 6G`、不強殺語音服務、只關自己拉起的；`--no-autostart` 關閉）；`comfyui_generate` 仍 exit 2 → 自行照環境 Gate 啟動重試，不行就回報原因（顯存不足／COMFYUI_DIR），不必請使用者手動啟動。
## 影片素材線
- **風格掛點**：自媒體影片場景／人物／隱喻圖的 look 由當前風格 `{x}-style` 的 Look 段決定（`styles-contract`；共用 look 表 `styles-contract/references/style-templates.md`），本 skill 只管生圖品質與效率；禁幾何圖形人物（video-assets GenRouteLaw）。
- **外型審美帳**：畫面有拍片角色（主持人、AI 搭檔等）或要改角色長相 → 動手前先 `/cast-look-ledger show {人格}`（ReadFirst），之後把使用者的認可／否決逐條回寫 `look`／`reject`；角色長相與審美內容不寫進本 skill。
- **T4 本人照編輯**：修圖、穿搭、全身、**臉＋姿勢合成**、首尾幀 → `references/t4-self-portrait.md`＋`scripts/t4_qedit.py`／`scripts/t4_wan_flf.py`（只用本人照、不裸露、禁 insightface 系、評估閘 3 次不過退回直用自拍）。
- **角色精修（多輪定稿）**：已有大致對的底圖、要依使用者逐條審美意見修到定稿，或同一角色要出新視角 → 先讀完 `references/character-refine.md` 再動手（一次改一處、過關才下一處、每步留檔、全版本交件不覆蓋）。
## Gate
- **deck 文字 Gate**：prompt 含文字渲染需求 → 自動剝除＋提示「文字由排版層負責」；deck 素材（theme.yaml/style-ref/定版圖）缺失 → 列清單請 user 準備，勿假設存在。
- **環境 Gate**：ComfyUI 線需本機 server（port 8300；`COMFYUI_PORT` 可改，落在 Windows 保留埠段自動往上避開）。安裝目錄＝`.ai-core/config/.env` 的 `COMFYUI_DIR`（WSL 路徑）。
  1. `comfyui_generate.py` 直接跑：等顯存、拉起 server、排隊、關 server 都內建；外層再包 `resgate.py wait` 會被 h32 擋（重複排隊）。只有手動啟動（自動拉起失敗、job 層共用 server、`t4_*` 腳本不會自動拉起）才先單獨跑 `python3 <skills>/self-management-contract/scripts/resgate.py wait --vram 6G`：綠燈且即時剩餘顯存足才 exit 0，逾時 3＝跳過重活回報；resgate watch 顯存紅會自動 `/free`（SSOT＝`self-management-contract/references/resgate.formula.md`）。
  2. 手動啟動（WSL 直接跑 Windows 版，使用者免動手）：`cd "$COMFYUI_DIR" && ./python_embeded/python.exe -s ComfyUI/main.py --windows-standalone-build --disable-auto-launch --reserve-vram 2.5 --port 8300`（埠須明寫，ComfyUI 自己的預設是 8188；改埠則以下 8300 全部跟著換），**須以背景工作掛著**（Bash `run_in_background`），輪詢 `http://127.0.0.1:8300/system_stats` 就緒。勿用 PowerShell `Start-Process`（實測下一次指令已連不上）。
     - **`--reserve-vram 2.5` 恆加**：不加會吃滿顯存致 Windows 當機；Qwen-Image-Edit cfg>1 會溢到共享記憶體，實測 353→13 秒／步。
  3. server 留著不關時，每批結束先卸模型：`curl -X POST http://127.0.0.1:8300/free -d '{"unload_models":true,"free_memory":true}'`（閒置 server 仍佔 Windows 主機記憶體、會卡死資源閘）。
  4. 用完關閉釋放顯存，只關本輪自己啟動的 server：`powershell.exe -NoProfile -Command "Stop-Process -Id (Get-NetTCPConnection -LocalPort 8300 -State Listen).OwningProcess -Force"`。
- **SharedGpuLaw（多 worker 並行）**：
  - server 由 job 層（主線）擁有，以 `flock -n {job}/comfyui-server.lock` 單例啟動；worker 只連不關，主線全部收工後才關。
  - GPU 互斥＝`comfyui_generate.py` 內建全機 `resgate` comfyui 租約（singleton＋整張卡 VRAM＋WSL 下 Windows 端主機 RAM，FIFO 跨視窗／repo，取代 per-job `{job}/gpu.lock`），只包單一推理；ComfyUI 佇列已序列化，批次請一次入列再輪詢 history。
  - 非 ComfyUI 的重工作（渲染、深度、TTS）各自腳本內建租約（ResourceAdmissionLaw，見 resgate.formula.md）；`--gpu off` 只用於 stills，不得拿來繞過閘。
  - 背景等待前一工作用 `flock` 或完成標記檔，禁 `pgrep -f "<字串>"`（會比對到自己）。

$$\delta(\text{image-create}) = \text{SourceDetect}(\text{檔案}\to\text{Register} \mid \text{自然語言}\to\text{Generate}) ;\; \text{Generate} = \text{Parse} \to \text{Route}(R1\,\text{含字}\to\text{HTML/SVG/Mermaid}\mid R2\,\text{實況}\to\text{不生成，請使用者提供真截圖}\mid R3\to\text{手刻}\succ\text{本機}\succ\text{Prompt}) \to \{\texttt{--engine} \neq auto \to \text{Override} \mid \text{ModelRoute}\} \to \text{攤牌}_{1\text{行}} \to [\text{human-gate}] \to \text{Gen} \to \text{Persist}(\text{圖}\times n + \text{prompt 全文} + \text{workflow JSON} + \text{主檔}) \dashrightarrow \text{降級}_{\text{出現文字}/\text{品質不佳}}(\text{手刻}\succ\text{中文四欄 Prompt 外部手動線}) ;\; \text{Gate}(\text{授權/計費/環境/deck 文字}) + \text{GeminiBan} + \text{影片線}(\text{style-templates}\;S\times C1 \mid \texttt{t4\_qedit}\to\texttt{t4\_wan\_flf})$$
