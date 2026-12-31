---
title: "Formula OS overview (blog video #0)"
script: .ai-core/tasks/{fos-showcase-review 任務}/references/{總覽影片旁白稿}.md
dur: 310
bgm: auto（explainer bed：90–110 BPM 低調 pad＋鋼琴、無人聲、不搶旁白；ducking 人聲上 12–14 dB）
persona: fos
---

# 範例 motion-board：FOS 總覽影片（第一個套用動態圖解風）

> 用途：`motion_board_check.py` PASS 樣本＋下游照抄的格式範例。時間取旁白稿各段預估（177 wpm），`beats` 為估計值；錄音後依旁白關鍵詞實際時間重填再跑閘。世界＝一顆俯視的「AI 大腦藍圖」，八段住在八個腦區，開場前 4 秒先畫出整顆腦、八個腦區標名依序亮起（OpeningMapLaw），再穿進第 1 區開講；相機沿腦區順時針旅行，最後拉遠看整顆腦、八個記憶錨依序亮起。提到產物（會議逐字稿、規格書、公式、名牌、程式……）的鏡都在 `specimen` 寫出畫面上真的秀出的幾行內容（ShowTheThingLaw）；`bgm`＋每鏡 `sfx` 是聲音設計（SoundLaw）。旁白時間軸為定稿，2026-12-17 迭代只把原第 1 鏡（0–6 s）拆成地圖定場（0–4）＋疊稿紙（4–8）、原第 2 鏡縮為 8–11，總長不變。

## World
| region | seg | adj | label | look |
|---|---|---|---|---|
| compress | 1 | brain | Compression | 左前額：稿紙山與漏斗，紙屑往漏斗流 |
| brain | 2 | compress,grammar | AI Brain | 頂葉：神經元網，會變成技能格 |
| grammar | 3 | brain,numbers | Name Grammar | 中央：名牌工廠，實體資料夾＋動作印章 |
| numbers | 4 | grammar,gaps | The Numbers | 右頂：兩堆方塊與蹺蹺板 |
| gaps | 5 | numbers,hub | Gaps & Rules | 右後：旋轉門（進＝新增、出＝封存）與規則量表 |
| hub | 6 | gaps,guard | The Hub | 後腦：中心端圓核與視窗陣列 |
| guard | 7 | hub,loop | Gates | 左後：一排門閘 |
| loop | 8 | guard,compress | OTA Loop | 腦幹：OTA 三圈圓環與模擬車跑道 |

## Anchors
| seg | anchor |
|---|---|
| 1 | 漏斗（字進去、公式出來） |
| 2 | 亮起的大腦格點 |
| 3 | 名牌 task-update |
| 4 | 蹺蹺板（技能升、字數降） |
| 5 | 旋轉門 |
| 6 | 門鈴 |
| 7 | 門閘 |
| 8 | 三圈圓環 |

## Figures
| fig | shot |
|---|---|
| img/00-overview-fig1.png | 3 |
| img/00-overview-fig2.png | 11 |
| img/00-overview-fig3.png | 23 |
| img/00-overview-fig4.png | 33 |
| img/00-overview-fig5.png | 26 |
| img/00-overview-fig6.png | 35 |

