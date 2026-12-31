---
name: video-update
description: video-update
desc-omitted: grammar
argument-hint: "<slug> [--sync] [--status <s>] [--link <url>] [--field k=v]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [videos-contract, ai-core-contract]
related: [note-to-topics, video-plan, video-subtitle, video-package, video-archive, video-audit, teach-style, video-slate-ledger]
type: crud
context-cost: light
scope: tool
---

# Video Update
## 定義
$$\text{VideoUpdate} = \text{Resolve}(\text{slug}) \to \text{ModeDetect} \to \{\text{SyncMode} \mid \text{StatusMode} \mid \text{LinkMode} \mid \text{FieldMode}\} \to \text{Patch} \to \text{Confirm}$$
## 規則
- **ReviewPackLaw**：重出回到 fdef／逐字稿階段＝同時產審閱包 `review-{yyMMdd}/`（`video-review-template`；script 逐字稿先行＋formula-def 四面＋review 記本版不一致與根因＋diagrams 圖稿 pending），`review_pack_gate.py submit {包}` 過才送審（SubmitGateLaw：check --require＋`## 審片帳對照` 逐條符合該片 review-notes／slate feedback／跨片審片律＋稿面閘以審稿包講稿重跑全過；送審訊息前 `ready {包}` 須 exit 0）；講稿從上一個已審改好的版本逐條改，不照抄成片現稿；已公開片凍結不重出。
## 架構
無腳本／hook；純流程 skill，呼叫 `videos-contract/scripts/video_slate.py`
## 流程
## Step 1: Resolve
$$\texttt{video\_paths.py resolve \{slug\}}\;（\texttt{videos-contract/scripts}）\to \text{exit 0} \to \text{Read}(md)；\;\text{exit 1} \to \text{ERROR}（\texttt{video\_paths.py list}\;\text{列出現有 slugs}）$$

## Step 2: ModeDetect（可複合）
$$\text{Mode} = \begin{cases}
\texttt{--sync} & \text{SyncMode：英文稿回填（本體，見 Step 3）} \\
\texttt{--status}\,s & s \in \{idea, script, animated, recorded, rough\text{-}cut, dubbed, packaged, published, archived\}（\text{SSOT＝videos-contract StatusLaw；}archived \to \text{改走 video-archive 成對搬}） \\
\texttt{--link}\,url\;[\texttt{--platform}\,p] & \texttt{video\_slate.py publish}（\text{PublishSyncLaw：帳本＋主檔 published 同步，缺標題 exit 4}）\text{；publish\_urls[] append（發布收斂錨；status 自動} \to published）\text{＋ExpressedLink（Step 3.5）} \\
\texttt{--field}\,k{=}v & \text{frontmatter 欄位 patch（}type \in entity\_types、share\_scope \in \{work, personal\}\text{ 驗值；改 work 須使用者原話確認）}
\end{cases}$$

## Step 0.5: RemakeGate（教學片重出必跑）
$$\text{教學片出新版（改內容）}\Rightarrow\texttt{video\_slate.py version \{slug\} --bump}\to\texttt{video\_slate.py fdef \{slug\} --data \{JSON\}}（\text{極簡 formula def：片名｜頻道｜片長、真理 }\neg X\wedge Y\text{、選材、拍點、這版改什麼}）\to\texttt{video\_slate.py review}\to\textbf{STOP}\;\text{等使用者 OK}\to\texttt{video\_slate.py fdef --ok --quote}\to\text{SlowTriage／寫稿／渲染}$$

- 先送審再動手：排查結論（主題卡、真理、併原子）寫進極簡 formula def（`slate.fdef`）給使用者看，不可直接改稿重渲；`render.py full` 以 `cfg_gate.py check` 擋（版號以 `{slug}/vN/` ≻ 帳本 `slate.version`）。
- 內容不變的重出（只換片尾、調速、修字幕）：`cfg_gate.py carry {vd} --to N --why "{一句}"`，理由入檔並在回報列出。
- 本機成片檔名由帳本版號自動帶 `-v{N}`（VersionNameLaw），禁手動補版號；Drive 名不帶版號＝TitleNameLaw（`videos-contract/references/title-name-law.formula.md`）。改標題＝`video_slate.py title {slug} --zh … --en …`（lint＋寫主檔＋鏡像帳本），Drive 檔隨改名。

## Step 0.6: CardChain＋NoBarrier（教學片重做必跑）
重做**任何教學片（全頻道、不限序號，含 001、002）**：先 `/note-concept-card {本片原子}`（心靈科學加 `--history`）補到 PASS → 講稿 `## 概念演化鏈` 照卡片更新（上限＝往上做不到什麼、下限＝入門門檻＋觸及廣度）→ 依 NoBarrierLaw 補 `## 前備鋪陳`（入口片補 `## 架構節點`＋預告句、節點先入帳）→ `video-audit/scripts/audit_all.py {製作目錄}` 全 ✅ 才重渲。

## Step 0.7: RegenPrecheck（重生配音必跑）
任一段配音重生（`tts_segments.py --resume`、改講稿、改 gap）後，**排回佇列前**先跑 `video-subtitle/scripts/clause_cues.py`（重出逐子句字幕）＋`video-audit/scripts/complete_gate.py`（主題卡／幕長預檢）；未過不入佇列。`--resume` 未帶 `--gap` 時自動沿用上輪停頓（ResumeGapLaw），刻意改停頓才顯式帶 `--gap`。

## Step 2.5: SlowTriage（改片必查）
$$\text{觸發}=\text{使用者點評含「語速慢／太慢／內容少／泛泛而談／不 complete」}\vee\text{教學片出新版（v}_{n+1}\text{）}\Rightarrow\texttt{complete\_gate.py \{vd|vN\} --slow}（\texttt{video-audit/scripts}）\to\text{三因全查}；\;\text{SSOT}=\texttt{video-audit/references/complete-gate.formula.md}$$

