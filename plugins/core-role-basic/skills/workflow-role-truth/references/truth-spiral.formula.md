---
title: "求真螺旋 formula def（workflow-role-truth SSOT）"
skill: workflow-role-truth
version: 2
created: 2026-11-04
---

# 求真螺旋（Truth Spiral）

## 一、命名律 NameLaw

$$\text{Name} = \{slug{=}\texttt{truth}\;(\texttt{workflow-role-truth}，\texttt{/task-run -w truth}),\;\text{正式名}{=}\text{求真螺旋},\;\text{口語別名}{=}\text{尋求真理}\}$$

$$\text{DeliveryClaim} = \text{目前最佳答案} \oplus \text{信心分數} \oplus \text{未決問題}；\;\neg\text{宣稱「找到真理」}$$

> 「尋求真理」「真理 workflow」「求真」皆解析到本 role；中文文件一律寫正式名「求真螺旋」。

## 二、主公式

$$\text{Truth}(Q, d) = \text{Frame}(Q) \to \text{DepthLaw}(d_0) \to \text{params}(d) \to \underbrace{\text{human-gate}(\text{計畫確認})}_{\text{唯一開跑前閘}} \to *\big(\text{Round}_n \to \text{LiftCheck},\; until{:}\;\text{Halt}\big) \to \text{Synthesis} \to \underbrace{\text{human-gate}(\text{停機呈報})}_{\text{唯一停機閘}}$$

$$\text{GateLaw} = \text{中途全自動}；\;\text{human-gate} \in \{\text{開跑前},\;\text{停機時}\}\;\text{僅此兩處}$$

## 三、Frame（第 0 步，只跑一次）

$$\text{Frame}(Q) = \{Q_0,\;\text{GoalCard},\;\text{成功判準},\;H_{1..k}(p_i^{0}),\;\text{depth}(d_0,\text{features}),\;\text{ScanPlan}\} > \text{Ledger.frame}$$

$$\text{GoalCard}（\text{i03 pilot F1}）= \{\text{決策用途}(\text{結論拿去做什麼}),\;SQ_{1..m}(\text{要回答的具體問題清單}),\;\text{不關心範圍}\}；\;\text{一句話目標} \Rightarrow \text{不足，須展開成 } SQ$$

$$\text{ScanPlan} = \exists\;\text{開源專案候選} \Rightarrow \text{ScanTierLaw}(\text{GoalCard}) \to \{(repo_j, L_j, \text{子系統}_j, SQ_j, \text{預估成本})\}；\;\neg\exists \Rightarrow \varnothing$$

$$\text{PlanConfirm}（\text{F7}）= \text{gate}_{plan}\;\text{必列}\;\{Q_0, \text{GoalCard}, H_i, \text{ScanPlan}+\text{預估成本}\}；\;\text{掃碼成本於此一次確認，中途不再問}$$

## 四、Round（每輪）

$$\text{Round}_n = \underbrace{\text{research}(Q_n \ominus \text{Ledger.queries}) \oplus \text{Scan}(\text{ScanPlan}_n)}_{\text{① 原料}} \to \underbrace{(\text{mece}\,\&\,\text{sese}_{cov}\,\&\,\text{pareto}) \oplus \text{Grade}}_{\text{② 結構化}} \to \underbrace{\text{audit} \mid \text{compare}}_{\text{③ 評估}} \to \underbrace{\text{chain} \mid \text{strategy-tree}}_{\text{④ 深挖}} \to \underbrace{\text{BestPractice} \oplus \text{Breakthrough}_{D}}_{\text{⑤ 產出}} \to \text{Ledger.update} \to (\Delta_n, \overline{conf}_n)$$

$$\text{SeseSplit} = \begin{cases}\text{sese}_{cov}\;(\text{第②步}) & \to \text{評原料覆蓋：調研有無漏面向／漏來源／漏反例} \\ \text{sese}_{concl}\;(\text{audit 內}) & \to \text{評結論本身：推理是否 Simple・Effective・Systematic・Exhaustive}\end{cases}$$

