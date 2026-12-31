# Note Topics（可拍主題池律）

> 來源：note-to-topics 設計與各項裁定（出處與裁定原文見 `resources/ledgers/cases.ndjson` NoteTopics 條）。消費者：`note-to-topics`（本律唯一寫者）、`video-plan --next`（NextLaw）、`video-update --link`（ExpressedLaw）、`notes-audit --check recommend`。

## 1. 定位

$$\texttt{note-to-topics} = \Omega_{\text{scope}}(\text{notes}\cup\text{refs}_{\{image,video,audio,doc\}}\cup\text{self}) \xrightarrow{\text{Shaped}} \text{Cluster} \xrightarrow{\text{教學序＋前備序}} \texttt{topics.md}（\text{候選池，非片單}）$$

$$\text{PoolPositioning}: \text{供給面（有什麼可拍，冪等）}\perp\text{需求面（下一支拍什麼）}；\;\text{出片順序與狀態 SSOT}=\text{發片帳本（videos-contract SlateLaw）}\Rightarrow\texttt{topics.md}\not\ni\{\text{出片日期},\text{製作狀態}\}；\;\text{資料流單向}=`notes → topics.md → video-plan --next → videos 實體 → (video-update --link) → notes.expressed`,\;\text{下游}\not\to\text{topics.md 人工欄}$$

## 2. 輸入範圍與落點

$$\Omega = \texttt{.ai-core/notes/\{domain\}/references/**.md} \cup \texttt{.ai-core/\{images,videos,audio,docs\}/*/references/**.md} \cup \underbrace{\texttt{.ai-core/self/\{BIOGRAPHY,SOUL\}.md}\cup\texttt{.ai-core/personas/*.formula.md}}_{\text{axis=persona 專用}}$$

$$\text{Exclude} = \text{SystemDir}（\texttt{archived/}\cup\texttt{\_*/}\text{，含 }\texttt{\_inbox}\text{、}\texttt{\_topics}\text{；domain-resolve SystemDirLaw}）\cup\texttt{*/resources/}\cup\text{SecretFile}；\;\texttt{\_inbox}\text{ 他人文章只當參考、不當主來源}$$

| 旗標 | Ω 限縮為 | topics.md 落點 |
|---|---|---|
| （無） | 全庫 | `.ai-core/notes/_topics/topics.md`（**全庫版＝推薦端預設讀的唯一一份**） |
| `-n {domain}` | `.ai-core/notes/{domain}/references/` | `.ai-core/notes/_topics/topics-{domain}.md` |
| `-t/-p {slug}` | 該容器 `references/` | `.ai-core/{C}/references/topics.md` |
| `--axis tech\|persona` | 過濾後同上 | 同上 |

$$\text{TopicsDirLaw}: `_topics/`\in\text{SystemDir}（`_`\text{ 前綴}）\Rightarrow\text{被 }`note-sort/scripts/build-index.py`\text{ 排除}（`any(p.startswith('_'))`）\Rightarrow\notin`notes/index.json`\wedge\notin\text{候選}(\text{note-link},\text{note-read})$$

## 3. 成形判準

$$\text{Shaped}(n) = \begin{cases} \text{level}(n)\ge whole \wedge \neg dirty & \text{level 欄位存在（SSOT}=\texttt{note-completion.formula.md}） \\ \text{proxy}(n)\ge 0.5 & \text{否則（v0 代理）} \end{cases}；\;\neg\text{Privacy}(n)\;\wedge\;\text{可拍性（使用者）}$$

$$\text{proxy}(n)=\textstyle\sum_{i=1}^{7}w_i m_i（\text{level、單一一級標題、二級標題數、四槽關鍵詞、外連、檔案大小、plain／published／成對}）；\;\text{權重與門檻}=`nt_topics.py signals`$$

$$\text{Privacy}(n) \iff \text{他人命盤／面相／手相} \vee \text{個人隱私／健康} \vee \text{家人} \vee \text{他人} \vee \text{客戶專案} \vee \text{金鑰類} \Rightarrow disclose=\text{不拍}（\text{只列類別，不列檔名}）$$

