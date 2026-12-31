---
persona: fos
---

# CompleteDepthEngine：教學片深度判斷與併題

> 目的：泛泛而談的主題集結相鄰原子成一章（約 3 分鐘）；閾值太低＝灌水，須併題；每部承先啟後、上下限邊界時間節點有所本。執行：`teach-style/scripts/depth_engine.py`；原話與樣本見 `resources/ledgers/cases.ndjson`（law＝CompleteDepth）。

$$\text{AtomLaw}' = \text{原子主題}\;\text{拆到不可再拆} \;\wedge\; \text{章節}\;\text{併到夠深}；\;\text{一部片}=\text{一章}=\{\text{原子}_1..\text{原子}_k\}\;\text{s.t.}\;\text{Depth}(\text{章})=\text{夠深}\wedge \text{片長}\approx 3\,\text{min}$$

> 拆（note-prereq）決定「先後順序與前備」；併（本引擎）決定「一部片裝幾個原子」。兩者不衝突：前備樹照拆到根，拍片單位改成相鄰原子組成的章節。

## 1. 判準與閾值（AI 大腦／心靈科學教學片，約 3 分鐘）

| # | 特徵 | 量法 | 閾值 | 級 | 正樣本 v8 | 負樣本 v5 |
|---|---|---|---|---|---|---|
| D1 | 片長 | 英文詞數 ÷ 142 WPM＋【靜】 | ≥ 150 s（目標 165–225 s） | 硬 | 201 s | 178 s |
| D2 | 機制層「原來如此」 | 講稿表頭自報 ①②…，人工核定可 `--aha` 覆寫 | ≥ 4 且 ≥ 1.2／分 | 硬 | 5（1.49） | 2（0.68） |
| D3 | 證據錨點 | 數字、年份、研究／論文字樣 | ≥ 4 | 警告 | 7 | 6 |
| D4 | 接回終極目標 | 主持人第一人稱講「我的 AI／我做了／我不再……」（引號內不算） | ≥ 1 行 | 警告 | 4 | 5 |
| D5 | 時間結構錨點 | 年份或「以前／發明於」 | ≥ 1 | 警告 | 0 | 0 |
| D6 | 回扣比 | remember／last time／we've seen 行數 ÷ 內容行 | ≤ 10 % | 警告 | 0 % | 0 % |
| D7 | UU 插話比 | 【AI】行 ÷ 內容行 | ≤ 30 % | 警告 | 18 % | 19 % |
| D8 | 概念演化鏈 | 講稿 `## 概念演化鏈` 三欄＋講稿行號，見 §1.5 | 三欄全過 | 硬 | 未宣告 | 未宣告 |
| D9 | 片長上限（AtomLengthLaw） | 英文詞數 ÷ 160 WPM＋【靜】（成片實測校準：v7 兩片 ±3 s） | ≤ 225 s（> 195 s 警告） | 過長（獨立 verdict，不算過薄） | — | — |

$$\text{Verdict}=\begin{cases}\text{過薄}&\exists\,D\in\{D1,D2,D8\}\;\text{不過}\\ \text{夠深（有警告）}&\text{硬項全過}\wedge\exists\,\text{警告}\\ \text{夠深}&\text{全過}\end{cases}；\;\text{exit}=1\iff\text{過薄}$$

### 人工核定（D2 的「機制層」判定，寫稿者必填，審片者抽查）

| 類 | 算不算原來如此 | 例 |
|---|---|---|
| 機制（為什麼／怎麼運作） | 算 | 擲加權骰子所以同題不同答；token 碎片所以數錯 r |
| 有來源的反直覺數據 | 算 | 15 兆 token＝人讀 80 年的千倍；迷失在中間（研究） |
| 現象描述（只說會發生） | 不算 | 「對話一長就變笨」 |
| 操作步驟／清單 | 不算 | 「交接三步」「提示詞五零件」 |
| 類比本身 | 不算（類比是載體，不是新知） | 「像新員工的手冊架」 |

> 灌水訊號（任一出現即疑薄，對照 D2）：同一隱喻重講 ≥ 3 次而沒帶新機制；UU 吐槽接吐槽；結論在片頭 10 秒就說完、後面只是舉例。

## 1.5 概念演化鏈（LineageLaw，D8）

$$\text{Lineage}(\text{片})=\underbrace{\text{前身}}_{\text{從哪個上一概念演化}+\text{時間節點}+\text{因什麼限制}}\to\underbrace{\text{邊界}}_{\text{上限}\cdot\text{下限}\cdot\text{優缺點}}\to\underbrace{\text{接手}}_{\text{解決不了什麼}+\text{下一個概念或方法}}；\;\text{三欄皆須唸進講稿，不只寫在表頭}$$

講稿表頭必填（寫在 `## 講稿` 之前；資料來自 content.formula §2 時間結構 g−1／g／g+1 與 §3 空間結構）：

```
## 概念演化鏈
- 前身：{上一概念}；痛點＝{它做不到什麼}→{本概念}｜時間：{YYYY-MM}｜出處：{URL 或「公認史實」}｜行：{講稿行號}
- 邊界：上限＝…；下限＝…；缺點＝…｜出處：…｜行：{≥ 2 行}
- 接手：{本概念解決不了的}→{下一個概念或方法}（{時間}）｜出處：…｜行：{講稿行號}
```