$$\text{Select}_{③} = \begin{cases}\exists\;\text{兩強候選互比} & \to \text{compare} \\ \text{otherwise} & \to \text{audit}\end{cases}\qquad \text{Select}_{④} = \begin{cases}\text{多方案相剋} & \to \text{strategy-tree} \\ \text{單鏈因果／前提可疑} & \to \text{chain}\end{cases}$$

$$\text{CounterLaw}（\text{每輪主動反證}）= \forall\;\text{關鍵主張 } c: \text{查詢}\{c\text{ 失敗案例},\;c\text{ 批評},\;c\text{ 替代方案}\} \in \text{Round}_n.①；\;\text{audit 的 steelman→critic 攻推理，CounterLaw 攻證據}$$

$$Q_{n+1} = Q_n \oplus \text{gaps}_n \oplus \text{反證查詢}_n \oplus \text{待驗突破解}_n\quad(\text{改寫問題，}\neg\text{原題重搜})；\;\text{ScanPlan}_{n+1} = \text{ScanEscalate}(\text{Ledger})$$

$$\text{BreakthroughLaw} = \text{突破解初始證據}{=}D \wedge \text{status}{=}\text{待驗}；\;\text{通過 LiftVerify 或下一輪取得 A／B 證據} \Rightarrow \text{已驗}$$

## 五、證據分級 GradeLaw（簡化 GRADE）

$$\text{Grade} = \begin{cases} A & \text{一手：原始碼實讀（附 repo@sha）、官方文件、論文、規格} \\ B & \text{可信二手：知名技術媒體、多源一致的整理} \\ C & \text{單一部落格、廠商說法、README／留言（未經程式碼核對）} \\ D & \text{推測、未證實、突破解} \end{cases}$$

$$\text{KeyClaimGate}: \text{關鍵主張成立} \Leftarrow \ge 1A \vee \ge 2B_{\text{獨立}}$$

$$conf(c) = \text{clamp}_{[0,1]}\big(base(\max grade) + 0.1\cdot[\ge 2\text{ 獨立來源}] + 0.1\cdot[\text{反證搜尋無反證}] - 0.3\cdot[\exists\text{ A／B 反證}]\big)；\;base = \{A{:}0.8, B{:}0.6, C{:}0.35, D{:}0.15\}$$

## 六、收斂閘 HaltLaw（可機械判定）

$$\text{Halt} \Leftarrow \underbrace{n \ge N_{min}(d) \wedge (n{=}1 \vee \text{Stable}_2) \wedge \Delta_n < \varepsilon \wedge \overline{conf}_{key} \ge \theta(d) \wedge \neg\text{Trigger}}_{\text{收斂}} \;\vee\; n \ge N_{max}(d) \;\vee\; \text{calls} \ge B(d) \;\vee\; \text{使用者喊停}$$

$$\text{Stable}_2 = \text{連 2 輪主推薦不變} \wedge \text{Jaccard}(\text{關鍵主張集}_{n}, \text{關鍵主張集}_{n-1}) \ge 0.8$$

$$\Delta_n = \frac{|\text{本輪新增且 grade} \ge B\text{ 的主張}| + |\text{被推翻或 } |\Delta conf| > 0.2\text{ 的主張}|}{|\text{Ledger 關鍵主張總數}|}$$

$$\text{NoAutoContinue} = n \ge N_{max} \wedge \neg\text{收斂} \Rightarrow \text{停機呈報}(\text{未收斂原因} + \text{建議再跑方向}) \to \text{human-gate}；\;\neg\text{自動續跑}$$

$$\text{Params} = \text{params}(d)\;(\text{§十二})；\;\varepsilon{=}0.15,\;k{=}2；\;\text{覆寫}\;\texttt{-n}／\texttt{--min}／\texttt{--budget}／\texttt{--depth} \Rightarrow \text{寫入 Ledger.frame}$$

