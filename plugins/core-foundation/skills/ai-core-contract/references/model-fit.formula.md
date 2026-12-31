# ModelFitLaw — 子代理模型委派判準（SSOT）

> 來源與證據：`ai-core-contract/resources/ledgers/cases.ndjson`（law＝model-fit）。判準表住模型帳本、預設 sonnet；本檔只定規則。

## 模型帳本（ModelChoiceLaw）

$$\text{Book}=\underbrace{\texttt{references/model-choice.json}}_{\text{FOS 預設}}\oplus\texttt{personas/fos}\oplus\underbrace{\texttt{personas/ray}}_{\text{使用者本人習慣}}\oplus\text{本窗人格}\;（\texttt{ledgers/model-choice.yaml}，\text{config overlay：只寫要改的鍵，classes 逐類合併，值}=null\text{ 刪類}）$$

$$\text{讀}：\texttt{scripts/model\_choice.py show}；\;\text{派誰}：\texttt{pick \{類別\}}；\;\text{總表}：\texttt{route}；\;\text{單查}：\texttt{check \{模型\} \{類別\}}$$

$$\text{Pick}(sub) = \begin{cases}
\text{使用者原話指定} & \to \text{照指定（理由寫「使用者指定」）；點名外家型號}\to\text{經 }\texttt{agy-delegate}\text{（}\texttt{ModelFit: ext:\{型號\}｜\{類別\}｜使用者指定…}\text{，h31 免查類別）} \\
\text{workflow 節點有定義模型} & \to \text{照節點（例 truth：研究}\to\text{research，綜述}\to\text{main）} \\
\text{帳本類別} & \to\text{PickLaw（三家依 route）；派 Claude 時}=Book.classes[c].model \\
\text{其餘} & \to Book.default\;(=\text{sonnet})
\end{cases}；\;\text{opus}\Leftarrow c\in\{arch,\,synthesis,\,aesthetic,\,security,\,fos\text{-}law,\,hard\text{-}impl\}；\;\text{fable}\Leftarrow\text{video-asset}\vee\text{使用者點名}；\;\neg\text{繼承主窗模型}$$

$$\text{類別}\to\text{模型對照}\in\text{模型帳本}\;（\neg\text{本檔抄表}）；\;\text{查生效表}=`python3 "${CLAUDE_SKILL_DIR}/scripts/model_choice.py" show`；\;\text{改個人習慣}=`personas/{人格}/ledgers/model-choice.yaml`\;（\text{只寫要改的類別}）；\;∵\;\text{對照是資料不是規則，抄進 skill 會與帳本互斥}$$

## 每個子代理都寫理由（WhyEveryLaw）

$$\forall\,\text{Agent}(\neg fork): prompt \ni \texttt{ModelFit: \{模型\}｜\{類別\}｜\{理由\}}\;\wedge\;\text{該行模型}=\text{實際模型}；\;fork\to\text{免}；\;\text{逃生}\;\texttt{H31\_ALLOW=1}$$

$$\text{類別段可省（相容舊寫法）}\;\wedge\;\text{opus}\Rightarrow\text{必點名 opus 類別}；\;\text{理由}=\text{為何是這一類}；\;\text{例}：`ModelFit: sonnet｜produce｜照分鏡表渲染兩部片`、`ModelFit: opus｜aesthetic｜QG7 獨立終檢`$$

## 單段長度（StageCapLaw）

$$\text{子代理每段}\le Book.stage\_cap.calls\;(60\text{ 次工具呼叫})\;\vee\;\le 150k\text{ 上下文}；\;\text{預估超過}\to\text{派工前拆段（每段產出落檔，下一段讀檔接續）}$$

> 依據：$m^*=\sqrt{2B/(g\,c_r)}$，$B$＝新開一段的固定成本（開局 53k 寫入＋交接檔），$g$＝每次呼叫上下文成長（實測 2.5k），$c_r$＝快取讀取單價；opus 與 sonnet 的 $B$、$c_r$ 等比例，$m^*\approx 40\text{–}70$ 次，與模型無關。

