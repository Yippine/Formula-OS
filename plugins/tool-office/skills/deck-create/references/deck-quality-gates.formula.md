---
note_type: formula
tags: [AI-Core, deck, pptx, pptxgenjs, quality-gates, visual-qa, layout]
---

# Deck Quality Gates

## §Shared QualityGates（Step2／Step5 共用，全 type）

### S1 Content Spec Gate（Step2 ContentDistill 前置；資訊圖／查核彙報類）

$$\text{ContentSpec} = \{\text{區塊}_i = (\text{icon},\;\text{標題},\;2\text{–}3\;\text{bullet},\;1\;\text{實例})\}_{i=1..N},\;N \geq 3；\;N < 3 \to \text{回 ContentDistill 加料，禁留白}$$

$$\text{S1 Content Spec Gate}: \begin{cases} \text{觸發：`--type` 產物為資訊圖／查核／流程機制頁時強制；產出物＝內容表（md），置於工作目錄，VisualQA 抽核「每頁區塊數 ≥3」以此表為準。} \\
\because\text{瓶頸是**密度**，非手刻 vs 生圖。} \end{cases}$$

### S2 ArtDirection Brief（Step2 AudienceInfer 之後）

$$\text{ThemeCard} = \{\text{主視覺意象詞},\;\text{情緒基調},\;\text{色彩語意分組},\;\text{禁用元素}\}$$

$$\text{S2 ArtDirection Brief}: \begin{cases} \text{唯一依據：所有生圖 prompt／裝飾層／icon 批次皆引用此卡；裝飾元素須呼應主題，通用素材＝反例。} \end{cases}$$

### S3 TemplateSelect（Step2→Step3；版式家族庫，每頁指派、全篇 ≥3 家族）

| 家族 | 適用 | 關鍵尺寸（16:9 13.333×7.5in，安全邊 0.4in） | 字數上限 |
|---|---|---|---|
| A｜資訊圖頁（N 欄編號卡＋頂部橫幅＋頁尾總結列） | 管線／機制說明，無截圖 | 欄數 ≤4，每欄 ≈2.98in | ≤220 |
| B｜單截圖主體頁 | 單一畫面即可佐證 | 主圖寬 7.6in（≈57%，目標 55–65%）；callout 3–4 張置右 | ≤120 |
| C｜雙截圖對照頁 | 前後對照／兩查核點並列 | 雙圖各 5.6in（≈42%，≥5in） | ≤150 |
| D｜指標／清單頁 | 純指標卡／checklist | 每卡 2.98in(1×4) 或 6.17in(2×2)；每卡 ≤25 字 | — |
| E｜封面／章節／收尾 | 結構頁 | 滿版 hybrid 背景＋原生白字 | ≤60 |

$$\text{S3 TemplateSelect}: \begin{cases} \text{各 type 自帶實作：`pptx`＝`tokens.js LAYOUT` 常數（§P1）、`pptx-md`＝reference-doc 版式、`html`＝版式 CSS。SpecDistill 逐頁標註家族名，不得逐頁自由推導。} \end{cases}$$

### S4 禁忌清單（Step4／Step5，照 Anthropic 官方 pptx skill）

$$\text{Forbid} = \{\text{純文字頁},\;\text{正文置中},\;\text{純裝飾性側欄色條},\;\text{預設米色背景},\;\text{裝飾性線條}\}；\;\text{grep 無語意裝飾矩形} \to \text{移除}$$

### S5 Icon 同批次律（Step4）

$$\forall\;\text{icon} \in \text{deck} \to \text{同一批次生成（同 prompt 風格模板）} \vee \text{同一素材庫}；\;\text{尺寸統一比例一次性調整全篇（如 0.34in→0.44in）}$$

### S6 可編輯律（生圖只作背景）

$$\text{image-create PNG} \to \text{背景／裝飾疊加層}；\;\text{文字／數字／icon 承載資訊者恆原生繪製}（\texttt{image}\;\text{type 天然豁免}）$$

### S7 美感 Rubric＋密度分（Step5 VisualQA，非機械項）

| 軸 | 判準 | 驗證 |
|---|---|---|
| 版式多樣性 | ≥3 種骨架輪替 | 家族統計表 |
| 主題契合度 | 裝飾／icon 呼應 ThemeCard | AI 逐頁自評＋main 抽 3 頁複驗 |
| 色彩分層 | 主／輔／強調三層可辨 | 同上 |
| 留白呼吸感 | 整頁留白 <20%（`measure-whitespace.py`）、每頁區塊 ≥3 | 密度分數表 |