$$\text{HaltLabel} = \{\text{收斂},\;N_{max},\;\text{budget},\;\text{lift 觸頂},\;\text{喊停}\}；\;\text{非「收斂」者 Synthesis 必標「因上限停」＋未解矛盾，}\neg\text{冒充真收斂}$$

## 七、ScanTierLaw（開源專案掃描判級，D3）

$$\text{ScanTierLaw} = \text{GoalFirst}(\text{找什麼} \wedge \text{為何調研此專案}) \to \text{TierSelect}(\text{Goal}) \to \text{AutoScan} \to \text{成品} \oplus \text{可再深掃區塊建議} \to \text{使用者給方向}$$

$$\text{Tier} = \begin{cases}
L0\;\text{定位} & \text{metadata／README／網路文章} \to \text{只准定位候選，}\neg\text{結構性結論} \\
L1\;\text{核心} & \text{核心模組＋架構＋主流程＋最新版本／最近 commit} \\
L2\;\text{目標深掃} & L1 \oplus \text{與 Goal 直接相關的子系統逐檔深讀} \\
L3\;\text{全量} & \text{僅在明確需要時}
\end{cases}$$

$$\text{TierSelect}(\text{Goal}) = \begin{cases}
\text{只需知道「是什麼／有沒有」} & \to L0 \\
\text{選型、架構借鑑、評估是否採用} & \to L1 \\
\text{借鑑或複製某一機制、排查特定行為} & \to L2(\text{該子系統}) \\
\text{fork 接手、遷移、安全審計、使用者明說全量} & \to L3
\end{cases}；\;\text{預設}{=}L1\;\text{（凡要下結構性結論）}；\;\neg L3\;\text{預設}$$

$$\text{AutoScan}(repo, L) = \begin{cases}
L0 & \to \texttt{repo-create}\;(\neg\texttt{--deep}) \\
L1 & \to \texttt{repo-create --deep} \mid \texttt{repo-update --deep}\;(\text{已存在}) \\
L2 & \to L1 \to \texttt{repo-update --research \{子系統\}} \\
L3 & \to L1 \to \forall\,\text{子系統}: \texttt{repo-update --research}
\end{cases}$$

$$\text{TierBySQ}（\text{F1}）= \forall\,SQ_i: \text{對到子系統} \to L2(\text{該子系統})；\;\text{對不到} \to L1\;\text{先找出子系統，下一輪再升}$$

$$\text{L1Recipe}（\text{F2，「核心」的操作定義}）= \text{入口點}／\text{build 設定} \to \text{一條真實主流程端到端追蹤} \to \text{測試當行為規格} \to \text{最近 commit}／\text{最新 tag}／\text{近期變動熱點}；\;\exists\;\text{code-graph 索引} \Rightarrow \texttt{code-graph-query path／neighbors}\;\text{輔助}；\;\text{出口證據}=\{\text{讀過的入口檔},\;repo@sha,\;\text{日期}\}$$

$$\text{FreshnessLaw}（\text{F3}）= \text{A 級程式碼主張} \Rightarrow \text{必附 } repo@sha+\text{日期}；\;\text{再引用時 HEAD 已前進} \Rightarrow \text{該主張重驗（ensure\_code pull 後比對）}$$

$$\text{DocDriftCheck}（\text{F4}）= \text{README}／\text{文章宣稱的功能、數量、指令} \to \text{進結論前以程式碼核對}；\;\neg\text{核對} \Rightarrow grade \le C$$

$$\text{ScanBudget}（\text{F5}）= \text{每輪}\;|L1\text{ repo}| \le 3 \wedge \text{每 repo}\;|L2\text{ 子系統}| \le 2；\;\text{由 pareto 挑}，\text{其餘} \to \text{RescanHint}$$

