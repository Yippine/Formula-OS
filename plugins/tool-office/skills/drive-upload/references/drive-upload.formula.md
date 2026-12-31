# DriveUploadLaw：具名雲端目錄登記與分級上傳

> What＝雲端目錄登記表 schema、命名律、分級（個人自動上傳／工作同意制）、觸發與記帳；When＝新增／修改 `drive-folders.json`、新增觸發端、定稿後、使用者驗收時；**MUST** 讀取後才改登記表。

$$\text{DriveUpload} = \text{Registry}(\texttt{\{user\}/personas/fos/ledgers/drive-folders.json}) \oplus \text{PathMap}(\texttt{watch}\;\text{glob}) \to \begin{cases}scope{=}personal & \to \text{AutoUpload}_{\text{once per sha256}} \\ scope{=}work & \to \text{Trigger}(\text{驗收}\mid\text{定稿}) \to \text{Remind}_{\text{once per sha256}} \to \text{Consent}_{\text{user}} \to \text{Upload}_{\text{new version}}\end{cases} \to \text{Ledger}$$

## 一、命名律（KeyLaw）

$$\text{key} = \texttt{\{domain\}-\{project\}-\{purpose\}}\;(\text{小寫 kebab，}\geq 3\text{ 段})；\;\text{例}：\texttt{work-115-checkpoint-formatted}、\texttt{personal-ai-conversation-pdf}$$

- 鍵是穩定識別，給工具與代理人用；`label` 是人讀名稱；真正身分是 `folder_id`。Drive 上的顯示名可加同一前綴方便人辨識，但工具只認 `folder_id`。
- 改鍵名不改引用：舊鍵寫進 `aliases`，工具以 `resolve_key` 相容解析。

## 二、Schema（每筆 `folders.{key}`）

| 欄位 | 必填 | 說明 |
|---|---|---|
| `kind` | ✅ | `upload-target`（交付上傳處）｜`container`（上層分組，不直接收檔） |
| `scope` | ○ | `personal`（個人根目錄）｜`work`（工作根目錄、外部共用目錄）；**缺省＝work（從嚴）** |
| `label`／`provider`／`folder_id`／`folder_url` | ✅（url 選填） | 顯示名、`google-drive`、雲端 ID |
| `parent` | ○ | 上層鍵（樹狀分組） |
| `repo` | watch 必填 | 交付檔所在 repo 名（主 worktree 根目錄名） |
| `watch` | ○ | repo 相對 glob 清單（`**` 跨層，不限副檔名）；只有 `upload-target` 可設 |
| `task` | ○ | 對應 task 路徑 |
| `naming` | ○ | 上傳檔名規則 |
| `upload_policy` | upload-target 必填 | 人讀政策說明（實際行為由 `scope` 決定） |
| `overwrite_policy` | ○ | work 預設：不得覆蓋他人檔；一律新版本號另存 |
| `aliases` | ○ | 舊鍵（相容） |
| `layout` | ○ | LayoutLaw：`channels.{ch}.{name,folder_id,genres.{genre}.{name,folder_id}}`、`channels.{ch}.only_genre`（選，OnlyGenreLaw：整個頻道只用這一個片種目錄，須為該頻道已登記的片種）（genre 鍵限 story／lecture／micro，名稱須「{中文} | {英文}」，lint 強制；GenreKeyLaw）、`namer`（選，NameLaw）＝`video_title.py name {stem}`，Drive 檔名取標題名、缺標題不上傳（FinishedGate）、`classifier`（發片帳本 route 指令，`{stem}` 代入）、`overrides`（slug→ch/genre）、`fallback`（ch/genre）；upload-target 專用，上傳進 `{頻道}/{片種}`，同日 >=2 檔才開 `{yyMMdd}` 日期目錄（僅實驗測試／個人頻道；序號頻道 `channel.flat`＝非實驗且非 prepublish_exempt 預設扁平，檔平鋪種類目錄，SerialFlatLaw`drive_layout.py normalize`）；`recorder`（選，i129）＝上傳核對全過後回寫帳本的指令，`{video}` 代入（UploadVerifyLaw，`drive_verify.py`）；`compressor`（選，CompressLaw）＝`media_backup.py compress {src} --out-dir {out} --json`，上傳前轉壓縮版、帳本記 `remote_md5／remote_size／encode`；`keep_folders`（選，AlbumKeepLaw）＝片種目錄下合輯資料夾 id 清單，reconcile 整個不碰（名須 `{yyMMdd}-{NNN} - 中 | 英`，`drive_album.py register` 登記）、`name_map`（選，SourceMapLaw）＝本機↔雲端對照表 JSON 路徑（`~` 可），上傳／改名後以 drive_id upsert `{drive_id,drive_name,prev_drive_name,source_name,source_dir}`，雲端檔同步寫 `appProperties.source_name／source_dir`；`resolver`（選，SerialName）＝`video_title.py slug {name}`，把 Drive 上未入帳的標題名反查回主檔 stem（migrate 用）；`serial`（主檔≻發片帳本）決定準發布名 `{yyMMdd}-{NNN} - 中 | 英`，頻道只依 overrides ≻ 發片帳本 classifier，不看有無序號（分類查無不上傳，見 FinishedGate） |
| `registered` | ○ | 登記日 |

