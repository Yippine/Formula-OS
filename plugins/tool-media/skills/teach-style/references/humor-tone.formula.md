---
title: "HumorToneLaw：吐槽偏美式、絕不嗆大 UU、不嘲笑他人（i152 R3）"
persona: fos
created: 2026-11-22
basis: "使用者審片原話（出處見 cases.ndjson law=HumorToneLaw）"
scope: "所有有主持人＋大 UU 對話的影片（教學、故事、心靈）；講稿階段 lint"
---

# HumorToneLaw（幽默語氣律）

$$\text{Humor}=\underbrace{\text{美式}}_{\geq\,\text{主體}}\oplus\underbrace{\text{台式}}_{\leq\,1\text{ 處／片}}；\;\text{方向}=\text{自嘲}\vee\text{荒謬誇張}\vee\text{UU 拆主持人的習慣}；\;\neg\text{主持人嗆 UU}\wedge\neg\text{嘲笑他人或群體}；\;\text{吐槽}\leq2\text{ 句／片}；\;\text{lint}=`scripts/humor\_lint.py`$$

## 一、範圍

$$\text{SSOT}(\text{語氣})=`teach-style`，`host`\text{、}`ai-hamster`\text{ 人格檔只留一行指標}；\;\because\text{語氣}\in\text{風格}\neq\text{版型}(`video-script-template`\text{ 只管段落骨架})；\;\text{適用}=\forall\text{ 有主持人}\oplus\text{UU 對話的片種（教學／故事／心靈）}$$

## 二、美式幽默是什麼（寫稿用）

| 手法 | 做法 | 範例（原創） |
|---|---|---|
| 自嘲（self-deprecation） | 主持人拿自己開刀，不拿別人 | *My code? Held together with tape and hope.* ‖ 我的程式？靠膠帶跟信念撐著。 |
| 荒謬誇張（absurd escalation） | 把一件小事推到離譜 | *Three pits? At this rate, I'm opening a mine.* ‖ 三個坑？照這速度我要開礦了。 |
| 冷面輕描（deadpan understatement） | 大事用很平的語氣講 | *Fifteen times the tokens. Small detail.* ‖ 花了十五倍 token。小事啦。 |
| 回扣（callback） | 接回前面講過的梗 | UU 記得主持人上次數錯 |
| 先接住再補正 | UU 猜錯時，主持人先肯定方向再修正 | *Close! It's not magic, it's a better page.* ‖ 差一點！不是魔法，是稿紙變好了。 |

$$\text{台式（諧音、生活梗、台語詞）}\leq1\text{ 處／片}；\;\text{吐槽方向}\in\{\text{往上}（\text{UU 拆主持人糗事、誇張、老毛病}）,\text{往自己}（\text{主持人自嘲}）\}\wedge\neg\{\text{往下}（\text{主持人對 UU}）,\text{往外}（\text{他人、群體、觀眾、其他公司或工具的使用者}）\}；\;\text{比較別家技術}=\text{對事不對人（講設計取捨，不講誰笨）}$$

$$\text{與 }`ai-hamster.formula.md`\text{〈禁區〉一致}：\neg\text{UU 嘲笑主持人的夢想與初衷}\wedge\neg\text{主持人嘲笑 UU 的可愛與天真}$$

## 三、禁止（lint 會擋）

| 代碼 | 什麼 | 改法 |
|---|---|---|
| `ROAST_UU` | 主持人回 UU 時用打槍句開頭（*Nice try*／想得美／少來／做夢／你想太多…），或台詞貶低 UU（廢鐵、笨、沒用…＋你） | 轉成肯定方向再補正或寵溺自嘲：*Close! Watch this.* ‖ 差一點！你看這個。｜*Deal. Cake with extra bolts?* ‖ 好啊，加量螺絲蛋糕？ |
| `MOCK_OTHERS` | 任何角色嘲笑他人或群體（白痴、笨蛋、idiots、clueless people…） | 對事不對人 |
| `ROAST_QUOTA` | 吐槽句 > 2 | 刪到 ≤ 2 |

$$\text{否定}(\text{命題：}Not\ quite./\text{也不盡然})\checkmark\wedge\text{否定}(\text{UU 這個人})\times；\;\text{回 UU 開頭}\neq\text{單字否定}(No./\text{不用。})\to\text{優先 }Not\ quite./Nope\,—/Actually,\ no.；\;\because\text{單字否定易被 TTS 念成喊叫}（`text-to-speech`\text{ ShoutGate，〈心跳〉0:18}）$$

## 三之二、教學片不沉悶（EngageLaw）

$$\text{Engage}=\text{UU 猜錯後被補正}\vee\text{UU 追問或考倒主持人}\vee\text{問觀眾一題再揭曉}\vee\text{荒謬誇張的例子}\vee\text{吐槽（計入 }\leq2\text{ 句／片）}；\;\text{必要時才加}：\text{主持人連講}>40\,s\text{ 沒有來回}\Rightarrow\text{補一處}$$

$$\text{位置}\in\{\text{一個概念剛講完},\text{換下一段之前},\text{難懂處的前一句（先替觀眾問出口）}\}；\;\text{位置}\notin\{\text{定義、數字、步驟的句子中間},\text{真理句前後},\text{前 30 秒的第一個答案之前}\}；\;\text{每處}\leq2\text{ 句，講完立刻回正題}$$

$$\text{不能犧牲}：\text{事實與來源、必要步驟、真理句、讀圖時間}；\;\text{刪除測試}：\text{拿掉這一處，教學仍完整}\wedge\text{留著，它問的或猜錯的正是本段主題}；\;\text{不合}\Rightarrow\text{不加}；\;\text{純旁白稿不硬塞角色，改用畫面演出（}\texttt{motion-explainer-style}\text{）}；\;∵\;\text{〈子代理〉樣片主持人最長連講 45 秒，使用者看了覺得枯燥；專業教學仍是主體}；\;\text{執行者}=\texttt{humor\_lint.py}\;\text{ENGAGE\_GAP（只提醒）}＋\text{審稿人工判}$$

## 四、執行與排查

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/humor_lint.py design/script.tts.md     # HUMOR_OK 才交 CFG／TTS
```

$$\text{時機}=\text{寫完講稿、送 TTS 前}\wedge\text{重寫講稿後重跑}；\;\text{排查已上傳片}=\forall`design/script.tts.md`\text{ 各跑一次，FAIL 行列入逐片修清單（任務報告）}$$

$$\text{lint}=\text{關鍵字層，抓不到語氣層的酸（如反諷語調）}\to`agent-role-teach-director`\text{ 審稿時照本表人工再看一次}$$
