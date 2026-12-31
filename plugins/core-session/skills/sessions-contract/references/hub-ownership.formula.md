---
title: "HubOwnershipLaw：中心歸屬準則 SSOT（兩中心共用）"
created: 2026-11-06T17:30:00+08:00
ssot: true
source: ["本機 task references：跨中心派送 SOP 調研 r15"]
---

# HubOwnershipLaw：中心歸屬準則

> 提需求時不必指明屬於哪個中心。中心討論端先判歸屬，判到另一中心就移交該中心開發端，結果只回報擁有中心。機械判斷＝`scripts/hub_route.py judge`。

## 一、單一擁有者

$$\text{Owner}(card) = \begin{cases}
h & card \in \texttt{hub-cards-\{h\}.yaml}\;（\text{卡檔歸屬，最強}） \\
\text{HubName}(taken\_by) & \text{不在任何卡檔} \wedge \text{SCROLL.json}.taken\_by \in \text{正式中心} \\
h & repo(card)\;\text{只出現在單一中心卡檔} \\
\text{Judge}(\text{title}\oplus\text{tags}) & \text{其餘（見 §二）} \\
ask & \text{皆判不出}
\end{cases}$$

$$\text{CardTable}：\text{卡歸屬表}=\text{各中心卡檔本身（本機使用者層，不寫進本包）}；\text{卡移中心}=\text{把卡從一份卡檔搬到另一份（使用者裁或中心依本準則提案）}，\text{本檔不另抄清單}；\text{兩中心卡檔出現同名卡（如兩邊都有 `Custom App`）}\to\text{卡名不當文字訊號，改看 ACS id 或 repo}$$

## 二、內容判準（需求文字 → 中心）

$$\text{Judge}(text) = \begin{cases}
\text{Owner}(x),\;high & text\;\text{點名唯一一邊的 ACS id／卡名／repo 名} \\
ask,\;low & \text{點名兩邊都有} \\
h,\;high\;(\text{signal `single\_hub`}) & \text{中心清單}=\{h\} \\
\arg\max_h |KW_h \cap text|,\;medium & \text{關鍵字差距} \ge 2 \\
ask,\;low & \text{差距} < 2\;\vee\;\text{全無}
\end{cases}$$

| 中心 | 範疇 | 代表關鍵字（`hub_route.DEFAULT_KEYWORDS` ∪ hub 帳本 `collect.keywords`） |
|---|---|---|
| personal | FOS（Formula-OS）、skill／hook／plugin、session／ACS／卷軸／中心機制、AI Core 記憶與筆記、個人生活與學習（居住、健康、求職、自媒體）、帳本 `collect.keywords` 加列的個人興趣主題 | FOS、skill、hook、session、卷軸、筆記、居住、學習、個人 |
| work | 工作專案、客戶、公司系統與工作 repo、上班事務（工時、週報、主管交辦） | 客戶、公司、主管、工時、週報 |

$$\text{KeywordLaw}：\text{公司、客戶、專案、產業、個人興趣等專屬詞只放使用者層 hub 帳本 `collect.keywords`（develop 座人格經 `hub-update` 改，同步中心卡相容副本，帳本缺該中心或該鍵才退回副本；不進包）；舊 `config/hub-route.json` 已不讀（i28 S6）}；\text{使用者層 `.ai-core` 所屬 repo}=\text{卡檔中掛正式中心 ACS 的 repo}；\text{名稱比對：含中文}\to\text{子字串；純英數}\to\text{整詞且至少 3 字元（防短名誤中）}；\text{一則需求同時涉及兩邊}\to\text{拆成兩則，各送擁有中心；拆不開}\to ask$$
$$\text{NamedHubForwardLaw（點名中心最強）}：\text{句中直接點名中心（`personal／work hub`、`work 中心`、`個人中心`、`兩中心`；卡名「雙中心 Feed 流」不算）}\to\text{單一點名}=high\;(\text{signal `hub_named`})；\text{點名多個}=\text{整段 }ask，\text{但 `judge --from-hub` 一律附 `forward`／`local`}$$
$$\text{ReviewRouteLaw（中心清單不寫死、覆盤逐句歸屬）}：\text{中心清單}=\text{`hub_route.py hubs`（hub 帳本 `sessions/hub-ledger.yaml` 非系統 hub}\cup\text{正式中心）}；\text{點名辨識與關鍵字計分都吃這份清單，新增中心只在帳本登記（含 `collect.keywords`）即可}；\text{覆盤講話用 `hub_route.py review-split`：點名中心}\succ judge\_text\,(high／medium)\succ\text{歸本窗中心（`unsure`）}；\text{`forward` 逐字送他中心開發端}$$
$$\text{SplitLaw}：\text{逐句切分}=\text{`hub_route.py split`}：\text{點名他中心的句子}\to\text{`forward[中心]`，必逐字送該中心（與整段判給誰無關、與同時移交的其他事項無關）}；\text{點名本中心}\to\text{`local`，本中心當輪執行}；\neg\text{改寫成「建議某中心……」}；\text{漏送檢查}=\text{`hub_route.py gap`（有漏 exit 2）}；\text{機械保底}=\text{h3 Stop `H3-HUB-FORWARD`：正式中心討論端本輪原話點名他中心，而他中心信箱自本輪起沒有任何收件逐字含該句}\to\text{擋一次}；\text{回歸案例}=\text{`tests/test_hub_named_forward.py`、`.claude/hooks/tests/test_h3_hub_forward.py`}$$

