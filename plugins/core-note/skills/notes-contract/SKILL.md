---
name: notes-contract
description: "Entity Contract Layer 0：note 實體憲法（I/O 八律 L1–L8／抓取共用律／domain 解析／排版腳本）。Auto-loaded by note-*。"
user-invocable: false
disable-model-invocation: true
layer: 0
blocked-by: []
blocks: [note-import, note-create]
references: [ai-core-contract, skills-contract]
related: [note-import, note-to-pdf, note-create, notes-audit]
type: contract
context-cost: medium
scope: core
---

# Notes Contract（note 實體憲法）

## 定義

$$D:\;\text{NotesContract}=\text{note 實體 Layer 0}=\text{EntityIOCore}(C_1..C_6)\triangleright\text{NoteIOLaws}(L_1..L_9)+\text{NotesTypeLaw}+\text{DomainResolve}+\text{CJKTypo}+\text{NoteNow}+\text{FetchLaws}$$

## 規則

$$R_1:\;L_1\,\text{SameName}\mid L_2\,\text{LayoutFidelity}\mid L_3\,\text{Direction}\mid L_4\,\text{Container}\mid L_5\,\text{ImportGate}\mid L_6\,\text{AssetDir}\mid L_7\,\text{CJKTypography}\mid L_8\,\text{Polish}；\;\text{通則}=\texttt{entity-layout-law §8}（L_1{\to}C_1,L_2{\to}C_4,L_6{\to}C_5,L_8{\to}C_3）；\;L_8:\texttt{resources/}\;\text{非 md 原始檔逐字、}\neg\text{改}\perp\texttt{references/}\;\text{md 潤稿孿生（TypoGate＋補標點＋}L_7\text{；直接覆寫不備份，}\neg\text{放進 }\texttt{resources/}）；\;\text{TypoGate}=\text{LLM 只列錯字}\to\text{產物（PDF 等）生成前使用者一次確認}\to\text{機械套用}；\;\text{owner}=\texttt{note-import}，\text{note-to-* 先定稿 md 再生成}；\;\because\text{原檔是逐字真相}；\;\text{自律}$$

$$R_2:\;\text{EntryLaw}：\text{新增來源}=+1\;\texttt{note-from-\{來源\}}+\text{frontmatter 自宣告 }\texttt{entry／accepts}；\;\text{入口清單}=\texttt{note\_entry.py}\;\text{掃描生成（list／resolve／--check）}，\neg\text{手寫路由表}；\;\text{網址來源落收集箱、不建來源 domain}（L_5\;\text{UrlSourceLaw}）；\;\text{SSOT}=\texttt{skills-contract}\;G_{5.\text{EntryLaw}}；\;\because\text{手寫必漂移}；\;\text{note\_entry.py}$$

$$R_3:\;L_9\,\text{NoAiPaths／NoAiRead}：\text{敏感路徑（履歷類含個資）零 AI（}\neg\text{VisionPass／--twin／看圖灰區），輸出 md 帶 }\texttt{sensitivity: no-ai}；\;\text{任何 skill 讀 note 內文入 AI 前遇此旗標}\Rightarrow\text{只回 frontmatter 與路徑、不載入內文，除非使用者當輪原話明確要求讀}；\;\text{各讀內文 skill 只留一行引用}；\;\because\text{個資不得進模型上下文}；\;\text{sensitivity.py＋note-import／note-from-pdf 閘}$$

$$R_4:\;\text{type}_{note}\in\{transcript\,(\text{逐字})\mid minutes\,(\text{整理後的決議／行動})\mid qa\,(\text{以問題為單位})\mid catalog\,(\text{以圖或條目為單位})\mid article\,(\text{殘差兜底})\}；\;\text{選填、舊檔的自由值不批次回填}；\;\text{衍生檔（}\texttt{.formula}／\texttt{.plain}／\texttt{.zh}／\texttt{.digest}\text{）繼承母檔 type，}\texttt{type: formula}\text{ 屬錯置}；\;\neg\text{新增值（須 skill-update 本契約）}；\;\texttt{expressed: [video slug, …]}：\text{唯一寫者}=\texttt{video-update --link}（\text{雙向，SSOT}=\text{note-topics §7}）；\;\text{講過}\neq\text{封存}，\neg\text{因 expressed 搬進 }\texttt{archived/}；\;\because\text{expressed 是互連而非生命週期}；\;\text{自律}$$

