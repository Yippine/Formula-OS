# Trigger Map — 非顯然 Skill Dispatch 表

> Type 1 CRUD（create/read/update/archive/link/sort）靠命名直推，不收錄。
> 本表收錄 Type 3/4 + 特殊 Type 2：trigger 詞 → skill-name。
> Updated: 2026-07-07

## 六問分流（開放式任務語意導航；語意 SSOT = thought-sphere-contract navigate Dispatch）

| 問題型態 | role |
|-----------|-------|
| 本質是什麼／第一性原理 | agent-role-{space,time,rel,val}-core 四路並行（DSL `-a` 組合） |
| 為什麼壞／根因在哪 | agent-role-rel-broad／time-deep 雙鏈→val-lean 最小復現（DSL `-a` 組合） |
| 選哪個／方案取捨 | agent-role-val-core 加權＋agent-role-steelman⊕agent-role-critic 對抗 |
| 怎麼做／實施步驟 | agent-role-planning |
| 做對了嗎／驗收交付 | agent-role-critic＋多 lens 反駁（DSL `-a` 組合） |
| 有什麼／全景地圖 | workflow-role-research |

> 開放式任務無 `-r` 時，navigate D_key 落格後可對照本表快取選角；多路獨立長任務 → `/task-run --detach`。

## 動詞分流（NLEntry；SSOT＝task-run Step 1 AutoSelect／PhaseInfer）

| 使用者只說 | 等同 | 偏好球 |
|---|---|---|
| 請調研／分析／比較／幫我想 | `/task-run`（AutoSelect） | thought |
| 請排查／偵錯／為什麼壞 | `/task-run`（AutoSelect，常落 ts-diagnose＋系統球驗證格） | thought→system |
| 請優化／重構 | `/task-run`（AutoSelect） | system（演進格） |
| 請開發／實作／部署／測試／安全審查 | `/task-run`（AutoSelect，查 `{stack}-contract/references/ss-mount-table.md`） | system |

> 使用者顯式給 `-r`／`-w`／`-a`／`-s`／`"DSL"`／`--sphere` 時一律以使用者為準。

## Workflow Roles

| trigger 詞 | skill |
|-----------|-------|
| /progress-report, 月報, 進度報告, 月份報告 | workflow-role-progress-report |
| 深度調研, 調研報告, research workflow | workflow-role-research |
| 並行審計, audit workflow | workflow-role-audit |
| 完備檢查, 完備三鏡, mece & sese & pareto, complete workflow | workflow-role-complete |
| 迭代, 迭代式開發, 根治, 排查根因並套用所有既有與未來物件, 優化項執行, iterate workflow | workflow-role-iterate |
| 達標, 達標式, 目標式, 做到達標為止, 自主完成目標, 自主續開到目標達成, goal workflow | workflow-role-goal |
| 演進, 演進式, 改善能力本身, 自我演進, rsi workflow | workflow-role-rsi |
| 審核, 審核式, 根因評估, review workflow | workflow-role-review |
| 精煉, 模板化, 精煉化, refine | workflow-role-refine |
| 多路委派, 編排派工, 並行子代理, 全委派, detach | `/task-run --detach`（細則 task-run/references/detach-mode.formula.md） |

## Agent Roles

| trigger 詞 | skill |
|-----------|-------|
| 3W分析, What Why How | agent-role-3w |
| 紅隊, 對抗分析, 批判性審查 | agent-role-critic |
| 執行 agent, execution agent | agent-role-execution |
| MECE分解, 窮盡分析 | agent-role-mece |
| 規劃 agent, planning agent | agent-role-planning |
| ReAct agent, Think Act Observe | agent-role-react |
| SESE審查, 品質審計 | agent-role-sese |
| 鏈路分析, 思路鏈, chain 分析, 前提驗證 | agent-role-chain |
| 生態巡檢, sentinel, provenance 觀察, 哨兵 | agent-role-sentinel |

## Conversion / Upgrade

| trigger 詞 | skill |
|-----------|-------|
| 升級 agent, agent-to-role, bare agent 轉正式 | agent-to-role |
| 升級 skill, skill-to-role, bare skill 轉正式 | skill-to-role |
| 升級 workflow, workflow-to-role | workflow-to-role |
| 把 tmp.md 轉成 session, session-from-md, import 對話 md | session-from-md |
| item 升格子 task, 升格 | task-create --parent --item |

## Note Conversion

