---
title: formula-short-law（無素材公式短片製作律）
persona: fos
---
# FormulaShortLaw（無素材公式短片）

## 定義
$$\text{FormulaShort}=\text{公式}\to\text{程式}\to\text{畫面（無人聲、不用圖片或模型檔）}；\;\text{觀眾看完要帶走}=\text{「AI 不用任何素材，靠哪一招把這個東西做出來」}$$

## 規則（派工單全文附上，樣片逐條驗）
$$R_1\;\text{WhyFirst}:\;\text{片中有一拍講出妙招（一句話＋對應畫面變化），並交代在哪裡看得到這個現象}；\;∵\;\text{只秀公式觀眾不知道拿來做什麼}$$
$$R_2\;\text{MoveAtZero}:\;\text{第 1 秒畫面已在動（煙火＝正在炸開）}；\;\text{高潮放兩次：開頭先放、講解完再放更大的一次}$$
$$R_3\;\text{LooksReal}:\;\text{主體一眼認得出是那個東西：有體積、明暗、材質與環境；}\text{立體物全片維持立體（任何一格不可壓扁成線或片）}；\;\neg\text{像別的東西（貝殼像排泄物）}$$
$$R_4\;\text{ShowTheTerm}:\;\text{字幕提到的名詞（黃金螺線、焦散……）同一拍畫出來並標名}$$
$$R_5\;\text{TrueClaim}:\;\text{畫面與標題只宣稱查得到的事實；理想模型與實物不同要在畫面講明（杯底＝平行光得腎形線；乘 2 的心形只在燈放杯緣時）}$$
$$R_6\;\text{PlainTitle}:\;\text{標題用觀眾生活裡的說法問現象，不用「畫得出」這類作者視角；術語附中文（caustic＝焦散）}$$
$$R_7\;\text{OwnMusic}:\;\text{每部依題材氣質另選曲}；\;bgm\notin\{\text{同系列近 5 支 }\texttt{assets.ledger.json}\text{ 的配樂（含 }\texttt{derived\_from}\text{）}\}$$

## 流程
$$\text{派工}(\text{本律全文}+\text{稿}+\text{上一版使用者原話})\to\text{算圖}\to\text{抽格目視：第 0、1 秒與每一拍，逐條 }R_{1..7}\text{ 記 pass/fail}\to\begin{cases}\text{有 fail}&\text{退回重做，}\neg\text{送審}\\ \text{全 pass}&\text{上雲端待審}\to\text{回報附 Drive 資料夾網址＋檔名}\end{cases}$$
$$\text{稽核者}\neq\text{寫畫面的模型；寫畫面者在沙盒算不了圖}\Rightarrow\text{派工方算圖並目視，}\neg\text{以靜態檢查當通過}$$