$$\text{ScanEscalate}: \text{關鍵主張 } c \text{ 依賴某 repo} \wedge conf(c) < \theta \wedge \text{現級} < L2 \Rightarrow \text{下一輪該子系統升一級}；\;\text{不升至 } L3$$

$$\text{RescanHint}（\text{停機呈報必附}）= \{(repo, \text{子系統}, \text{建議級}, \text{理由})\}$$

## 八、跨輪記錄檔 LedgerLaw（防重搜、可續行）

$$\text{Ledger} = \texttt{\{T\}/references/\{item-id\}\_truth-ledger.md}；\;\forall\,\text{Round}_n: \text{Read}(\text{Ledger}) \to \ldots \to \text{Append}(\text{Ledger})；\;\neg\text{覆寫既有列}$$

```yaml
frame:        {Q0, goal_card: {purpose, scan_questions: [SQ1], out_of_scope}, success_criteria,
               depth: {features: {kind, stakes, uncert, evidence, breadth}, d0, source: auto|override}, params: {d, n_min, n_max, eps, theta, calls_budget, scan_ceiling}}
hypotheses:   [{id: H1, text, p0, p_now, status: open|supported|refuted}]
queries:      [{round, q, kind: main|gap|counter|breakthrough}]          # 已搜，下一輪 ⊖
sources:      [{id: S1, ref: url|repo@sha, grade: A|B|C|D, round}]
claims:       [{id: C1, text, key: true|false, grade, conf, sources: [S1], status: open|held|refuted, round}]
scans:        [{repo, tier: L0|L1|L2|L3, subsystem, sq: [SQ1], sha, scanned_at, entry_files_read: [], round}]
rounds:       [{n, delta, conf_key, main_rec, calls_used, triggers: [], lift: none|lift|halt_report, d_after, halt_check}]
rescan_hints: [{repo, subsystem, suggested_tier, why}]
```

## 九、最終綜述 SynthesisLaw（結論先行）

$$\text{Synthesis} = ①\,\text{一句結論}+\overline{conf} \to ②\,\text{建議行動} \to ③\,\text{業界最佳實踐（附 grade）} \to ④\,\text{突破解（已驗／待驗）} \to ⑤\,\text{反證與未決問題} \to ⑥\,\text{停機原因}+\Delta\text{ 曲線} \to ⑦\,\text{RescanHint} \to ⑧\,\text{Ledger 路徑}$$

## 十、落點 OutputLaw

輸出路徑（每輪／跨輪／終稿／task-run 管的 tracking）見 `../SKILL.md` Output Spec。

$$\text{AdHocScope} = \sim(-t\;T) \Rightarrow \texttt{task-create}(\text{truth-\{英文 kebab slug\}},\;\text{最小作用域}) \to \text{RoleMode}；\;\text{理由}=\text{Ledger 與輪次檔須可續行}$$

## 十一、編排約束 OrchestrationLaw

$$\text{外層迴圈} \in \text{main}；\;\text{research 節點由 main 直派}（[sub]\text{ 巢狀上限 3 層}）；\;\neg\text{嵌套 ts-build／ss-build}；\;\texttt{--exhaustive}\;\text{僅第 1 輪可選}；\;\text{strategy-tree 判斷節點恆留 main}$$

## 十二、深度律 DepthLaw（自適應深度，連續範圍）

$$d_0 = \text{clamp}_{[0,1]}\big((0.35\,\kappa + 0.25\,s + 0.25\,u + 0.15\,b)\cdot(1 - 0.5\,e)\big)；\;\kappa=\{\text{fact}{:}0.1,\text{select}{:}0.4,\text{mechanism}{:}0.6,\text{frontier}{:}0.85\}$$

