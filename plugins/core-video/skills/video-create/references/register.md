---
title: "video-create Register 分支（給檔案即登記 videos）"
created: 2026-10-26
tags: [video-create, register, videos]
---

# Register 分支（給檔案就登記）

> 律 SSOT＝`videos-contract`（路徑、frontmatter、type 七值、StatusLaw、ShareScopeLaw、Boundary）；本節不複述。比照 audio-create／image-create：create＝登記＋生成兩入口，不改名。

$$\text{Register} = \text{SourceDetect} \to \text{Probe} \to \text{Classify} \to \text{Gate} \to \text{Commit} \to \text{Confirm}；\text{Invariants}: `videos/_inbox/{來源}/` \text{ 內檔 mv（恆）}\wedge\text{Gate 恆執行、一次確認（被 note-import 呼叫時先 plan 並併入其四區 Gate；使用者直接 }`/video-create 檔`\text{ 仍先出確認畫面）}\wedge\text{主檔 }`type`＋`share_scope`\text{ 恆填}$$

1. **SourceDetect**：本機影片檔（ext ∈ VideoExts）、目錄（＝同一支片的多段原片，一份主檔，C2 BundleMap）、`videos/_inbox/{來源}/` 內檔（mv）；純音訊 → 轉 `audio-create`；靜態圖 → 轉 `image-create`；網址 → 不走本分支（入口 SourceDetect 已轉交 `note-from-{來源} --video-only`，見 SKILL.md RouteLaw）。
2. **Probe**：`python3 ${CLAUDE_SKILL_DIR}/../videos-contract/scripts/video_paths.py probe <file>` → duration／寬高／fps／ratio／`track`（types.yaml axes.track）／`creation_time`。
3. **Classify**：`type`＝`--type` ＞ 內容推斷（TypeLaw 判定順序：未剪的錄屏／活動錄影→recording、手機實拍原片→footage；已剪者依序 story→music→lecture→talk→documentary；需要時 `ffmpeg -ss` 抽 3 幀 Read 判斷），判不出於 Gate 標「推斷」；`domain`＝`-n` ＞ DomainResolve；`content_provenance` 依 ProvenanceLaw；`share_scope`＝`--share` ＞ AI 依題材建議＋一句理由（他人肖像為主→personal）；`status`＝self_made→`recorded`（生成片→`animated`）、external 省略；`slug`＝`{yyMMdd 取 creation_time，無則今日}-{track}-{basename kebab}`；`resolve {slug}` 已存在 → STOP 建議 `--rename`。
4. **Gate**：見 Invariants
```
🎬 video-create 登記計畫
  {src} ──mv|cp──▶ .ai-core/videos/{channel}/resources/{slug}/src/{原檔名}（{N} 段，{size}）
  新建            ▶ .ai-core/videos/{channel}/references/{slug}.md
  type={type}（推斷|指定）  track={track}  domain={domain} ← 依據：…
  share_scope={work|personal} ← 理由：…（未確認＝personal）  provenance={…}  status={recorded|—}
確認？(Y/n，可改 type／domain／share_scope／slug)
核可後若你在執行前改動、搬走或新增這些檔案，系統會停下並重新出計畫，不會照舊計畫硬做。
```
   計畫＝`video_paths.py plan <src...> [-n D] [--type T] [--keep-source] [--rename a=b] --out $CLAUDE_JOB_DIR/tmp/video-create/plan.json`（**零檔案變動**；引擎＝ai-core-contract `media_plan.py`，與 note-import 共用）。MoveRule：預設 `mv`；`--keep-source` → `cp`；來源在他 `.ai-core` 實體 → `cp`＋`derived_from`。
5. **Commit**：`video_paths.py apply --plan {P} [--set i.share_scope=work]…`（先驗來源指紋，變了 exit 4 拒套用並指名→重出計畫；`{work}/src/` 收 mv／cp 原片〔**不改原片**，C3；檔名不改，原名記 `original_name`〕＋建主檔骨架＋journal，`revert --journal` 可還原）→ 補主檔（FrontmatterLaw；`type`＋`share_scope`（Invariants）；`resource_status: local`；`created` 由 `note_now.py` 產生；正文：一行情境＋「檔案 → 說明」映射）→ `video_paths.py scan --domain {d}` 驗 PairCheck（FAIL 0、本支 warn 空）。
6. **Confirm**：列 md／製作目錄＋Next：`video-link`（接 notes／events）｜`video-package/scripts/media_backup.py --only {slug}`（self_made 備份）｜`audio-create --from-video`（要逐字稿時）。

> `video-clip` 生成鏡頭或本 skill 成片若要入 videos 實體（會單獨觀看／重用），完成後以本分支登記該成片目錄（`type` 依內容、`status: animated`、`made_with: video-clip｜video-create`）；只當某支片素材者留在該片 `resources/{slug}/assets/`，不登記（BoundaryLaw）。
