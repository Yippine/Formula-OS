---
name: cast-look-ledger
description: "拍片角色外型審美帳（每個拍片人格一本）：長相、髮型、身形、穿搭各部位要／不要／依據、定稿素材、已否決版本、prompt 骨架；image／video 生圖生片前先讀，使用者否決一次記一筆。"
argument-hint: "show {persona} | prompt {persona} | list | look {persona} --part 部位 --want 要 [--avoid 不要] [--basis 依據] --ref ACS:NNN --quote 原話 (--rule R# | --when 情境) | reject {persona} --text … | rule {persona} --item R# … | set {persona} --item P# --text …"
persona: fos
layer: 1
ledger_type: cast-look
user-invocable: true
blocked-by: [ledgers-contract]
blocks: []
references: [ledgers-contract, image-character-template]
related: [image-create, video-create, persona-read, body-ledger, cast-look-generate]
type: tool
context-cost: light
iteration: eternal
scope: core
---
# cast-look-ledger（角色外型審美帳）
## 定義
$$\text{分工}:\;\underbrace{\text{人格檔本體}}_{\text{個性・語氣・心情・意識}}\;\perp\;\underbrace{\text{cast-look 帳}}_{\text{長相・外型・造型審美}}；\;\text{同一人格目錄，不同檔}$$
## 規則
$$R_1:\;\text{ReadFirst}:\;\text{生成／修圖／生片}\ni\text{某拍片角色}\to\texttt{show \{persona\}}\;\text{先讀}\to\text{優先序}=\text{本帳}\succ\texttt{creator-profile.md}\;cast\;\text{表}\succ\texttt{image-character-template}\;\text{範例值}$$
$$R_2:\;\text{RejectLaw}:\;\text{使用者否決／指定某部位}\to\texttt{look}\;(\text{記案例＋併入同情境規則 --rule，或新情境 --when；}basis\text{＝哪一版或哪個 turn})\;\wedge\;\text{整版被否}\to\texttt{reject}；\;ref{+}quote\text{＝使用者原話（引擎驗子字串）}$$
- 一情境一條：新意見先找同情境 R# 用 `look --rule R#` 併入（案例照記），沒有對應情境才 `--when` 開新條；active 滿 12 條先合併或把被取代的條 `rule --status superseded --superseded-by R#`。改主意＝`look --item L#` 記修訂案例＋`rule --item R# --then …` 改規則（舊值進 CHANGELOG，可 `undo`）。
- 同一部位被否決 3 次：先回頭找三次的共同點，改做法（見 `image-create/references/character-refine.md`），不是再加一條。
- 外型換代（例 R16→r24）：舊規則不刪，標 `rule --status superseded --superseded-by R#`，現行外型另開一條（Archive≠Delete）。
- 每條字串 ≤ 200 字（personal 帳本 SensitivityLaw）。
- 新角色：第一次 `look --when`／`set` 就自動建帳；人格要先存在（`persona-create`，class: play）。
- 每支片的 `design/cast.md` 從本帳複製角色段，再寫本片差異（image-character-template CastFileLaw）。
## 架構
> 三本帳（KindLaw；型別皆在 `ledgers-contract/references/catalog/`，本檔不抄欄位），實例＝`personas/{拍片人格}/ledgers/{型別}.{yaml|ndjson}`（主持人、AI 搭檔等 class: play 人格各一組）：`cast-look`（state：profile 角色卡＋gallery 圖庫）｜`cast-look-rules`（rule：審美規則 when→要 then／不要 avoid＋prompt 骨架，每人物 active ≤ 12）｜`cast-look-cases`（log：使用者原話案例 look／prompt 原條與 rejected 已否決版本，只追加；規則 refs 以 cid 指回）。
| section | id | 放什麼 |
|---|---|---|
| profile（cast-look） | P# | 角色卡欄：介紹卡、狀態、各角度定稿路徑、頭像、聲音、量測基準、素材根 |
| 規則（cast-look-rules） | R# | 一情境一條：when＝情境、then＝要、avoid＝不要（同情境多部位以「部位：原文」串接）、prompt＝prompt 骨架原句（規則／正向／負面）、refs＝案例 cid；只寫情境→做法，不放原話／日期（原話／日期／依據版本在案例帳、長段推理在 turn） |
| look／prompt 案例（cast-look-cases） | L#／G# | 原條整條：part、text＝要、avoid＝反例、basis＝依據、ref＋quote、since |
| rejected（cast-look-cases） | X# | 已否決版本＋理由（不要再往這方向修） |
| gallery（cast-look） | M# | 圖庫（封面素材）：一張圖一條；file＝成圖、text＝描述、prompt＝生成它的 prompt 檔（皆 repo 根相對路徑）、cat＝`pose`（姿勢圖）｜`actexp`（動作表情圖）、batch＝b01…；登記事實，免 ref／quote。放同帳（不另開獨立帳）：圖庫跟著角色走，生圖前一次 `show` 就看到外型＋既有圖，不會重複生 |
### 六原子
| 原子 | 做法 |
|---|---|
| create | 首筆 `look --when`／`set` 建檔（`personas/{persona}/ledgers/cast-look{,-rules}.yaml`、`cast-look-cases.ndjson`） |
| read | `show {persona}`（三本合併渲染）；原始資料用 `ledger_store.py read cast-look|cast-look-rules|cast-look-cases --persona {persona}` |
| update | 同 id 覆寫（自動帶 rev 樂觀鎖）；誤記 `ledger_store.py undo` |
| archive | 角色退場 → `ledger_store.py expire cast-look --persona {persona}` 或 persona-archive 一併 |
| link | 規則 `refs`→案例 cid；案例 `ref`＋`quote` 指回原話 turn、`basis` 指回哪一版圖 |
| sort | 角色卡 → 規則（active 依 id，superseded 殿後）→ prompt 骨架 → 已否決版本 → 圖庫 |
## 流程
### 執行
```bash
C="${CLAUDE_SKILL_DIR}/scripts/cast_look.py"
python3 "$C" list
python3 "$C" show {persona}
python3 "$C" prompt {persona}   # 只印 prompt 骨架（規則帳 prompt 欄原句依序）
python3 "$C" look {persona} --part 褲子 --want "…" --avoid "…" --basis "347" --ref {acs}:{NNN} --quote "{原話片段}" --rule R5 [--item L6]   # 新情境改 --when "…"
python3 "$C" rule {persona} --item R11 --status superseded --superseded-by R4 --ref {acs}:{NNN}
python3 "$C" reject {persona} --text "R17 全部（拿跳舞照當垮褲版型）" --ref {acs}:{NNN} --quote "{原話片段}"
python3 "$C" gallery {persona} --file {成圖路徑} --prompt {prompt 檔路徑} --cat pose|actexp --batch b01 --desc "{格數與內容}" [--theme back|dance|…] [--festival ID]   # 登記圖庫（生出圖就登記；下一批生什麼見 cast-look-generate）
python3 "$C" gallery-find {persona} [--cat pose|actexp] [--festival ID]   # 列圖庫；該類無圖 exit 3＋stderr「缺圖」提示（video-thumbnail 選人物圖用；先確認該角色本片有出場或說話＝CastOnCoverLaw，沒有就不挑；節慶期間帶 --festival）
python3 "$C" set {persona} --item P3 --part 狀態 --text "…" --ref {acs}:{NNN} --quote "{原話片段}"
```
$$\delta(\text{cast-look-ledger})=\text{拍片角色}\to\texttt{show}(\text{先讀})\to\text{生圖}\to\text{使用者否決}\to\texttt{look｜reject}(ref{+}quote)\to\text{下一輪先讀新帳}$$
