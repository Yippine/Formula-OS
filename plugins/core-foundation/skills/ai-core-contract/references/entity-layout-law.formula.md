# Entity Layout Law（圖文影音四實體目錄與 frontmatter SSOT）

> 來源與被引用者：`ai-core-contract/resources/ledgers/cases.ndjson`（law＝entity-layout-law）；被引用者含 notes-contract `domain-resolve.formula.md`、note-import（PairCheck）、notes-audit、images-contract、image-*、videos-contract、video-*、audio-*、`ai-core-directory.formula.md`。本檔取代「外部影片進 notes、videos 只放自製」舊規則。

## 1. 四實體（文圖影音）

$$\text{Entity}(x) = \text{「這是文、圖、影、還是音？」} \to \{\texttt{notes},\;\texttt{images},\;\texttt{videos},\;\texttt{audio}\}\;；\;\text{誰做的／從哪來}\;\perp\;\text{放哪}（\text{寫 frontmatter，不開子目錄}）$$

| 實體 | 根目錄 | `resources/` 放（原檔） | `references/` 放（md 主檔） | 例外判準 |
|---|---|---|---|---|
| 文 | `notes/` | pdf、docx、xlsx、pptx、html、網頁抓取 | 逐字 md（＝筆記） | 含圖的 pdf／pptx 仍歸文（辦公文件） |
| 圖 | `images/` | 照片、插圖、截圖、生圖、影片抽幀 | 圖片描述／生成紀錄 md（VLM 描述要旗標＋先報價） | 抽幀 `derived_from:` 指回影片 |
| 影 | `videos/` | 外部抓取原片、自製成品與製作檔 | 字幕／ASR 逐字 md；自製片＝企劃與成品紀錄（原 `VIDEO.md`） | `content_provenance` 分自製／外部 |
| 音 | `audio/` | 音樂、歌曲、人聲、音效、Podcast | ASR 逐字或曲目資訊 md | 影片抽出的音軌 `derived_from:` 指回影片 |

四實體以 frontmatter `references:`／`derived_from:` 互相 link；管線（收集箱 → 文 → 影消化筆記 …）本身就是實體間的 link 關係。

## 2. 共用 domain 層（N5，261026）

$$\text{Path}(e, d, s) = \texttt{.ai-core/}\,e\,\texttt{/}\,d\,\texttt{/} \begin{cases} \texttt{references/}\,s\texttt{.md} & \text{主檔} \\ \texttt{resources/}\,s\{\texttt{.ext}\mid\texttt{/}\} & \text{原檔（單檔用 }s.ext\text{；多檔用 }s/\text{ 目錄）}\end{cases}\quad e \in \{notes, images, videos, audio\}$$

$$\text{DomainLaw}: \text{domains}(e)=\begin{cases}`~/.ai-core/personas/fos/ledgers/notes.json`\text{ 的 }`domains`（\text{四實體共用一份}） & \text{檔存在}\\ \text{free 模式（同 notes：既有目錄即 domain）} & \text{否則}\end{cases}；\;\text{DomainResolve／三約束／SourceDomainCheck}\equiv`notes-contract/references/domain-resolve.formula.md`\;(\neg\text{另立})；\;\text{domain}=\text{主題（work／life／learning／spirit…）：屬生活哪一塊}$$

$$\text{CategoryLaw}: \text{類別}\mapsto\text{frontmatter}\{`type:`（\text{主要種類，單值}）,\;`tags:`（\text{多值}）\}\wedge\text{類別}\not\mapsto\text{子目錄}；\;\because\;\text{類別可多選（一張照片同時是自拍與旅遊），單一子目錄放不下}；\;\text{類別例}=\{\text{自拍},\text{朋友照},\text{家庭旅遊},\text{短影片},\text{長影片},\text{教學影片},\text{podcast}\}$$

$$\text{SlugLaw}: \text{slug}(e)=\begin{cases}`{yyMMdd}-{track}-{name}` & e=\text{videos}\\ \text{kebab-case（可加 }`{yyMMdd}-`\text{ 前綴）} & \text{其他}\end{cases}；\;\text{stem}(\text{references})=\text{stem}(\text{resources})\;(\text{SameNameLaw})；\;`resources/{slug}/`\equiv\text{一份原檔（製作目錄）}\Rightarrow\text{主檔相對路徑基準}=\text{該目錄（例 }`src/source.mp4`、`out/*.mp4`\text{）}；\;\text{成對檢查}=`note-import/scripts/ni_pair_check.py {entity}/{domain} --bundle`$$