| 欄 | 引擎檢查（`depth_engine.py`） | 人工核定（審片抽查） |
|---|---|---|
| 前身 | 有年份＋出處（URL 或「公認史實」）；標記行至少一行唸出年份 | 前身是真的前一代而非並列名詞；「因什麼限制才演化」講得出來 |
| 邊界 | 標記行 ≥ 2；至少一行講到做不到（can't／only／fail／risk／cost／but…） | 上限與下限各一；優缺點不是只有一面 |
| 接手 | 標記行講到下一步（next／that's why／standard／fix／instead／built…） | 接手的概念真的回應本片邊界；預告坑可兼任，但本體段至少一行 |

$$\text{時間節點與出處}=\text{MUST 查證（論文 arXiv 首版日、官方公告日）}；\;\text{查不到}\Rightarrow\text{寫「［待查］」}\to\text{引擎判缺出處}\wedge\neg\text{估計年份頂替（寧慢求真）}$$
$$\text{演化鏈}\perp\text{RecallLaw}：\text{前身講「概念史」}\neq\text{「我們上一部看過」}；\;\text{要口說回顧前片仍走 }`videos-contract`\text{ RecallLaw}$$
$$\text{D8 不過}=\text{補演化鏈段落（約 +40–70 s）}\wedge\neg\text{併題}；\;\text{只有 D1／D2 不過才走 §2 MergeLaw（}`need.merge_atoms`\text{）}；\;\text{拆題端資料}：`note-prereq`／`note-to-topics`\text{ 每個原子記 }`lineage: {from, from_when, to}`\text{，寫稿直接取用}$$

## 2. 過薄 → 併題（MergeLaw）

$$\text{Merge}(\text{atom}) = \text{候選}=\text{帳本 prereqs 圖相鄰層}（|\Delta depth|\leq 1：\text{直接前備}\cup\text{直接後繼}\cup\text{同非根前備的兄弟}）\to \text{選}\;k\;\text{個使}\;\sum aha \geq 5 \wedge \text{片長}\leq 225\,s \to \text{新章名}=\text{能同時回答各原子問題的上位問題}$$

$$\text{候選}=`depth_engine.py --slate {video-slate.yaml}`\text{ 自動列}；\;\text{選題看「同一個終極目標問題下的相鄰原子」，不看編號鄰近}；\;\text{一個原子}\approx1\text{–}2\text{ 個機制層原來如此、}40\text{–}60\text{ s；缺幾個就併幾個（}`need.merge_atoms`\text{）}；\;\text{章名}=\text{上位問題（例：「AI 為什麼看起來會思考」吃掉「接龍／取樣／token／記憶／對齊」五原子），不寫系列名}$$
$$\text{被併原子}：\text{帳本保留原 topic 條目，不刪（Archive}\neq\text{Delete）；前備樹不變}；\;\text{併定即 AutoChain }`video_slate.py chapter --video {slug} --topic T-主 --absorb T-x… --why`\text{（ChapterMergeLaw：片 slate 記 }`covers`\text{、被併原子記 }`merged_into`\text{、空 idea 位清掉；決策者}=\text{teach-style，寫手唯一}=`chapter`\text{）}$$
$$\text{反向（太滿）}：D9>225\,s\vee\text{原來如此}>8\Rightarrow\text{verdict「過長」}\to`video-audit/references/complete-gate.formula.md`\text{ §3.5 LongTriage（B1 砍枝節｜B2 拆題 SplitLaw）}；\;`need.cut_sec／cut_words`\text{ 給砍量（以 180 s 為準星）}$$

## 3. 讀取點（ChainPoints）

| 階段 | skill／步驟 | 動作 |
|---|---|---|
| 拆題 | `note-prereq` 產出後、`note-to-topics` 收池時 | 標註「拍片單位＝章」：depth 相鄰且共同回答一個上位問題的原子，預先合成章節候選 |
| 選題／formula | `teach-style` ContentFormulaGate | content.formula 加「深度預估」：預估原來如此、證據錨點、目標連結；預估過薄就先併題再送審 |
| 寫稿前 | `agent-role-teach-director` S1.5 TruthDensityGate | 三問之後跑本表；過薄→回 formula 併題（¬灌水，見 SKILL R1）；formula §2 g−1／g＋1 缺時間或出處先查證補齊，才准寫稿（D8 來源） |
| 寫稿後 | `video-script-template` 規則 9 | 落稿即跑 `depth_engine.py design/script.md --slate …`，exit 1 不進 TTS |
| 成片審 | `style-audit` T5、`video-audit` 內容軸 | 引用引擎輸出列 verdict；過薄＝不過 |
| 被嫌慢／改片 | `video-update` Step 2.5 SlowTriage、`video-create` Step 0.9 | `video-audit/scripts/complete_gate.py --slow` 三因全查（A1 本引擎 D1／D2 → 併章＋`chapter`） |

$$\delta(\text{CompleteDepthEngine})=\text{講稿或 formula}\to D_{1..8}\to\text{Verdict}\to\begin{cases}\text{夠深}&\to\text{續}\\ \text{過薄}&\to\begin{cases}D1\vee D2&\to\text{Merge}(\text{相鄰原子})\\D8&\to\text{補演化鏈}\end{cases}\to\text{約 3 分鐘章節}\to\text{重送 CFG}\end{cases}$$