## 三、中心討論端流程（RouteFirst）

$$\text{RouteFirst}(msg) = \texttt{hub\_route.py judge --text\text{-}file \{msg\} --from-hub \{本中心\}} \to \begin{cases}
\text{本中心處理} & hub = \text{本中心} \\
\text{Handoff} & handoff = true \\
\text{問一次} & hub = ask\;（\text{附兩邊候選＋理由；使用者答過的同類需求不再問}）
\end{cases}$$

$$\text{Handoff} = \texttt{session-send \{擁有中心 ACS\}}\;（\text{需求原文逐字＋一行「移交自 \{本中心\}：依 HubOwnershipLaw 判 \{hub\}（\{reason\}）」}）\to \text{收件中心開發端認定為己任並自行委派} \to \text{結果只回報擁有中心討論端}；\;\text{本中心}\;\neg\text{登記回報}，\neg\text{抄送}；\;\text{本中心 T1／對話一行「已移交 \{hub\}」}$$

$$\text{SingleOwnerLaw}：\text{繞過擁有中心直送他中心子卡、移交後又回報轉出中心（雙重回報）}\to\text{違反單一擁有者}；\text{使用者明說兩邊都要看}\to\text{轉出中心卷軸只留一行連結，不另寫第二份回報}；\text{機械（r15 P7／P8 已落地）}：\text{中心送另一中心或其卡}\to\text{`session-send` 自動移交（首段加「移交自」行、callback 帶 `handoff`＋`owner`），`--handoff` 可強制}；\text{回報端只回 owner，owner}=\text{自己}\to\text{不回報}$$

## 四、自動歸類與跨卡推播

$$\text{AutoFile} = \forall\,acs\;(\text{active}\wedge\neg hub\wedge acs\notin\text{任何卡檔}) \to \text{Owner}(acs)\in\{high,medium\} ? \texttt{cards add}\;\text{進該中心卡檔} : \text{列 unfiled（不硬歸）}；\;\text{歸類}\neq\text{接管（仍 solo）}$$

$$\text{ClassifyLaw}：\text{全量}=\text{`hub_route.py classify [--name ACS=卡名] [--apply]`（預設乾跑；卡名預設＝title 第一個分隔符前）}；\text{新卡：`cards add` 未指定中心且 repo 在多份卡檔}\to\text{依 `--field ACS` 判，判不出照舊請 `--cards-hub`}$$

$$\text{XCard}(s\to t) = \begin{cases}\text{放行} & s = t\;（\text{同卡兩端互推}）\;\vee\;s,t\;\text{任一是中心} \\ \text{放行} & |\text{Comp}_{72h}(s,t)| = 2 \\ \text{放行}+\text{提示「這幾張應由中心接管」} & |\text{Comp}_{72h}(s,t)| \ge 3\;（\text{第三張卡或分岔}）\wedge\neg\text{全由同一中心接管}\end{cases}$$

$$\text{Comp}=\text{近 72 小時非中心卡送件帳（`{claude_dir}/state/xcard-sends.ndjson`）的無向連通塊}；\text{送件沒有「同一件事」編號，以時間窗近似：72 小時內不相干的送件會被併算（誤報只多一行提示），超過 72 小時的長鏈會漏算}$$

## 五、門鈴對象（r15 P9／P10）

$$\text{DoorbellLaw}：\text{窗名依實際綁定 ACS（session-mode 檔}\succ\text{進場 intent）重算，名稱卡與綁定卡不一致}\to heal\text{ 改名}；\text{討論端：已改綁他卡的舊登記不當對象，進場時順手從 `discuss_ccs` 剔除；有標 O 仍在線的端時，比它早進場（`discuss_last` 最新，其餘依 `discuss_ccs` 由後往前）的端視為舊窗，不送鈴、不叫回，無較晚的接替端就開新端}$$

## 六、待裁在起因卡的中心呈現（OriginShowLaw）

$$\text{Show}(u) = \begin{cases}\text{Owner}(\text{起因卡}) & u \in \text{中心自己的 D／T 單位} \wedge \text{起因卡屬另一中心} \\ \text{本中心} & \text{其餘}\end{cases}；\;\text{處理端}=\text{本中心（不變）}$$

- 起因：① 單位本文點名的卡 ACS；② 否則取本輪回應的他中心交辦／回報中，與單位本文（及 ai 原檔對應 ⊢ 行）雙字組重疊最高、≥20% 且 ≥ 次高 1.5 倍的段落所點名的卡；writer-main（使用者自己）不算起因。
- 一處呈現：起因中心卷軸列入（標頭仍是處理中心的 `{acs} | {turn} | {item}`），處理中心卷軸只藏不刪；回覆照子卡路徑轉回處理中心，處理中心收他中心轉回＝移交，不再回報。
- 例：work 卡提出的 FOS 待批，移交個人中心處理，待批顯示在 work 中心卷軸。`scroll.py expand work {個人中心 ACS}/{turn}/{item}` 可補列既有單位（同中心卷軸擋下的 Q／S 單位照擋）。
