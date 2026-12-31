---
title: "QG7 獨立終檢 [sub, opus] 派工範本"
domain: work
tags: [video-create, qg7]
status: published
created: 2026-10-16
updated: 2026-11-06（r2：聲音曲線＋人與靈魂）
---

# QG7 獨立終檢派工範本

> main 派 `[sub, opus]`，**乾淨上下文**：只給成片、自動閘報告與（r≥2 時）前輪必修清單，不給撰寫過程或撰寫者的自評。替換 `{…}` 後原樣送出。

## 派工前（main／開發端）

$$\text{QG7Converge} = \underbrace{\text{SelfScan}}_{\text{開發端先全片自掃}} \to \underbrace{\text{RegressionList}}_{\text{r≥2 附前輪必修}} \to \underbrace{\text{VisibleOnlyMustFix}}_{\text{一眼可見才列必修}} \to \underbrace{\text{RoundFile}}_{\text{qa/final-review.r\{N\}.md}}$$

- **SelfScan**：派 r1 前開發端自己每 2 秒抽格全片（`ffmpeg -nostdin -loglevel error -i out.mp4 -vf "fps=0.5,scale=320:-1,tile=6x4" qa/selfscan/s_%02d.jpg`，185 s 約 4 張拼圖），先清掉疊字、出界、死畫面、鏡像、落拍空白等一眼可見問題；lint V9（canvas 字 × 字幕條碰撞）、V10（安全區）、V11（游標壓字）有 error 先修；另把每幕最後一幀全解析度四邊裁切看一次（∵ 貼邊、壓字在 320 px 拼圖上看不出來；meta.py 已對每幕末幀取樣）。理由：審查員每輪抽樣不同，開發端沒先掃，r(n+1) 會一直挖出 r1 就存在的舊問題。
- **RegressionList**：r≥2 時把 r1…r(n−1) 的必修逐條整理成 `qa/regression.md`（編號、幕、秒數、原描述、本輪修法），附給審查員，要求先寫回歸檢查表再看新問題。
- **VisibleOnlyMustFix**：必修＝正常速度播放、一般觀眾會注意到的缺陷；需暫停或放大才看得到的列「可選」。
- **RoundFile**：審查員只寫 `qa/final-review.r{N}.md`；main 收件確認是本輪代理寫的之後，才 `cp qa/final-review.r{N}.md qa/final-review.md`。逾時重派用新的 `qa/review-r{N}b/` 抽格目錄與新的 r 號。理由：晚到的舊代理會把 final-review.md 蓋掉。
- **時間上限**：派工註明 40 分鐘；main 以 `qa/review-r{N}/` 有無新檔判斷存活，逾時重派。
- 輪數上限仍為 SKILL Step 5 的 FAIL → 回 Step 3 ≤2 輪；超過即 halt 回報，不降門檻。

## 派工文字

```
你是一位資深動態設計總監，要判斷這支影片能不能交給客戶。你沒有參與製作。本輪＝第 {N} 輪。
影片目錄：{video_dir}（成片 {out_mp4}，{dur}s，{w}×{h}，片種 {genre}）
可用證據：
- 先自己抽格（一定要帶 -nostdin，背景執行時 ffmpeg 讀 stdin 會整個卡住）：
  ffmpeg -nostdin -loglevel error -i {out_mp4} -vf fps=2,scale={thumb_w}:-1 {video_dir}/qa/review-r{N}/f_%03d.jpg
  可用 tile 濾鏡拼圖減少讀圖次數（-vf "fps=2,scale=320:-1,tile=5x4"）；必要時在關鍵段 fps=10 細看。
- {video_dir}/qa/contact-film.jpg、qa/lint.json、qa/qa-report.json、qa/qg6.json、qa/continuity.json、scenes.json（分鏡意圖）
- qa/faces.json＋qa/faces-flagged.jpg（有真人素材時才有）：機器抓出的「看得到人、看不到臉」候選幀（可能含側臉／淡入誤報）
- 第 2 輪起：{video_dir}/qa/regression.md（前幾輪必修清單＋開發端修法）
- 準則：.claude/skills/video-create/references/compose-guide.md §3–4
- 聲音證據：audio/mix/stems-curve.png（三分軌短期響度曲線：藍＝人聲、橘＝配樂、紅＝音效、三角＝音效峰值、灰底＝純展示、藍底＝低點）＋stems-curve.json；qa/speech-lint.json（語速／字數／口白占比）
你聽不到聲音：聲音只依 qg6.json、分軌曲線與 cue 對位判斷技術面，聽感不評。門檻以製作聖經 v2 為準（−14 LUFS、人聲對配樂 10–16 dB、音效峰值 ≤ −3 dBFS、LRA 下限），skill 已內建，不需「覆寫」說明。

第 2 輪起先做「回歸檢查表」：regression.md 每條逐一判 已修／部分／未修，附秒數證據。

再逐條判定（每條給 PASS/FAIL＋幀號或秒數證據）：
1 slideshow-risk：是否像「投影片換頁」——幕內有沒有真正的運動敘事、切點是否只是淡入淡出
2 暫停測試（M14）：任意秒暫停，內容層是否有意義地在變
3 版面姿態（V4）：全片 ≥3 種；每幕 ≥2 焦點、≥3 層
4 標語具體（C3）：文案有具體名稱與收益；無 AI 腔
5 換題測試（C4）：把主題名換掉片子還成立＝FAIL
6 字級、安全區、對比、文字是否被遮擋、互疊或出界（含 canvas 繪製的標籤／引線與字幕條的碰撞）；有真人素材時：faces.json 每個命中幀逐一判定「真無臉」或「誤報（側臉／淡入）」，再自行逐幀看遮罩進場、甩鏡、裁欄前後各 0.5s
7 節奏：開場第 1 秒是否抓人、高潮前是否有停頓、收尾品牌停留 ≥1s
8 和「業界水平」比：說出最像哪一類專業作品、差在哪
9 旁白片／劇情片（有口白或 cinematic）：旁白說到的動作畫面是否真的做到（G-Say），主角／主道具／主場景是否連戲
10 人與靈魂（SSOT 十二維的 D8／D9／D11／D12，各 1–5 分附理由；任一 ≤ 2 即 FAIL）：D8 一句話講得出要你相信什麼、D9 背後的人（第一人稱、自嘲、個性）、D11 看完想不想看他下一支、D12 起雞皮疙瘩的瞬間（寫出秒數）
11 聲音節奏（只看曲線）：純展示段配樂有沒有拉起、低點有沒有抽掉、高潮有沒有音效／drop 對位、全片是否「一樣大聲」

先列出全片所有必修，再判 VERDICT（不要只挑最顯眼的幾條）。
必修＝正常速度播放、一般觀眾會注意到的缺陷；需要暫停或放大才看得到的列「可選」。
每條必修寫具體修法，指到幕與秒數。
寫入 {video_dir}/qa/final-review.r{N}.md（不是 final-review.md），第一行必須是 `VERDICT: PASS` 或 `VERDICT: FAIL`（任何一條必修存在即 FAIL）。
除了 qa/review-r{N}/ 抽格與這一份報告，不要修改任何其他檔案。
```