$$\text{features}（\text{Frame 時 main 估，各}\in[0,1]）= \{s{=}\text{利害}(\text{不可逆／FOS 律／架構}\uparrow),\;u{=}\text{不確定度}(\text{來源分歧、無共識}\uparrow),\;e{=}\text{已知證據量}(\text{ledger／notes／repo 已有}\uparrow\Rightarrow d\downarrow),\;b{=}\text{廣度}(|SQ|、\text{候選數})\}$$

$$\text{params}(d) = \{N_{max}{=}1{+}\text{round}(2d),\;N_{min}{=}\min(N_{max},\,1{+}[d{\ge}0.35]),\;\theta{=}0.70{+}0.15d,\;B{=}40{+}140d\;\text{calls},\;\text{subs/輪}{=}1{+}[d{\ge}0.5],\;\text{queries/sub}{=}4{+}\text{round}(8d),\;L_{ceil}{=}L1{+}[d{\ge}0.5],\;\text{full16}{=}[d{\ge}0.85]\}$$

$$\text{band}（\text{僅顯示，不另分檔}）= \text{lite}(d{<}0.25：③④ \text{ 併入 main 一步，}\neg\text{派 audit／chain}) \mid \text{standard} \mid \text{deep}(d{\ge}0.6)$$

$$\text{Override} = \text{使用者原話} \succ \texttt{--depth}\;d \succ \texttt{-n}／\texttt{--min}／\texttt{--budget}\;(\text{單項覆寫}) \succ \text{auto}；\;\text{原話強調「深入／徹底」} \Rightarrow d \ge 0.7\;(\texttt{--floor})；\;\text{判級器}=\texttt{scripts/truth\_depth.py frame}$$

$$\text{FrugalDefault} = d\;\text{偏低起跑（證據會再拉高），}\neg\text{預先給滿}；\;d{<}0.25 \wedge \text{第 1 輪收斂} \Rightarrow \text{單輪出結論}$$

## 十三、升維律 LiftLaw（深度回溯＋螺旋升維）

$$\text{Trigger}_n = \{\text{contradiction}：\exists\,c_i \perp c_j,\;key,\;grade \ge B\} \cup \{\text{premise}：\exists\,H_i\;p_0{\ge}0.5 \to \text{refuted} \vee \text{GoalCard 前提被 A／B 推翻}\} \cup \{\text{breakthrough}：\text{BT}_D \text{ 若成立將改主推薦}\}$$

$$\text{LiftCheck}（\text{每輪 HaltCheck 前，外部判定，}\neg\text{模型自述}）= \texttt{truth\_depth.py lift}(d, n, \text{lifts}, \text{calls}, \text{Trigger}_n) \to \begin{cases}\text{none} & \to \text{HaltLaw 照常} \\ \text{lift} & \to d \mathrel{+}= \min(0.2\,|\text{Trigger}|, 0.4) \to \text{params}(d)，N_{max} \ge n{+}1 \\ \text{halt\_report} & \to \text{停機呈報}(\text{觸發}\oplus\text{建議回溯方向})\end{cases}$$

$$\text{Backtrack} = \begin{cases}\text{contradiction} & \to \text{升維改題}：Q' = \text{使兩方同真的條件／更高層變數}，\text{opus 裁決節點（synthesis）僅此時派} \\ \text{premise} & \to \text{回溯 Frame 重寫 } H_i／\text{GoalCard，重算依賴主張} \\ \text{breakthrough} & \to \text{LiftVerify 專輪取 A／B 證據，未驗}\neg\text{改主推薦}\end{cases}$$

$$\text{LiftCap} = \text{lifts} \le 2 \wedge n \le 4 \wedge \text{calls} \le 220 \wedge \text{同一矛盾 id 只升 1 次}；\;\text{觸頂仍有 Trigger} \Rightarrow \text{halt\_report} \to \text{human-gate}；\;\texttt{--no-lift} \Rightarrow \text{有 Trigger 即停機呈報}$$

節點模型與 StageCapLaw 見 `../SKILL.md` NodeModelLaw。
