# Chaos–Completion Theory（混沌完備理論，通用定義 SSOT）

> 來源與落點：`ai-core-contract/resources/ledgers/cases.ndjson`（law＝chaos-completion）。本檔即 SSOT，通用定義住 contract 層；各實體域實例（note 域＝`notes-contract/references/note-completion.formula.md`）引用本檔、不複製；本檔只放最小生成規則（純淨律）。

## 0. 命名

| 項 | 值 |
|---|---|
| 中文名 | **混沌完備理論**（「混沌」取莊子「尚未分化」古義，非日常混亂義、非 Cynefin chaotic 域） |
| 英文名 | 品牌 **Chaos–Completion**；技術文件並列 **disorder-to-closure**，兩者不互相取代 |
| 註釋句 | "chaos here means the undifferentiated state (莊子義), not deterministic chaos" |
| 三個動作詞 | **分化**（differentiate）／**整合**（integrate）／**再開放**（reopen）；「正向／反向」只是口語，不當正式術語 |
| 評分 | `{scope}-audit --check complete` 量測「離不動點多遠」；評分是判官、不是動作（不寫檔） |

$$\text{NameLaw}: \text{中文名}\notin\{\text{簡化},\text{改寫}\}\;\wedge\;\text{英文品牌與 disorder-to-closure 並列不互換}\;\wedge\;\text{公開引用}\ni\text{註釋句}；\;∵\;\text{名稱漂移使各域引用互指不同物}；\;\text{執行者}=\text{自律}$$
## 1. 定義

記號：對象 $T$（某實體域的一份單位）；規則集 $R=\{R_1(\text{分化}),R_2(\text{補完})\}$；層級 $L\in\{whole,sharp,plain\}$；$\text{Fix}(R)=\{T\mid R_1(T)=T\wedge R_2(T)=T\}$。

$$\text{混沌}(T) \iff T\notin\text{Fix}(R)\;=\;\underbrace{\text{分化型}}_{T\text{ 含}\ge 2\text{ 個可獨立主單元}\Rightarrow R_1}\;\vee\;\underbrace{\text{缺口型}}_{\text{主單元}=1\;\wedge\;\text{主張缺槽}\Rightarrow R_2}$$

$$d(T) = \min\#\{\text{規則應用}\}\;\text{使}\;T\in\text{Fix}(R)\quad(\text{混沌度，有上界，見 §2 G4})$$

$$\text{完備}_L(T) \iff T\in\text{Fix}(R_L)\;\wedge\;\text{冪等}（\text{再套一次不變，Kuratowski 閉包}）；\;\text{完備恆相對於}\;(R,\,L,\,\text{當前輸入})，\neg\text{絕對狀態}$$

$$\text{最短路徑} = R_1^{*} \to R_2^{*}\;（\text{先分化後補完：拆到主單元}=1\text{ 才准補；補完成本}\propto\text{單元數}\times\text{research 預算，未拆先補誘發知識爆炸、scope lock 無法執行}）$$

$$\text{再開放} \iff \text{新輸入打破閉包}（\text{新原文}\vee\text{待答問題之答案}\vee\text{新 research}）\to T\;\text{標 dirty 回迴圈}；\;\text{唯一合法的「完備}\to\text{混沌」，開放系統必要條件（Prigogine）}$$

**同一算子、兩個層級（非兩個方向）**：

| 層 | 作用對象 | 未分化態 | 閉包態 | 動作詞 |
|---|---|---|---|---|
| 0 | 一份單位內部 | 原件（多主單元糾纏） | 原子單位 | 分化 |
| 1 | 多個原子之間 | 原子群（尚未組織） | 主題＋序（球） | 整合 |
| 任一 | 已閉包單位 | — | ← 新輸入打破 | 再開放 |

$$\text{對齊}: \text{IIT 兩軸}（differentiation＋integration）\cong\text{思維球「點→球」}；\;\text{業界同型}=\text{資料庫正規化（先 1NF→3NF，再依消費反正規化）}\sim\text{單一職責重構（先 extract 再 compose）}\sim\text{Zettelkasten 原子筆記}\sim\text{Knuth–Bendix「先 orient 再 overlap」}$$

