---
title: TmpPlacementLaw — AI 暫存檔放置律
source_skill: ai-core-contract
created: 2026-11-30
trigger: 要寫暫存檔、中間檔、給本人複製的長指令前按需載入；常駐層只留一行指路
note: 常駐層只留一行指路，本檔為全文；執行者＝h39_repo_tmp_guard.py
---

# TmpPlacementLaw

$$D:\;\text{TmpPlacementLaw}=\neg\text{AI 寫 repo 根 }\texttt{tmp/}\;(\text{h39 擋新建})；\;\texttt{tmp/}\text{ 只留本人自放輸入檔，AI 只讀}$$

$$R_1:\;\text{Place}(f)=\begin{cases}\texttt{\$CLAUDE\_JOB\_DIR/tmp/\{用途\}/}\;\text{（無 job：}\texttt{/tmp/aicore-\{用途\}-\{唯一後綴\}}\text{，開機＋30 天清）} & f\in\text{AI 自用中間檔（草稿、json、臨時腳本、[sub] 產出、下載暫存）}\\ \texttt{\textasciitilde/.ai-core/tmp/}\;\text{（KC 內回報寫 }\texttt{.ai-core/tmp/…}\text{，7 天 GC）} & f\in\text{給本人看或複製}\wedge\text{屬 AI Core／FOS}\\ \texttt{/tmp/cmd-\{用途\}-\{唯一後綴\}.sh}\;\text{（回報絕對路徑）} & f\in\text{給本人複製的一般長指令}\vee\text{非 AIC／FOS 交付檔}\end{cases}$$

$$R_2:\;\text{唯一後綴}\in\{\texttt{\$(date +\%H\%M\%S)},\,\texttt{mktemp}\}；\;\neg\text{固定檔名}；\;\because\text{多 job 共用 /tmp 會互蓋}$$

$$R_3:\;\text{子代理}\Rightarrow\text{一律寫絕對路徑}；\;\because\text{worktree 內相對 }\texttt{tmp/}\text{ 主線看不到}$$

$$R_4:\;\text{每個名為 }\texttt{tmp}\text{ 的目錄都自動清}：\begin{cases}\text{閒置 }7\text{ 天}\to\text{直接刪} & \texttt{\textasciitilde/.ai-core/tmp/}\\ \text{閒置 }14\text{ 天}\to\text{移到 }\texttt{\textasciitilde/.ai-core/tmp/repo-tmp-\{repo\}-\{原位置\}-\{yyMMdd\}/}\;(\text{再留 }30\text{ 天才刪})\oplus\text{記進原處 }\texttt{已移走清單.md} & \text{KC 根與 KC、}\texttt{\textasciitilde/.ai-core}\text{ 內各層（}\texttt{work/tmp}\text{、}\texttt{resources/tmp}\text{…）}\\ \text{同上，要 }\texttt{--repo}\text{ 點名} & \text{其他專案的根 }\texttt{tmp/}\end{cases}；\;\neg\text{移}\Leftarrow\text{活卡或所屬專案仍引用}\vee\text{有追蹤檔}\vee\text{未被 git 忽略}\vee\text{別的 git repo、}\texttt{.cache}\text{ 內第三方原始碼}；\;\because\text{h39 只防新增，舊檔沒人清；但裡面可能有本人的檔，}\neg\text{無聲刪}；\;\text{執 }\texttt{tmp\_gc.py}$$

$$R_5:\;\text{實體內可以有 }\texttt{tmp/}\text{（}\texttt{work/tmp}\text{ 等），但只放可重產的中間檔}；\;\text{要留的成品、報告引用的證據}\Rightarrow\text{放 }\texttt{tmp/}\text{ 以外}；\;\text{目錄名只用 }\texttt{tmp}\;(\neg\texttt{tmp-xxx}、\texttt{xxx-tmp})；\;\because R_4\text{ 只認 }\texttt{tmp}\text{ 這個名字，改名就沒人清}；\;\text{自律}$$

$$\delta(\text{TmpPlacementLaw})=\text{分類 }f\to\text{R}_1\text{ 選位置}\to\text{R}_2\text{ 唯一後綴}\to\text{R}_3\text{ 絕對路徑}\to\text{R}_5\text{ 要留的不放 tmp}；\;\text{執 h39；清理執 tmp\_gc}$$
