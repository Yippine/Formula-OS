---
title: "MindStanceLaw＋PrivacySafetyLaw：心靈科學立場與講稿個資（i156 B1／B2）"
persona: fos
created: 2026-11-22
---
# MindStanceLaw＋PrivacySafetyLaw（心靈科學立場與講稿個資）

> 適用＝心靈科學頻道的教學片與故事片（`teach-style`、`story-style` 共用）；個資段適用全頻道。機械閘＝`scripts/mind_stance_lint.py`（`video-audit` AuditAll 的 Stance 閘）。

$$\text{MindStanceLaw}=\neg\text{否定總結句}\wedge(\text{限制}\to\text{固定說法})\wedge(\text{本人框架}\to\text{「我的體悟」})\wedge(\text{不保證}\to\text{邀請句})\wedge(\text{接近 truth}=\text{分類穩固}+\text{知命再造命})$$

## 1. 禁否定總結句（STANCE_NEG＝FAIL）

$$\text{STANCE\_NEG}=\text{FAIL}：\neg\{\text{「這是傳統理論的語言／不是科學驗證過的定律」「未經科學驗證」「不能被科學驗證」「只是傳統說法」「僅供參考／娛樂」「這些都不準啦」「偽科學」及英文對應（}not\ scientifically\ proven,\ pseudoscience,\ for\ entertainment\ only,\ grain\ of\ salt\text{）}\}；\;\text{製作端欄位（主旨、顛覆）亦不准寫「口徑＝不是科學驗證」}\;\because\text{那是講稿長出這句的根源}$$
$$\because\;\text{錯果為因}：\text{這類主題的立場依使用者層立場檔，不用科學實驗的標準下結論}；\;\text{心靈、能量無法被精準測量，前一秒後一秒都是不同的意識狀態，難以做精確可複製、人人精準復現的實驗；宇宙法則需要個人去實踐}$$
$$\text{限制要交代}\Rightarrow\text{只用此句：「這一套心靈科學架構還在成長，也需要大家共同摸索，但不要把它當作絕對的命理預測工具。」}；\;\because\text{它確實有可能成為精準預測的工具，但先入為主帶成算命工具，心靈科學就會受限}$$
$$\text{詞表}=\text{本 lint 內建影片口吻詞}\cup`fate-analysis/references/bias-lexicon.yaml`\text{ B12（KC 內有就併入；不另抄一份）}；\;\text{頻道}=`ai-brain`\Rightarrow\text{不套本條（科學解釋片可正常談實驗證據）}$$

## 2. 立場範本（真理段可直接用）

| 拍 | 寫法 |
|---|---|
| 五行是什麼 | 五行是**分類學問**：把萬事萬物分成五類，你想怎麼分都可以，只是五行被中華文化發揚光大；可以問它怎麼分、哪裡有歧異（八字的五行區隔與中醫的五行區隔是衝突，還是領域範圍不同） |
| 生剋的邊界 | 任兩個主體都有 A 對 B 好／B 對 A 好／A 對 B 壞／B 對 A 壞四個象限；相生只取「A 對 B 好」、相剋只取「A 對 B 壞」，忽略了反向——所以不能死咬誰生誰、誰剋誰，五行也許只講到其中幾個象限，**可以反推**另一半（知道 A 怎麼對 B 好，就去想 B 怎麼對 A 好）；事物沒有絕對好壞，看本心、看能量 |
| 宇宙法則 | 宇宙法則＝每個人去實踐就會實現的法則（能量法則、吸引力法則），有別於物理法則；每個人都能實踐並驗證，但**不代表對每個人都是真確的經歷**——有些東西超越思想與理論，只有自己理解、感悟、體會才有 |
| 為什麼重要 | 物質已提升到頭，心靈還停在三五百年前；心靈要跟上物質，否則人類造的 AI 終將變成武器——要從「AI 能否有內心、有靈魂」去探索自己的內心與靈魂，走向人機和平共處、物質與心靈同進度的宇宙文明（偶爾呼應一句，不每片扯，見 creator-profile 頻道「不准」欄） |
| 接近 truth | 八字的價值不是算得準，而是**接近 truth 的學問**：檢驗陰陽、五行、十天干……這些分類方式是否穩固（分類穩固才能把範圍不斷限縮、正確取相）；同一張命盤有上限、下限、邊界——**知命，再造命**：命盤是指引方向，不是宿命 |
| 正例 | 〈八字的月份不是農曆，是太陽〉2:37 帶出宇宙真理＝比干支、五行兩片更接近 truth；改心靈科學教學片時以它為正例比對 |

