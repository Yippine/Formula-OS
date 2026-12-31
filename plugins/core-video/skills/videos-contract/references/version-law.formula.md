---
persona: fos
---
# VersionLaw（成片版本：何時升版、怎麼開新版、舊版何時可清）

> 出處：`resources/ledgers/cases.ndjson`（law＝VersionLaw）。

$$\text{VersionLaw}=\text{BumpReasonLaw}\wedge\text{NewVersionCopyLaw}\wedge\text{RetentionLaw}$$

## 一、BumpReasonLaw（升版要有理由，內容未變不升版）

$$v_{n+1}\iff reason\in\{\texttt{content},\texttt{engine},\texttt{reading},\texttt{review}\}\wedge why\neq\varnothing；\;\text{同 design 重渲}\Rightarrow\text{覆寫 }v_n\text{（不升版）}$$

| reason | 何時用 |
|---|---|
| `content` | 講稿、幕表、spec、圖稿有實質改動 |
| `engine` | 換渲染引擎或 kit 大版（v5→v6 客廳等），畫面會不同 |
| `reading` | 只改配音讀音／停頓，且需要重新上傳 |
| `review` | 依審片意見改稿（review-notes 對得到條目） |

- ∵ 版本號不是重渲計數器；空升版整份複製舊目錄會讓磁碟膨脹。
- 機制：`video_slate.py version SLUG --bump --reason {content|engine|reading|review} --why "…"` 記進帳本 `version_log`；`--reason rerender|same` 直接拒絕升版（exit 2）；未填理由放行但 stderr 警告並記「未填」（相容 drive_verify 的 `--set` 對齊呼叫）。型別未宣告 `version_log` 時只警告不落筆。
- 升版同時在新版 `work/i153-progress.md`（或該片 progress 檔）頂端寫一行 changelog：`v{n} ← v{n-1}｜reason｜why`，舊版刪除後仍能由 changelog 還原迭代脈絡。

## 二、NewVersionCopyLaw（開新版只帶設計，不帶產物）

$$v_{n+1}=\text{copy}(v_n/\{\texttt{design},\texttt{publish}\})\;\cup\;\text{新生成}(\texttt{audio},\texttt{work},\texttt{out},\texttt{subs})；\;\neg\text{copy}(\texttt{audio/voice/pace-raw},\;\texttt{seg\_*.wav},\;\texttt{*.bak*},\;\texttt{stale-out},\;\texttt{work/*.mp4})$$

- **陷阱一：舊 pace-raw 覆寫新段**——整份複製 `audio/voice` 後，`pace_fit --apply` 會拿舊版 pace-raw 備份覆寫新配的段。
- **陷阱二：殘留 wav 在靜音段號**——講稿插刪行後段號位移，新時間軸該 index 已是 `silence`，舊 `seg_{i}.wav` 與 `asr-check.json` 舊紀錄還在，名字讀音閘誤報（修法見 `text-to-speech/references/voice-quality.formula.md` §八）。
- **陷阱三：散落備份**——`script.md.bak*`、`k8dry.*`、`stale-out/` 隨複製一路帶到新版；開新版時一併不複製。
- 例外：只改【靜】或讀音的 `reading` 升版可以沿用語音段，但要跑 `retime_one`／`--only-changed` 讓時間軸重建，並以 LegacyLexLaw 掃 mtime 早於規則上線的段。

## 三、RetentionLaw（舊版何時可清）

$$\text{protect}(slug)=\max_n v_n\;(\text{本機最新版，不論 Drive 狀態、不論是否通過審片})；\;\text{clearable}(v_k)\iff k<\max n\;\wedge\;\text{Pre}_{1..4}$$

- **受保護者含**退回審稿、未通過、未上 Drive 的成片：Drive 待定稿目錄只放逐字稿規劃與圖表，本機最新版是唯一副本，任何磁碟清理（`disk-clean`、手動 `rm`）都不刪。
- **已公開片**：PublishedFreezeLaw 凍結＝不重渲、不換版；其最新版（＝公開那版）照樣保留，舊版照本律可清。
- 刪舊版 `v{k}`（k < 最新）前四個前提：
  1. **經驗先繼承**：該批舊版的迭代經驗已盤點並寫進對應 skill 的定義／規則／架構／流程（盤點清單「未繼承／部分繼承」＝0），才可刪；只存在記憶檔不算繼承。
  2. **帳本對齊**：`video_slate.py version SLUG` 的版號＝本機最大目錄號（`check` 無 release_drift 警告）；不符先查明，不刪。
  3. **凍結檢查**：`publish_freeze.py check SLUG`，凍結片確認最新版即公開版（`publish/yt.result.json` 在最新版目錄）。
  4. **文字層留存**：舊版的 `design/`、`publish/`、`qa/*.json`、`disclosure.md`、progress／changelog 很小，先併進最新版 changelog 或搬進 `videos/archived/`；只刪媒體與中間檔（`audio/`、`work/`、`out/`、`assets/` 複本）。
- **Archive ≠ Delete**：
  - 整片退場（slug 不再做）＝`video-archive`：主檔＋製作目錄成對搬到 `videos/archived/`，不刪任何檔。
  - 舊版媒體清理＝delete：只刪可由最新版 design 重生的舊產物，且要先滿足上面四個前提；清理清單先 dry-run 給本人看總量與逐片版號。
