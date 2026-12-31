---
persona: fos
---

# 角色造型圖做法（業界慣例摘要＋本 skill 對應）

## 角色 sheet 慣例

| 慣例 | 要點 | 本 skill 對應 |
|---|---|---|
| Turnaround（轉面圖） | 正、3/4、側、3/4 背、背五視角；同比例、同尺度、中性姿勢，是角色的唯一真相來源 | `anchors/` 固定參考圖（前後合圖、全身錨）每次都上傳，不重生 |
| Pose sheet（姿勢表） | 全身、角色常做的站坐姿與手勢；一張多姿勢同光源 | pose sheet：單排全身、白底、平光、只留接地陰影 |
| Expression sheet（表情表） | 基本情緒組（中性、開心、難過、生氣、驚訝、擔心、懷疑），再依角色個性加誇張款 | actexp sheet 的 6 格表情；daily 門檻 18 格≈三輪不重複 |
| 鎖定設計 | 進量產前先定稿，之後不改辨識特徵 | 真人角色只寫「與參考圖 100% 一致」；換裝類型（節慶、扮演）改用 `lock_costume`，臉與體型仍鎖 |
| 每格描述到肌肉 | AI 生圖易把表情收斂成同一微笑 | 每格寫眉、眼、嘴具體動作，negative 加 same smile repeated |

## 季節限定造型（節慶 skin）慣例

- 先建「關鍵節日行事曆」，不臨時想；素材需要迭代與重生時間，所以提前做（行銷業常見 1～2 個月；本頻道每節只 2 張，取 1～2 週）。
- 限定造型＝主題服飾＋道具＋色系，角色本體不變；數量少、只在節期上架。
- 節後不要晚到才上：生成窗過了就標「盡快」，造型期結束即不再列。

## 類型分類與門檻設計理由

- **兩軸正交**：版型格位（站／坐／趴／動作／表情）由使用者定死；題材（daily、back、dance…）是一批一個的修飾，所以「主持人 3 站 3 坐」在跳舞批也一樣，只是姿勢變成舞姿。
- **daily 門檻**＝約三張 sheet：封面挑圖要有選擇，又不無限生。
- **back** 排第二：使用者點名、而且轉面圖慣例本來就需要背面；背面表情看不到，actexp 可改成動作多、表情少（轉頭回望）。
- **rare**（跳舞、運動、奇特古怪、職業扮演）各 1 套（奇特古怪範圍最寬給 2 套）；全滿後 AI 自選或在 `taxonomy.yaml` 新增類型。

## 節慶日期規則

- 國曆固定日、農曆（`lunar_table` 2025～2040，由 lunardate 生成並抽驗）、第 n 個星期幾（母親節）、節氣（清明、冬至用壽星公式）。
- 連假：依 114.05.28《紀念日及節日實施條例》與人事總處說明，放假日逢週六補前一個上班日、逢週日補後一個上班日；春節逢週末則順延到春節後。小年夜起放、教師節、光復節、行憲紀念日（12/25）為 114 年新增放假日。彈性放假與補班以人事總處當年行事曆為準。
- 和平紀念日屬紀念性質，`enabled: false` 不換造型，只列連假。

## 來源

- [Model sheet — Wikipedia](https://www.wikipedia.org/wiki/Model_sheet)
- [Character Sheets (2026): The Blueprint for Consistent Animation — CG Wire](https://blog.cg-wire.com/character-sheet-animation)
- [How To Make An Amazing Character Design Sheet — CharacterHub](https://characterhub.com/blog/character-resources/character-design-sheet)
- [How to Create a Character Reference Sheet With AI — Kapwing](https://www.kapwing.com/resources/how-to-create-a-character-reference-sheet-with-ai/)
- [Designing Engaging Holiday Events — Meta Developers](https://developers.meta.com/horizon/blog/designing-engaging-holiday-events/)
- [How to plan a seasonal marketing campaign — HubSpot](https://blog.hubspot.com/marketing/seasonal-marketing-campaign-guide)
- [Storm8 CEO on holiday and seasonal game updates — App Developer Magazine](https://appdevelopermagazine.com/storm8-ceo-perry-tam's-insights-into-holiday-and-seasonal-game-updates/)
- [紀念日及節日實施條例（臺中市政府附全文）](https://tcrt.taichung.gov.tw/df_ufiles/030/紀念日及節日實施條例.pdf)
- [新增國定假日與條例內容 — 台灣英文新聞](https://www.taiwannews.com.tw/zh/news/6106365)
- [補假安排說明 — 台灣英文新聞](https://www.taiwannews.com.tw/zh/news/6121490)
