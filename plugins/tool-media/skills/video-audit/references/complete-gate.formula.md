---
persona: fos
---

# CompleteGate：教學片 complete｜truth 必查閘

> 真理樣本與反例評語見 `resources/ledgers/cases.ndjson`。
> 執行：`video-audit/scripts/complete_gate.py`（唯讀，不改片）。

$$\text{CompleteGate}(v)=C1_{\text{主題卡}}\wedge C2_{\text{真理}}\wedge C3_{\text{complete}}\wedge C4_{\text{語速}}\wedge C5_{\text{片長}}；\;\neg\text{PASS}\Rightarrow\text{SlowTriage}(A1\vee A2\vee A3)\oplus\text{LongTriage}(B1\vee B2)\to\text{Route}$$

> 片長準星：原子影片約 3 分鐘即要帶出 complete 與接近的宇宙真理，不為滿足二者讓片越拉越長（3:35 內容偏多但可接受、4:30 太多）；真理段維持 §2.5 模板。

## 1. 四個硬項

| # | 項 | 講稿表頭宣告 | 量法 | 過 |
|---|---|---|---|---|
| C1 | 主題卡 | `## 主題卡` `- 行：n`（第一次把片名主題講出口的那一行） | 該行 → 字幕 cue 起點（比文字，退回 seg_index；無字幕用詞數估） | ≤ 22 s（字詞遊戲 v9 實測 21.55 s＝可接受上限樣本）；> 15 s 警告 |
| C2 | 真理 | `## 真理判準` 四欄，各標講稿行（見 §2） | 三判準逐項 | 句＋三判準 3/3 |
| C3 | complete | `## 概念演化鏈` 等（teach-style） | `teach-style/scripts/depth_engine.py` | verdict ≠ 過薄 |
| C4 | 語速 | — | `audio/voice/speech-stats.json`＋`segments-timeline.json` 分角色有聲＋字幕含停頓 | 單位音節／秒（SyllableUnitLaw）。英：主持人 3.66–4.21、UU 3.33–4.21、含停頓 3.10–3.55；中：主持人 4.17–4.83、UU 4.25–5.00、含停頓 3.50–4.17（**speech-stats 口徑**：段長合計，含句內逗號停頓與頭尾殘響；pace_fit 中文量法 ×1.14）；另逐句上限 en 6.0、zh 6.3；交審稿面閘（`audit_all --script`）豁免為 SKIP：未配音新片，或講稿台詞與舊配音不一致（改／增／刪句，配音後再驗）；渲前／成片審核不豁免 |
| C5 | 片長（AtomLengthLaw） | — | 成片 `out/*.mp4` ffprobe ≻ 字幕末 cue ≻ 英文詞數 ÷ 160 WPM＋【靜】（v7 兩片誤差 ±3 s）；`--duration` 可覆寫 | 目標 ≈ 180 s；> 195 s 警告（3:35 屬此）；> 225 s FAIL（4:30 屬此）→ LongTriage §3.5 |

## 2. 真理判準（TruthCheck）

```
## 真理判準
- 句：{真理一句}｜行：{講稿行}
- 顛覆：常識＝{大家以為}；本片＝{其實}｜行：{講稿行}
- 轉人：{套到人身上的那句}｜行：{講稿行}
- 夢想：{身體｜內在}（{怎麼接回}）｜行：{講稿行，不含簽名}
```

| 判準 | 引擎檢查 | 人工核定（審片抽查，寫進 audit-report） |
|---|---|---|
| 顛覆常識 | 兩面都寫；講稿行含翻轉語（not／never／just／其實／不是／只是…） | 觀眾看片前說不出這句；不是「早就知道」的常識換句話說（反例：字多不等於懂得多） |
| 轉到人 | 講稿行含人稱（you／people／人／你…） | 換掉 AI 這個字，對人仍成立且有用 |
| 接回十年夢想 | 標明接回哪一半（組裝 AI 的**身體**｜**內在**）；講稿行命中（body／hands／robot／my AI／記憶…）；簽名行不算 | 主持人第一人稱講出「我的 AI 因此怎樣」；心靈科學片禁接外部目標 → 改接「內在」＝主持人拿自己實證（第一人稱行） |

$$\text{評分}=\text{三判準過幾項（0–3）}；\;\text{寫稿前 content.formula 先填四欄}\to\text{寫稿後引擎核對}$$
$$\text{分類互斥窮盡·四面齊·連線語意·圖稿核准}\to\text{ReviewPackGate 驗（}`references/review-pack-gate.formula.md`\text{）}$$
$$\text{本閘只驗「有宣告、有唸出、有證據行」}；\;\text{好不好笑·震不震撼}\to\text{使用者與留存數據（SKILL.md R2）}$$

## 2.5 真理段模板（TruthTemplate；與 §2 同一份 `## 真理判準`，不另立第二套）

> 樣本＝越長越笨 v7 講稿 39–43 行。四拍一一對到 §2 四欄，寫稿照拍、審稿照欄，只多一個「引子」與「機制回扣」。