### S8 截圖後製標準＋MaskLedger 律（Step5 子步驟）

$$\text{S8 截圖後製標準＋MaskLedger 律}: \begin{cases} \text{後製：`sharp.trim()` 去白邊 → 去瀏覽器 chrome（網址列／書籤列）→ 統一裁切比例／圓角／陰影。} \\
\text{**MaskLedger**：(a) 遮罩一律作用於 HD 母圖單一入口，裁片只繼承不再疊框；(b) 每張裁片遮罩座標逐張核對，禁「清一支腳本的框即視為全修」；(c) 交付前跑「遮罩前後非遮罩區逐像素 Δ=0」閘；(d) 來源圖與產物圖分目錄，禁同名覆寫（就地畫框會烙進位元組，重跑不還原）。} \\
\text{含真實姓名之聚合資料依 SecretHygiene 不得入頁。} \\
\text{**截圖解析度＋同源律**：網頁截圖一律 Playwright `device_scale_factor=2`（2×）擷取，1× 圖之 inset 小字在投影與 S9(b) 局部放大必糊；同一畫面若同時入簡報與報告書／手冊 → **同一批檔**（如 `screenshots/v2x/`）兩處共用，換圖即兩處同步換（報告書依其版號＋底色迭代律），禁一處新圖一處舊圖。重截腳本入檔可重現，舊 1× 圖保留不覆寫。} \end{cases}$$

### S9 看圖三步律（Step5 收工閘，Fable 親驗）

$$\text{Look}_3 = (a)\;\text{不帶清單自由掃全頁 PNG} \to (b)\;\text{每個含圖／密集文字區裁局部放大再看} \to (c)\;\text{四閘全綠}；\;\text{禁只憑程式碼註解或量測數字判定「應該沒問題」}$$

$$\text{S9 看圖三步律}: \begin{cases} \text{交付 turn 附局部裁圖親驗紀錄；帶上一輪退貨清單看圖＝只核舊項的反例。} \end{cases}$$

### S10 AI 手刻天然缺口（Step5 逐項 Gate）

| 缺口 | Gate |
|---|---|
| 標題單行 | 中文全形＋標點 ≤26 字，超過拆主標＋副標，禁依賴自動 wrap |
| 孤行 | 末行僅 1–2 字 → 語意斷點 `breakLine`，兩行字數接近；圖說同律 |
| 卡內重疊／裁切 | padding 主卡 ≥0.18in／副卡 ≥0.15in；元素間距 ≥0.15in（同列）／0.2in（跨區塊） |
| 截圖淪為色塊 | 家族 B 主圖 55–65% 寬；家族 C 各 38–42% |
| callout 偏位 | 座標以裁切後相對位置 (dx+w·比例, dy+h·比例) 重算，逐一目視 |
| 圖說壓卡 | caption y ＝ 卡高＋≥0.10in，置卡外下方 |
| 固定寬短文字換行 | 頁碼等一律 `wrap:false`＋預留寬度 |
| 副標／案例杜撰 | 數字／案例須逐字回溯報告書或截圖；缺者改規則說明式 |
| 大圖卡內圖過小 | 卡內截圖為主要證據且上下排版後圖寬 <50% 卡寬 → 改**左文右圖**（標題＋說明置左半、圖置右半並重選裁切框放大），不縮字硬塞 |
| 示意圖數字標記孤標 | 右側說明卡 ①②③ 凡能在示意圖上定位者（側欄項、按鈕、欄位）**全標**且同色；無法定位者（終端機輸出等非畫面證據）一律不標，禁只標部分 |

### S11 多產出物範圍欄杆（Step6 Deliver）

$$\text{刪減指令} \to \text{僅作用於明確指定之產出物，禁跨產出物類推}；\;\text{連動刪除} \to \text{列受影響產出物清單} \to \text{逐項確認}；\;\text{命中契約必交項} \to \text{halt}$$

### S13 子代理初稿事實覆核（Step5，main 親核）

$$\forall\;\text{子代理產頁} \to \text{main 逐頁對 SSOT 文件（報告書／契約）核} \{\text{附件／章節編號},\;\text{日期／月份},\;\text{條號／法規出處},\;\text{數字}\} \to \begin{cases} \text{不符} & \to \text{退修（記「頁／錯值→正值」）} \\ \text{無據} & \to \text{刪除，禁保留「看起來合理」的條號} \end{cases}$$