$$\text{ReservedNames}(e/\ast) = \{\texttt{\_*}\;(\text{系統目錄：}\_inbox\text{ 等，不算 domain}),\;\texttt{archived}\}\;\cup\;\{\text{實體根層檔案（例：}\texttt{videos/glossary.csv}\text{ 跨片正字資產）}\}；\;\text{實體層共用資產目錄}\Rightarrow`_`\text{ 前綴（例：}`videos/_assets/branding/`\text{）}\wedge\neq\text{domain 名}$$

## 3. frontmatter 欄位（四實體共用；notes 舊檔不強制回填）

| 欄位 | 值 | 必填條件 |
|---|---|---|
| `domain` | 同目錄 domain | 恆（與路徑一致） |
| `type` | 實體內主要種類（例：video＝recording｜footage｜story｜music｜lecture｜talk｜documentary 七值（內容類別，判定順序與 SSOT＝`video-create/references/types.yaml` 的 `entity_types`；製作形式另記 `genre`、長度另記 `track`，皆非 type）；image＝photo｜screenshot｜illustration｜diagram｜design 五值，SSOT＝images-contract TypeLaw（「生圖」記 `made_with`、「影片抽幀」記 `derived_from`，皆非類別）；note＝article｜qa｜transcript｜minutes｜catalog 五值選填、舊檔不回填，SSOT＝notes-contract NotesTypeLaw；audio＝voice｜podcast｜narration｜song｜music｜sfx｜ambience 七值，SSOT＝audio-contract TypeLaw） | 建議 |
| `share_scope` | `work`（可給公司看）｜`personal`（只限個人）；與 `domain`（內容領域）分開判，缺欄位＝`personal`（從嚴） | `self_made` 恆；外部內容建議 |
| `tags` | 多值類別（自拍、旅遊、家庭、教學…） | 建議 |
| `content_provenance` | `self_made`｜`external_fetched`｜`external_provided` | images／videos／audio 恆 |
| `source_url` | 原始網址 | `external_fetched` 恆 |
| `derived_from` | 上游實體路徑（抽幀、抽音軌、轉錄來源） | 有上游時 |
| `resource_status` | `local`（本機有原檔）｜`refetch`（缺檔可依 `source_url` 重抓）｜`backup-only`（本機不留，備份處有） | resources 含影音二進位時恆 |
| `backup` | 備份位置（Google Drive 檔案連結 `https://drive.google.com/file/d/{id}/view`） | `self_made` 成品恆（空＝潛伏債，見 §5） |

## 4. MediaBinaryLaw（影音二進位不進 git）

