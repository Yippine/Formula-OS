---
title: "HumanReviewLaw：人審分級與轉成自動驗收"
persona: fos
created: 2026-12-24
ssot: true
status: active
related: [work-mode.formula.md, never-free.formula.md]
---

# 人審分級（人審是最貴的關卡：機器能判的先判完，人只看機器判不了的）

> 出處見 `resources/ledgers/cases.ndjson`。機械：`sessions-contract/scripts/item_check.py`（項目驗收指令）、`goal_check.py`（目標判準）、`task-update/scripts/tasklist_io.py` ItemAcceptGate。

## 一、分級（由上往下，首個符合者）

$$V(x)=\begin{cases}V_3\;\text{必審} & x\in\text{NeverFree 的 NF1、NF2、NF4、NF5、NF7（不可逆、對外、花錢權限、涉及他人、和你說過的話衝突）}\\V_2\;\text{機器先篩、人定} & \text{答案含審美、口吻、方向、好不好用（NF6 屬此）}\\V_1\;\text{自動驗收} & \text{一條指令能判對錯}\wedge\text{可復原}\\V_0\;\text{不需驗收} & \text{可復原、無人會看成果的瑣事}\end{cases}；\;\text{NF3（FOS 內容）}\to\text{照 SkillChangeConsentLaw 取得同意後，成果按 }V_1\text{ 驗收（合併閘的測試＋獨立審查）}$$

$$\text{只能往嚴判}：\text{拿不準在兩級之間}\to\text{取較嚴者}；\;\text{有驗收指令}\not\Rightarrow\text{可跳過 }V_3$$

## 二、各級怎麼轉

| 級 | 人原本做什麼 | 轉成 | 人還剩什麼 |
|---|---|---|---|
| V3 必審 | 每次問 | 送審前機器先查完（`verify`、dry-run、影響清單），附一行建議；同類授權過一次就記範圍，範圍內不再問 | 一次決定 |
| V2 機器先篩、人定 | 從頭看到尾找毛病 | item 設驗收指令＋`--look "只要看哪一點"`；指令沒過不送到人面前 | 只答那一點 |
| V1 自動驗收 | 做完看一眼 | item 設驗收指令，過了自動標完成、證據留在 item；每張卡合成一行 📣（`item_check.py digest {acs}` 的 `line`，尾註「不滿請寫不對＋項目編號」；落檔後才 `--apply --items …` 記已報）；沒過的單獨通知 | 不滿才回「不對」 |
| V0 | — | 直接做完 | 無 |

## 三、ItemAcceptLaw（項目驗收指令）

$$\text{開工前}：V_1\vee V_2\wedge\text{能用指令判定}\Rightarrow\texttt{item\_check.py set \{acs\} \{id\} --cmd …}\;[\texttt{--look}]；\;\text{不能}\to\text{項目填 }\texttt{accept\_exempt=免（理由）}$$

- `item_check.py set … --apply` 先實跑一次。有效結果未達門檻才存，已達的維持型判準須附 `--maintain '理由'`。逾時、未評分或指令故障時拒絕設定。預跑存 `accept.baseline`，收尾仍須另外實跑。
- 實作項目進入待驗收、待審閱或完成時，應已有驗收指令，或用 `tasklist_io.py {task} set {id} 'accept_exempt=免（理由）'` 註明理由。2026-12-30 00:00 至 2027-01-06 00:00（臺北時間）只記錄覆蓋情況。可查使用者層 `.ai-core/personas/fos/ledgers/closeout-trial.ndjson`，或用 `ledger_store.py read fos:closeout-trial --root {使用者層 .ai-core} --raw` 查詢。

$$\text{做完}：\texttt{item\_check.py run \{acs\} \{id\} --apply}\to\begin{cases}\text{過，無 look} & completed\\\text{過，有 look} & awaiting\_acceptance\;(\text{📌 待辦只寫 look 那一點})\\\text{沒過／評分檔被改} & \text{狀態不動，繼續修}\end{cases}$$

