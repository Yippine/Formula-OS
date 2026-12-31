---
name: meme-ledger
description: "梗與流行用語帳（ray:meme）：有機會就蒐集使用者的梗與網路迷因；寫稿前 pick 找剛好接得上的才用、不硬塞；片後回寫用過的片。"
argument-hint: "show [--all] [--lang zh|en] [--channel CH] | pick --brief 主題 | add --section own|net --text 梗 --meaning 意思 … | used ID --video SLUG | expire ID | scout [zh|en]"
persona: fos
layer: 1
ledger_type: meme
user-invocable: true
blocked-by: [ledgers-contract]
blocks: []
references: [ledgers-contract, styles-contract]
related: [video-create, video-script-template, video-endcard-template, style-audit, teach-style, story-style, epic-style]
type: tool
context-cost: light
iteration: eternal
scope: tool
---

# meme-ledger（梗與流行用語帳）

## 定義
> 型別＝`ledgers-contract/references/catalog/meme.yaml`（state；欄位 section／text／meaning／source／date／use_when／channels／lang／heat／used_in，本檔不抄）；實例＝`personas/ray/ledgers/meme.yaml`（使用者的創作素材，所有窗共同維護，同 `video-slate`）。
## 規則
$$\text{MemeLaw}:\;\underbrace{\text{Collect}}_{\text{有機會就記}}\;\perp\;\underbrace{\text{Use}}_{\text{剛好接得上才用}}；\;\text{Use}(m)\iff\exists\,\text{講稿某處}：m\text{ 的意思}\approx\text{那句本來要講的話}\;\wedge\;\text{拿掉 }m\text{ 句子仍成立}；\;\text{零命中}\Rightarrow\text{不用梗}（\text{正常結果，不是缺失}）$$

| section | id | 放什麼 | 出處規則 |
|---|---|---|---|
| own | U# | 使用者自己說過的梗、自嘲句 | `--ref {acs}:{NNN} --quote 原話`（引擎驗原話子字串） |
| net | M# | 網路迷因、流行語、時事梗 | `--source` 寫網址或平台＋看到的日期 |
### 蒐集入口（兩個，不建排程）
1. **順手記（主入口）**：任何窗（寫稿、討論、審片）遇到使用者講出好笑的句子、自嘲或新梗 → 當輪 `add --section own`；寫稿時查到或想到適合的網路梗 → `add --section net`。不必等使用者、不開待裁（ledgers-contract L18）。
2. **觀察最新迷因（`scout`，手動觸發）**：使用者說「觀察最新迷因／找梗／最近流行什麼」，或要拍輕鬆片而帳上該語言 `hot` 不到 3 條時可順做一次 → WebSearch 2–3 查（例「{年月} 流行語」「{年月} meme trend」，依頻道語言），每筆查證意思與出處後 `add --section net --source 網址 --date 看到的日期`；同輪順手把帳上 `net` 的舊條目降溫：看過半年沒人再用 → `fading`，已明顯過時或意思變調 → `expire`。**禁** CronCreate／schedule（背景窗禁用 Cron；要定期就由使用者開口或寫行事曆提醒）。

## 架構
scripts：`meme_ledger.py`｜契約：ledgers-contract、styles-contract｜連線：video-create、video-script-template、video-endcard-template、style-audit、teach-style、story-style、epic-style

## 流程
### 用法（寫稿時）
- 寫稿前（video-create Step 0.8）：`pick --brief "{主題＋講稿關鍵字}" --lang {zh|en} [--channel {ch}]` 看候選；候選只是提示，不是待辦。
- 一支片最多 1–2 個梗；放在本來就有停頓或轉折的地方（結論後收一句、預告對話段、自嘲換氣），不另造一幕來放梗。
- 片子渲染定稿後（video-create Step 6）：真的用了哪條 → `used {ID} --video {slug}`；沒用就不寫。
- 正向例：講完「所有方法其實都是同一個原理」，主持人接一句「宇宙真理，要不要乾脆創立宗教？」——本來就要收尾、意思吻合、拿掉也通。
- **反例（禁）**：①為了用 U1 在講 Python 迴圈的片硬插「這是宇宙真理」——主題接不上，硬塞；②帳上有梗所以每支片都排一個梗位；③pick 零命中後再改寫講稿去製造能接梗的句子；④用過期（`expired`）梗或意思不確定的網路梗；⑤嚴肅主題（悲傷、健康、他人隱私）玩梗。
- 寫的是狀態（現在有哪些梗、熱不熱、用過哪片），不是規則（ledgers-contract LocateLaw）；梗被使用者嫌冷或否決 → `expire --note 原因`，不另開規則。
- 每條字串短（text ≤ 80、meaning／use_when ≤ 120 字）；長段分析留 turn。

### 執行
```bash
M="${CLAUDE_SKILL_DIR}/scripts/meme_ledger.py"
python3 "$M" show [--all] [--lang zh] [--channel teach]
python3 "$M" pick --brief "{主題與講稿關鍵字}" [--lang zh] [--channel {ch}] [--top 5]
python3 "$M" add --section own --text "{梗}" --meaning "{意思}" --use-when "{情境}" --channel "{ch,…}" --lang zh --heat evergreen --ref {acs}:{NNN} --quote "{原話片段}"
python3 "$M" add --section net --text "{梗}" --meaning "{意思}" --use-when "{情境}" --lang en --heat hot --source "{網址}" --date {YYYY-MM-DD}
python3 "$M" used {ID} --video {slug}
python3 "$M" expire {ID} --note "{原因}"
```

### 六原子
| 原子 | 做法 |
|---|---|
| create | 首筆 `add` 建檔（`personas/ray/ledgers/meme.yaml`） |
| read | `show`／`pick`；原始 YAML 用 `ledger_store.py read meme --persona ray` |
| update | `used`／`expire`／`add --item {ID}` 覆寫（自動帶 rev 樂觀鎖）；誤記 `ledger_store.py undo` |
| archive | 不刪：`expire` 標過期（`show --all` 仍看得到） |
| link | own 條目 `ref`＋`quote` 指回原話 turn；`used_in` 指回片 slug |
| sort | 依 section（own → net），同 section 依 id |

$$\delta(\text{meme-ledger})=\text{遇梗}\to\texttt{add}(\text{順手}\mid\texttt{scout})\to\text{寫稿前}\;\texttt{pick}\to\text{剛好接得上才用}\to\text{片後}\;\texttt{used}\to\text{過時}\;\texttt{expire}$$
