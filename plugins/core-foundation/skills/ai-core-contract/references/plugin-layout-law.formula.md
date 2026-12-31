---
title: "PluginLayoutLaw：外掛佈局不飄移律（跨包定位／hook 註冊／設定分層／發布閘）"
created: 2026-10-28
source: "i68；使用者回饋；根因報告 i66 r01、260101-demo-2b533c r04"
---

# PluginLayoutLaw

$$\text{PluginLayoutLaw} = \text{XpkgLocate}(\S1) \oplus \text{HookRegistry}(\S2) \oplus \text{ConfigLayer}+\text{HubTuned}(\S3) \oplus \text{PathLint}(\S4) \oplus \text{ExternalSmoke}(\S5) \oplus \text{DriftEachRound}(\S6) \oplus \text{OldCopyPrune}(\S7)$$

$$\text{前提（i66 §3.1）}：\text{KC 窗}=\texttt{.claude/}\text{ 原檔（外掛全停用）}；\;\text{外部 repo 窗}=\text{Formula-OS 工作樹 }\texttt{plugins/<包>/}\;（\text{marketplace source=directory，無版本層}）；\;\texttt{\textasciitilde/.claude/plugins/cache}\;\text{不是執行來源}$$

## §一 XpkgLocateLaw（R1：跨包找檔一支函式三佈局，找不到報錯）

$$\text{包根}(r)=\begin{cases}\texttt{.claude} & \text{KC 平鋪}\\ \texttt{plugins/<包>} & \text{FOS 工作樹}\\ \texttt{cache/<mkt>/<包>/<版>} & \text{快取（github 來源安裝）}\end{cases}$$