## 機械閘

$$\texttt{h31\_agent\_model\_gate.py}：\text{無 ModelFit 行}\to\text{擋}；\;\text{模型}>\text{類別所定}\to\text{擋}；\;\text{opus 未點名 opus 類別}\to\text{擋}；\;\text{使用者指定}\vee\text{帳本讀不到}\to\text{放行}；\;\text{出錯一律放行}$$

Claude 的 `Agent`／`Task` 若宣告帳本類別，且當下 `pick` 回 `codex` 或 `agy`，須改用 `agy-delegate`，或在 ModelFit 理由內或 prompt 的獨立一行寫 `不派外家：具體理由`。`Explore`／`claude-code-guide`／`web-fetch`／`statusline-setup` 免查外家路由。外家完成後交 Claude 後審時，另起一行寫 `外家後審：codex｜已完成｜job ID 或產物路徑`（`codex` 可換成 `agy`），h31 依此宣告放行外家路由檢查。`pick` 失敗、無可用路由或回 Claude 時，沿用既有守門規則。

$$\text{OrcaModelFit}: \text{用 Orca 指令開代理}\Rightarrow\text{必有 ModelFit 行（}\texttt{--prompt}／\texttt{--spec}\text{ 內文、}\texttt{\#}\text{ 註解或 description）}；\;\begin{cases}\text{代理}=claude & \to\text{同子代理規則，且必帶 }\texttt{--model}\\ \text{其他家} & \to\texttt{ext:}\text{ 規則（ExtChoice）}\end{cases}；\;∵\;\text{換一條路派工，選模型的規則不變}；\;\text{判定細節 SSOT＝h31 檔頭 R8}$$

## 帳本與迭代（ModelFitLedger）

$$\text{h31 放行}\to\text{pre}\{ts,ccs,fam,explicit,fit,reason,type,desc,bg,ph\}；\;\text{SubagentStop}\to\text{stop}\{ccs,agent,fam,tokens,tools,ph\}；\;\text{agy 委派結束（}\texttt{agy\_delegate.py}\text{ worker）}\to\text{stop}\{ccs,fam{=}ext:\{model\},ext,job,status,tokens\}\text{，以（ccs, ext）先進先出對上 pre}；\;\text{落點}=\texttt{\{.ai-core\}/self/model-fit-ledger/\{yyMM\}.ndjson}$$

$$\text{UsageAlert}: \text{h13 SessionStart（24h 節流）}\;\texttt{model\_fit\_ledger.py alert}：\text{近 7 天單一模型 token 佔比}>40\%\wedge\text{比前 7 天}\ge+15\text{ 點}\to\text{一行 ⟪model-usage⟫ 提示}；\;\text{只抓突增不抓常態、不看單次呼叫數（D1.2 不設上限）}$$

$$\text{Iterate}: \texttt{model\_fit\_ledger.py summarize [--days N]}\to\text{發現}\{\text{sonnet 類別失敗重派}\vee\text{opus 低工具數小任務}\}\to\text{改 FOS 預設或人格覆寫帳本（附帳本證據）}$$

## 三家分配與座位（ModelRouteLaw）

$$\text{TierMap}=Book.ext.tier\_map[\text{家}][\text{Claude 等級}]\;（\text{只在點名某家卻沒點型號時用；值見帳本，}\neg\text{本檔抄表}）$$

$$\text{PickLaw}: \text{派工前}\;\texttt{model\_choice.py pick \{類別\} [--avoid \{另外想避開的家\}]}\to\text{照回傳的家、型號、強度派，貼它給的 ModelFit 行，外家另可直接貼 args 給 agy\_delegate.py}；\;\text{第一順位}=Book.classes[c].route\text{ 排序後第一個能用的（家}\in ext.auto\wedge\text{已裝且已登入}\wedge\text{型號 active}\wedge c\in ext.allowed\wedge\neg\text{額度不該再派}）；\;\text{額度不該再派}=\text{每週用完}\vee\text{5 小時}\geq95\%\vee\text{已到派工額度上限}\vee(\text{平均用的管法}\wedge\text{用得比節奏快})\text{，pick 自己讀，不必帶 --avoid；5 小時欄是空的＝沒有這個限制；讀不到→照派並在 quota\_note 提醒；Claude 不因額度略過}；\;\text{失敗}\to\text{依 fallback 換下一家}；\;∵\;\text{三家額度各自歸零，只用一家就浪費另外兩家}$$

$$\text{候選排序（平均用且類別無 }fixed\_order\text{）}=(\neg(\text{外家 idle}\vee\Delta\leq-10),\,prefer\text{ 順位},\,\Delta,\,\text{帳本原序})；\;\Delta=used-target\text{，即未封頂的 idle 外家與落後目標 10 點以上的家先派}；\;\text{額度讀不到、缺欄}\to\Delta=0；\;\text{agy 的 Gemini 與 Claude 型號各看自己那一組，缺 }other\text{ 組}\to\Delta=0；\;\text{其他管法或 }fixed\_order\to(prefer,\text{原序})；\;\text{順序改變}\to\text{在 }quota\_note\text{ 說明}；\;\text{h31 外家路由檢查對「使用者指定」免查}$$

批次也用 PickLaw 檢查候選。同批每家可用的 idle 或明顯落後外家先接一件合格工作。單派由 Claude 備援時，`fallback_reason` 記錄外家候選的具體淘汰原因，或說明該類路由沒有外家候選。

$$\text{ExtChoice}: \text{家}\in ext.auto\text{（使用者開放自動派，寫在 }\texttt{personas/ray}\text{ 帳本；FOS 預設空）}\to\text{免逐次聲明，照 PickLaw}；\;\text{家}\notin ext.auto\to\text{使用者聲明才派（ModelFit 理由寫「使用者指定…」）}；\;\text{點名型號}\succ route；\;c\in ext.forbidden\vee\text{強度}\in\{ultra,persistent\}\vee\text{型號非 active}\to\text{只有使用者點名才派}；\;\text{合併前審查閘（h45）恆認 Opus，外家審查只算加做}$$

$$\text{BookAudit}: \texttt{model\_choice.py audit}\text{（帳本 vs 本機實際型號清單）有差}\to\text{查官方頁補帳（用途、強度、單價、來源、}\_checked\text{）再派新型號}$$

$$\text{Seat}=\texttt{sv\_config.role\_models}：\text{薄殼綁定}\succ\text{ACS SESSION.md }\texttt{models}\succ\text{PERSONA.md }\texttt{models}\succ\texttt{session.json roles}；\;\text{總覽}=\texttt{model\_choice.py route}$$

**ShellSeatLaw**。開發端及討論端綁 agy／Codex 時，由座位進場認領。討論端跨接手與話題沿用綁定。開發端經 `relay-mark` 續開時，原窗保有認領權直到接手窗進場；原窗喚回亦可續用。已有主且未續開的開發端，一般新窗按 Claude 座位設定進場。外殼預設 Sonnet 與 `low`，`bind --shell-effort` 可覆寫，顯式 `spawn --effort` 優先。

同一卡同角色換家或回 Claude 時，用 `agy_shell.py switch` 開新窗。新窗經 `develop-enter`／`discuss-enter` 認領後，既有交棒與退場規則接手。開窗失敗或五分鐘內未認領時，保留原窗身分與綁定。已解除或綁定換家的薄殼舊窗，以及綁定前開啟的 Claude 窗，由 `show` 指示換窗。

$$\text{NoStageCapFable}: \text{fable 不另設工具次數／token 上限（座位 20\% 上下文換窗門檻已足）}；\;StageCapLaw\text{ 對 fable 為建議非閘}$$