$$R_5:\;\text{domain}\in\texttt{.ai-core/personas/fos/ledgers/notes.json}\;\text{domains}；\;\text{note／memory 可見性同源}；\;\because\text{domain 清單單一來源}；\;\text{自律}$$

$$R_6:\;\text{共用腳本跨包呼叫者走 locator（KC 同層}\to\text{plugin cache 內 core-note）且找不到即 WARN（抓取腳本＝exit 2，fetch-laws §8），}\neg\text{靜默略過}；\;\text{note frontmatter 時間戳唯一產生器}=\texttt{note\_now.py}（\text{時區}=\texttt{locale.json timezone}），\neg\text{寫死 +08:00}；\;\texttt{cli\_common.py}／\texttt{sensitivity.py}\;\text{有位元組相同複本（VendorRule）：先改本處再同步複本}；\;\neg\text{在各 note-* SKILL.md 複製律文（只留 StrongRef）}；\;\because\text{複本漂移與靜默略過皆無聲失效}；\;\text{測試斷言＋自律}$$

$$R_7:\;\text{FetchLaws}：\text{各抓取 skill 的 exit 碼 0..6 以 fetch-laws §1 為準，只能多加 reason 欄}；\;\neg\text{另創碼值}\wedge\neg\text{stdout 混印人讀行}\wedge\neg\text{對 4xx／風控重試}\wedge\neg\text{直接 write\_text 落最終檔}；\;\because\text{批次／排程 wrapper 靠碼表判讀}；\;\text{fetch\_common.py＋自律}$$

## 架構

$$\text{表內「何時」成立}\Rightarrow\text{動手前 MUST 讀該檔}；\;\text{日期、原話、事故}=`resources/ledgers/cases.ndjson`$$

| 律文（SSOT） | 對應 | 何時 |
|---|---|---|
| `references/note-io-laws.formula.md` | R_1／R_3；通則在 `ai-core-contract/references/entity-layout-law.formula.md` §8 | — |
| `references/domain-resolve.formula.md` | R_5 | — |
| `references/fetch-laws.formula.md` | R_7；§8 共用碼上提／跨包定位 | 新增或修改任何抓取腳本、寫批次／排程 wrapper、判讀抓取結果 |
| `references/note-completion.formula.md` | 混沌完備理論的 note 域實例；通用定義與揭露句只引用 `ai-core-contract/references/chaos-completion-theory.formula.md`，不複製 | 建或改 note-complete／note-to-topics、notes-audit `--check complete`、判斷一份 note 是否「完備」 |
| `references/note-prereq.formula.md` | 前備知識遞迴律；缺 note 的前備只標知識缺口，不捏造 note | 建或改 note-prereq；在 video-create／video-plan／video-sort 判斷觀眾聽得懂嗎、先拍哪支 |
| `references/note-topics.formula.md` | 可拍主題池律；topics.md 只由 note-to-topics 寫，前備未發→改取根原子 | 建或改 note-to-topics、video-plan `--next`、video-update `--link`、判斷下一支拍什麼 |

| 腳本（`scripts/`；用法見檔頭） | 用途 |
|---|---|
| `cjk_typo.py`、`note_now.py` | R_1 排版（AI 產出 md 加 `--code`；`--json` 需 -o）／R_6 時間戳（`--from <檔>`、`--date`） |
| `scripts/note_entry.py`、`note_inbox.py` | R_2 入口清單／收集箱路徑、網址去重與正規化、原子寫入：`dir`／`find-url`（未命中 exit 5）／`norm-url` |
| `fetch_common.py`、`fetch_note.py` | R_7 碼表、JSON 外殼、重試（`codes`）／網頁來源落檔函式庫，google-ai／gemini／zhihu 以它為 LocateStub 探測檔（避開 plugin cache 舊版 core-note） |
| `sensitivity.py`、`cli_common.py` | R_3 判定（`--check PATH...`、`--fm MD...`，exit 1＝敏感；複本在 note-from-pdf）／轉換腳本外殼（複本在 note-from-{docx,html,pdf,pptx,xlsx,youtube}） |

## 流程

$$P:\;\text{note-* 讀本契約}\to\text{各 skill 只留一行 StrongRef}；\;\text{抓取類}\to R_7；\;\text{寫 note}\to R_3\,(\text{敏感先閘})\to R_1\,(\text{TypoGate 先於生成})$$