## Shots
| # | t0 | t1 | seg | region | concept | act | hero | cam | in | why | beats | wow | number | text_en | text_zh | specimen | sfx |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0 | 4 | 1 | all | The whole map first | map：俯視 AI 大腦藍圖一筆畫出，八個腦區標名依序亮起，左前額壓縮區開始脈動 | 世界地圖 | pull | open |  | 0.4,1.4,2.4,3.4 |  |  | Formula OS: the map | 全貌地圖 |  | whoosh,pop,chime |
| 2 | 4 | 8 | 1 | compress | AI gets lost in too many words | stack：穿進壓縮區，稿紙一張張往上疊成看不到頂的紙山 | 無限捲動的厚稿紙堆 | dive | zoom-through |  | 4.7,6.7 |  |  | Too many words | 字太多 | 代表性虛構：最上面一張是會議逐字稿「PM：這週先把登入頁改好」「工程：權限那段要一起改嗎？」「PM：再說吧……」，可讀 2 s 後被新紙蓋過 | whoosh,paper |
| 3 | 8 | 11 | 1 | compress | Thicker spec, missed point | flow：紙山繼續長高，重點字被紙屑淹沒、亮點熄滅 | 厚稿紙堆 | push | morph |  | 8.7,10 |  |  | Missed the point | 抓不到重點 | 代表性虛構：規格書第 37 頁「若為管理者且非唯讀，則……」重點行被紙屑蓋住、螢光筆亮點熄滅 | paper,whoosh |
| 4 | 11 | 16 | 1 | compress | Three laws, every motion | compress：紙山被三張公式卡往下一壓，紙屑噴散 | 三張公式卡 | push | morph |  | 11.7,14.7 |  |  | 3 laws, every motion | 三條定律 | 代表性虛構：整座紙山 → 三張卡各一行：慣性／F = ma／作用＝反作用 | impact,paper |
| 5 | 16 | 24 | 1 | compress | 22,952 → 3,654 words | pour：22,952 字像沙倒進漏斗，下方只滴出 3,654 字，計數器滾到 0.16× | 漏斗 | pull | morph |  | 16.7,19.7,22.7 | y | 0.16×@formula vs plain spec | Plain spec → Formula | 白話規範→公式 | 代表性虛構：會議紀錄三行「決議：改檔前先跑測試」「補充：測試沒過不合併」「例外：只改文件可略過」 → 一行公式 R: Δ檔 ⇒ test 先行 ∧ ¬pass ⇒ ¬merge（文件除外）；22,952 → 3,654 字與 0.16× 只在兩端實物之後當註腳 | whoosh,tick,impact |
| 6 | 24 | 30 | 1 | compress | Same rules, fewer words | balance：天平左邊厚稿、右邊三張卡，指針停在相等 | 三張公式卡 | truck | match |  | 24.7,27.7 |  |  | Same rules | 同樣的規則 |  | whoosh,click |
| 7 | 30 | 36 | 2 | brain | Why tens of thousands of skills | rise：鏡頭升起，地圖頂葉上的問號拔地而起 | 標題卡 | rise | travel |  | 30.7,33.7 |  |  | Why tens of thousands? | 為什麼要上萬？ |  | whoosh |
| 8 | 36 | 43 | 2 | brain | An AI brain with feelings | draw：大腦線稿一筆一筆畫出來，接著亮起暖光 | 大腦線稿 | push | morph |  | 36.7,39.7,42.7 |  |  | Consciousness + emotion | 意識＋情感 |  | whoosh,chime |
| 9 | 43 | 50 | 2 | brain | Billions of neurons | spread：穿進去後神經元一顆接一顆點亮、連線 | 神經元網 | dive | zoom-through |  | 43.7,46.7 |  |  | Billions of neurons | 上億個神經元 |  | whoosh,pop |
| 10 | 50 | 60 | 2 | brain | Every prompt becomes a skill | grow：每顆神經元變成技能格，格子一波波往外長到上萬 | 技能格網 | pull | morph |  | 50.7,53.7,56.7 | y | 10000@skills (target) | Tens of thousands of skills | 成千上萬個技能 | 代表性虛構：一句提示詞「幫我把這週任務依急迫度排好」 → 一張技能名牌 task-sort | riser,tick,impact |
| 11 | 60 | 67 | 3 | grammar | Entity + action | merge：「實體」「動作」兩半名牌從兩側飛來卡合 | 名牌 | truck | travel |  | 60.7,63.7,66.7 |  |  | Entity + Action | 實體＋動作 | 代表性虛構：「task」＋「update」兩半名牌卡合成 task-update | whoosh,click |
| 12 | 67 | 75 | 3 | grammar | Entities are records AI keeps | build：三個資料夾從地面組裝立起，各自吸進記錄 | 三個資料夾 | push | morph |  | 67.7,70.7,73.7 |  |  | Tasks · Notes · Memories | 任務・筆記・記憶 |  | whoosh,paper |
| 13 | 75 | 83 | 3 | grammar | Six atomic actions each | stamp：六枚動作印章依序蓋下，格子一格格填滿 | 動作印章格 | pan | match |  | 75.7,78.7,81.7 |  | 6@atomic actions | 6 atomic actions | 六個原子動作 |  | whoosh,tick |
| 14 | 83 | 90 | 3 | grammar | The name is the manual | flip：名牌翻面，背面就是說明書 | 名牌 | push | morph |  | 83.7,86.7 |  |  | The name is the manual | 名字就是說明書 | 代表性虛構：名牌正面 task-update → 背面說明書兩行「改一筆任務的狀態或欄位」「只改指定欄、其餘不動」 | whoosh,paper |
| 15 | 90 | 98 | 3 | grammar | Picked out of 500 | scan：五百張名牌散開，搜尋光束掃過鎖定 task-update | 名牌 | pull | morph |  | 90.7,93.7,96.7 | y | 500@skills | Picked from 500 | 從五百個挑中 | 代表性虛構：五百張名牌中看得清的 note-read、task-sort、task-update，光束停在 task-update | whoosh,tick,impact |
| 16 | 98 | 105 | 3 | grammar | Same score without descriptions | fill：兩條分數條同時從 0 長到同樣高度 | 兩條分數條 | follow | wipe-obj |  | 98.7,101.7,104.7 |  | 50@test questions | 50 questions, same score | 50 題分數相同 | 代表性虛構：左條附說明「更新任務狀態與欄位」、右條只有名牌 task-update，兩條同分 | whoosh,tick |
| 17 | 105 | 113 | 4 | numbers | Skills 226 → 513 | stack：方塊堆從 226 一層層長到 513 | 方塊堆 | truck | travel |  | 105.7,108.7,111.7 |  | 513@skills | Skills 226 → 513 | 技能 226 → 513 |  | whoosh,tick |
| 18 | 113 | 122 | 4 | numbers | Text read went down | balance：蹺蹺板一邊技能升、一邊字數降，計數器滾 −15% | 蹺蹺板方塊堆 | pull | morph |  | 113.7,116.7,119.7 | y | -15%@text the AI reads | Text read: −15% | 要讀的字 −15% |  | whoosh,tick,impact |
| 19 | 122 | 130 | 4 | numbers | Many need no description | peel：88 和 134 兩群方塊變灰、從堆上剝離 | 方塊堆 | push | match |  | 122.7,125.7,128.7 |  | 134@skills with no description | 88 unlisted · 134 no description | 88 不列・134 免說明 | 代表性虛構：被剝離的方塊上寫著 note-read、task-archive——名字已說明用途，不必再附說明文字 | pop,tick |
| 20 | 130 | 137 | 5 | gaps | Who keeps order? | spread：名牌網往外蔓延、開始纏在一起 | 名牌網 | rise | travel |  | 130.7,133.7,136.7 |  |  | Who keeps order? | 誰維持秩序？ | 代表性虛構：名牌網上看得清的 note-to-pdf、note-to-docx、note-to-blog 開始纏在一起 | whoosh,swell |
| 21 | 137 | 145 | 5 | gaps | Gap → propose a skill | spin：旋轉門轉入，缺口處長出新技能名牌 | 旋轉門 | push | morph |  | 137.7,140.7,143.7 |  |  | Gap → propose skill | 缺口→提議新技能 | 代表性虛構：缺口卡「沒有把會議錄音轉成筆記的技能」 → 新名牌 note-from-audio（提議中） | whoosh,pop |
| 22 | 145 | 152 | 5 | gaps | Unused → propose archive | spin：旋轉門轉出，久未用的名牌被帶走封存 | 旋轉門 | pan | match |  | 145.7,148.7 |  |  | Unused → propose archive | 久未用→提議封存 | 代表性虛構：名牌 video-animate（90 天未用） → 封存箱標籤 archived/video-animate | whoosh,click |
| 23 | 152 | 160 | 5 | gaps | Rules that grow get blocked | lock：提交撞上規則量表，指針爆表、門閘重重落下 | 規則量表與門閘 | follow | zoom-through |  | 152.7,155.7,158.7 | y |  | Rules grew → blocked | 規則變多→擋下 |  | whoosh,impact |
| 24 | 160 | 165 | 5 | gaps | Developer decides | stamp：開發者確認章蓋下，門閘放行 | 確認章 | hold | morph |  | 160.7,163.7 |  |  | Developer decides | 開發者決定 |  | thud |
| 25 | 165 | 172 | 6 | hub | I talk to one hub | pulse：中心端圓核脈動，一句話化成光點射入 | 中心端圓核 | pull | travel |  | 165.7,168.7,171.7 |  |  | One hub | 一個中心端 |  | whoosh,chime |
| 26 | 172 | 180 | 6 | hub | It splits the request | split：交辦卡從中裂成多張，飛向不同方向 | 交辦卡 | follow | morph |  | 172.7,175.7,178.7 |  |  | Split into cards | 拆成卡片 |  | whoosh,paper |
| 27 | 180 | 188 | 6 | hub | Five to ten windows | build：3D 視窗陣列一扇扇從地面立起 | 視窗陣列 | orbit | wipe-obj |  | 180.7,183.7,186.7 |  |  | 5–10 windows | 五到十個視窗 |  | whoosh,pop |
| 28 | 188 | 196 | 6 | hub | Cheap talks, strong builds | split：視窗分成藍、橘兩色，各自亮起工作 | 雙色視窗 | truck | match |  | 188.7,191.7,194.7 |  |  | Cheap: discuss · Strong: build | 討論便宜・施工最強 |  | whoosh,click |
| 29 | 196 | 203 | 6 | hub | Builder rings the doorbell | ring：門鈴一按，漣漪擴散到討論端視窗 | 門鈴 | follow | wipe-obj |  | 196.7,199.7 |  |  | Ding: ready to review | 叮：送審 |  | bell |
| 30 | 203 | 215 | 6 | hub | 102 windows in one day | grow：視窗陣列快速增殖，計數器滾到 102 | 視窗陣列 | pull | morph |  | 203.7,206.7,209.7,212.7 | y | 102@AI work windows in one day | Dec 8: 102 windows | 12/08：102 窗 |  | riser,tick,impact |
| 31 | 215 | 222 | 7 | guard | Understanding can fail | crack：公式卡出現裂痕，碎片往下掉 | 裂開的公式卡 | push | travel |  | 215.7,218.7,221.7 |  |  | Understanding can fail | 理解會失手 | 代表性虛構：公式卡上那行 R: Δ檔 ⇒ test 先行 裂開，旁邊 AI 照樣直接改檔 | whoosh,hit |
| 32 | 222 | 230 | 7 | guard | High risk → code | rise：門閘從地面拔地而起，擋在檔案前 | 門閘 | push | morph |  | 222.7,225.7,228.7 |  |  | High risk → code | 高風險→程式 | 代表性虛構：高風險動作「把金鑰寫進筆記」 → 擋它的三行程式 if SECRET.search(text): deny（擋下並說明原因） | whoosh,thud |
| 33 | 230 | 240 | 7 | guard | Blocked before it happens | lock：假金鑰飛向檔案，門閘落下、火花四濺、跳出擋下原因 | 門閘 | follow | wipe-obj |  | 230.7,233.7,236.7 | y |  | Blocked before it happens | 發生前就擋下 | 代表性虛構：遮罩假金鑰 sk-****** 飛向 notes/demo.md，門閘落下跳出「已擋下：疑似金鑰」 | whoosh,impact |
| 34 | 240 | 250 | 7 | guard | Formulas grow, gates guard | merge：公式卡與門閘並排靠攏，合成一道防線 | 公式卡與門閘 | pull | match |  | 240.7,243.7,246.7,249.7 |  |  | Formulas grow · Gates guard | 公式長大・閘門守住 | 代表性虛構：左公式卡一行 R: Δ檔 ⇒ test 先行、右門閘一行「合併前必跑測試」，兩者靠攏成一道防線 | whoosh,thud |
| 35 | 250 | 258 | 8 | loop | Observe, think, act | draw：觀察→思考→行動三段弧線畫成圓環並開始轉 | OTA 圓環 | rise | travel |  | 250.7,253.7,256.7 |  |  | Observe → Think → Act | 觀察→思考→行動 |  | whoosh,chime |
| 36 | 258 | 266 | 8 | loop | Task, data, itself | orbit：三圈圓環一圈套一圈各自旋轉 | 三圈圓環 | orbit | morph |  | 258.7,261.7,264.7 |  |  | Task · Data · Itself | 任務・資料・自身 |  | whoosh,swell |
| 37 | 266 | 276 | 8 | loop | The loop drives a car | drive：模擬車沿圓環軌道開出，前進 1.5 m 後左轉 | 模擬車 | dive | zoom-through |  | 266.7,269.7,272.7 |  | 1.5@meters forward | Stage 0: a simulated car | Stage 0：模擬車 |  | whoosh,tick |
| 38 | 276 | 284 | 8 | loop | First step to a robot brain | morph：車的循環變形成大腦 | OTA 圓環 | pull | morph |  | 276.7,279.7,282.7 | y |  | First step to a robot brain | 機器人大腦第一步 |  | riser,impact |
| 39 | 284 | 296 | 8 | all | The whole map, every anchor | spread：拉遠看全圖，八個記憶錨依序亮起 | 世界地圖 | pull | travel |  | 284.7,287.7,290.7,293.7 |  |  | Formula OS | 公式作業系統 |  | whoosh,chime |
| 40 | 296 | 303 | 8 | all | Goal: the Turing test | balance：圖靈天秤兩端人與 AI 慢慢趨於平衡 | 圖靈天秤 | hold | match |  | 296.7,299.7,302.7 |  |  | Goal: the Turing test | 目標：圖靈測驗 |  | chime |
| 41 | 303 | 310 | 8 | all | Formula OS end card | build：片名字母一個個組裝落定，最後一閃 | 片名卡 | hold | fade |  | 303.7,306.7,309.7 |  |  | Formula OS | 公式作業系統 |  | swell |
