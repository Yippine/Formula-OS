---
persona: fos
title: PublishedFreezeLaw（已公開片凍結＋排程時限）
law: PublishedFreezeLaw ⊃ AirStateLaw ⊃ DeadlineLaw ⊃ NoPostponeLaw
source:
impl: videos-contract/scripts/publish_freeze.py（唯一判定處；exit 78）
---

# PublishedFreezeLaw

原話見 `videos-contract/resources/ledgers/cases.ndjson`（law＝PublishedFreezeLaw）。

## 原則

$$\text{每日一部準時發片}\succ\text{單片最新版／完美}；\;\text{已上 YouTube 的版本}=\text{可接受的階段性完美}$$

## 狀態（AirStateLaw）

$$\text{state}(v)=\begin{cases}
\text{已發布 published（凍結）} & \min(\text{publishAt}_v)\le now\;\vee\;\text{帳本 published 而無時間戳（保守）}\\
\text{可發布 approved／stage scheduled（排程）} & \text{已上 YT}\wedge\min(\text{publishAt}_v)>now\\
\text{未上 YT（可改）} & \text{其餘（含 private／unlisted 人審上傳）}
\end{cases}$$

$$\text{時間戳}=\text{`published.links[].at`}（\text{`yt_publish record`}=\text{YouTube publishAt}；\text{`release --public`}=\text{當下}）\cup\text{`publish/yt.result.json`}\text{ 的 `publishAt`}；\;\text{`video_slate.py publish`}:\,publishAt>now\to\text{stage `scheduled`／status 可發布}\;\text{else}\;\text{`published`}；\;\text{到點轉態}=\text{`publish-due`}（\text{sync-wip 每輪自動跑；乾跑預設、`--apply` 寫}）\wedge\neg\text{碰 YouTube}$$

## 凍結範圍

`publish/yt.uploading.json` 提供中斷上傳的公開狀態與時間。同 ID 優先採用可判定狀態的 `publish/yt.result.json`。
`frozen` 含狀態不明的保守凍結。清檔、歸檔及封面降為警告只認 `confirmed_public` 所標示的已公開證據。

$$\text{frozen}(v)\Rightarrow\neg\{\text{重渲},\text{重配音},\text{換版 version},\text{重新上傳／換片},\text{改公開／排程},\text{改 Drive 成片位置與版本},\text{排入任何批次}\}；\;\text{封面}\wedge\text{說明欄}\;\text{可改（不影響觀看數與留言）}$$

$$\text{`--force`}\not\to\text{越過凍結}（\text{無越過變數}）$$

## 排程時限（DeadlineLaw＋NoPostponeLaw）

$$\text{scheduled}(v)\wedge\text{替換類動作}\Rightarrow\text{允許}\iff publishAt-now\ge est+margin；\;\text{否則放棄重渲、不換、不延後公開}；\;publishAt_{new}>publishAt_{old}\Rightarrow\text{拒}$$

$$\text{`est`}=\begin{cases}180\text{ 分（`PUBLISH_FREEZE_EST_MIN`）}&\text{重渲＋替換預設}\\30\text{ 分}&\text{只剩上傳（yt_publish）}\end{cases}；\;\text{`margin`}=30\text{ 分（`PUBLISH_FREEZE_MARGIN_MIN`）}；\;\text{派工前先 `publish_freeze.py check SLUG --est N`}：\text{exit 78}=\text{來不及或凍結}\to\text{不派}$$

### 使用者明令改期（UserRescheduleLaw）

$$\text{reason}=\texttt{user-reschedule}\wedge\text{by}(\text{turn})\wedge\text{同一連結只換時間}\Rightarrow\neg\text{DeadlineLaw}\wedge\neg\text{NoPostponeLaw}；\;\text{仍拒}\iff publishAt_{實際}\le now\;\vee\;publishAt_{new}\le now；\;publishAt_{實際}=\text{YouTube 讀回（yt.result.json）}\succ\text{帳本}$$

$$\text{入口}:\;\text{`yt_publish.py release SLUG --publish-at ISO --reason user-reschedule --by {turn}`}（\text{改 YouTube＋帳本}）\;\vee\;（\text{YouTube 已另行改好只補帳本}）\text{`video_slate.py publish SLUG --platform youtube --url U --at ISO --reason user-reschedule --by {turn}`}$$

$$\text{帳本}:\;\text{同 (platform,url) 連結的 `at` 換新時間}\wedge\text{`published.reschedules[]`}\ni\{from,to,by\}；\;\text{publish-due 依舊時間誤轉已發布者}\to\text{改回 scheduled／approved}；\;\text{無此連結（換片）}=\text{exit 4}；\;\text{已公開}=78；\;\text{缺 `--by`}=2；\;\because\;\text{兩律防的是「換版來不及就延後公開」，純改時間不重渲、不換片；對換版照舊}$$

## 跨片批次

$$\forall\,\text{規則修正「套用所有非發布片」}:\text{名單}\xrightarrow{\texttt{publish\_freeze.py filter}}\text{名單}\setminus(\text{凍結}\cup\text{排程來不及})$$

$$\text{`mark --all-unpublished`}\Rightarrow\text{已內建排除}$$

## 來源不分（DevRefuseLaw）

$$\forall\,\text{要求}\in\{\text{使用者轉述},\text{hub 中心},\text{討論端},\text{relay},\text{子代理}\}:\text{改／重渲 frozen}(v)\to\text{拒絕}\wedge\text{T1 回報（片名＋理由）}，\;\text{不照做}$$

## 機械閘（exit 78）

| 入口 | 動作 |
|---|---|
| `video_slate.py` | `version --bump/--set/--drive-*`、`stage` 倒退／hold／drop、`mark`（含 --force）、`publish` 新連結；`feedback` 只留紀錄；`--all-unpublished`／sync-wip 排除；`route`／`lifecycle --drive-map` 報 `frozen` |
| `video-create` | `render.py full`、`run_v6.sh`、`rerun_v6_chain.sh` |
| `videos-contract` | `video_chain.py run`（`@cd` 屬凍結片） |
| `text-to-speech` | `tts_segments.py`、`pace_fit.py --apply`（輸出在 `…/resources/{slug}/`） |
| `video-publish` | `yt_publish.py upload／release／autochain`（`update`＝說明欄、`thumb`＝封面不擋） |
| `drive-upload` | FinishedGate `published-frozen`（不上傳新版）；relocate 遇 frozen 只走已發布終點 |

$$\text{DeleteOldVersionLaw}:\;\text{凍結}\to\text{只護「目前最新版」}；\;\text{被新版取代的舊 YouTube 上傳（任何狀態）}\xrightarrow{\text{新版讀回驗證後}}\text{刪除}\wedge\neg\text{私人副本}（\text{SSOT}=\text{`video-publish/SKILL.md`}，\text{`yt_publish.py retire`}）$$