$$\texttt{\_xpkg\_dirs}(name,\,r,\,kind{\in}\{skills,hooks\}) = [\,r/kind/name\,] \;\Vert\; \begin{cases}\texttt{sorted}(r.parent/\texttt{*}/kind/name) & r.parent.name=\texttt{plugins}\\ \texttt{semver\_desc}(r.parents[1]/\texttt{*/*}/kind/name) & r.name\;\text{為版號}\\ [\,] & \text{else}\end{cases}$$

| 端 | 實作 | 找不到 |
|---|---|---|
| 正本 | `ai-core-contract/scripts/xpkg.py`（`# >>> XpkgStub v1` 區塊＋CLI `xpkg.py SKILL REL [--kind hooks]`） | exit 3＋stderr `XPKG_MISSING` |
| hook | `aicore_paths.skill_path`／`require_skill_path`／`sessions_script`（內嵌同一 stub） | 記 `{state}/xpkg-missing.log`（6 小時去重）＋stderr；h13 SessionStart 浮現近 24 小時紀錄 |
| skill 腳本 | 逐字內嵌 stub（session_views、text_to_readable、scroll_model（reflow）、n2p_common、note-from-gemini／google-ai／zhihu／bilibili、media_backup） | 依腳本契約報錯（note-from 族：stdout 單一 JSON `missing_dependency`＋exit 2） |
| SKILL.md bash | XpkgSh v1：`xpkg(){ …; }; S=$(xpkg sessions-contract scripts/session_views.py) \|\| exit 3`（正本 `xpkg.XPKG_SH`） | exit 3＋`XPKG_MISSING` |

$$\textbf{禁}：\texttt{ls … \textasciitilde/.claude/plugins/cache/… | head -1}（\text{字典序取到最舊 0.2.14}）；\;\text{退回 }\texttt{\{repo\}/.claude/skills}（\text{cp 時代舊副本}）；\;\text{找不到時靜默略過步驟}$$

$$\text{同包引用}\;\texttt{\$\{CLAUDE\_SKILL\_DIR\}/../X}\;\text{合法（三佈局皆同根）}；\;\text{改 stub}=\text{改正本後}\;\texttt{xpkg.py --sync <所有內嵌檔>}$$

## §二 HookRegistryLaw（R2：hooks.json 由 KC settings 產生，未進包擋發布）

$$\text{Owner}(h)=\text{FOS 包 hooks/ 現有檔}\cup\text{PLUGIN.md }\texttt{hook\_includes}\;（\text{首次進包的宣告處}）；\;|\text{Owner}(h)|>1\to H0$$

$$\text{hooks.json}(p)=\text{KC }\texttt{settings.json}\;\text{各事件各 matcher 群組原序}\;|_{\text{Owner}=p}\;,\;\texttt{\$CLAUDE\_PROJECT\_DIR/.claude/hooks/X}\mapsto\texttt{\$\{CLAUDE\_PLUGIN\_ROOT\}/hooks/X}；\;\text{其餘欄位原樣、description 沿用}$$

$$\text{發布閘（fos\_build）}：H1\;\text{KC 已註冊}\wedge\neg\text{Owner}\wedge\notin\text{allowlist}\;\vee\;H2\;\text{hooks.json 指向包內無檔}\;\vee\;H0 \to \textbf{擋}；\;\text{產生結果}\neq\text{FOS 現檔}\to\text{變更 }\texttt{hooks/hooks.json}\text{ 並覆寫}$$

$$\text{UnpackagedGate}：\text{KC skill／hook}\notin\text{任何 includes／包 hooks}\wedge\notin\texttt{unpackaged-allowlist.txt}\to\textbf{擋}（\texttt{--allow-unpackaged}\;\text{放行須回報列出}）$$

$$\text{新 hook 進包}=\text{加入 PLUGIN.md hook\_includes}＋\text{hook 檔頂部 ManagedGate（fos\_gate.exit\_if\_unmanaged）}；\;\text{實作}=\texttt{formula-os-release/scripts/fos\_hooks.py}$$

## §三 ConfigLayerLaw＋HubTunedLaw（通用與養成分開存放、分別存取）

$$\text{ConfigLayer}(name) = L_0\;\text{程式預設正本} \prec L_1\;\texttt{\textasciitilde/.ai-core/config/\{name\}.json} \prec \texttt{\{name\}.local.json} \prec L_2\;\texttt{\{repo\}/.ai-core/config/\{name\}.json} \prec \texttt{\{name\}.local.json}\quad(\text{深合併})$$

$$L_0(\texttt{session})=\texttt{sessions-contract/references/session.defaults.json}\;（\text{hook 端經 }\S1\text{ 跨包讀；兩端嵌入備援須與之一致，測試擋}）；\;L_2\equiv L_1\;\text{同目錄（KC 符號連結）}\to\text{只算一次}；\;\texttt{spawn.permission\_flag}\;\text{例外：skill 端不採 }L_2\;（\text{別人的 repo 不能替使用者跳過權限確認}）$$

$$\text{讀}=\texttt{aicore\_paths.load\_session\_config}\equiv\texttt{session\_views.load\_config}\;（\text{同序同法}）；\;\text{寫回}=L_1\;\texttt{\{name\}.json}\;（\texttt{config\_write\_path}，\neg\text{寫專案覆寫層}）$$

$$\text{HubTuned}(hub,key) = \texttt{\textasciitilde/.ai-core/config/hubs/\{hub\}.json}[key] \succ \text{現行存放處}\;（\text{不搬動}）\succ \text{預設}；\;\text{存取}=\texttt{session\_views.hub\_config(hub, key)}$$

| 類 | 存放 | 存取 | 例 |
|---|---|---|---|
| 通用設定（全中心、全 repo 同值） | L1 `~/.ai-core/config/*.json`（＋`.local`） | ConfigLayer | session.json 的 roles／ctx_threshold／model_letter／spawn／prod；locale、notes、repos、squash-release、readable-autoformat、media-backup；`.env`（機敏，SecretHygiene） |
| 專案覆寫（單一 repo 例外） | L2 `{repo}/.ai-core/config/` | ConfigLayer（後蓋前） | 某 repo 的 `prod-share.yaml`（prod 例外清單）；某 repo 的實驗參數檔（該 repo 專屬，非 session） |
| 中心養成值（刻意調出來、各中心不同） | H `~/.ai-core/config/hubs/{中心}.json`（新）＋現行處 | HubTuned（新檔優先，退回現行處） | 卡序（現行：`hub-cards-{中心}.yaml`、`~/.claude/state/card-rank/{中心}/`） |
| 中心養成值 | `order.pinned` → `hubs/{中心}.json` 的 `pinned` | 各中心一份 | D332.2 裁定各中心一份；舊 `session.json order.pinned` 不再為來源，經 `session_views.py pin-migrate` 一次性遷入 |
| ACS 運作狀態（非設定） | 各 ACS `SESSION.md`／SCROLL／CALLBACKS／INBOX／turns；各 repo `.claude/state` | 各自腳本 | — |

$$\text{遷移}：\neg\text{遷移}。\text{現行養成值本來就逐中心分開（中心 SESSION.md、}\texttt{hub-cards-\{中心\}.yaml}\text{、card-rank/\{中心\}/）}；\;\text{複製到 hubs/ 會造成同值兩處（違反單一存放）}；\;\texttt{hubs/\{中心\}.json}\;\text{只收「新增」的養成值或使用者裁定要改存處者（例：order.pinned 已依 D332.2 裁定遷入 hubs/\{中心\}.json pinned，session.json 不再保留）}$$

## §四 PathLint（R4：禁寫死 .claude 路徑；trigger-map 指外掛內版）

$$X1\;\text{別包相對路徑未走 }\S1 \;\vee\; X2\;\text{全域快取掃描} \;\vee\; X3\;\text{可執行指令寫死 }\texttt{.claude/(skills|hooks|scripts)/} \;\vee\; X4\;\text{stub 不一致} \;\vee\; X5\;\text{XpkgSh 不一致}$$

$$\text{baseline}=\texttt{formula-os-release/references/fos-lint-baseline.json}（\text{規則｜檔｜行文字為鍵，只縮不長}）；\;\text{發布只擋新增}；\;\text{實作}=\texttt{fos\_lint.py}$$

$$\text{同包 hook 腳本}：\texttt{\$\{CLAUDE\_SKILL\_DIR\}/../../hooks/X.py}（\text{KC 與外掛包根同構}）；\;\text{別包}：\texttt{xpkg --kind hooks}；\;\text{hook 訊息內指令}：\text{印解析後絕對路徑}$$

$$\text{trigger-map}：\text{KC}=\texttt{.claude/trigger-map.md}；\;\text{外部 repo}=\text{core-foundation 包 }\texttt{references/trigger-map.md}；\;\neg\text{讀 repo 內或 }\texttt{\textasciitilde/.claude}\text{ 舊副本}（\text{全域 CLAUDE.md SSOT＝claude-md-sync references}）$$

## §五 ExternalSmoke（R3）

$$\texttt{fos\_smoke.py}：\text{暫存}\{\text{FOS 工作樹佈局（由 KC 依 includes／hook 成員複製＋產生 hooks.json）},\;\text{外部 repo},\;\text{隔離 HOME}\}\to S1..S10（\text{佈局判定、XpkgSh、hooks.json 所指檔、h3 Stop＋卷軸同步、scroll sync、cards list、budget、h13、不落 KC、GuardTests}）$$

$$\text{GuardTests（S10）}：\texttt{GUARD\_TESTS}\ni\texttt{.claude/hooks/tests/test\_i68r03\_inject\_acsid.py}\to\text{逐支 pytest 必過}；\;\text{檔不在}=\text{FAIL}（\neg\text{靜默略過}）；\;\because\text{27b26652 常駐層超量截掉 trigger-map 路徑，既有測試本可擋卻沒人跑，0.27.12 照發}；\;\text{執 }\texttt{fos\_smoke.py}$$

$$\text{fos\_build 非 dry-run 寫入前必跑}；\;\text{失敗}\to\textbf{擋}（\texttt{--skip-smoke}\;\text{放行須回報}）；\;\texttt{--fos}\;\text{可對既有工作樹做發布後驗證（唯讀）}$$

## §六 DriftEachRound（R6）

$$\texttt{fos\_drift.py --kc . --brief}\to\text{一行}\{\text{內容落差（扣清洗等價）},\;\text{hooks.json 待重產},\;\text{hook／skill 未進包}\}；\;\text{觸發}=\text{中心開發端進場}\cup\text{git-commit 含 }\texttt{.claude/(skills|hooks)}；\;\text{只列 T1，}\neg\text{自動發布}$$

$$\text{SanitizeEq}：\text{KC 與包只差在命中 private-patterns 的行}\to\text{一致}；\;\texttt{\_\_pycache\_\_}／\texttt{.pyc}\;\text{不計}$$

## §七 OldCopyPrune（R8）

$$\text{前提}=\S1\;\text{已發布＋逐 repo 部署}\wedge\S5\;\texttt{--fos}\;\text{通過}；\;\text{對象}=\texttt{\textasciitilde/.claude/plugins/cache/formula-os/<包>/<版>}\;\text{非 installed\_plugins.json 所記版本}\cup\texttt{\textasciitilde/.claude/\{trigger-map.md, output-styles/ai-core.md\}}\cup\text{各 repo }\texttt{.claude/trigger-map.md}$$

$$\texttt{fos\_prune.py}：\text{預設 dry-run 列清單}；\;\texttt{--apply}\to\text{先 tar 備份到指定目錄再刪}；\;\textbf{禁}\;\text{marketplace add/remove、手改 installed\_plugins.json、刪 marketplaces/ 或現役版本}$$