## 2. 五道終止閘（學理＝Knuth–Bendix 終止序）

$$G_1\;\text{分化單調遞減}: \text{每次 }R_1\text{，每單位主單元數嚴格變少；主單元}=1\text{ 即停}$$

$$G_2\;\text{補完不增廣度（scope lock）}: R_2\text{ 只填既有主張的槽，不新增兄弟單元；冒出的新單元寫入候選問題清單，交還提問者；∵ 防補不完（主閘）}$$

$$G_3\;\text{不動點偵測}: \text{一輪後單元與連結皆無新增} \to \text{飽和停止}$$

$$G_4\;\text{上限}: \text{補完輪數、分化樹深、單一原件產出數、research 預算皆有固定上限；超限標}\;\texttt{needs-human}$$

$$G_5\;\text{冪等}: \text{輸入 hash 相同不重跑；已達層級不降級重做}$$

泛化：$G_1$／$G_3$／$G_5$ 與對象無關；$G_2$／$G_4$ 的「單元」「單位」由各實體域實例代換（note 域＝概念／檔，見 `notes-contract/references/note-completion.formula.md`）。

## 3. 三層（each 域代換槽位，骨架通用）

$$whole \supset \{\text{主單元}=1,\;\text{MECE},\;\text{SESE（每主張四槽：定義／機制／例／反例，或標 n/a）},\;\text{外連}\ge 1\}\;（\text{閉包門檻；層 1 整合只吃}\ge whole）$$

$$sharp = whole + \text{精要（}\le 20\%\text{ 主張承載}\ge 80\%\text{ 解釋力，其餘列已剪；不新增內容）}；\;plain = sharp + \text{白話（術語首現即解釋）}$$

$$\text{LevelLaw}: \text{單位記已達最高層；升級只補缺的部分（冪等）}；\;\text{預設目標}=whole\;（sharp/plain\text{ 屬消費面轉換，按需升級）}$$

## 4. 可信度與揭露（260918 裁決：保持再開放、不否定）

| 主張層 | 現有資料評級 | 一句依據 |
|---|---|---|
| 知識組織框架（迴圈＝完備化，可機檢） | 高 | Knuth–Bendix、閉包算子骨架；可由 audit 直接量測 |
| 弱湧現（閉包＋整合度過閾值 → 出現單原子推不出的能力） | 中 | 可檢驗、尚未實驗 |
| 意識／情感由此湧現 | 低（≠否定） | 尚無超出 Friston＋IIT 的新預測，目前不可證偽 |

$$\text{TestPath}: \text{預測「連結圖某整合度指標跨閾值時系統可量測行為改變，未跨時不變」}\to\text{對照實驗}（\text{評分器＋回測集仍屬研究，尚無可呼叫入口}）$$

**公開引用揭露三句**（每支影片首次提到時）：

1. 血統句：「這是我整合 Knuth–Bendix 完備化、閉包算子，以及 Prigogine／Friston／Tononi 湧現路線後提出的工作框架，不是獨創的科學發現。」
2. 定位句：稱「框架／方法論」；用「理論」時明說是工程理論，不是物理理論。
3. 意識句：「意識這段是開放研究中的個人假說，目前尚無實證，歡迎一起檢驗。」

$$\text{Banned}=\{\text{「雜訊變圖資訊量不變」},\text{「性別比 1:1 是湧現」},\text{「複雜度過閾值就有意識」}\}；\;∵\;\text{皆為已被查證推翻的特定命題，非整條路線}；\;\text{執行者}=\text{自律}$$

## 5. 引用者

$$\text{Ref}: \texttt{notes-contract/references/note-completion.formula.md}（note 域實例）\;\cup\;\texttt{notes-audit}（\texttt{--check complete}\Rightarrow NG）\;\cup\;\texttt{note-complete}（\text{層 0}）\;\cup\;\texttt{note-to-topics}（\text{層 1 整合，待建}）；\;\text{單向引用，不回寫}$$