> 新增來源＝多一支 `note-from-{來源}`（frontmatter 自宣告 `entry`／`accepts`）＋本段加一列網址特徵；入口清單由 `notes-contract/scripts/note_entry.py` 掃描生成，不做手寫路由表（skills-contract G5 EntryLaw）。

| 總入口（不知該用哪支時） | skill |
|-----------|-------|
| 文件／網頁／KC 實體轉筆記, 轉成筆記 | note-from-note |
| 影片轉筆記, 影片整理成筆記 | note-from-video |
| 錄音轉筆記, 音檔整理成筆記 | note-from-audio |
| 筆記轉成文件, 筆記輸出成 PDF／Word／簡報 | note-to-note |

| trigger 詞 | skill |
|-----------|-------|
| canvas, 互動報告, HTML 報告 | note-to-canvas |
| 公式化, formula, to-formula | note-to-formula |
| markdown, 結構化 MD, to-markdown | note-to-markdown |
| mermaid, 流程圖, diagram | note-to-mermaid |
| notebooklm, export to notebooklm | note-to-notebooklm |
| xmind, 心智圖, mindmap | note-to-xmind |
| 翻譯, 中文化, to-zh | note-to-zh |
| 從 Word 建立筆記, docx to note | note-from-docx |
| 從圖片建立筆記, image to note | note-from-image |
| note-from-notion, 從 Notion 建立筆記, notion.so, notion.site | note-from-notion |
| 從 PDF 建立筆記, PDF to note | note-from-pdf |
| 從 PPT 建立筆記, pptx to note | note-from-pptx |
| 從 Excel 建立筆記, Excel 轉筆記, xlsx 讀入, 匯入 Excel／試算表, xlsx to note, xls／csv 轉筆記（轉筆記／讀入／匯入類；建立／產生試算表走 sheet-create） | note-from-xlsx |
| 從網頁檔建立筆記, html to note, 本機 html 轉筆記 | note-from-html |
| 長文自述, 心情／背景／記憶拆檔, 獨白轉筆記, monologue | note-from-monologue |
| 匯入檔案, 匯入目錄, import 檔案進筆記, 檔案歸檔逐字轉錄 | note-import |
| 筆記版本差異, md 版本標記, 改版標色, 差異標記 v2, revise | note-revise |
| 筆記轉 Word, md 轉 docx, 產生 docx 講義, note to docx | note-to-docx |
| 從 YouTube 建立筆記, yt to note, youtube.com/watch, youtu.be, shorts | note-from-youtube |
| 下載 YouTube／B 站影片, 存原片, 影片入庫, 影片也要留 | note-from-youtube／note-from-bilibili `--video`（只要影片：`--video-only`） |
| 從 B 站建立筆記, bilibili to note, bilibili.com/video/BV, b23.tv, B 站專欄／動態, bilibili.com/read/cv, bilibili.com/opus, t.bilibili.com, B 站評論 | note-from-bilibili（評論：`--comments N`） |
| Google AI 模式分享連結, share.google/aimode | note-from-google-ai |
| Gemini 分享連結, gemini.google.com/share, g.co/gemini/share, share.gemini.google | note-from-gemini |
| 知乎回答／專欄／想法／作者, zhihu.com, zhuanlan.zhihu.com | note-from-zhihu |
| 從 Drive 下載, drive.google.com, docs.google.com | note-from-google-drive |
| ACS 整理成筆記, 對話完整整理, ACS 轉 md／PDF, session to note | note-from-session（`--pdf` 接 note-to-pdf pocket） |
| task 完整整理, task 轉 md／PDF | note-from-task |
| project 完整整理, 專案轉 md／PDF | note-from-project |
| 卡片完整整理, 一張卡轉 md／PDF | note-from-card |
| 中心完整整理, hub 轉 md, hub-cards-{中心}.yaml 轉筆記 | note-from-hub |
| 帳本轉筆記, 帳本轉 md／PDF, 教訓／主線／規則帳本整理成筆記, ledger to note | note-from-ledger（`--pdf` 接 note-to-pdf） |

## Audit & Meta

| trigger 詞 | skill |
|-----------|-------|
| 審查 skill, audit skill, skill 符合嗎, skill 對嗎 | skill-audit |
| 審查 agent, audit agent, agent 符合嗎 | agent-audit |
| 審查 workflow, audit workflow, workflow 符合嗎 | workflow-audit |
| 審查 hooks, hooks 覆蓋分析 | hook-audit |
| run task, task-run, 跑 workflow, 執行 workflow | task-run |

