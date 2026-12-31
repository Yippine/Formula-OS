---
name: note-from-youtube
description: note-from-youtube
desc-omitted: grammar
argument-hint: "[video-url (youtube.com/watch | youtu.be | shorts)] [domain?] [--pdf] [--video | --video-only] [--type T] [--share work|personal] [--cookies {path}] [-t/--task {slug} | -p/--project {slug} | -n/--domain {d}]"
disable-model-invocation: false
layer: 5
user-invocable: true
blocked-by: []
blocks: []
references: [note-create, note-import, skills-contract, videos-contract, note-to-pdf]
related: [note-from-bilibili, note-from-google-drive, video-create, video-link]
type: conversion
context-cost: medium
scope: domain
domain_tag: youtube
entry: note-from-video
accepts: [vtt, srt]
extract: scripts/vtt2md.py
---

# note-from-youtube

## 定義
$$\text{NoteFromVideo} = \text{Locate}(\text{SourceDispatch}) \to \text{FetchSubs}[\texttt{yt\_fetch\_subs.py}] \to \text{note-import}(\texttt{.vtt}) \to [\text{VideoIngest}[\texttt{yt\_fetch\_video.py}]]_{\texttt{--video}} \to \text{Digest}[\texttt{\{stem\}.digest.md}] \to \text{Confirm}$$

## 規則
$$\text{VideoMode}= \begin{cases} \text{預設} & \text{只產筆記（字幕→逐字稿＋digest），不下載影片} \\ \texttt{--video} & \text{筆記}+\text{原片入 videos 實體（Step 3.5），筆記} \leftrightarrow \text{影片互連} \\ \texttt{--video-only} & \text{只入原片（跳 Step 2–4）；無字幕片、只想收藏原片時用} \end{cases}；\;\text{網址來源一律 }\texttt{note-from-\{來源\}}\;(G_5)，\text{不另開 }\texttt{video-from-*}$$

$$\text{Step 0 ImportGate（note-io-laws L5）}: \text{locate N/A（來源為 URL，無本地檔）}；\;\text{可執行入口}=\text{Step 2 抓下字幕檔}\;\texttt{\{stem\}.vtt}\to\texttt{note-import}\;\text{（resource=}\texttt{.vtt}\text{，孿生=逐字稿，由}\;\texttt{scripts/vtt2md.py}\;\text{零 LLM 產生）}；\;\text{本 skill 只寫}\;\texttt{\{stem\}.digest.md}$$

$$\text{ContainerFlag（L4）}: \texttt{-t/-p/-n} \to \text{透傳 note-import}；\;\text{digest 與孿生同落}\;\texttt{\{C\}/references/}；\;\text{容器鏈}：\text{旗標}\succ\text{ACS 綁定}\succ\text{CWD}\succ\text{NL}\succ\text{notes/DomainResolve}$$

## 架構
腳本＝`scripts/cli_common.py`、`scripts/vtt2md.py`、`scripts/yt_fetch_subs.py`、`scripts/yt_fetch_video.py`；契約／依賴＝note-create、note-import、skills-contract、videos-contract、note-to-pdf

## 流程
## Step 1: Locate（來源分派）
$$\text{Domain} = \text{args[1]} \mid \text{ContentInfer} \mid \text{DomainResolve}(x)\quad\text{SSOT}\to\texttt{notes-contract/references/domain-resolve.formula.md}$$

$$\text{SourceDispatch}(\text{URL}) = \begin{cases}
\text{youtube} & \text{youtu.be/\{id\}} \vee \text{v=\{id\}} \vee \text{shorts/\{id\}}，\;\text{SubLangs}=\text{locale 語言優先序（}\texttt{yt\_fetch\_subs.locale\_langs}\text{ 由 locale.json 推導）＋en} \\
\text{bilibili} & \to \text{note-from-bilibili}（\text{字幕腳本仍共用本 skill scripts/，SSOT 在此）} \\
\text{其他} & \to \text{回報「來源未支援」中止}
\end{cases}$$

$$\text{VideoIntent}: \text{使用者說「下載／存原片／影片也要留／入庫」}\Rightarrow\texttt{--video}；\text{「只要影片、不用筆記」}\Rightarrow\texttt{--video-only}；\text{未提}\Rightarrow\text{預設（不下載）}$$

