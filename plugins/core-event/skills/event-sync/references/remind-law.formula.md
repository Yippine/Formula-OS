# RemindLaw r2 — 行事曆提醒時點與自動判斷

> 實作＝`scripts/event_wake.py`；測試＝`scripts/tests/test_event_wake.py`；來源與業界依據見 `resources/ledgers/cases.ndjson`（law=RemindLaw）。

## 一、時點種類（stage）

$$\begin{array}{lll}
\text{代號} & \text{觸發時點} & \text{預設給誰} \\
\text{`week`｜`Nd`} & \text{開始日前 7 天（`Nd`＝前 N 天）09:00} & \text{要預約／購買／繳費／報名／請假的事件、考試、生日} \\
\text{`days3`} & \text{開始日前 3 天 09:00} & \text{要多日準備的期限或會議（報告、簡報、提案）} \\
\text{`eve`} & \text{前一天 21:00} & \text{期限；外出要帶東西／禁食／交通超過 30 分} \\
\text{`morning`} & \text{當天 09:00；10:00 前開始改前一天 21:00} & \text{全天、公告、外出、個人定時} \\
\text{`leave`} & \text{開始 − 交通 − 10 分（交通＝事件 `travel:`，缺省 50 → 等於前 60 分）} & \text{外出行程（取代固定 60）} \\
\text{`prep`} & \text{開始 − 準備（事件 `prep:`，缺省 30）} & \text{會議要做簡報／報告／提案／demo} \\
\text{`N`｜`Nh`} & \text{開始前 N 分／N 小時} & \text{會議、外出、個人定時} \\
\text{`followup`} & \text{開始（全天＝當天結束）隔天 09:00，事件仍在（未刪＝未結案）才送} & \text{期限、待辦（`todo: true`）}
\end{array}$$
$$\text{後置（不做，理由）}：`nag`（沒確認就每 5 分再響）——提醒走中心卷軸、目前沒有「已讀確認」回傳通道，做了只會洗版；卷軸已閱回寫帳本後再開。`review`（結束後回顧）——查無業界依據，優先度最低。$$

## 二、旗標（事件 frontmatter 本地欄位，不回寫 Google）

$$\text{Flag} = \begin{cases}\text{`remind: off`} & \to \emptyset \\ \text{`remind: [..]`} & \to \text{整組取代（任一代號混用，如 [week, eve, leave, 15]）} \\ \text{`remind_add: [..]`}／\text{`remind_drop: [..]`} & \to \text{自動判斷結果再加／減} \\ \text{`travel: N`}／\text{`prep: N`} & \to leave／prep\;\text{的分鐘數} \\ \text{`wake_before: N`}\;(\text{舊}) & \equiv \text{`remind: [N]`}\end{cases}$$
$$\text{查判斷}：`event_wake.py explain {事件 md}` 逐步印出每一步命中／未中與最終時點；`list [--days N] [--all]` 列未來排程。$$

## 三、自動判斷（無 `remind:` 時；逐步、先中先用定類別，再套加成）

$$\text{Auto}(e) = \text{Cap}_5\big(\text{Dedup}(\text{Base}(\text{Class}(e)) \cup \text{Mod}(e) \cup add - drop)\big)$$
$$\text{Class}（先中先用）：\text{有 }\text{`wake:`}\to\text{指名喚醒：只在開始時間叫醒該卡（不走下列）}；\text{唯讀日曆（別人的、假日）}\to\text{不提醒}；\text{期限（標題含 期限／截止／到期／deadline）}\to\text{`eve, morning, followup`}；\text{全天事件}\to\text{`morning`}（\text{`todo: true`}\text{ 再加 }\text{`followup`}）；\text{公告（消毒、停水電、施工、檢修）}\to\text{`morning`}；\text{會議（會議詞，或地點／描述含 Meet／Zoom／Teams 線上連結）}\to\text{`15`}；\text{外出（外出詞，或有實體地點且非線上）}\to\text{`morning, leave, 15`}；\text{個人日曆其餘定時}\to\text{`morning, 60, 15`}；\text{其餘定時}\to\text{`15`}$$
$$\text{Mod}（可疊加）：W\;\text{預告：標題含 預約／訂位／訂票／買票／繳費／報名／請假／考試／生日}\to\text{`+week`}；D\;\text{多日準備：期限或會議且標題含 報告／簡報／提案／企劃／作業}\to\text{`+days3`}；P\;\text{準備：會議且標題含 簡報／報告／提案／demo}\to\text{`+prep`}；E\;\text{前晚：外出且（}\text{`travel`}>30\text{，或標題／描述含 帶／禁食／空腹／證件／健保卡／文件）}\to\text{`+eve`}$$
$$\text{收斂}：\text{事件旗標：}\text{`remind_add`}\text{ 加入、}\text{`remind_drop`}\text{ 移除}；\text{去重：觸發時刻相同只留一段（早場 morning 與 eve 同落前晚）}；\text{上限 5 段（比照 Google API）}\to\text{超過依 `leave > 15 > prep > eve > morning > followup > days3 > week > 60 > 其他` 保留}$$

## 四、送達（同 r1）

$$\text{送達}：\text{時間窗}=\text{段到點起至事件開始（全天＝當天結束；指名喚醒延 12h；}\text{`followup`}\text{＝到點起 12h）}；\text{同事件多段同時到點只送最後一段；同目標同輪合併一則 writer 交辦（標頭 }\text{`event-wake`}\text{）}\to\text{notify-run 響鈴}；\text{帳本 }\text{`events/.sync/wake-ledger.json`}\text{ 去重}；\text{中心開發端以 T1 }\text{`⊢ 你`}\text{ 逐件提醒}\to\text{上中心卷軸}；\text{提醒寫在中心自己的輪次，焦點名單只裁切子卡，不會被藏}$$
$$\delta(\text{RemindLaw r2}) = \text{Flag}(off\succ remind\succ wake\_before) \succ \text{Auto}(\text{唯讀}\to\emptyset;\;\text{Class}_7\to\text{Base};\;+W/D/P/E;\;\pm add/drop;\;\text{Dedup};\;\text{Cap}_5) \to \text{fire}(stage) \to \text{hub T1 ⊢ 你} \to \text{scroll}(\text{中心自己的輪次})$$