## Chat CRUD（特殊 Type 2）

| trigger 詞 | skill |
|-----------|-------|
| 同步 Chat, 拉取訊息, 更新 Chat 記錄 | chat-update |
| 關聯 Chat, 把這個 chat 跟 task 連結 | chat-link |
| 清理 View, GC Chat | chat-archive |
| 找 Chat, 主管說了什麼, 搜尋訊息 | chat-read |

## Recall / Self-Awareness

| trigger 詞 | skill |
|-----------|-------|
| 想起, 回想, 找回, 之前那個 | entity-recall |
| 迭代式, 先斬後奏, 不用先審, 直接做再回報 | entity-mark-iterate |
| 審核式, 先審再做, 審過才能做, 要先給我看 | entity-mark-review |
| 觀察中, 先觀察, 再看看, 觀察到第三次 | entity-mark-observe |
| 你最近在忙什麼, 你是誰, 自我介紹 | self-projection |

## Media / Video / Voice

| trigger 詞 | skill |
|-----------|-------|
| 生圖, 畫圖, 配圖, image | image-create |
| 新姿勢, 新表情, 新動作, 造型圖, 節慶造型, 姿勢表, 表情表 | cast-look-generate |
| 做影片, 影片, 動畫影片, 影片特效, 存影片（總入口，依 types.yaml pipeline 轉交） | video-create |
| 前備知識, 先備知識, 觀眾聽得懂嗎, 太超前／太難啃, 原子主題起點, 由淺入深排片 | note-prereq（AI 大腦／心靈科學頻道說明片由 video-create PrereqGate 自動鏈） |
| 寫劇本, 故事片, 短劇, 史詩感, 能量表, 五元素, 改編故事 | agent-role-epic-director（故事片寫稿／審稿；video-create Step 0.8 自動載入） |
| 教學影片講稿, 講解片, 找真理, 這就是宇宙真理, 六步模板, 原子主題講稿 | agent-role-teach-director（TruthFrame＋六步；video-create Step 0.8 自動載入） |
| 講稿模板, 劇本模板, 旁白模板, 發布說明欄, 照片影片腳本 | text-to-template `video-script --variant explainer|mind|story|montage|publish` |
| 可拍主題, 主題清單, 筆記挖題, 哪些主題能拍, 系列片清單, topics.md | note-to-topics（全庫版落 `.ai-core/notes/_topics/topics.md`，staleness 未過期不重建） |
| 下一支拍什麼, 下一題, 推薦下一支, 接著拍哪支 | video-plan --next（從 topics.md 提案序取題，前備未發改取根原子；≥20 支有數據才拆 video-recommend） |
| 生成影片鏡頭, 動圖, 圖生影, i2v | video-clip |
| 封裝, 合成, package, 對時 | video-package |
| 粗剪, rough cut, 剪片 | video-rough-cut |
| 直版, 9:16, 豎屏, reframe, 追蹤主體裁切 | video-reframe |
| 成片, 乾淨版, 合併 ok sr, final.mp4 | video-assemble |
| 亮點照片, highlights, 精華截圖, 接觸表 | video-highlights |
| 高清化, 超解析, SeedVR2, sr.enhanced | video-upscale |
| 字幕, subtitle, srt, 對齊 | video-subtitle |
| 馬賽克, 打碼, 遮罩機敏, 錄屏去金鑰, redact | video-redact |
| 逐字稿, 轉錄, transcribe, 轉寫 | voice-transcribe |
| 存錄音, 音檔歸檔, 歌曲／音效／Podcast 收藏, 影片抽音軌存檔（實體名非「audio」字面，NL→實體映射） | audio-create（查找：audio-read） |

## Dev Verification / Use-Layer

| trigger 詞 | skill |
|-----------|-------|
| 驗收, UI測試, E2E, browser verify, 瀏覽器驗證, 測這個網頁 | browser-verify |
| 偵錯, debug, 修 bug, 修復錯誤, 重現錯誤, fix bug | debug-loop |
| browser use, computer use, os use, 瀏覽器自動化, 桌面自動化, 選層, UIA, pixel 操作 | use-layer-select |
| windows-mcp, 桌面控制, Windows 自動化, 啟用桌面操作 | windows-mcp-setup |

## Tools / Special

