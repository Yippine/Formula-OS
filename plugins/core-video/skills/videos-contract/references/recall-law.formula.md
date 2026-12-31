---
persona: fos
---

# RecallLaw：跨片記憶（驚鴻一瞥）比例與講法

> 原話見 `videos-contract/resources/ledgers/cases.ndjson`（law＝RecallLaw）。
> 執行：`videos-contract/scripts/video_recall.py {pick|check|mark}`；帳本欄位＝`ray:video-slate` slate 條目 `recalls`（型別 v1.4.0，沿用發片帳本，不新增帳本種類）。

$$\text{RecallLaw}=\underbrace{\text{只引已發布}}_{R5}\wedge\underbrace{\le 1\text{ 處}\cdot\le 2\text{ 行}\cdot\le 2\text{ 部}}_{R1}\wedge\underbrace{\le 5\%\,\text{片長}}_{R2}\wedge\underbrace{\text{連 3 部}\le 2\text{；想起型每 5 部}\le 1}_{R3}\wedge\underbrace{\text{同片 5 部內口說}\le 1}_{R4}\wedge\underbrace{\text{回顧}\notin\text{新知}}_{R6}$$

## 1. 三種講法與優先序

| 型 | kind | 什麼時候用 | 誰開口 | 放哪 | 出聲 |
|---|---|---|---|---|---|
| 承先 | `prereq` | 本片的原子主題在帳本 prereqs 上**直接或間接依賴**一部已發布片，而且觀眾不懂那個前備就跟不上第一個機制 | 主持人起一句，UU 接一句反應 | 頭三秒 hook 之後、第一個機制之前 | 是 |
| 驚鴻一瞥 | `glimpse` | 沒有前備關係，但 UU 或主持人「剛好想起」前片一個**具體瞬間**（不是主題名），而那個瞬間正好幫本片某個機制落地 | UU 起（記性是牠的人設：人格檔「記性拆台」「拿記憶當證據」） | 機制段中間，接在主持人講完機制之後 | 是 |
| 導引複習 | `review` | 想叫觀眾回去看 | — | 畫面回看卡＋片尾「相關複習」卡（≤ 2 部）＋說明欄連結 | 預設**不出聲**；要出聲時就算本片那唯一一處 |

$$\text{Priority}=\text{承先}（\text{直接前備}>\text{遠前備}）>\text{驚鴻一瞥}（\text{同系列}>\text{共同前備兄弟}）>\text{不回顧}；\;\text{同級取被口說次數少者}$$

$$\begin{aligned}&\text{承先型是主力}(\text{承先啟後、脈絡相成，前備知識拆到根的回報})；\text{驚鴻一瞥是調味}(\text{讓人覺得 UU 和主持人真的記得，量少才有驚喜})\\ &\text{導引複習不出聲}：\text{口說「之前拍了 A、B，可以先去複習」會擠掉頭三秒、聽起來像派作業}\;\Rightarrow\;\text{交給畫面卡、YouTube 資訊卡與說明欄，零口說成本}(\because\text{觀眾要的是能點的東西})\\ &\text{無已發布前備}\Rightarrow\neg\text{ 說「我們之前看過」「上次說過」}；\text{改用 teach-style PrereqGate 的前情句}(\text{直接一句把前備講清楚})；\text{執行者}=\text{自律}\wedge`video_recall.py check`\end{aligned}$$

## 2. 比例上限（check 機械判，FAIL 擋 TTS 與發布）

| # | 規則 | 數字 | 理由 |
|---|---|---|---|
| R1 | 每片口說回顧處數／每處行數／每處引用部數 | ≤ 1／≤ 2（主持人 1＋UU 1）／≤ 2 | 驚鴻一瞥＝一閃而過；兩部以上就變目錄 |
| R2 | 回顧句占片長 | ≤ 5 %（3 分鐘片約 9 秒） | 與挖坑預告合計仍守 LinkRatioLaw ≤ 10 %（CompleteDepthEngine D6） |
| R3 | 同水道（channel／genre）頻率 | 連續 3 部至多 2 部有口說回顧；驚鴻一瞥型每 5 部 ≤ 1 | 不讓每部都有，防回憶片 |
| R4 | 同一部舊片被口說引用的冷卻 | 任 5 部新片內 ≤ 1 次；冷卻中只能上卡片、說明欄 | 防止幾部老片越積越常被提，把新講稿框窄 |
| R5 | 引用來源 | slate `stage=published` 且有 `published.url`；排程中且 `publish_on` 早於本片者可暫列，發布前 video-audit 重驗 | 不捏造、不預支未上架內容 |
| R6 | 回顧內容 | 只講舊片**一句結論**，不重講舊機制；不計入 D2 原來如此；不得拿來填 content.formula 任何一格 | 回顧不是新知，避免拿舊料灌水 |
| R7 | 登記 | 講稿 `## 回顧` 段逐處登記（無也寫「無」）；講稿裡像回顧卻沒登記的句子（remember／last time／we've seen／上次／我們看過……）＝FAIL | 沒登記就無法驗證引用真假 |

