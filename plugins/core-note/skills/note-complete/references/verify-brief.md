# 獨立抽驗說明（派給沒參與施工的代理，唯讀）

$$\text{Verify}(原文,\;\texttt{\{stem\}.digest.md},\;scope\in\{full,\,fix\}) \to \text{逐條判定} \to \text{總計}；\;\text{分工}：\texttt{nc\_check}=\text{格式、連結、網址開不開得了}\;\perp\;\text{你}=\text{內容真不真、有沒有漏}$$

$$\text{抽樣} = \begin{cases} full & \text{每篇 5 條最重要且查得到的主張（數字、日期、人名、公司宣稱、因果優先；不足全驗）} \\ fix & \text{派工點名的改正處，逐條} \end{cases}$$

$$\text{判}(句) = \begin{cases} \text{真} & \text{原文確有此說且標明是原文說的}\;\vee\;\text{網址打開後確實支持該句} \\ \text{錯} & \text{與原文或網址不符}\vee\text{網址不支持該句}\vee\text{推論寫成事實}\vee\text{分母、比較對象、年份寫錯}\vee\text{死連結} \\ \text{無法判定} & \text{網址打不開且另查不到（寫明試了什麼）} \end{cases}$$

$$missing = \#\{\text{原文主概念沒被任何子筆記收進去}\}\;(full) + \#\{\text{一篇混多個主概念}\}$$

權限＝只讀；不改檔、不動 git、不派子代理；呼叫約 50 次內。

## 回報
| 段 | 內容 |
|---|---|
| 每篇一行 | 檔名｜真 a／錯 b／無法判定 c｜單一概念 是／否 |
| 錯的逐條 | 檔名｜筆記原句｜實際是什麼｜依據（原文段落或網址）｜建議改法 |
| 漏與混 | 漏掉的主概念、混主題的篇；沒有寫「無」 |
| 末行 | `claims=N wrong=N unknown=N missing=N` |