檢查：`python3 ${CLAUDE_SKILL_DIR}/scripts/drive_upload.py lint`（鍵格式、kind、scope、parent、watch 相對路徑、別名衝突；錯誤 exit 3）。

## 三、分級（ScopeLaw）

$$\text{personal}: \text{候選 state}=new \Rightarrow \text{上傳（gws drive files create）}；\;\text{同路徑內容變} \Rightarrow \text{同一 file\_id 更新內容（Drive 新 revision，連結不變）}；\;\text{失敗不記帳，下次觸發重試}$$

$$\text{work}: \text{只在驗收為最終版時提醒一次} \to \text{使用者本輪明確同意} \to \text{新版本號另存（}\texttt{\_v\{n+1\}}\text{）}\wedge\neg\text{覆蓋他人檔} \to \texttt{mark-uploaded}$$

- 「每迭代一版就上傳一次」＝版本鏈每個新版號（或同檔新內容）各上傳一次；同 stem 版本鏈只取最新（`_final` ≻ max `_v{n}`），兩次觸發間連出多版只傳最新。

## 四、觸發與提醒（TriggerLaw）

$$\text{PathMap}: \text{以檔案路徑比對 watch，不靠檔內註記}；\;\text{略過}\;\texttt{\textasciitilde\$*}、\texttt{archived/}$$

$$\text{Trigger} = \begin{cases}\text{產出最終檔的 skill（現：}\texttt{docx-finalize}\text{）產出}\;\texttt{\_final}\;\text{後} & \to \texttt{deliver\_files([final])}：personal\;\text{上傳}\oplus work\;\text{提醒}\;(event{=}final) \\ \text{UserPromptSubmit（h29\_drive\_upload）每輪} & \to \text{本 repo 有 personal 登記} \Rightarrow \text{背景}\;\texttt{sync}（\text{不擋輸入}） \\ \text{h29：語句含驗收通過／定稿／最終版／可以交件，且前綴非否定} & \to work\;\text{全部 watch 候選提醒}\;(event{=}accepted) \\ \text{手動} & \to \texttt{drive\_upload.py sync|remind [FILE…]}\end{cases}$$

$$\text{Once}: \text{帳本}\;\texttt{personas/fos/ledgers/drive-folders.ledger.json}\;\{reminded, uploaded\}[\text{絕對路徑}].sha256 = \text{目前}\Rightarrow\text{不再動作}；\;uploaded\;\text{另記}\;file\_id$$

- work 提醒文字以 `⟪upload-remind⟫` 開頭；AI 收到後在本輪回覆末尾用一行問使用者要不要上傳，不另開待裁。personal 上傳結果以 `⟪drive-upload⟫` 開頭（僅 finalize／手動 sync 印出；h29 背景 sync 靜默）。
- 積壓（登記前已有大量舊版）：work 用 `ack` 一次記為已提醒；personal 新登記前先 `sync --dry-run` 確認批量，必要時以 `mark-uploaded` 記帳略過。