$$\text{S13 子代理初稿事實覆核}: \begin{cases} \because\text{子代理「合理推測」型錯誤看圖三步抓不到，須對文件。} \\
\text{交付 turn 列退修清單；截圖內容與報告書數字不一致（正式機資料後續異動）→ 告知不擅改報告書。} \end{cases}$$

### S14 成果／驗收類措辭律（Step2 PlainLanguage 延伸）

$$\text{S14 成果／驗收類措辭律}: \begin{cases} \text{已交付項一律**正向完成式**（「已完成…串接，並符合…規範」），禁沿用需求書／契約的「須…、同時符合…」未完成式。} \\
\text{不加不言自明的來源備註（如期末驗收天然為正式環境，「以上為正式環境實截」反令人起疑）；來源說明只在與讀者預期不同時才寫。} \\
\text{同規則回溯同批報告書：簡報措辭修正若源自報告書原句，同步提示報告書是否一併修（不擅改，S11）。} \end{cases}$$

### S12 轉圖鏈（依 type）

| type | 轉圖 |
|---|---|
| pptx／pptx-md／pptx-html | `soffice --convert-to pdf` → `pdftoppm`；失敗走 `scripts/convert/export.ps1`（PowerPoint COM） |
| html | `chrome --headless --print-to-pdf` 或 playwright |
| image | 免轉 |

$$\text{---}$$

## §Conditional Gates（僅 .pptx 產物：pptx／pptx-md／pptx-html）

### C1 機械四閘（`scripts/gates/`，任一 FAIL 不得進目視）

| 閘 | 腳本 | 讀取 | 判準 | exit |
|---|---|---|---|---|
| 留白 | `measure-whitespace.py <png> [out]` | PNG（**全 type 共用**，含 html／image） | 整頁留白 <20% 且非頁緣格 ≤85% | 1＝FAIL |
| 重疊 | `check-overlap.py <pptx> [out]` | 文字框 bbox | 交疊數 = 0 | 1＝FAIL |
| 長寬比 | `check-aspect.py <pptx> [out] [--tol 0.02]` | `p:pic` ext vs 來源像素比（含 srcRect） | 偏差 ≤2% | 1＝FAIL |
| 溢出 | `check-overflow.py <pptx> [out]` | bodyPr／字級估行 | 需高 ≤ 框高＋0.08in；wrap:false 單行 ≤ 框寬 | 1＝FAIL；孤字為警示須逐筆目視 |

$$\text{C1 機械四閘}: \begin{cases} \text{依賴：`python-pptx`、`Pillow`。轉圖後先跑四閘再進 S9。} \end{cases}$$

### C2 GeomFeedback 回饋步（Step5 之後；使用者手校版 vs 生成版）

```
python3 scripts/gates/pptx-geom-diff.py 手校版.pptx 生成版.pptx --out report.md --json out.json --tol-in 0.005
```

$$\text{C2 GeomFeedback 回饋步}: \begin{cases} \text{**參數順序固定**：`目標 自製`，delta ＝ 自製 − 目標，正值＝自製偏大需減（方向搞混白跑一輪）。} \\
\text{**張數必須一致**：腳本遇不一致直接 ABORT（單頁輸出對全冊＝vacuous pass）；或改以 title/text_head 配對。} \\
\text{侷限：pptxgenjs 多不寫顯式段落間距；shape 無穩定 id，大搬動＋同文字時最近鄰可能誤配；表格跨版增刪列會錯位。} \\
\text{pptx-md／pptx-html 未實測，標「理論適用」；回寫層見 §P6。} \end{cases}$$

### C3 手校後迭代律（使用者已在 PowerPoint 手調並存檔）

$$\texttt{cp v}_n \to \texttt{v}_{n+1}\;(\texttt{v}_n\;\text{原封}) \to \text{局部改 }\texttt{ppt/slides/slideN.xml}\text{／換 media 位元組} \to \texttt{pptx-geom-diff.py v}_n\;\texttt{v}_{n+1} \to \Delta \subseteq \text{本輪授權 shape}；\;\text{其餘 shape }\Delta = 0$$

