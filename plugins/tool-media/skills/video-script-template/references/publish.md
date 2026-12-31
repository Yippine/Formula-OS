# ⑤ 發布包裝骨架（publish：`publish/metadata.md`）

> 用在：每支要發的片。`video-package` 讀本檔組 YouTube／B 站說明欄；Shorts 預告（9:16、30–60 秒）也在這裡寫文案。

```skeleton
---
video: {slug}
channel: {creator-profile channels 的 key}
platforms: [youtube, bilibili, douyin] | [xiaohongshu, douyin, threads, x]
created: {YYYY-MM-DD}
---

## 標題
- 主標（中／英）：{…}（不出現主旨字眼；可用反直覺、數字、具體物件）
- 備選 2 個：{…}

## 封面字
- ≤ 8 個中文字／≤ 5 個英文字：{…}
- 封面圖 `publish/thumb.jpg`（1280×720）；同目錄放上傳用字幕 `publish/{slug}.en.srt`、`publish/{slug}.zh-TW.srt`

## 說明欄
{2–3 句：這片會給你什麼（承諾）}

章節：
00:00 {…}
{…}

{頻道簽名一行（creator-profile channels 簽名欄）}

## 配樂署名（照 `out/credits.txt` 整段貼上；CC BY 必含：曲名、作者、來源網址、授權名稱＋連結）
"{曲名}" by {作者} — {來源網址} — licensed under {CC BY x.x} ({授權連結})

## AI 標示
- 上傳時勾「經過變造或合成的內容」：{寫實 AI 人物／本人 T4 修圖／AI 人聲}（有任一即勾）
- 說明欄一行：本片畫面與旁白部分由 AI 生成。／Parts of the visuals and narration in this video were generated with AI.

## Shorts 預告（9:16，30–60 秒，`video-reframe` 剪最強的一波高潮＋問題）
- 片段：{起訖秒}
- 標題：{…}；related video 連到本片

## 申訴備忘（被 Content ID 認領時）
- 用上面配樂署名的授權連結申訴；Jamendo 曲目可請其釋放認領
- 要營利：避開 CC BY-NC 曲目
```