## 五、收斂（SupersedeLaw）

$$\text{Topic}(f) = (\text{dir}(f),\;\text{ext}(f),\;\text{base}(f))；\;\text{base}=\text{stem}\;\text{去變體標籤}（\text{首個 . 之後全為}\;\texttt{[a-z][a-z0-9-]*}）\text{再去版號}（\texttt{-v\{n\}}\mid\texttt{\_v\{n\}}\mid\texttt{\_final}）$$

$$\text{Keep}(\text{Topic}) = \arg\max_{f\,\neg temp}\big(\text{主檔}\succ\text{變體},\;rank(\texttt{final}{=}\infty \succ v_n \succ \text{無版號}{=}1),\;mtime\big)；\;temp(f) \in \text{Superseded} \Leftarrow \exists\,\text{Keep}\;\text{於同 dir＋ext}$$

| 排查項 | 結論 |
|---|---|
| 何謂同一原子主題 | 標題名檔（`{yyMMdd} - {中} | {英}.mp4`）整個 stem 即主題鍵，並可反查回舊工作檔名視為同片；其餘：同目錄、同副檔名、同 base（`x.mp4`／`x.av1.mp4`／`x.post.mp4`／`x-v2.mp4` 同主題）；docx 與同名 pdf 為不同交付物，各自保留 |
| 暫時件 | 檔名含 sample／voice-sample／test／draft／preview／trial／tmp／試聽／測試／草稿／樣本；同目錄同副檔名還沒完整版時照傳，有了即收回（審片用樣片 `work/*.sample.mp4` 不走本表，見 SKILL.md SampleReviewLaw）；完整版之後新渲染者不再上傳（晚於成片渲染的樣本仍屬暫時件，故不採「比 mtime」） |
| 最完整 | 非暫時件中主檔優先（變體＝壓縮／後製中間檔），再比版號、再比時間 |
| 原版 vs AV1 | **只放壓縮版**（CompressLaw）：上傳前經 `layout.compressor` 轉 AV1，Drive 名仍由 namer 決定、不帶 `.av1`；本機 KC videos 留原檔；既有原檔用 `migrate` 就地換內容（同 file id，連結不變） |
| 刪除方式 | 一律 Drive trash（30 天內可還原），禁永久刪除；且必經 `drive_guard.py`（SecondCopyLaw）：雲端另有指紋相同的第二份才准，唯一例外＝影片舊版成片且同片新版已讀回；擋下者留在原位、不記帳 |

$$\text{Apply}: personal \to (\text{被取代者不上傳}) \wedge (\text{Keep 已在雲端且 sha 最新} \Rightarrow \text{trash 其餘} \to \texttt{uploaded[path].\{trashed\_at, superseded\_by\}})；\;work \to \texttt{prune}\;\text{只列}\;\texttt{work-hold}$$

- 帳本：`trashed_at` 存在且 sha 相同 → 狀態 `retired`，永不重傳；同路徑內容變 → 視為新候選（仍受取代判定），上傳時另建新檔不更新垃圾桶內的舊 file_id。
- 安全閘：Keep 本身上傳失敗或不在雲端 → 不收回任何同主題檔。
- 入口：`sync`（含 h29 背景與 `deliver_files`）自動；`prune [--dry-run]` 手動收斂既有目錄；`migrate [--key K] [--dry-run]` 既有檔一次收斂（壓縮換內容→搬頻道／種類→改標題名→同應有名的未入帳舊版移垃圾桶→normalize→prune-empty）；`prune-empty [--dry-run]` 收回空種類／日期目錄（EmptyGuardtrash 前隔數秒複查仍空才收；帳上有雲端檔卻列到 0 檔＝列檔失真，整筆中止）；`mark-trashed PATH --folder KEY --file-id ID` 記帳雲端已手動收回者（PATH 可不存在，例 media_backup 暫存的 `.av1.mp4`）。

## 五之一、命名與放置

