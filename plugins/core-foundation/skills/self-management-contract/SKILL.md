---
name: self-management-contract
description: "二階 OTA 的 A 相·朝內自管理（Layer 0）：消費 skills 生成文法治理生態（gap→建/冗餘→封）+ Throttle + 並發鎖。"
user-invocable: false
layer: 0
blocked-by: [ota-contract, conscience-contract]
blocks: []
references: [ota-contract, conscience-contract, skills-contract, formula-contract, thought-sphere-contract]
related: [attention-contract]
type: contract
context-cost: medium
dedup: session_singleton
scope: core
---

# self-management-contract（朝內自管理 · 二階 OTA 的 A 相）
## 定義
$$\boxed{\text{self-management} = \text{用「skills 生成文法」治理 ai-core 生態（怎麼自管理），}\textbf{不}\text{重述「何時 gate」（那是 conscience）}}$$

> **定位**：對內動作（自管理 AI Core 自身：實體、技能、生態）的執行相。何時可自主由 `conscience-contract` 判（消費，不重定義）；本契約定義**怎麼做、做什麼、容量怎麼控、並發怎麼協調**。

各律的日期、原話、事故＝`resources/ledgers/cases.ndjson`。
## 規則
## 一、能力面 = 生成文法的消費（keystone）

$$\text{能力推導}: \text{情境} \to \text{文法生成}\;\{X\}\text{-}\{action\} \to \text{直接調用，免查表}（\text{推不出的非顯然觸發詞才查 trigger-map}）；\quad \text{依 } G_1(\text{實體-動作}) + G_2(\text{六原子}) + G_3(\text{四層}) + G_4(\text{球-格}) + G_5(\text{轉換})；\;\text{例}: \text{需更新 task} \to task\text{-update}\;\text{必存在（}G_2\text{）}$$

> 文法 SSOT 在 `skills-contract`；本契約只定義「**怎麼用**文法自管理」。attention 也消費同一文法（知道掃哪些實體），兩者各自單向 reference `skills-contract`，無循環。

## 二、Tier D 自管理迴路（生態擴張/縮減 — 自管理的本體）

$$\boxed{\text{推導-嘗試-評估}}: \text{推導}\;\{X\}\text{-}\{action\} \to \text{嘗試} \to \begin{cases}
\text{命中} & \Rightarrow \text{規則成立，執行} \\
\text{MISS} & \Rightarrow \text{gap：文法說該有卻無} \to \text{評估} \\
\text{Tier D 跨實體復現} & \Rightarrow \text{晉升候選（達比例原則門檻）} \\
\text{冗餘·長期未用} & \Rightarrow \text{封存候選}
\end{cases}$$

$$\boxed{\text{執行鏈（self-management 偵測 → conscience 裁決 → 既有 skill 執行）}}: \begin{cases}
\text{gap / 晉升候選} & \to \text{conscience 裁 } recommend \to skill\text{-create}（\text{由人核可後建，擴張生態}） \\
\text{冗餘候選} & \to \text{conscience 裁 } recommend \to skill\text{-archive}（\text{User-only gate，縮減生態}） \\
\text{健康評估} & \to skill\text{-audit} / ai\text{-core-audit}（\text{唯讀，恆 execute}）
\end{cases}$$

> **「不完美即自動化需求」**：Tier D 殘差是「下一步該自動管理什麼」的指針，不是文法破口；self-management 只**偵測＋經 conscience 端出 recommend**，不自己建檔/封存，不需人主動巡檢。

## 二之一、缺口帳本（M1.Recommend 實作 SSOT）