$$\text{防自己放水}：\text{評分檔鎖雜湊}；\;\text{重設必附 }\texttt{--why}\text{ 且舊證據作廢}；\;\text{有驗收指令而沒過}\Rightarrow\texttt{tasklist\_io}\text{ 拒收 completed}；\;\text{重設過者 T1 必寫一行}；\;\text{整張卡的目標判準仍由討論端實跑（GoalCheckLaw）}$$

$$\text{收尾看 }\texttt{status}／\texttt{held}\text{，不只看離開碼（通過但 held＝狀態沒動）}$$

$$\text{退回重做}\Rightarrow\text{舊的通過作廢，須重跑}；\;\text{自動推進}\Leftarrow\text{施工中}；\;\{\text{待裁未回},\text{已在等你看},\text{已封存}\}\to\text{只寫證據}$$

$$\text{不管}：\texttt{exec}\text{ 子命令與直接改檔繞得過（防粗心，不防蓄意）；合併審查與討論端監督補這一段}$$

## 四、RatchetLaw（人審越審越少）

$$\text{使用者每一條退件意見}\to\text{問一次「這條能不能用指令抓到」}\begin{cases}\text{能} & \to\text{同輪加進該類的稽核腳本或驗收指令（同一條意見不該有第二次）}\\\text{不能} & \to\text{留在 }V_2\text{，寫成更窄的 look}\end{cases}$$

$$\text{降級（要你看的變少）}\Rightarrow\text{改變審核範圍}\to\text{⚖️ 待裁一次}，\neg\text{AI 自行降}；\;\text{升級（變嚴）}\to\text{自決}；\;\text{自動驗收過、但你回「不對」}\to\text{該類升回 }V_2\text{，補好指令再議}$$

## 五、現有人審清單與分級

| 人審關卡 | 級 | 機器先判（現成） | 人還看什麼 |
|---|---|---|---|
| 影片講稿 | V2 | `audit_all.py {目錄} --script {稿}` | 內容想不想講、口吻 |
| 影片樣片 | V2 | `sample_verdict.py coverage`＋`audit_all.py` | 風格、節奏（使用者明令先審，保留） |
| 影片成片 | V2 | `audit_all.py {目錄} --json` 的 FAIL＝0＋`review_notes.py gate` | 好不好看 |
| 審片意見改好沒 | V1；觀感類 V2 | `review_notes.py verify`（逐條附證據） | 只看觀感類那幾條 |
| 影片公開 | V3 | `yt_publish.py verify {SLUG}` 全 true | 公不公開；排程授權過即不再問 |
| 部落格文章 | 稿件 V2、公開 V3 | `blog_check.py check`、`blog_publish.py check` | 內容與口吻、公不公開 |
| ⊢ 待批：先審後做的方案 | V2；能打分者改標迭代式即 V1 | 項目驗收指令 | 方向取捨 |
| ⊢ 待裁 | 依 NeverFree 判 V3／V2 | `decision_ledger.py mine` 提名可自決的類別 | 真的要取捨的 |
| 介面驗收 | V2 | `browser-verify` 固定腳本（開工前寫定並鎖） | 版面觀感、好不好用 |
| 迭代做完的通知 | V1 | 項目驗收指令 | 不滿才回 |
| 執行目標達成 | V1（有判準）／V2（沒判準） | `goal_ledger.py check-run` | 沒判準時確認一次 |
| 技能、hook 改動 | 同意 V3、成果 V1 | `h45_merge_gate.py test`＋獨立審查 | 同意改不改 |
| 批次刪改技能 | V3 | `skill-audit`＋測試 | 刪除名單 |
| 筆記歸檔位置 | 指定容器 V1、推斷 V2、含金鑰 V3 | `ni_plan.py` | AI 猜的歸屬 |
| 能力升格 | V2 | 固定驗收腳本 | 值不值得留 |
| 危險指令、雲端刪除 | V3 | 可復原檢查、`drive_guard.py` | 全部 |

> 影片與文章的「目前進度」看各自帳本，不在本檔；本檔只定誰來判。

$$\delta(\text{human-review})=V(x)\to\text{能打分先設驗收指令}\to\text{機器過了才到人}\to\text{人只答 look 那一點}\to\text{退件意見}\to\text{變成下一條機器檢查}$$
