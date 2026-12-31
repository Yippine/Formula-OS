---
name: distill-audit
description: "全域唯讀排查 FOS 內部 md 的精煉／模板化／formula 化：佔比、模板符合率、候選與封存。"
layer: 4
type: tool
context-cost: light
user-invocable: true
argument-hint: "[scan|lossless OLD NEW|laws] [--json]"
blocked-by: []
blocks: []
references: [formula-contract, self-management-contract]
related: [ai-core-audit, skill-audit, stack-pack-audit, note-distill]
iteration: eternal
scope: core
---
# Distill Audit（精煉校準器）
## 定義
> **精煉（簡單）和完整（系統）是槓桿兩端，所以精煉恆是方向，但不是為壓而壓。**

$$\text{SSOT}=\texttt{formula-contract}\;\text{RefineLaw}；\;\text{本 skill}=\text{全域排查入口}，\text{寫檔當下的檢查屬機制}（\texttt{h23}＋\texttt{template\_lint.py}；\text{提交當下}=\texttt{h43}\;\text{RefineGate}）$$

## 架構
scripts：distill_audit.py、law_lint.py、refine_lint.py、refine_score.py、hook_score.py｜references：law-baseline.json｜hooks：h23、h43（關係見流程）。

$$\texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/distill\_audit.py" scan [--json] [--days 30]} \to \begin{cases}\text{formula 佔比} & \text{skills／tasks references（排除 .plain.md 使用者可見檔）＋NL 偏多前五} \\ \text{模板} & \text{每份：命中數、近期抽 200 符合率、閒置天數、違規樣本} \\ \text{唯一律＋總數} & \text{同檔多模板衝突；}|T|>50\to\text{合併建議} \\ \text{候選} & \texttt{gap\_ledger}\;template{:}*\geq 3\;\text{未結算}\end{cases}$$
$$\texttt{lossless OLD NEW… [--cases C.ndjson…]} \to \text{硬事實缺漏（exit 1＝不過）}＋\text{邏輯三項自檢清單}；\;\texttt{--cases}\;\text{把案例帳解碼併入 NEW（quote 欄還原成引文行）}；\;\text{精煉提案前必跑}$$
$$\text{LawLint（壓縮引擎最小版）}: \texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/law\_lint.py" [--skill N…|--changed] [--json]} \to \{\text{律數},\text{律行},\text{補丁行（律行含 yyMMdd）}\}；\;\text{棘輪}=\texttt{references/law-baseline.json}，\text{律數或補丁行變多}\to⚠️\;\text{同輪指名合併／封存一條（一進一出）}；\;\text{恆 exit 0 只警告}；\;\texttt{--write-baseline}\;\text{只在精煉縮小後用}；\;\texttt{--add-missing}\;\text{只補新 skill，既有數字不動}$$
$$\text{RefineLint（規則海審查，RefineGate 量測器）}: \texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/refine\_lint.py" scan|gate [--staged|--changed]|file P} \to rs=patch+forbid+enum+prose+quote+log（log＝律文行含 yyMMdd／turn・中心編號／使用者引號原話／情緒敘述＝流水帳，\texttt{formula-contract}\;R_2；\texttt{scan --sort log}\;\text{依分項排行}；『』長引號同計；fence 內「律名＋日期」計 patch：∵ 換標點／藏 fence＝逃分，skill-def-template R6）；\;\texttt{scan}=\text{全 FOS md＋人格帳本排行}；\;\texttt{gate}=\text{對 HEAD}，rs\uparrow\to\text{exit 2（h43 擋 commit）}；\;\texttt{wrap OLD NEW}=\text{包殼偵測}：nl\downarrow\geq0.15\wedge(\text{舊 NL 子句原樣入 }\backslash\text{text}\{\}\geq 40\%\vee\text{白話少掉的中文字}\geq60\%\text{ 又長在公式行})\to\text{exit 2（精煉併回驗收用；換符號、改幾個字也抓得到）}；\;\texttt{dup [--skill 字首…]}=\text{跨 skill 重複行字數比＋兩兩相似候選（唯讀；像}\neq\text{能合併，先比條件差異）}；\;\text{審查流程}=\texttt{scan}\to\text{取前 N}\to\texttt{/task-run -w mece}（\text{分情境}）\to\texttt{-w refine}（\phi_{1..k}）\to\texttt{lossless}\to\texttt{gate}$$

$$\text{RefineScore（全域總分，執行目標判準用）}: \texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/refine\_score.py" score [--log F]} \to SCORE=\sum_s debt(s)\;(\text{低者佳})；\;debt=\sum rs+5\,|\text{缺格}|+\text{長度項}；\;\text{行為不變}=\text{硬閘}\{facts,front,wrap,longer,drap,delta,quote,probe\}，\text{未過}\Rightarrow debt=\max(\text{原},\text{現})+10；\;\text{每批}：\texttt{rank}\to\text{改}\to\texttt{probe-prompt}\to\text{非作者模型比對}\to\texttt{probe-record}\to\texttt{check}\to\text{commit}；\;∵\;\text{只看長度，刪規則就能得分}$$

$$\text{HookScore（hook 與設定檔，與 RefineScore 分開出分）}: \texttt{python3 "\$\{CLAUDE\_SKILL\_DIR\}/scripts/hook\_score.py" score|rank|check} \to SCORE\;(\text{低者佳})；\;\text{行為不變}=\text{語法樹相同}\vee\text{原列測試沒改過且全過}；\;\text{搬走的事故記}\;\texttt{hooks-contract/resources/ledgers/cases.ndjson}；\;\text{閘定義 SSOT＝檔頭}$$

## 規則
$$\text{CasesLaw}: \text{律文只留不變量＋一句為什麼}；\;\text{事故日期／使用者原話}\to\texttt{\{skill\}/resources/ledgers/cases.ndjson}\;（\text{event 帳，一行一事}\;\{law,date,src,quote,why\}；\text{SKILL.md 只放一行子目錄參照，不抄 schema}）；\;\text{搬移前後必跑}\;\texttt{lossless}；\;\text{寫入前 }quote,src\text{ 先過 }\texttt{.ai-core/plugins/private-patterns.md}\text{（命中即改寫或遮罩）}；\;\because\text{cases 隨包發布，到 ExitGate 才擋＝重工}$$

$$\text{後續}: \text{符合率低} \to \text{先依 DriftLaw 判模板是否過時（同偏離}\geq 3\to\text{提議改模板）}；\;\text{NL 偏多目錄} \to \text{列精煉提案（過 LosslessGate），不自動改寫}；\;\text{唯讀，除 --apply 二子命令只動登記表}$$

## 流程
$$\delta(\text{distill-audit}) = \text{scan}(\text{formula 佔比}\times\text{模板符合率}\times\text{唯一律}\times\text{候選}) + \text{lossless}(\text{硬事實}\oplus\text{邏輯自檢}) + \text{LawLint}(\text{律數}\times\text{補丁行棘輪，只警告}) + \text{RefineLint}(rs\;\text{排行}\times\text{h43 只降不升}) + \text{CasesLaw}(\text{事故}\to\texttt{cases.ndjson})$$
