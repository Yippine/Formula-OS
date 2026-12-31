---
title: "SeatLaw：座位總覽＋座位預設模型"
created: 2026-11-15
ssot: true（sessions-contract §十九 RoleLaw 的座位總覽）
status: active
persona: fos
---

# SeatLaw：座位總覽

$$\text{Seat}\in\{chat,\;discuss,\;develop,\;hub\text{-}discuss,\;hub\text{-}develop,\;prod\text{-}discuss,\;prod\text{-}develop,\;solo\}；\;\text{座位}=\text{視窗對 ACS 的擁有方式}，\neg\text{task 欄位}$$

## 一、座位（一座一行）

| 座位 | 進場 skill | 定位 |
|---|---|---|
| 一般聊天座 | 無專屬 skill；只用 `session-read`／`session-update`／`session-mode` | 讀寫 ACS 內容、開關常駐同步；不接力、不派工、不登記 `*_ccs` |
| 討論座 | `session-discuss` | 一般 ACS 的使用者窗口：補 plain、能答先答、需開發則 session-send；登記 `discuss_ccs` |
| 開發座 | `session-develop` | 一般 ACS 的執行端：消費交辦、產 T1、session-notify 討論端；登記 `develop_ccs` |
| hub 討論座 | `session-hub-discuss` | 中心（ai core hub）的使用者窗口：共用討論規則＋Δhub，只廣播子 ACS；`session-hub-chat` 可切聊天模式 |
| hub 開發座 | `session-hub-develop` | 中心的執行端：共用開發規則＋Δhub，只調研／委派／決定，寫入一律委派子 ACS |
| prod 討論座 | `session-prod-discuss` | prod 分支模式的討論端：共用討論規則＋Δprod（限 prod 分支、進場先 pull） |
| prod 開發座 | `session-prod-develop` | prod 分支模式的開發端：共用開發規則＋Δprod（進場先 pull、依交接時機同步本 ACS） |
| solo 座 | `session-solo` | 一窗包辦不接力：ExclusiveGate 後登記 `solo_ccs`，直寫白話 turn 進卷軸 |

$$hub\perp prod\;(`hub-acs.formula.md`)\wedge solo\perp\text{接力}\;(\text{ExclusiveGate})；\;solo\in\text{Seat}\wedge solo\notin\{hub\}\wedge solo\neq task\text{ 預設狀態}\;(task\text{ 恆 }solo，見 hub-system-unify\text{ 定案第 2 點})；\;\text{誰坐}=\text{人格 }`PERSONA.md`\;`seats`；\;\text{中心有哪些、收錄規則}\to`hub-ledger`$$

$$\text{SeatEntryLaw}\to\texttt{references/seat-entry.md}；\;\text{六種接力入口}=\{discuss,develop\}\times\{normal,hub,prod\}\to\texttt{seat-enter}；\;\text{實際模式由進場 JSON 判定}$$

$$\text{NoSoloVariant（§6 327，適用全座位）}：solo\to\texttt{/session-solo}；\;hub\perp solo\;(\text{中心透過接力委派})；\;solo\oplus prod\to\texttt{/session-solo --prod}；\;\text{禁增 hub 或 prod 專用 solo 技能}；\;\text{認領照常執行 ExclusiveGate}$$

## 二、座位預設模型（SeatModelLaw）

$$\text{models}(role,\,acs)=\text{ShellSeat}(acs,role)\;\succ\;\texttt{SESSION.md}(acs).models[role]\;\succ\;\text{PERSONA}(\text{seat\_persona}(acs)).models[role]\;\succ\;\texttt{session.json}.roles[role].models\;\succ\;\texttt{DEFAULT\_CONFIG}；\;\text{預設}=\text{首項}；\;\texttt{--model}\;\text{顯式恆優先}$$

$$\text{effort}(role,\,acs)=\text{ShellEffort}(acs,role)\succ\texttt{SESSION.md}.efforts[role]\succ\text{PERSONA}.efforts[role]\succ\texttt{session.json}.roles[role].effort\succ\varnothing；\;\varnothing\Rightarrow\neg\texttt{--effort}\;(\text{用 Claude Code 自己的預設})；\;\text{值}\in\{low,medium,high,xhigh,max\}，\text{其餘}\Rightarrow\text{開窗報錯並指出設定位置}；\;\text{ShellEffort}=\texttt{bind --shell-effort}\text{（預設 low）}；\;\texttt{spawn --effort}\;\text{顯式恆優先}；\;\text{模型可寫別名或完整名（}\texttt{claude-opus-5-6}\text{）}；\;\texttt{sv\_config.role\_effort}$$

| 層 | 位置 | 例 |
|---|---|---|
| 薄殼綁定（ShellSeatLaw） | agy／Codex 薄殼綁定（`sv_config.shell_seat_models`）。開發端在初綁、續開或指定換窗時生效。討論端跨接手與話題沿用綁定 | `sonnet` |
| ⓪ 單卡覆寫（AcsModelLaw） | 該 ACS `SESSION.md` frontmatter `models: {develop: .., discuss: ..}`（只影響這張卡的開窗與接棒） | `models: {develop: fable}` |
| ① 人格覆寫 | `~/.ai-core/personas/{persona}/PERSONA.md` frontmatter `models: {develop: .., discuss: ..}`（值可字串或清單） | `models: {develop: opus, discuss: [haiku, sonnet]}` |
| ② 全域設定 | 使用者層 `personas/fos/ledgers/session.json` 的 `roles.{develop,discuss}.models`（ConfigLayerLaw 疊加） | `["opus"]`／`["sonnet"]` |
| ③ 程式預設 | `sessions-contract/scripts/sv_config.py` `DEFAULT_CONFIG`（正本 `references/session.defaults.json`） | develop＝opus、discuss＝sonnet |

$$`seat_persona(acs)`=\begin{cases}\text{人格 }`binds`\text{ 對到的中心人格（hub 人格可分設，例 }`hub-work`\text{）}&acs=\text{中心}\\ \varnothing\to\text{直接用 ②}&\text{其餘 ACS}\end{cases}；\;`sv_config.role_models(cfg, role, acs)`\leftarrow`build_spawn_cmd`\;(\text{開窗})\vee`role_model`\;(\text{喚回／重新命名})；\;\text{測試}=`scripts/tests/test_seat_model.py`；\;\text{SeatModelLaw}\perp\text{ModelFitLaw}：\text{座位開窗預設}\to\text{本律}；\;\text{派子代理選哪個模型}\to\text{ModelFit}\;(`ai-core-contract/references/model-fit.formula.md`)$$

$$\delta(\text{SeatLaw})=8\;\text{座}（chat\;\text{無 skill}）\oplus\text{SeatModelLaw}(\text{薄殼}\succ\text{單卡}\succ\text{人格}\succ\text{全域}\succ\text{程式})$$