## Step 2: FetchSubs（決定性腳本，不下載影片）
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/yt_fetch_subs.py "{URL}" ${CLAUDE_JOB_DIR:-/tmp}/tmp/note-from-youtube [--cookies {path}]
```

$$\text{L1 例外}: \text{URL 無來源 basename}\Rightarrow\text{stem}=\text{sanitize(影片標題)}，\text{寫成}\;\texttt{\$\{CLAUDE\_JOB\_DIR:-/tmp\}/tmp/note-from-youtube/\{stem\}.vtt}；\;\text{stdout 恰一個 JSON 物件（}ok/code/status\text{＋video\_id/source\_url/uploader/upload\_date/duration/lang/auto）供 Step 4；人讀行走 stderr}$$

$$\text{選語言}: \text{手動字幕（依 SubLangs 序）}\succ\text{自動生成}；\;\text{exit 5＋}reason{=}no\_subtitles\text{（無字幕；FetchExitLaw）}\to\begin{cases}\texttt{--video} & \text{跳 Step 3–4，續 Step 3.5 入原片，Confirm 附 Next：}\texttt{audio-create --from-video}\text{／voice-transcribe 補逐字} \\ \text{預設} & \text{回報建議 voice-transcribe 或改帶 }\texttt{--video}\text{，中止}\end{cases}；\;\text{exit 4→cookies 指引，中止；exit 5＋}reason{=}video\_gone\text{→影片已下架，中止；exit 3→暫時網路錯，稍後重跑；exit 2→來源未支援或 yt-dlp 未裝}$$

## Step 3: Import（逐字孿生）
$$\texttt{note-import \$\{CLAUDE\_JOB\_DIR:-/tmp\}/tmp/note-from-youtube/\{stem\}.vtt --fm source\_url=\{url\} --fm video\_id=\{id\}}\;[-t/-p/-n] \Rightarrow \texttt{\{C\}/resources/\{stem\}.vtt}\;（\text{原始字幕}）+\texttt{\{C\}/references/\{stem\}.md}\;（\text{逐字稿}）$$

$$\text{逐字稿規則}（vtt2md.py）: \text{去標頭/時間碼/行內標籤}；\;\text{滾動字幕重疊只折疊}\textbf{相鄰}\text{重複行}；\;\textbf{禁}\text{全篇去重（非相鄰的重複句是真實內容）}；\;\text{可加}\;\texttt{--stamps}\;\text{每 60 秒標 [mm:ss]}$$

## Step 3.5: VideoIngest（僅 `--video`／`--video-only`；決定性腳本）
```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/yt_fetch_video.py "{URL}" --channel {c} --type {T} [--share work|personal] \
  --stem "{stem}" --note ".ai-core/{C}/references/{stem}.md" --note ".ai-core/{C}/references/{stem}.digest.md" [--cookies {path}]
```

$$\text{Args}: d=\text{筆記 domain}（\text{-t/-p 容器}\to\text{該實體 role}；\text{皆無}\to\text{DomainResolve}）；\;T=\text{AI 依 videos-contract TypeLaw 判（標題／頻道／Step 2 JSON），判不出省略}\to\text{腳本以平台分類保底、再落殘差 documentary}；\;\text{share 缺}=personal；\;\texttt{--video-only}\;\text{不帶 --stem／--note}$$

$$\text{腳本保證}: \text{videos/\{d\}/resources/\{slug\}/src/\{stem\}.mp4}（C3 唯讀，\le 1080p\;h264/m4a）+\text{主檔 references/\{slug\}.md}（external\_fetched，\text{無 status}）；\;\text{暫存}=\texttt{videos/\_inbox/\{來源\}/}；\;\text{影音二進位 gitignored}；\;\texttt{--note}\;\text{已存在者回寫 related（BiLink）}$$

$$\text{Exit（FetchExitLaw，SSOT＝}\texttt{notes-contract/references/fetch-laws.formula.md}\text{ §1）}: 0＋mode{=}duplicate\to\text{已入庫（JSON }md\text{＝既有主檔，略過）}；6＋mode{=}oversize\to\text{預估超過 2GB：報大小，使用者同意後加 }\texttt{--max-size-mb}\text{ 或降 }\texttt{--max-height}\text{ 重跑}；2＋mode{=}collision\to\text{slug 撞名，改 }\texttt{--name}；2\to\text{--type／--domain 不合法}；4\to\text{cookies}；3\to\text{暫時網路錯}；5\to\text{影片不存在}；\;\text{判讀一律看 stdout JSON 的 }code／mode\text{，先看計畫可加 }\texttt{--dry-run}；\;\texttt{yt\_fetch\_video}／\texttt{yt\_fetch\_subs}\text{ 收 }\texttt{--json}（\text{Law 22 P1 相容旗標）}；\;\texttt{vtt2md.py}\;[\texttt{-o}]\;[\texttt{--json}]\text{（FilterCli：位置 out.md 或 -o 原子落檔；無參數 2、輸入不存在 5，fetch-laws §7）}$$

## Step 4: Digest（AI，transform）
讀 `references/{stem}.md`，寫 `{C}/references/{stem}.digest.md`（不改孿生、不覆寫）：

```markdown
---
created: {upload_date ISO 8601}
modified: {today ISO 8601，tz＝locale.json（note_now.py）}
tags: [{domain}, {source}, {topic-tags}]
source_system: youtube
note_type: literature
source_url: {URL}
video_id: {video_id}
content_provenance: external_fetched
related: ["[[{stem}]]"{, "[[{Step 3.5 JSON md}]]"（--video 時）}]
---