```
## 回顧（RecallLaw；無則寫「無」）
- 行 3-4｜V-260101-demo-ecd809｜承先
```

## 3. 口吻（與人格檔一致）

$$\begin{aligned}&\text{UU 回顧句}=`ai-hamster.formula.md`\;\text{VoiceColorLaw}：\text{句首放一個語助詞}(\text{*Ooh*／*Hmm*／*Whoa*；中文 喔～／嗯哼／欸})\text{，一句只一個，不蓋到術語；回顧句算進 UU 台詞，不另加吐槽配額}\\ &\text{主持人回顧句}=`host.formula.md`：\text{口語、一句講完舊片結論，不說片名書名號、不說「請看」}\\ &\text{片名只出現在畫面卡與說明欄}；\text{口說用「那個文字接龍」這種內容指稱}(\text{與 OutroBlock「禁〈片名〉」一致})\end{aligned}$$

## 4. 畫面：回看卡 RecallCard

| 項 | 規格 |
|---|---|
| 位置 | 右上角（避開下方字幕與 UU 說話圓框），寬約畫面 22 % |
| 內容 | 舊片縮圖＋中英片名＋「↖ 回看 Rewatch」小字 |
| 時間 | 跟口說回顧句同步進場，停 3 秒，淡出；一片最多一張（對應 R1） |
| 平台 | 同一秒掛 YouTube 資訊卡（i-card）連到該片；片尾 end screen 放「相關複習」≤ 2 部（`pick` 的 `review_cards`，不出聲、不計 R1）；說明欄列「前備：…／相關：…」連結 |
| 登記 | `design/shots.md` 該幕寫 `recall_card: {id: V-…, at: 行號}`；video-package 讀它掛資訊卡與說明欄 |

## 5. 範例（現有教學片主題；以「該片已發布」為前提示範）

**例 1｜承先（推薦主力）**——〈為什麼對話越長 AI 越笨〉（T-C6）承〈AI 只是在玩文字接龍？〉（T-A9）：

```
3. Remember the word game? Each word is a guess. ‖ 還記得文字接龍嗎？每個字都是猜的。
4. 【AI】【升】Ooh— longer page, more to look back at? ‖ 喔～稿紙越長，要回頭看的越多？
5. Exactly. And that's where it starts to slip. ‖ 對，問題就從這裡開始。
```
畫面：行 3 進回看卡〈文字接龍〉3 秒＋資訊卡。回顧 2 行 17 個英文字，約 7 秒（3 分鐘片 ≈ 4 %，R2 內）；行 5 起就是新機制。

**例 2｜驚鴻一瞥（調味，UU 發起）**——〈AI 怎麼呼叫工具〉講到「數數交給工具」時：

```
14. 【AI】Hmm, like when I counted two r's in strawberry? ‖ 嗯哼，就像我數草莓只數到兩個 r 那次？
15. Right. Counting letters is hard from the inside, so it hands the job to a tool. ‖ 對，從裡面數字母很難，所以它把這件事交給工具。
```
只登記第 14 行（約 4 秒）；想起的是一個具體瞬間（*two r*），不是主題名，第 15 行立刻回到本片機制。此型每 5 部 ≤ 1；若帳本上兩片其實有前備關係（`pick` 列為承先），就登記為承先。

**例 3｜導引複習（不出聲）**——〈提示詞與 skills〉：口說零回顧；片尾 end screen 放〈文字接龍〉〈對話越長越笨〉兩張「相關複習」卡，說明欄寫「前備：文字接龍／相關：對話越長越笨」。只有本片沒有其他口說回顧時，才可把 UU 收尾句換成一句 *Homework: rewatch the word game!* ‖「作業：回去複習文字接龍！」（算本片那一處，仍守 OutroBlock 字數）。

**反例**：片頭一口氣列「之前我們拍了 A、B、C……」（R1）；每部都「記得上次嗎」（R3）。

## 6. 讀取點（ChainPoints）

| 階段 | skill／步驟 | 動作 |
|---|---|---|
| 選題／formula | `teach-style` PrereqGate／CFG | formula「前備」欄標出哪些前備已發布（可承先）、哪些未發布（只能前情句） |
| 寫稿前 | `agent-role-teach-director` S1.5 之後 | `video_recall.py pick --video {slug}`：取候選（前備關係排序）、R3 額度、冷卻；無候選或無額度＝本片不口說回顧 |
| 寫稿後 | `video-script-template` 規則 12 | 寫 `## 回顧` 段；`video_recall.py check design/script.md`：exit 1 不進 TTS；PASS 後 `mark --video {slug} --cite V-x:kind:行 --apply` |
| 成片審 | `style-audit` G8、`video-audit` RecallLaw | 重跑 check（含 R5 重驗上架）；FAIL 擋片 |
| 上架 | `video-package` | 依 `shots.md` `recall_card` 掛資訊卡、end screen 相關複習、說明欄連結 |

> 分工：CompleteDepthEngine D6 量回扣比 ≤ 10 %（警告級、含挖坑），本律管引用哪部、多常、是否真的已發布，數字更嚴（R2 ≤ 5 %）；口吻規則只在人格檔（PersonaReadFirst），本律只引用。