$$\text{MediaBinaryLaw}: \forall f \in (\texttt{**/resources/**} \cup \texttt{videos/**}),\; \text{ext}(f) \in \{mp4, mov, mkv, webm, avi, m4v, flv, wav, mp3, m4a, flac, aac, ogg, opus, wma, aiff, aif, amr\} \Rightarrow \texttt{.gitignore}$$

$$\text{MediaBinaryOps}: \text{規則落點}=`~/.ai-core/.gitignore`\text{ MediaBinaryLaw 段（副檔名大小寫皆擋；audio 原檔位於 }`resources/`\text{ 已涵蓋）}；\;\text{實體歸屬}\perp\text{入 git}（\text{檔仍在該實體 }`resources/`\text{，僅不入版控}）；\;\{png,jpg,webp\}\notin\text{本律}\Rightarrow\text{照常入 git}；\;\text{已追蹤}\Rightarrow\text{一次性 }`git rm --cached`（\neg\text{刪檔},\;\neg\text{重寫歷史，容量留在歷史}）；\;\text{他機缺檔}=\text{合法狀態}（\text{回復路徑}=`source_url`／`backup`）$$

$$\text{PairCheck}' : \text{references/}s\texttt{.md}\;\exists \wedge \text{resources/}s\;\nexists \Rightarrow \begin{cases} resource\_status \in \{refetch, backup\text{-}only\} \vee source\_url \vee backup & \to \text{Info（可回復缺檔，合法）} \\ resource\_status = local \wedge \neg source\_url \wedge \neg backup & \to \text{Warn（唯一副本不在本機）} \\ \text{無上述欄位} & \to \text{Info（md 來源，原規則）} \end{cases}$$

（resources→references 方向的孿生要求不變：resources 有檔而 references 無 md ⇒ FAIL。）

## 5. 自製成品備份（N3，261026）

| 項 | 值 |
|---|---|
| 備份處 | Google Drive 指定資料夾；folder id 存 `~/.ai-core/personas/fos/ledgers/media-backup.json`（非機密 config，不用環境變數） |
| 工具 | `video-package/scripts/media_backup.py`（gws CLI；預設 dry-run，`--apply` 才上傳，成功後回寫 md `backup:`） |

$$\text{BackupOps}: \text{範圍}=\text{videos 成品}\cup\text{audio 實體 }`content_provenance: self_made`\text{ 錄音}（`--entity video|audio|all`\text{，預設 all}）；\;\text{目的地}=`{頻道}/{片種}`（\text{drive-upload LayoutLaw}）\perp`share_scope`（\text{欄位保留；依它分 Work／Personal 子資料夾的 ShareScopeLaw 已由使用者撤銷，備份全數上傳}）；\;\text{同一支影片只留最新版（media\_backup SupersedeLaw）}；\;`content_provenance: self_made`\wedge\exists\,\text{成品}\wedge`backup`=\varnothing\Rightarrow\text{dry-run 清單＝待備份項（潛伏債）}；\;\text{v1：換備份處}=\Delta\{\text{config},\text{本腳本}\}（\text{原話見 cases.ndjson}）$$

## 6. 目錄命名單複數律

$$\text{DirName} = \begin{cases} \text{可數名詞} & \to \text{複數}（notes、images、videos、tasks、projects） \\ \text{不可數名詞} & \to \text{單數}（audio、memory、schedule） \end{cases}\;；\;\text{skill／plugin 名一律單數}（\texttt{audio-read}、\texttt{image-create}、\texttt{connect-video}）$$

$$\text{DirNameRules}: \text{實體 contract}=\text{G3 Tier A }`{X複數}-contract`\Rightarrow\text{套 DirName}（\text{可數}\to`notes-contract`、`images-contract`、`videos-contract`；\;\text{不可數}\to`audio-contract`）；\;\text{其餘 skill／plugin}\to\text{單數（}`image-read`、`core-image`\text{）}；\;`image`\succ`photo`（image\supset\{\text{照片},\text{插圖},\text{截圖},\text{生圖}\}）；\;`audio`\equiv\text{台灣「音訊」}\equiv\text{大陸「音頻」}\supset\{\text{音樂},\text{人聲},\text{歌曲},\text{音效}\}$$

## 7. 建置節奏

$$\text{BuildOrder}: \text{實體 CRUD skills＋契約}\prec\text{目錄}；\;`{entity}/{domain}/references|resources/`\text{ 於第一筆寫入時才 }`mkdir -p`（\neg\text{預建空目錄；使用者裁決，audio-* 7 支已建}）；\;\text{video-* skills 取路徑}\to`videos-contract/scripts/video_paths.py`（\text{單一入口}）$$

| 實體 | 路徑解析／PairCheck 入口 | 備註 |
|---|---|---|
| images | `images-contract/scripts/image_entity.py` | i07 新建 |
| audio | `audio-contract/scripts/audio_entity.py` | — |
| videos | `videos-contract/scripts/video_paths.py` | i32 自 video-sort 移入；list／resolve／new／domains／probe／scan，新舊版面與 archived 皆可解析；舊位 `video-sort/scripts/video_paths.py` 留相容 shim |

## 8. EntityIOCore（四實體 I/O 通則，261026 i07 上提）

> 原居 notes-contract `note-io-laws` L1／L2／L6／L8 通則上提至此；note-io-laws 保留 L 編號（20+ 支 note-* StrongRef 不改），只留文字專屬補充。四實體 contract（notes／images／videos／audio）引用本節，不各自複述（來源見 cases.ndjson）。

$$\text{EntityIOCore}(e) = C_1\,\text{SameName} + C_2\,\text{BundleMap} + C_3\,\text{ResourceImmutable} + C_4\,\text{Fidelity} + C_5\,\text{AssetDir} + C_6\,\text{PairCheck}'；\;e \in \{notes, images, videos, audio\}$$

| 條 | 律 | 內容 |
|---|---|---|
| C1 | SameName（含子目錄） | `references/{s}.md` ⇔ `resources/{s}.{ext}｜{s}/` 同 stem；`references/{sub}/` ⇔ `resources/{sub}/` **逐層同名**；同目錄衍生物可加後綴白名單（`.formula`／`.mermaid`／`.plain`／`.clean`／`.zh`／`.digest`／EditionLabel），stem 本體不變；改名只在 Gate 確認後兩側同步一次，**禁**以 AI 標題取代來源 basename |
| C2 | BundleMap（md 主檔映射） | 每份原檔——單檔或原檔資料夾（整體視為一份）——**恰對應一份同名 md 主檔**；資料夾型原檔的主檔須含「檔案 → 說明／所屬分卷」映射清單，主檔內相對路徑以該資料夾為基準；需要多份 md（分卷、分批）時，放 `references/{s}/`（與 `resources/{s}/` 同名子目錄），主檔仍在 `references/{s}.md` 並連到各分卷 |
| C3 | ResourceImmutable（原檔不可改） | `resources/` 原檔＝provenance，**永不修改**；修圖、剪輯、降噪、轉檔 → 產新檔＋`derived_from`；md 只放 `references/`（**禁** md 進 `resources/`，含備份）。**例外**：自製影片 `videos/{d}/resources/{slug}/` 是製作資料夾，`comp/`、`out/` 等工作檔可改，**只保護 `src/`**（外部素材原檔） |
| C4 | Fidelity（逐字不改寫不摘要） | mirror 層＝保留原文、用字、樣式、架構、排版（標題階層、順序、清單、表格、頁界、圖位、強調），**禁**摘要／刪減／重排／截斷／改寫；transform（摘要、描述、重構）必宣告，另存 `{s}.digest.md` 或另一實體。各實體 mirror 層：notes＝文件逐字；images＝圖中可見文字 OCR 逐字（描述屬 transform）；videos＝字幕／ASR 逐字；audio＝ASR 逐字。錯字只能經使用者確認後更正並留痕（notes L8 TypoGate） |
| C5 | AssetDir | 只為單一主檔而存的附屬資產 → `resources/{s}/`（與主檔同 stem，無後綴）；與同層檔案同主幹且全為圖片之目錄 PairCheck 豁免、不建 md 主檔；會被單獨搜尋／重用者才進 images／videos／audio 實體 |
| C6 | PairCheck′ | 見 §4（md 有原檔缺分 INFO／WARN；原檔有 md 缺＝FAIL）；檢查器 `note-import/scripts/ni_pair_check.py {entity}/{domain} --bundle` 或各實體 `*_entity.py scan` |

- **實體專屬補充**（不在本節）：notes＝PDF hybrid OCR／SpliceException、Direction、Container、ImportGate、CJK 排版、TypoGate／Polish／RewriteLaw、OutputNameLaw（`notes-contract/references/note-io-laws.formula.md`）；images＝SafetyLaw（截圖遮罩、GPS）、OCR 寫回（images-contract）；audio＝TranscriptLaw（audio-contract）；videos＝製作資料夾分層（videos-contract）。
- **登記 plan／apply 引擎**（i02 P2）：`ai-core-contract/scripts/media_plan.py`（images／audio／videos 三實體；`plan` 零檔案變動＋來源指紋，`check`／`apply` StaleLaw 拒套用並指名檔案，`apply` 寫 journal、`revert` 還原；`kind` TieBreak gif 幀數／webm 有無影像串流）；各 `*_entity.py`／`video_paths.py` 的 `plan`／`apply` 子命令與 note-import MediaRoute 皆委派此檔。
- **共用工具**（位置不動，四實體皆可 locator 呼叫）：`notes-contract/scripts/cjk_typo.py`（L7 排版，四實體 AI 產出 md 皆套）、`note_now.py`（時間戳）、`note_inbox.py --entity {e}`（收集箱、網址去重）。

---

$$\delta(\text{entity-layout}) = \text{Entity}(\text{文圖影音}) \to \text{Path}(e/\{domain\}/\{references,resources\}/s) + \text{Domain}_{shared}(\text{notes.json}) + \text{類別}\to\text{frontmatter}(type, tags) + \text{Provenance}(self\_made \mid external\_fetched \mid external\_provided) + \text{MediaBinaryLaw}(\text{.gitignore} + \text{PairCheck}') + \text{Backup}(\text{Drive},\;\text{config 非機密}) + \text{DirName}(\text{可數複數}\mid\text{不可數單數};\;contract\;\text{可數複數}) + \text{EntityIOCore}(C_1\,\text{SameName 逐層} + C_2\,\text{BundleMap 一原檔一主檔} + C_3\,\text{原檔不可改〔影片製作資料夾只護 src/〕} + C_4\,\text{逐字} + C_5\,\text{AssetDir} + C_6\,\text{PairCheck}')$$