$$\text{C3 手校後迭代律}: \begin{cases} \text{**禁重跑 build.js 產 v{n+1}**：生成管線不含使用者手調，重跑即還原。改動寫成 `v{n+1}/rebuild_v{n+1}.py`（python-pptx／lxml 局部改）可重現。} \\
\text{換截圖：同 rId 換 media 位元組時新舊比例不同 → 在原框內 contain 等比縮（C1 長寬比閘仍須過），並於回報列出微變 shape 與位移量。} \\
\text{若修改量大到需重建：先 C2 geom-diff 手校版 vs 生成版 → §P6 回寫常數 → 重建 → Δ=0 後才可取代 cp 路線。} \\
\text{交付附 geom-diff 摘要（變動 shape 清單＝授權清單）＋ v{n}/v{n+1} 目錄分層（PoC 版本子目錄律）。} \end{cases}$$

$$\text{---}$$

## §pptx 專屬（anthropic-pptx／pptxgenjs；Step4 §pptx）

### P1 `tokens.js LAYOUT` 常數化

$$\forall\;\text{座標／padding／inset maxW／MAX\_SCALE／KPI 框高} \to \text{具名常數} \in \texttt{tokens.js LAYOUT}；\;\text{grep 硬編字面座標} = 0$$

$$\text{P1 `tokens.js LAYOUT` 常數化}: \begin{cases} \text{累加式偏移（`y = 上一元素 y + 固定加量`）疊越多層落差越大 → 每族群元素改具名常數，以手校實測值為初值。} \end{cases}$$

### P2 pptxgenjs 無漸層

$$\texttt{fill.type:'gradient'} \to \text{PowerPoint COM 匯出不渲染（橫幅消失）}；\;\text{grep 命中} = 0；\;\text{漸層需求} \to \text{預生漸層 PNG 背景} \in \texttt{tokens.js}\;\text{資產清單}$$

### P3 圖片 contain 自算（check-aspect 修法）

$$\texttt{sizing:cover/contain}\;\text{在 COM 退化為 stretch} \Rightarrow \text{scale} = \min(\tfrac{maxW}{w},\;\tfrac{maxH}{h},\;\text{MAX\_SCALE})，\;w' = w\cdot\text{scale},\;h' = h\cdot\text{scale}；\text{框線貼合圖片}$$

$$\text{P3 圖片 contain 自算}: \begin{cases} \text{極寬條 inset（9:1）contain 後太矮 → 重裁更緊區域（chips-only）＋允許該項較寬 maxW，文字欄隨之 reflow。} \end{cases}$$

### P4 文字框高公式（check-overflow 修法）

$$h_{\text{KPI}} = \tfrac{fontSize}{72}\times 1.2 + \text{餘裕}；\;\text{緊湊框} \to \texttt{margin:0}（\text{預設 inset 0.1in 吃掉可用寬}）；\;\text{文案字數} \leq \text{可用寬}/\text{字寬}；\;\text{兩行塞不下} \to \text{單行 runs}$$

### P5 手校常數修法

$$\text{P5 手校常數修法}: \begin{cases} \text{單行 11.5pt 粗體標籤框高 0.32→0.26（貼合行高），top 略降；統計卡標題／副標同律。} \\
\text{icon＋caption 垂直間距下修 0.02–0.05in。} \\
\text{右側說明框與主卡留白：起始位移 ≈0.27in、寬度收窄 0.56in，不得貼滿容器。} \\
\text{里程碑時間線 tlTop +0.03–0.06in。} \end{cases}$$

### P6 GeomFeedback 回寫律

$$\text{同族 } \Delta \text{ 一致} \to \text{聚合為候選常數} \to \text{回寫 } \texttt{tokens.js LAYOUT}／\texttt{pages/pNN.js} \to \text{重建} \to \texttt{geom-diff 手校版 重建版} \;\Delta = 0（\text{tol 0.005in}）$$

$$\text{P6 GeomFeedback 回寫律}: \begin{cases} \text{**級聯過沖**：使用者常只校「部分」下游元素；改共用上游基準前先列出依賴該變數的全部 shape，逐一對照手校 diff，有遺漏者解耦成 `xxxOld` 分支。} \\
\text{有效證據＝真重建輪；cp 後只換圖片位元組的版本 Δ=0 屬平凡成立，不可當管線復現證據。} \end{cases}$$

### P7 執行方式

$$\text{P7 執行方式}: \begin{cases} \text{sonnet 子代理背景 build；main 親眼看圖（S9）。build→轉圖→四閘（C1）→看圖三步→修→再轉圖，直到零已知殘留。} \\
\text{每輪退貨紀錄「現象→根因→修法」對照表逐輪累積，下次同類任務先比對。} \end{cases}$$