| 拍 | 做什麼 | 對到 §2 | 樣本（越長越笨 v7） | 限制 |
|---|---|---|---|---|
| 0 引子 | 一句宣告進真理段 | — | 39 So, here's the truth:｜所以真理是： | 固定句，不加形容 |
| 1 AI 真理 | 一句翻轉常識：不是 X，而是 Y | 句＋顛覆 | 40 AI doesn't get dumber because it forgets. It gets dumber because it can't forget. | 用本片已講過的意象，不引入新名詞 |
| 1′ 機制回扣（選） | 一句把本片機制收進真理 | — | 41 The rules, the mistakes, the noise… all talking at once. | ≤ 1 行 |
| 2 人性對應 | 換掉 AI 這個字對人仍成立且有用：People work the same way. ＋ 人該怎麼做 | 轉人 | 42 A good memory isn't keeping everything. It's choosing what to write down… | 給一個人可以做的選擇，不說教 |
| 3 接回內在主旨 | 主持人十年夢想（身體｜內心），用真理反推「我要做的 AI 第一課是什麼」 | 夢想 | 43 I dream of a robot that remembers decades with someone. Its first lesson… knowing what to let go. | 第一人稱；心靈科學片改接主持人自身實證 |

$$\text{四拍成段}:\;\text{句}\to\text{轉人}\to\text{夢想順序}\wedge\text{相距}\le3\text{ 行}\wedge\text{整段}\le6\text{ 行}\wedge\approx15\text{–}20\,s；\;`complete_gate.py`\text{ 對順序／散開／缺引子發}\textbf{警告}（\text{不改 C2 判定；舊片如工具呼叫 v7 夢想在 36 行屬合法例外但建議收攏}）$$
$$\text{片長吃緊}\Rightarrow\text{真理段}\textbf{不砍}（\text{LongTriage 砍別處}）；\;\text{真理段}=\text{一部原子片的終點}$$

## 3. 慢因三分診（SlowTriage）

$$\text{觸發}=\text{使用者嫌語速慢}\vee\text{內容少／泛泛而談}\vee\text{CompleteGate FAIL}；\;\text{三因全查，不只調速}$$

| 因 | 判定（引擎） | 去向 |
|---|---|---|
| A1 原子主題切太碎 | depth D1（片長）或 D2（機制層原來如此）不過 | `teach-style` MergeLaw 併相鄰原子 → **`video_slate.py chapter` 必跑**（§4） |
| A2 筆記養分沒吸收完 | 來源 note（講稿 `notes` ≻ 帳本本片 topic＋covers 的 notes）小節被講稿涵蓋比例 < 0.3；> 20 小節的多原子筆記只列清單供人工對照 | 回讀來源 note；缺的是 note 本身 → `/note-complete`；改 content.formula 再寫稿 |
| A3 語速本身 | C4 不過 | `text-to-speech` `pace_fit.py --apply`（先砍停頓再調 rate） |

> 三因可同時成立：語速拉正後片長變短，常會再暴露 A1／A2（內容撐不住 3 分鐘）（語速慢 → 內容少 → 泛泛而談）。只調速不補內容＝沒修。

## 3.5 過長分診（LongTriage，C5 不過或警告）

$$\text{觸發}=C5>195\,s；\;\text{need}=\text{cut\_sec}=\text{片長}-180,\;\text{cut\_words}=\text{cut\_sec}\times160/60$$

| 因 | 判定 | 去向 |
|---|---|---|
| B1 枝節太多 | 同一機制講了第二個例子／研究；非主線年代節點；UU 插話 > 2 句；重講隱喻；產品參數細節（指令名、門檻值）在口白裡 | 砍：參數細節移到說明欄文獻檔，口白只留概念；保留主題卡、演化鏈三欄各 ≥ 1 行、真理段四拍 |
| B2 原子太大 | 砍完仍 > 225 s；或一片含 ≥ 2 個可各自成立的真理；或演化鏈 ≥ 2 條平行 | 拆題：`teach-style` SplitLaw → `video_slate.py split`／新原子，各自 ≈ 3 分鐘 |

$$\text{LongTriage 禁}:\;\text{加速語速硬塞（C4 上限照守）}\vee\text{砍真理段}\vee\text{砍演化鏈到 D8 不過}$$

## 4. 合併原子主題的歸屬（ChapterMergeLaw）

$$\text{併章決策}=\texttt{teach-style}\;\text{DepthGate／MergeLaw（唯一決策者）}；\;\text{寫帳}=\texttt{video\_slate.py chapter --video \{slug\} --topic T-主 --absorb T-x… --why}\;(\text{唯一寫手，AutoChain 必跑})$$

$$\text{併章觸發點}\in\{\text{video-create Step 0.2（CFG 前深度預估過薄）},\;\text{video-update SlowTriage A1},\;\text{teach-director S1.5}\}$$
$$`chapter`\text{ 一次做完}:\;\text{片的 slate 掛主原子＋}`covers`；\;\text{被併原子記}\;`merged_into`\text{（原子條目、前備樹不動）}；\;\text{被併原子的空 idea 位移除}；\;\text{衝突（原子已有他片成片）}\Rightarrow`--force`$$
$$\text{併章}\neq\text{ConceptMerge}（`video_slate.py merge`\text{，同一概念換說法去重，video-slate-ledger 審查表，需使用者裁定}）；\;\text{併章}=\text{不同原子同一部片，原子仍各自存在}$$
$$`video_slate.py check`\text{ 警告}:\;\text{成片未掛主題}\vee\text{主題已拍成卻仍有 idea 空位（＝版本落差）}$$