$$\text{FilmableLaw}: \text{命理}(n)\Rightarrow\begin{cases}\text{可拍},\;axis=\text{mind-science（心靈科學頻道）},\;\text{口徑「能預測，講的是機率」} & n\in\text{本人命盤}\cup\text{命理原理}\{\text{八字},\text{紫微},\text{干支曆},\text{易經}\}\\ \text{不拍（Privacy）} & n\in\{\text{他人命盤},\text{家人}\}\end{cases}；\;\text{舊檔不拍區的命理}\xrightarrow{\text{下次重建}}\text{可排}$$

$$\text{ClusterLaw}: \text{Cluster}=\text{title 詞頻}\oplus\text{tags}\oplus\text{外連圖}\oplus\text{graph.db 社群（有則用）}；\;\text{同源多版}\{\text{v1–v4},\;\text{formula／plain／zh}\}\equiv\text{一個原子},\;\text{主來源}=\text{最新}\wedge\text{最白話}$$

## 4. topics.md 結構

```yaml
---
title: "可拍主題池"
type: catalog
generated_at: {ISO，note_now.py}   # staleness 基準
scope: all | -n {d} | -t {slug} ...
source_count: N
shaped_count: N
generator: note-to-topics vX
---
```

正文固定段落（順序不變；`nt_topics.py` 依段名機械讀取）：

1. `## 結論`：系列數、集數、下一題（＝NextLaw 結果）、知識缺口數。
2. `## 提案序`（NextLaw 唯一讀取段）：表頭固定 `| 序 | topic_id | 集名 | 前備 | 狀態 | 備註 |`。
   - `前備`：要先發布的 `topic_id`（逗號分隔；空＝根原子或無技術前備）；非 topic_id 文字＝知識缺口名。
   - `狀態` ∈ `可排`｜`缺口:{補法}`（本身沒有承載 note）｜`延後:{sphere|strategy-tree|fos-spoiler|persona}`｜`重複:{片單編號}`｜`已製作:{說明}`｜`不拍`；只有 `可排` 進 NextLaw；依賴非可排前備的題一併跳過並回報。
   - 排序＝前備拓撲序（根原子先，note-prereq OrderLaw）≻ level_order（科普先）≻ 主線（AI 大腦→人形機器人）。
3. `## 背後公式`：`| topic_id | 背後公式 |`，片尾小字彩蛋用（片單 v2 公式彩蛋律）；寫不出式子＝未成形。
4. `## 系列總表`、`## 各系列集表`：每集一列 `topic_id｜集名｜一句真理｜片種（r02 起預設原子 short；舊 L1 值只留歷史）｜axis｜disclose｜scope｜來源（repo 根相對路徑，反引號）｜重複`。`topic_id` 跨版本不變（片單以它引用）。
5. `## 不拍區`：只列類別＋理由＋約略篇數。
6. `## 已講區`：由 ExpressedLaw 機械回填（`nt_topics.py shot`），本 skill 不刪、不搬來源 note。

## 5. staleness 閘

$$\text{stale}(\texttt{topics.md}) \iff \exists\,n\in\Omega_{\text{scope}}: \text{mtime}(n) > \texttt{generated\_at} \;\vee\; \texttt{graph.db} \text{ mtime} > \texttt{generated\_at}$$

$$\text{StaleOps}=\begin{cases}\neg\text{stale}\wedge\neg`--force` & \to\text{印「topics.md 仍新（generated\_at=…）」並結束}\\ \text{stale}\vee`--force` & \to\text{重建}=\text{merge}_{`topic_id`}:\;\text{保留}\{\text{舊 }`topic_id`,\;\text{使用者改過的一句真理／disclose／狀態}\},\;\text{新聚類}\mapsto\text{新 id（系列字母＋下一個序號）},\;\neg\text{重排舊號}\end{cases}；\;\text{過期判準}=\text{任一 }\Omega\text{ 內 note 變新（不分 }`level`\text{）}$$

## 6. NextLaw（`video-plan --next`）