$$path=\texttt{\{頻道\}/\{種類\}/[\{yyMMdd\}/]\{TitleName\}}；\;種類\in\{故事\,|\,story,\;教學\,|\,lecture,\;短片\,|\,micro\}；\;\text{同日同種類}\ge 2\Rightarrow\text{日期目錄}；\;\text{一片一檔，版號記帳本}$$

- **規則放哪**：邏輯／SOP（日期目錄門檻、命名格式、版號比對、同片只留一檔）＝本 skill 與 videos-contract TitleNameLaw（程式強制：`normalize`／`topic_of`／`expected_name`／`lint`）；具體 folder id 與目錄顯示名＝`drive-folders.json` layout（id 會變、名稱使用者可改）；Drive 檔名來源＝影片主檔 `title_zh`／`title_en`。帳本只放資料不放規則。
- 標題補齊後 `drive_rename.py titles` 就地改名；之後上傳由 `namer` 自動取標題名；缺標題不上傳、列 TitleGate 債（FinishedGate 起取消「退本機檔名」）。

## 五之二、FinishedGate（影片只傳完成品）

$$\text{Upload(video)} \Leftarrow \text{formal}(f)\wedge\text{title}(f)\wedge\text{classified}(f)；\;\text{任一不成立}\Rightarrow\text{不傳、hook 靜默、sync 列債}$$

$$\text{formal}(f)=`resources/{slug}/vN/out/`\;\text{下通過}\;`vout_version`（`_is_slug_stem`）\vee\text{頂層}\;\texttt{out/}\;\text{且主幹}=\text{片 slug／TitleName}；\;\text{引擎中間檔（}`-v{k}body`／`-v{k}base`／`-body`／`-preview`／`.raw`／`.post`／`.main`\text{）與}\;`work/`\;\text{一律不傳}；\;\text{主檔}\;`status`\;\text{欄不可靠（實測已發片者多標 script），}\neg\text{作判準}$$

$$\text{title}(f)=`layout.namer`\;\text{回得出 TitleName}；\;\text{缺標題}\Rightarrow\text{不上傳（取消「缺標題退本機名」），列 TitleGate 債，補}\;`title_zh`／`title_en`\;\text{後下次觸發自動上傳}；\;\text{classified}(f)=\text{classifier 或 overrides 有結果；查無}\Rightarrow\neg\text{fallback 到「0 - 實驗測試」（該目錄只收被分類為實驗測試頻道的成品；PrepublishLaw 已廢除，無序號不再改放實驗頻道，頻道正片依帳本歸所屬頻道）}$$

$$\text{SupersedeLaw 同閘}: \text{改版覆蓋（新版取代雲端同主題檔、舊版收回）}\Leftarrow\text{取代者本身過 formal}\wedge\text{title}\wedge\text{classified（一片一檔）；中間檔永不觸發覆蓋}；\;\text{非影片檔（srt、metadata.md、pdf 等）與 resources 以外的影片行為不變}；\;\text{實作}=`scripts/drive_gate.py`（`check`／`gate_items`）；\text{測試}=`scripts/tests/test_finished_gate.py`$$

## 六、授權

上傳走 `gws`（Google Workspace CLI，drive v3）；$acct(k)=folders.k.\texttt{gws\_config\_dir}\succ\text{頂層同名欄}\succ\text{外層環境}；\;layout(k)\Rightarrow\neg\text{覆寫}；\;\nexists dir\Rightarrow\text{失敗}$（`drive_account.py`）；授權失效 → 失敗清單提示 `gws auth login`（Drive 完整讀寫）。

## FORBIDDEN（不變式，各條已併入上列律）

$$\neg\big(\text{work 未經同意上傳}\vee\text{覆蓋他人檔}\vee\text{未標 scope 當 personal}\vee\text{以檔內註記取代 watch}\vee\text{重複上傳／提醒}\vee\text{非驗收語句提醒 work}\vee\text{h29 內同步上傳}\vee\text{鍵含中文／空白／大寫或以 label 識別}\vee\text{傳中間檔／缺標題／分類查無（含 fallback 實驗測試）}\vee\text{同主題雲端留多份}\vee\text{永久刪除雲端檔}\vee\text{work 自動收回}\big)$$