| 因 | 改片動作 |
|---|---|
| A1 原子太碎（D1／D2 不過） | `teach-style` MergeLaw 選相鄰原子併章 → 改 fdef 重送 CFG（Step 0.5）→ **AutoChain** `video_slate.py chapter --video {slug} --topic T-主 --absorb T-x… --why "{一句}"`（帳本與講稿同輪改，禁只改其一） |
| A2 養分未吸收 | 回讀引擎列出的未吸收小節；note 本身缺 → `/note-complete`；補進 formula 再寫稿 |
| A3 語速 | `text-to-speech` `pace_fit.py --apply`；拉正後片長變短 → 重跑本步看 A1／A2 |

- 不等逐片點評：被嫌慢過的片種每版都跑本步；結果寫進 `qa/complete-gate.md`（三因＋去向＋人工核定真理分數）。
- 主題卡、真理判準（C1／C2）不過同樣在本步回講稿表頭補宣告並改稿。

## Step 3: SyncMode（英文稿回填，IterationLaw 語意）
$$\text{SyncMode} = \text{Read}(\text{定稿 zh 逐字稿}\;\texttt{*.zh.srt} \mid \text{校對後文本}) \to \text{Diff}(\text{vs storyboard 參考逐字稿}) \to \text{重生英文跟讀稿}\,v_{n+1}$$

$$\text{重生律}: \begin{cases}
\text{內容基準} & = \textbf{實錄內容}（\text{即興偏移為準，非原稿}） \\
\text{DubTiming} & \text{每段字數} \approx \text{剪定畫面段秒數} \times 120\text{WPM} \times 0.9（\text{源頭消減對時落差}） \\
\text{寫回} & \text{storyboard.md 英文稿節} + \texttt{version+1} + \text{Changelog 行（原 v1 保留於 Changelog 上方註記）}
\end{cases}$$

## Step 3.5: ExpressedLink（`--link` 必跑）
$$\forall\,n \in \text{sources}(v): \text{note}(n).\texttt{expressed} \mathrel{+}= [v.slug] \;\wedge\; v.\texttt{sources} \mathrel{+}= [n]\;(\text{雙向、去重、冪等})；\;\text{sources}(v)=v.\texttt{sources}\cup\{v.\texttt{source}\mid\texttt{.ai-core/notes/**.md}\}；\;\text{SSOT}=\texttt{notes-contract/references/note-topics.formula.md §7}$$

- 只改 note frontmatter 的 `expressed:` 一欄（無欄位則新增於 frontmatter 尾），正文與位置不動；**禁**因已講把 note 搬進 `archived/`。
- 來源 note 不存在 → 警告不中止；`sources` 為空 → Confirm 註明「無來源 note 可互連」。
- 補漏：`nt_topics.py shot`（core-note 的 note-to-topics）的 `one_way` 列單向缺漏，舊片逐支重跑 `--link`（publish_urls 去重）。

## Step 3.6: SlateSync（`--status`／`--link` 必跑）
$$\texttt{--status}\,s \Rightarrow \texttt{video\_slate.py stage --video \{slug\} --from-status }s；\;\texttt{--link}\,url \Rightarrow \texttt{stage --video \{slug\} --to published --url }url；\;\text{只准前進（帳本已較前＝略過不倒退）}；\;\text{SSOT}=\texttt{videos-contract SlateLaw}$$

```bash
python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_slate.py stage --video {slug} --from-status {s}      # packaged→ready、animated|recorded|rough-cut|dubbed→production
python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_slate.py publish {slug} --platform {youtube|douyin|…} --url {url} [--at ISO8601]   # PublishSyncLaw：一指令同改帳本 published＋主檔 published／publish_urls／status
```

- 帳本無此片 → exit 3：Confirm 註明「帳本無條目」，補 `--channel {ch} --format {track}` 重跑即建；主檔照更新。

## Step 4: Patch + Confirm
先讀 `ai-core-contract/references/entity-write.formula.md`，專用指令完成後重新取得主檔快照，其他欄位與正文使用 `replace`。清單欄位先讀現值，合併去重後整欄寫回完整清單（Step 3.5 的來源 note 僅寫 `expressed`，不帶 `modified`）。
$$\forall\,\text{mode}: \text{modified} \to \text{today}；\text{輪次產物（srt/成片）恆不可變，可變者僅主檔（原 VIDEO.md）/storyboard.md}$$

```
✅ Video updated: {slug}
Mode:   {sync vN→vN+1 | status a→b | link +url（expressed ↔ sources {n} 篇） | field k}
Slate:  {V-{slug} a→b | 略過原因}
Next:   {sync→錄英文 | published→video-archive 收斂}
```

---

$$\delta(\text{video-update}) = \text{Resolve} \to \text{ModeDetect}(\texttt{--sync}|\texttt{--status}|\texttt{--link}|\texttt{--field}) \to \text{SlowTriage}(\text{嫌慢}\vee v_{n+1}\to\texttt{complete\_gate --slow}\to A1\,\text{併章}+\texttt{chapter}|A2|A3) \to \text{SyncMode}(\text{實錄 zh 逐字稿重生 EN 稿}\,v_{n+1}) \to \text{ExpressedLink}(\texttt{--link}：note.\texttt{expressed}\leftrightarrow v.\texttt{sources}\text{ 雙向冪等，不封存}) \to \text{SlateSync}(\texttt{video\_slate.py stage}\text{，只前進}) \to \text{Patch}(\text{modified；產物不可變律}) \to \text{Confirm}$$