$$\text{Next} = \text{first}\{t \in \text{提案序} : \text{狀態}(t)=\text{可排} \wedge \neg\text{expressed}(t) \wedge \neg\text{planned}(t)\}；\;\exists\,p\in\text{前備}(t): \neg\text{expressed}(p) \Rightarrow t \mapsto \text{Root}(p)\;(\text{遞迴到前備皆已發布的根原子主題})$$

$$\text{NextOps}: `expressed(t)`\iff\text{stage}(t)=`published`\;\vee\;\exists\,n\in\text{src}(t):n.`expressed`\neq\varnothing（\text{已有發布影片講過}）；\;`planned(t)`\iff\text{stage}(t)\notin\{`idea`,`published`\}\;\vee\;\exists\,v:\,v.`source`／`sources`\ni\text{src}(t)\vee`topic_id: t`（\text{已立項未發、暫緩或捨棄，不重複企劃}）$$

$$\text{SlateFirst}: \text{stage}(t)=\text{發片帳（只讀；現值段}\cup\text{終態封存段 }`*.archived.yaml`\text{）中掛 }t\text{ 的片，含 }`covers`、`merged_into`\text{ 併入他片者；同題多片取最前進者}；\;\text{無帳本或題未入帳}\to\text{只看其餘條件}；\;\text{帳本讀不出來}\to\text{exit 6},\;\neg\text{退回舊判法}$$

$$\text{PrereqOps}: \text{前備}(t)\notin\text{topic\_id（知識缺口）}\Rightarrow\neg\text{企劃}\wedge\text{回報「先補 note：/note-create \{缺口\}」}\wedge\text{改取下一個可排題}；\;\text{前備來源}=`前備`\text{ 欄}\succ\text{同容器 }`*-prereq-*.md`（\text{note-prereq 輸出}）；\;\text{皆無}\wedge\text{channel}\in\{\text{ai-brain},\text{mind-science}\}\Rightarrow\text{提示先跑 }`/note-prereq`（\neg\text{擋}）；\;\text{機械層}=`note-to-topics/scripts/nt_topics.py next`（\text{零 LLM}）,\;\text{stale}\Rightarrow\text{先提示}\;(`--refresh`\text{ 才 AutoChain note-to-topics})$$

$$\text{PromotionGate}（\text{拆獨立推薦 skill 的晉升條件}）: \big|\{v \in \text{videos} : status=published \wedge \text{觀看數據已回填}\}\big| \ge 20 \Rightarrow \text{評估拆出 }\texttt{video-recommend}（\text{加入時效、觀看回饋、採納率評分}）；\;\text{未達前一律走 video-plan --next，}\textbf{禁}\text{另建推薦 skill}$$

## 7. ExpressedLaw（拍完互連）

$$\texttt{video-update --link \{url\}} \Rightarrow \forall\,n \in \text{sources}(v): \text{note}(n).\texttt{expressed} \mathrel{+}= [v.slug] \;\wedge\; v.\texttt{sources} \mathrel{+}= [n]（\text{雙向、去重、冪等}）$$

$$\text{ExpressedOps}: `sources(v)`=v.`sources:`（\text{路徑清單}）\cup v.`source:`|_{`.ai-core/notes/**.md`}；\;=\varnothing\Rightarrow\text{只寫 publish\_urls}\wedge\text{回報「無來源 note 可互連」}；\;\text{expressed}(n)\not\Rightarrow\{\text{移進 }`archived/`,\;\text{改正文}\}（\text{收斂循環 note-distill／note-archive 由使用者另行決定}）；\;`expressed: [video slug, …]`=\text{note frontmatter 選填欄（notes-contract R_4）},\;\text{寫者}=\text{video-update }`--link`\text{ 唯一},\;\text{舊檔不回填}$$

## 8. 誠實邊界

- proxy 分數與聚類是代理訊號，不等於「真的成形」；一句真理寫不出、背後公式寫不出＝未成形。
- 前備欄是模型判斷（note-prereq §7）；使用者可直接改提案序表後重跑 `nt_topics.py next`。