# {title}

> 來源：{Source}｜頻道：{uploader}｜時長：{duration}s｜字幕：{lang}{（自動生成）?}

{摘要／章節／重點}
```

寫檔前 `xpkg(){ local d; for d in "${CLAUDE_SKILL_DIR}/../$1" "${CLAUDE_SKILL_DIR}"/../../../*/skills/"$1" $(ls -d "${CLAUDE_SKILL_DIR}"/../../../../*/*/skills/"$1" 2>/dev/null | sort -rV); do [ -e "$d/$2" ] && { echo "$d/$2"; return 0; }; done; echo "XPKG_MISSING: $1/$2（包未安裝或版本過舊 → /formula-os-deploy）" >&2; return 3; }; python3 "$(xpkg notes-contract scripts/cjk_typo.py)" --code < out.md`（XpkgSh v1：notes-contract 屬 core-note 包）（L7）。DomainGate → DomainResolve（SSOT 同上）。

## Step 5: Confirm
```
✅ {Source} imported
VideoId: {video_id}   SubLang: {lang}
Resource: .ai-core/{C}/resources/{stem}.vtt
Twin:     .ai-core/{C}/references/{stem}.md
Digest:   .ai-core/{C}/references/{stem}.digest.md
Video:    .ai-core/videos/{d}/references/{slug}.md ＋ resources/{slug}/src/{stem}.mp4（--video；未入 git）
```

## Step 6: Chain（`--pdf`）
$$\texttt{--pdf} \Rightarrow \text{PdfFlagLaw（SSOT＝note-from-google-ai Step 10）}；\;\text{接 Step 3 逐字孿生}\;\texttt{\{C\}/references/\{stem\}.md}（\text{原文逐字；字幕缺標點由 note-to-pdf Polish 補}），\text{不接 digest}；\;\texttt{--video-only}\;\text{或無字幕中止}\Rightarrow\text{無 md 可轉，印一行略過}；\;\text{AI 層旗標，呼叫腳本前剝除}$$

$$\text{NoteIO}: \text{StrongRef}(\texttt{notes-contract/references/note-io-laws.formula.md}；\text{What}=\text{I/O 八律 L1–L8}；\text{When}=\text{首次讀寫 references／resources 前}；\textbf{MUST}\;\text{讀})；\;\text{孿生}=\text{mirror（腳本層逐字）}；\;\text{Digest}=\text{transform：本 skill 為 transform，原文另由 note-import 保全}$$

$$\delta(\text{note-from-youtube}) = \text{Locate}(\text{youtube}) \to \text{yt\_fetch\_subs}(\text{stem}{=}\text{sanitize(title)}) \to \text{note-import}(\texttt{.vtt}\to\text{resource}+\text{vtt2md 孿生}[\text{相鄰去重}]) \to [\text{VideoIngest}(\texttt{yt\_fetch\_video}\to\texttt{videos/\{d\}/\{references/\{slug\}.md, resources/\{slug\}/src/\}}，\text{BiLink})]_{\texttt{--video|--video-only}} \to \text{Digest}(\texttt{\{stem\}.digest.md}) \to \text{Confirm} + \text{ContainerFlag}(-t/-p/-n)$$

$$\text{ExternalContentLaw}(L_{19}): \text{mark}(source{=}untrusted) \to \text{provenance 標記（source\_url + content\_provenance:external\_fetched）；injection flag 不阻斷}$$