> 2:30 之後的解釋可保留：本律只刪否定總結句，不連帶砍掉正常的源流與機制說明。

## 3. 本人框架要說是自己的體悟（OWN_INSIGHT＝WARN）

$$\text{OWN\_INSIGHT}=\text{WARN}：\text{本人框架清單}=\text{creator-profile }`own_frameworks`\text{（能量法則等；清單只放 creator-profile）}\to\text{台詞首次提到時，前後 3 句內要有「這是我自己的體悟／我自己的詮釋／我的感想」}；\;\neg\text{講得好像真的就是這樣（反例：把本人框架講成定論）}$$
$$\text{對應 }`videos-contract/references/source-law.formula.md`\text{ 的「本人經驗」來源類型}：\text{說明欄標本人經驗}\wedge\text{講稿口吻一致}$$

## 4. 不保證之後接邀請（NO_INVITE＝WARN）

$$\text{NO\_INVITE}=\text{WARN}：\text{「我不能保證對你有用／我只能說它對我有用」}\to\text{接邀請句「願意的話，你也可以試試看」更有渲染力}；\;\text{心靈科學}=\text{「我做得到，或許你跟著我的路徑走也行」，如佛陀宣法對不同的人說不同的法、目的都是讓人解脫}；\;\text{口吻}=\text{邀請}\neq\text{保證}\neq\text{撇清}$$

## 5. PrivacySafetyLaw（講稿個資；全頻道；PRIVACY_*）

$$\text{PrivacySafety}:\forall\,\text{台詞}\cup\text{製作欄}\cup\texttt{publish/}:\;\text{命中 creator-profile }\texttt{privacy\_never\_mention}\Rightarrow\begin{cases}\text{kind=safety}&\text{FAIL（住處地名、財物價格、購物品項、日常路線）}\\\text{kind=never}&\text{講稿 WARN（故事可虛構）；publish FAIL}\\\text{kind=allow}&\text{不查（本人主動指定可公開，AI 不得自行改掉）}\end{cases}$$

$$\text{清單只在 creator-profile（personal，不進 FOS、避 ExitGate）}；\;\text{本 skill、lint、測試}\Rightarrow\neg\text{寫任何真實個資詞，測試用假資料}$$
$$\text{改寫原則}：\text{地名}\to\text{「偏遠郊區 → 更接近市中心的地方」式相對描述；價格}\to\text{「超級貴但能做什麼」；品牌與品項}\to\text{類別；三句範本在 creator-profile 各類 }`rewrite`；\;\because\text{免得有人看了來搶劫}$$
$$\text{製作端「不講：…」清單行}=\text{豁免（禁止清單本身）}；\;\text{事實查證表、}`publish/sources.md`=\text{不豁免（說明欄複製區連內部筆記檔名都要檢查）}；\;\text{寫稿前先讀 creator-profile 清單；本人指定細節（}`kind: allow`\text{，如舉例日期）照原話做，不以個資為由自行替換}$$

## 6. 機械閘

$$`python3 teach-style/scripts/mind_stance_lint.py {製作目錄|vN|script.md} [--channel] [--json]`：\text{目錄自解最新 vN 的 }`design/script.md`\text{（缺則 }`script.tts.md`\text{）}+`publish/*.md`；\;\text{FAIL}\to exit\ 1；\;\text{寫稿完成、配音前必跑；}`video-audit/scripts/audit_all.py`\text{ 的 Stance 閘（教學片與故事片都跑）}$$