| trigger 詞 | skill |
|-----------|-------|
| Playwright, JS wall, SPA抓取（無對應 note-from-{來源} 的網址） | web-fetch-dynamic |
| Edge 擴充, 本機橋, grab_bridge, 用我的瀏覽器抓, Formula OS Web Fetch | web-fetch-browser |
| 切 bundle, dispatch bundle, 語意切割 | chat-bundle-create |
| 下載 Chat 附件, gws-chat-fetch | gws-chat-fetch |
| 清理 native memory, native-to-memory | native-to-memory |
| squash, squash-release, 壓縮提交 | squash-release |
| 全部 repo 壓縮合併, 一鍵 release, squash all | squash-release-all |
| KC sync, entities-sync, 同步實體 | entities-sync |
| overview 加一筆, +t, +s, entities-overview | entities-overview |
| 週會進度, weekly report | report-weekly |
| FSD, scaffold feature, 建立 feature | web-feature-create |
| 新設備, device setup, 重裝環境 | device-setup |
| 同步 skills, skills sync, 蓋掉 skills | skills-sync |
| sync ACS, 更新 ACS, 推送至 ACS, 推送基礎設施, KC 同步至 ACS | ai-core-sync |
| git-stage, 暫存本次對話, add 到暫存區 | git-stage |
| git-commit, commit, 提交, 幫我 commit | git-commit |
| 建 github repo, 新 repo, gh repo | gh-repo-create |
| sync gitignore, 同步 gitignore | gitignore-sync |
| 加標點, 標點, 幫我加標點 | text-punctuate |
| 排版, 斷行排版, format plain, 整理成好讀, 句號換行 | text-to-readable |
| 套模板, 寫白話, 轉白話, plain 一下, 中心白話 | text-to-template（`plain {acs}`；中心 ACS 自動轉 `hub-plain`） |
| 會議記錄, 整理會議, 生成會議紀錄, 逐字稿整理 | meeting-notes-master |
| 當前 session id, 記錄這次對話 | session-current |
| 扮演 {角色}, 角色扮演, roleplay, 進場, 退場扮演, 變回自己 | persona-play |
| 找 session, resume 對話, session id | session-find |
| 卷軸改好了, 回覆卷軸, 送出卷軸, SCROLL.md 改完, 我回完了 | session-reply |
| 單窗包辦, 不開開發端討論端, solo 端, 一般端（原 normal 端） | session-solo |
| 卷軸壞了, 卷軸改壞, 重產卷軸, 重新生成 SCROLL.md | session-scroll-update（`{acs} rebuild`；覆蓋卷軸上的回覆，先提醒） |
| session card 可以 archive, 卡片封存, 卡片可 archive | task-archive + session-archive（sessions-contract §十八 CardLaw：Task+ACS，Project 除外；不寫 cards 檔） |
| 有哪些 hub, 這張卡歸哪個 hub, 孤兒卡, 系統 hub, 新增 hub | hub-ledger（`list`／`resolve {acs｜task}`／`sweep-orphans`／`add`） |
| 排卡, 卡片排序, 重排卡序 | hub-cards-ledger（`sort`；原 session-card-sort） |
| 執行目標, card goal, 綁定目標, 加開續開次數, 目標封存, 爬山, 驗收判準 | goal-ledger（`bind`／`check-set`／`grant`／`archive`；監督與失效判定＝monitor-contract climb-law） |
| 保留 worktree, 接手 worktree, 施工分支歸誰, worktree 帳本, 暫停的 worktree | worktree-ledger（`keep`／`release`／`enter`／`close`；回收器 hold 第一來源） |
| 連結本機 repo, 設定 local_path | project-code-link |
| 匯出 project json, project-to-json | project-to-json |
| clone repo, fetch repo 代碼, 我想看 repo 源碼 | repo-code-fetch |
| 匯出 repo json, repo-to-json | repo-to-json |
| 模型請更新, 型號更新, claude-proxy 模型, check-models | hermes-model-update |
| 啟動自轉, 開始自主管理, Tier D 巡檢, loop 試運轉 | ai-core-loop |
| 做報表, 建立試算表, 產生試算表, 產出試算表, 新建 Excel／xlsx（建立／產生類） | sheet-create |
| C 槽滿了, 磁碟空間, 清理硬碟, 盤點快取, 哪裡占空間 | disk-audit |
| 照方案刪, 執行清理, 刪 Docker image/volume | disk-clean |
| 縮 vhdx, 縮虛擬磁碟, 空間沒還給 C 槽, Optimize-VHD | disk-compact |