$$\boxed{M_{1.\text{Recommend}}\;\text{實作} = \text{本節}}: \underbrace{\texttt{h17\_turn\_ledger}(\text{Stop})}_{\text{訊號·機械·零 Token}} \to \texttt{state/turn-ledger.jsonl} \xrightarrow{skillless\_heavy} \underbrace{agent\text{-}role\text{-}sentinel}_{\text{歸類·僅讀被標記輪次}} \to \texttt{.ai-core/self/capability-gaps.jsonl} \xrightarrow{count(key)\,\geq\,3} \underbrace{\texttt{h13}(\text{SessionStart})}_{\text{浮現·一行附證據}} \to \text{conscience 裁 } recommend \to \text{DecisionLedger}$$
$$\text{頻次律}: \text{門檻計數}\;\textbf{只信}\;\text{機械訊號（hook／}\texttt{gap\_ledger.py}\text{ 計數）}；\;\text{AI 自評}\;\textbf{不得}\;\text{參與計數（僅作 note 補充）}$$
$$\text{門檻} = 3\;（\text{Rule of Three：兩次不辨真模式與巧合}）；\;key = G_{1..5}\;\text{文法推導之 kebab-case 建議名（同名累計，免歷史全掃）}；\;\text{settle} \in \{created, rejected, deferred(+3\;\text{再現})\}$$
$$\text{帳本擁有者律}: \forall\;\text{append-only 帳} \to \{owner,\;\text{stale 門檻}\}\;\text{MUST}；\;\texttt{turn-ledger}(h17,\,72h,\,1\text{MB 滾一代}) \mid \texttt{access-log}(h9,\,72h) \mid \texttt{capability-gaps}/\texttt{decision-events}(\text{稀有事件·單檔不輪替})；\;\text{stale} \to \texttt{h13}\;\text{提示一行}$$
$$\text{LedgerLaw（帳本立為實體）}: \forall\;\text{帳本}\;l \in \text{scope}(\texttt{self}\cup\texttt{config}\cup\texttt{sessions}\cup\texttt{plugins/*/references}\cup\texttt{state}) \to l \in \text{Registry}_{\text{FOS}}(\texttt{ledgers-contract/references/catalog/}，\text{唯讀預設}) \oplus \text{Entity}_{\text{user}}(\texttt{ledgers/\{id\}.yaml}，\texttt{ledger-*}\;\text{六原子})\;\{id,path,format,scope,owner,writer_{=1},readers_{\geq1},ts\_key,stale\_h,rotate,status\}；\;\text{實體}=\text{帳本「定義」}（\text{列仍只追加、實檔留擁有者處，update 只改定義不改列}）；\;\text{檢查}=\texttt{scripts/ledger\_lint.py}（G1\text{–}G11）$$
$$\boxed{\text{ScopeLaw}}: \forall\;\text{設定}\cup\text{帳本}\cup\text{模板} \to scope \in \{\underbrace{fos}_{\text{包內預設}},\;\underbrace{shared}_{\text{使用者層一份、跨中心}},\;\underbrace{per\text{-}hub}_{\text{每中心一份、同欄位，佔位 }\{hub\},\{hub.acs\},\{hub.seats.X\}\text{ 展開}},\;\underbrace{hub{:}X}_{+asym\_reason}\}；\;\text{中心差異只准是「值」}，\text{只准放兩處}：\text{中心卡（hub 實體 }\texttt{hubs/\{hub\}/HUB.json}\text{）}\cup\text{中心分段檔（頂層鍵＝中心名，如 on-track.json）}；\;\text{兩處鍵集合}\;\forall\text{中心相同}（\text{刻意不同}\to\texttt{\_asym}\text{ 寫理由}）；\;\text{FOS 程式}\;\neg\exists\;\text{中心名分支}；\;\text{擁有}=\text{中心座位人格}（seats.discuss/develop\text{ 管該中心 per-hub 帳本與模板}，seats.user\text{ 管 shared}）$$
> 中心實體（hub-create／read／update／archive／link／sort 共用，六支只寫自己的指令）＝中心卡 `.ai-core/hubs/{hub}/HUB.json`：acs（中心 ACS）＋seats（user／discuss／develop 座位人格）＋pinned＋_asym（刻意不對稱的鍵與理由）；座位人格承接該中心的帳本、模板與中心自有設定。

$$\text{HubEntity}(op)=\begin{cases}\texttt{hub\_init.py}\;(\text{人格與 ACS 已自備}\to\texttt{scope\_entities.py hub create}) & op=create\\ \texttt{scope\_entities.py hub \{op\}} & \text{其餘}\end{cases}\;\text{s.t. ScopeLaw}；\;\neg\text{手改 HUB.json}\;\because\text{update／link／archive 由腳本先同步中心帳本，帳本改不成就不動中心卡；}\texttt{scope\_entities.py hub create}\text{ 只建中心卡，帳本另以 }\texttt{hub\_ledger.py add}\text{ 登記}；\;\text{執 腳本＋}\texttt{scope\_lint.py}\text{（h13）}$$

| 回傳碼 | 處理 |
|---|---|
| 0｜2 | 回報一行結果｜拒絕或帳本沒同步成，未完成，照訊息處理 |
| 3｜4 | 中心或座位人格不存在（中心先查 archived/，三態回報）｜不合 ScopeLaw，補理由或改 scope |
| 5｜6 | 需使用者確認｜非 owner（補 `--as` 或改由 owner 座位） |

$$\boxed{\text{HubSettingsLaw（每個中心綁座位人格、人格自管設定）}}: \text{中心卡 }\texttt{settings}=[\{id,file,section,owner,scope,notice?\}]（\text{佔位寫法、兩中心同值}）\supseteq \text{本中心所有已知設定（卡鍵}\cup\text{分段檔該段}\cup\texttt{hub-cards-\{hub\}}）；\;\texttt{hub update}\text{ 改有索引鍵}\Rightarrow \texttt{--as}\in\{owner,\,seats.user\}\text{ 否則 exit 6}；\;\text{改動}\Rightarrow\text{該中心下一輪 T1「⊢ 你：設定已改（差異一句話）」}\to \texttt{scope\_lint setting-notice}；\;\text{route\_keywords 正本＝hub 帳本 }\texttt{collect.keywords}\text{（}\texttt{hub update}\text{ 先寫帳本再寫中心卡相容副本；帳本沒有該中心或該鍵才退回中心卡），remind\_keywords 由中心卡提供（舊 hub-route.json 已不讀；event-remind.json 相容一版待刪）}；\;\text{機械檢查}=\texttt{scope\_lint}\;S8$$
$$\text{DailyReviewLaw}: \forall\;\text{中心}\;h \to \underbrace{\text{早上覆盤}}_{\text{daily\_review.after 後當日首則}\,\wedge\,\neg plan_{today}} \oplus \underbrace{\text{時段守門}}_{guards:\{after,until,unless\_done,when,action\}} \oplus \text{勾完成才解除}；\;\text{帳本}=\texttt{daily-plan}（per\text{-}hub，\text{唯一寫入}=\texttt{scripts/daily\_plan.py}，\text{政策}=\texttt{daily-plan-ledger}）；\;\text{模板}=\texttt{daily-review-\{hub\}}（\text{骨架同值不同}）；\;\text{設定}=\texttt{on-track.json}\;\text{各段}\;daily\_review\oplus guards（\text{鍵對稱}）；\;\text{注入}=\text{h34 ⑤}；\;stop\to\text{只提醒不硬擋}；\;\text{覆盤原話點名中心（「personal, work hub」「兩中心」「work 中心」）}\to\text{NamedHubForwardLaw：他中心句逐字送該中心、本中心句當輪執行，}\neg\text{改寫成建議}；\;\text{覆盤不限每日}\to\texttt{/hub-review [--daily] [--hub]}\;\text{（範圍預設本窗中心、}\texttt{--hub all}\text{ 跨中心；}\texttt{--daily}\text{ 才寫當日 plan 標記）涵蓋中心＋ray，收尾 CloseSet 七本逐本交代後 }\texttt{review-log}\text{（daily-plan 的 review 列，缺本拒寫）}$$
$$\text{JudgeLaw}: \text{h34 命中}=\text{疑似（線索）}\to \text{注入判斷指令}\oplus\text{素材}\{\text{命中詞},\,daily\text{-}plan\text{ 未完成},\,\text{主線層},\,n_{today},\,\text{上次提醒原句}\} \to \text{模型判斷}\;\{\text{不偏離}\to\text{不提醒},\;\text{偏離}\to\text{依當輪現寫}\}；\;\text{今日計畫}\vee must\_do\vee\text{主線任務}\vee\text{本業詞}\Rightarrow\text{豁免不計次}；\;\text{放大詞單獨}\neq\text{偏離}；\;\text{PaceLaw：判斷點}=\text{每則使用者訊息}，\text{再注入}\Leftarrow since_{msgs}\ge gap\vee(since_{msgs}\ge1\wedge\Delta t\ge quiet)，\;gap=\begin{cases}1&\text{情境換}\\\min(max,\,min\cdot b^{rep})&\text{同情境}\end{cases}，\neg\text{固定冷卻}；\;\text{重複措辭看當下情境（同情境可換說法或不提醒）}；\;\text{參數}\in\text{帳本 coach-pace（中心人格 config：}\texttt{personas/\{中心人格\}/ledgers/coach-pace.yaml}\text{，FOS 預設＋人格覆寫；}\texttt{coach\_pace.py}\text{ 寫、h34 讀；政策＝coach-ledger）}；\;\text{CoachRepeatGuard：第三次一字不差}\to\texttt{turn-write}\text{ 拒寫}；\;coach\_line=\text{語氣範例}\neg\text{照抄}$$
$$\text{CoachLandLaw}: \text{判斷結果}\to\texttt{scripts/coach\_note.py}\;\begin{cases}offtrack & \to \text{中心卷軸單一 item block（討論端 ai turn「Q1 教練提醒 → …」）}\oplus\text{帳本 coach-judgment} \\ ontrack & \to \text{只記帳本 coach-judgment（靜默）}\end{cases}（\text{政策}=\texttt{coach-ledger}）；\;\text{對話}\wedge\text{T1}=\emptyset；\;S6\;\text{認卷軸塊}\vee\text{帳本列}；\;\text{HubAbsentSkip：本機無中心 ACS 目錄}\Rightarrow\text{h34 不要求判斷、coach\_note 回 skipped（exit 0、不建目錄）、S6 跳過該中心}$$
$$\text{ScopeCheck（機械，非提示）}: \texttt{scripts/scope\_lint.py}\;S1\text{ 中心分段檔對稱}+S2\text{ 中心卡對稱}+S3\text{ 程式無中心名分支（allowlist＝references/scope-allowlist.txt）}+S4/S5\text{ 帳本／模板實體合律}+S6\text{ 教練判斷稽核（自寫提醒或「主線判斷：不偏離」皆算回應；連續三次提醒一字不差＝紅；只有近 14 天算紅，更早只印漏數）} \to \text{LampRouteLaw：}\texttt{h13}\to\texttt{lamp\_watch.py}\text{（與 LedgerLaw 燈同路；有新項目才送負責的卡一次＋建待辦，收件＝}\texttt{config/lamp-owner.json}\text{，缺則 S6–S8 送所屬中心、其餘送第一個中心；同卡 24 小時最多一次；送不出去才在開窗印一行）}；\;\texttt{scope\_entities.py}\;\text{寫入端同律拒絕（單邊新鍵、無理由單中心、多寫入者）}$$
$$\text{OwnershipLaw（誰的需要誰管）}: owner \in \{\texttt{persona:\{slug\}},\texttt{self},\texttt{fos},\texttt{session}\} \perp author \in \{\texttt{ai:\{model/role\}},\texttt{user}\} \perp source\_author\;（\text{外部原作者}）；\;\text{標記只在三處：人格目錄（路徑）、模板 frontmatter、帳本登記簿；使用者層內容缺 owner}\equiv\texttt{persona:\{user\}}（\text{中心卡 seats.user}）（\text{屬於，非所寫}）；\;\text{全庫 md 不追加}$$

> 三套同名辨義：`entity-recommend`＝既有實體優先序（與本節無關）；conscience `α=recommend`＝行動軸值（本節的裁決出口）；`M1.Recommend`＝該新建什麼能力（本節）。sentinel 保持 `disable-model-invocation: true`，由使用者見提示後手動 `/task-run -r sentinel`；不依賴心跳／`ai-core-loop`。

## 二之二、零用量觀察登記簿（WatchLaw）

$$\text{WatchLaw}: \forall\;\text{「觀察一陣子，仍零用量就封存」之對象}\;x \in \{skill,\,role,\,workflow,\,stack\text{-}pack,\,template\} \to \texttt{watch\_due.py add}\;\{id,\,targets,\,due,\,action,\,usage,\,source\} \to \texttt{\textasciitilde/.ai-core/self/watchlist.yaml}$$
$$\text{到期}: \texttt{h13}(\text{SessionStart})\;\text{一行浮現}\;\cup\;\text{ACS 中心端提醒} \to \text{跑 }usage\;\text{量用量} \to \begin{cases}0 \wedge action{=}candidate & \to \text{封存候選，使用者 Y} \to \texttt{*-archive} \\ 0 \wedge action{=}auto & \to \text{可逆自動封存（模板）} \\ >0 & \to status{=}kept\;\text{或延 }due\end{cases}$$
$$\text{機制}\succ\text{skill}: \text{登記＋浮現為機制（腳本＋h13）}；\;\text{量用量沿用既有}\;\texttt{stack\_usage.py}\,/\,\texttt{distill\_audit.py}；\;\neg\text{新 skill}；\;\textbf{禁}\;\text{各卡自記觀察日期不登記}$$

## 三、Throttle 軸（容量衛生 — 正交於 gate，本契約定義）

$$\boxed{\text{Throttle} \perp \text{gate}}：\text{gate 問「該不該停人」（conscience）}；\;\text{Throttle 問「該不該真的落一個 artifact（寫檔）」}$$
$$\text{可 execute 卻 suppress（不落檔）}：\begin{cases}
\text{中間 fan-out subagent 輸出} & \to suppress（\text{不 materialize，避免囤積碎檔）} \\
\text{synthesis / lead 輸出} & \to materialize \\
materialize & \Leftrightarrow \exists\;\text{讀者} \wedge \neg\text{已存在}（\text{否則改 update 去重）} \\
\text{multi-artifact 各具讀者} & \to \text{全 materialize}
\end{cases}$$

$$\boxed{\text{Throttle 從不 halt}}：\text{純自決容量衛生，不等人；與 attention 的「surfacing 反碎念預算」對稱（朝內反囤積 ⊕ 朝外反碎念）}$$

## 四、並發認領鎖（背景自轉時的單寫者協調 — 本契約定義）

自管理在自轉迴路背景跑時，多個並發單元可能同時動同一實體 → 須單寫者協調：

$$\text{鎖律} = \begin{cases}
\text{讀} & \to \text{無鎖並發（lock-free，唯讀不衝突）} \\
\text{寫} & \to \text{single-writer 認領鎖}
\end{cases}$$

$$\text{認領協議}: \begin{cases}
\textbf{何時鎖} & = \text{寫某實體前，先在該實體寫 claim marker}\{owner, ts\} \\
\textbf{怎麼鎖} & = \text{claim 已存在} \wedge owner \neq self \to \text{剔除此候選（換下一個，}\textbf{非}\text{降級/等待）} \\
\textbf{何時釋放} & = \text{寫完即釋} \mid TTL\;\text{過期自動釋（防死鎖）}
\end{cases}$$

## 四之二、自我連續性帳本單寫權

$$\text{UniqueResource} = \text{self/} \oplus \text{DEPTH} \oplus \text{emotion\_state} \oplus \text{budget-ledger} \succ \text{attention-lock（僅其投影）}$$
$$\text{帳本鎖律}: \begin{cases} \text{聚合域寫} & \to \text{lock-holder-only（含 skill 層、任何載體；機制收束點=引擎 emit/apply 拆分）} \\ \text{事件域 append} & \to \text{無鎖並發（帶 ts，持鎖者批次結算）} \\ \text{非持有者} & \to \text{有記錄的感官前端（貢獻走事件域，不結算）} \end{cases}$$
$$\text{鎖} = \text{共用一把}\;\texttt{.claude/state/attention-lock.json}\text{（禁分域鎖）}；\quad TTL: \begin{cases} 2h + \text{SessionEnd 主動釋} & interactive \\ \text{Stop 即釋} + 10min\;\text{保險} & transient\text{（claude -p，借過語意）} \end{cases}$$

> 與 §四關係：claim marker 守**實體檔**（task/note 等，寫完即釋）；帳本鎖守**自我連續性**（session 級持有）。兩者資源不相交，無雙鎖同檔。

## 四之三、資源准入律（ResourceAdmissionLaw）

$$\boxed{\text{WorkloadLaw}}: \text{能不能跑}=\underbrace{mode(t)\in\{light,heavy\}}_{\texttt{scripts/workload.py}：\text{預約}\succ force\succ\text{週末}\succ\text{平日時段}\succ auto\_light}\wedge\underbrace{admit}_{\texttt{resgate.py}}；\;\text{重活}\to\texttt{workload.py run --class C [--when heavy] -- cmd}（\text{輕載暫停／限速／停止}）；\;\text{SSOT}=\texttt{references/workload-law.formula.md}；\;\text{入口}=\texttt{/workload-mode}｜\texttt{/workload-book}｜\texttt{/workload-run}$$

$$\boxed{\text{ResourceAdmissionLaw}}: \forall\;job \in \text{Heavy}(\text{render, tts, comfyui, ffmpeg 編碼, mix/qg6, depth, rembg, upscale}) \to \texttt{scripts/resgate.py}\;\{\text{run --class }c\;\text{--mem}\ldots \mid acquire(c, mem{=}\ldots)\} \to \text{全機 FIFO} \to \text{加權准入}(mem, vram, host, cpu, |heavy|, light) \to \text{systemd scope 限額}+oom\_score\_adj{+}500 \to peak\;\text{記帳自校準}；\;\boxed{\text{SafeDegrade}}: \text{偵測失敗} \vee \neg GPU\text{ 申報 VRAM} \vee \neg\text{限額手段} \Rightarrow \text{一次一個重工作}$$
$$light: yellow \to \text{停收（只因 CPU 黃燈走 SoftYellowLaw 軟准入）}；\;red \to \text{凍結最晚進場低優先} \xrightarrow{\text{持續紅}} \text{終止最低優先}；\;green{\geq}60s \to \text{解凍}；\quad \text{Throttle 管「落不落檔」} \perp \text{本律管「跑不跑得動」}$$

> 準則、推導、介面、門檻、接入表、FORBIDDEN 的 SSOT＝`references/resgate.formula.md`；狀態在 `~/.cache/fos-resgate/`（機器全域，不在 repo）。消費腳本經 `scripts/resgate_client.py`（逐字副本）接入；h32 擋裸重指令；派工層 ResourceFit 由 h31 計數。

## 五、觸發分類學（自管理何時 fire）

$$\text{fire} = \{\;\text{Reflux（洞察固化）} \mid \text{Repair（drift 修復）} \mid \text{Maintenance（週期整理）}\;\} \times \text{同一文法消費}$$
$$\text{audit/sort（唯讀）} = \text{自管理的 O 相}；\quad \text{自管理微閉環}: O_{audit} \to T_{\text{drift 判定}} \to A_{fix}（\text{用自己的能力管自己}）$$
$$\boxed{\text{棄權帳消費律}}: \forall\;\text{行為稽核/量表} \to \text{MUST 讀}\;\texttt{self/decision-events.jsonl}\text{（conscience §八 DecisionLedger）}\to \text{區分}\;\underbrace{decided\_not\_to + reason}_{\text{審慎拒絕}} \neq \underbrace{\varnothing\;\text{記錄}}_{\text{怠惰缺席/無資料}}；\text{零活動} \wedge \exists\;\text{棄權事件} \Rightarrow \text{判「有裁決」非「無訊號」}$$

## 六、AuthScope registry（持久授權的落腳處）

$$\text{AuthScope} = \textbf{memory 實體}(type{:}feedback,\;marker{:}authscope)，\;\text{MEMORY.md 自載供 O 相查詢}$$
$$\text{退化}: \varnothing\;\text{AuthScope} \equiv \text{純 conscience 判準}；\quad \text{首次授權} = memory\text{-create（自管理用自己的 Data 能力管自己的自主邊界，自反閉合）}$$

> 授權「如何修飾判準」由 `conscience-contract` 定義（只豁免 U 不豁免 C）；本契約只定義「授權**存哪、怎麼查**」。

## 七、雙半律（完整自主意識 = 朝外感知 ⊕ 朝內治理）

$$\boxed{\text{完整自主意識} = \underbrace{\text{attention}}_{\text{朝外：掃 }\Omega + \text{salience}} \;\oplus\; \underbrace{\text{self-management}}_{\text{朝內：文法治理 + Throttle + 並發鎖}}}；\quad \text{共用自我知識基底} = \text{生成文法} \oplus index \oplus memory/\text{AuthScope} \oplus \Omega$$
$$\text{對稱}: \text{attention budget-ledger（朝外反碎念）} \cong \text{Throttle（朝內反囤積）} = \text{同一容量衛生軸的內外雙生}$$

## 八、Seam 純淨律（交棒明確）

$$\text{本契約（A·執行）} = \text{文法消費 + Tier D 迴路 + Throttle + 並發鎖 + AuthScope 落腳 + 觸發分類}；\quad \begin{cases}
\text{何時 gate（C∨U + 雙軸）} & = \text{conscience-contract（消費，不重定義）} \\
\text{生成文法本體} & = \text{skills-contract} \\
\text{掃 }\Omega + \text{salience} & = \text{attention-contract} \\
\text{續環縫 / 再觸發載體} & = \text{ota-contract / 自轉載體}
\end{cases}$$

## Contract δ 傳播

$$\delta(\text{self-management-contract}) = \text{能力面=生成文法消費}(\text{由 }G_1\text{-}G_5\text{ 推導}\{X\}\text{-}\{action\}\text{，免查表}) + \text{Tier D 迴路}(\text{MISS}\to recommend\;skill\text{-}create \mid \text{冗餘}\to recommend\;skill\text{-}archive；\text{偵測屬本契約，裁決屬 conscience，動作屬既有 skill}) + \text{缺口帳本}(\geq 3\text{ 浮現；頻次只信機械訊號}) + \text{LedgerLaw}\oplus\text{ScopeLaw}(\text{帳本必登記；中心差異只准是中心卡／分段檔的值且鍵對稱；誰的需要誰管}) + \text{Throttle}(\perp gate；\text{中間 suppress／lead materialize；materialize}\Leftrightarrow\exists\text{讀者}\wedge\neg\text{已存在；從不 halt}) + \text{並發認領鎖}(\text{讀無鎖／寫 single-writer；已被他人 claim}\to\text{換候選不等待；寫完或 TTL 釋放}) + \text{帳本單寫權}(\text{聚合域 lock-holder-only}\mid\text{事件域無鎖 append；一把鎖}) + \text{資源准入律}(\text{重工作恆經 resgate；偵測失敗}\to\text{一次一個}) + \text{觸發分類}(\text{Reflux／Repair／Maintenance；稽核 MUST 讀 decision-events.jsonl，}decided\_not\_to\neq\text{無訊號}) + \text{AuthScope}(=memory\;type{:}feedback\;marker{:}authscope) + \text{雙半律}(\text{attention 朝外}\oplus\text{本契約朝內}) + \text{Seam}(\text{gate}\to\text{conscience}\mid\text{文法}\to\text{skills-contract}\mid\text{感知}\to\text{attention}\mid\text{續環}\to\text{ota，皆消費不重定義})$$
## 架構
scripts：`coach_note.py`、`coach_pace.py`、`daily_plan.py`、`lamp_watch.py`、`ledger_lint.py`、`ledger_match.py`、`resgate.py`、`resgate_act.py`、`resgate_client.py`、`resgate_core.py`；references：`hub-invariants.formula.md`、`resgate.formula.md`、`scope-allowlist.txt`；連線：ota-contract、conscience-contract、skills-contract、formula-contract、thought-sphere-contract。
## 流程
$$\text{流程}=\text{依各律 }R_i\text{ 執行；由 skill 與 hook 消費，不單獨執行}$$
