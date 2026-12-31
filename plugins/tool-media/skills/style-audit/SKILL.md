---
name: style-audit
description: "審任一 {x}-style：結構檢（六段介面齊）＋產物檢（逐列判 Review 表），列不符與優化點，回原風格 skill 迭代。"
argument-hint: "<{x}-style> [<製作目錄|design/script.md|content.formula.md>] [--structure-only]"
user-invocable: true
layer: 5
blocked-by: []
blocks: []
references: [styles-contract]
related: [teach-style, story-style, epic-style, motion-explainer-style, dialogue-explainer-style, video-create, skill-audit, meme-ledger, cast-look-ledger, persona-read]
type: tool
context-cost: light
iteration: converge
scope: tool
persona: fos
---

# style-audit（風格審查）
## 定義
$$\text{StyleAudit}(s,p)=\underbrace{\text{Structure}(s)}_{\text{styles-contract §3 六段}}\oplus\underbrace{\text{Product}(s,p)}_{\forall\,r\in s.\text{Review}:\;\text{判}(r,p)}\to\text{報告}\to\text{不符}\Rightarrow\text{回}\;s\;\text{迭代}$$
> 一支審全部風格：不論現在套的是哪個 `{x}-style`，跑一次本 skill 就列出哪裡不符、哪裡可優化，接著回原風格 skill 繼續做。
## 規則
$$R_1:\;\text{Structure A1–A8 全過才 PASS；Product 逐列附證據，無法判列記缺檔}；\;∵\;\text{審查結論須可追溯}；\;\text{執行者：自律＋styles-contract}$$
## 架構
連線：styles-contract。

## Step 1：Structure（必跑）

讀 `.claude/skills/{s}/SKILL.md`，逐項判：

| # | 檢 | 依據 |
|---|---|---|
| A1 | 名稱 `-style` 後綴；單媒介有 `video-`／`image-` 前綴 | NamingLaw |
| A2 | frontmatter `type: style`、`media` 非空 | NamingLaw |
| A3 | 六段齊：Scope／PreGates／Script／Look／Review／δ | InterfaceLaw |
| A4 | Review 每列是可判定的一問（是／否），非形容詞 | AuditLaw |
| A5 | 無個人值（姓名、頻道 ID、聲音配方），只引用 creator-profile | LayerLaw |
| A6 | 不複製共用素材（five-elements、style-templates）只引用 | FORBIDDEN |
| A7 | engine 側（video-*、image-*）未寫死本風格條文：`grep` 本風格關鍵字於 video-create／image-create SKILL.md | SwapLaw |
| A8 | `style-base`／`style-refs` 指到的 skill 都存在、`type: style`、無循環；被 `style-refs` 引用的風格有 `Lend` 段 | MixLaw |

## Step 2：Product（給了產物才跑）

- 產物＝製作目錄（讀 `first-gate.md`、`design/content.formula.md`、`design/script.md`、`design/shots.md`、`qa/*`）或單一檔。
- 對 `s` 的 Review 表逐列判「過／不過／無法判（缺檔）」，每列附證據（檔名＋行或幕號）。
- 風格有 PreGates（如 teach-style CFG）→ 先查閘紀錄，未過閘直接判 FAIL 並停。
- teach-style 的 T5 以 `teach-style/scripts/depth_engine.py design/script.md --slate {video-slate.yaml}` 輸出為證據（verdict、D1–D8、併題候選貼進報告）；過薄＝FAIL，修正方向：D1／D2 寫「併 {候選} 成約 3 分鐘章節」，D8 寫「補演化鏈 {缺的欄}（前身＋時間節點／上下限優缺點／接手），附出處」。
- **通用列（任何風格都判）**：G1 講稿用了梗 → 拿掉梗那句仍成立、且意思接得上該幕主題？否＝FAIL（`meme-ledger` MemeLaw 反例：為用梗而用梗）；G2 用了的梗已 `meme-ledger used` 回寫？否＝優化點；G3 片中拍片角色外型與 `cast-look-ledger show {人格}` 的 look／rejected 一致？抵觸 rejected＝FAIL；G4 每個出聲角色的台詞（`design/script.md`）符合其人格檔 `personas/{人格}.formula.md` 的語氣與句式、禁區、句數上限與角色自訂口吻律（如語助詞／情緒詞份量）？逐角色抽句附行號，違反禁區＝FAIL、份量不足＝FAIL（人格檔寫「要」的才算）；G5 說話圓框頭像＝外型帳 profile「頭像」路徑、佔位立板只出現在帳上指定的場景（`design/cast.md`＋抽格比對）？不符＝FAIL。G6 片尾結尾語逐字＝creator-profile 頻道簽名，講稿、字幕、收尾卡都沒有舊版標語？有＝FAIL（`grep -E '靈魂|內在' design/script*.md subs/*.srt`）；G7 下一步卡＋收尾卡帶版權聲明（中英對照、小字）？缺＝FAIL（`video-endcard-template` CopyrightLaw）。
- **G8 跨片回顧（RecallLaw，任何風格都判）**：`python3 {videos-contract}/scripts/video_recall.py check design/script.md` PASS？FAIL（> 1 處、> 2 行、> 片長 5 %、引用未發布片、R3 頻率或 R4 冷卻超標、講稿有像回顧卻沒登記在 `## 回顧` 的句子）＝FAIL，修正回 `video-script-template` 規則 12；有口說回顧時 `design/shots.md` 該幕有 `recall_card`？否＝優化點。
- **混用（MixLaw）**：阻擋列＝主風格 Review ∪ 各 `style-base` 的 Review（如 story-style 帶入 epic-style E1–E14）；`style-refs` 只判其 Lend 段對應列，結果寫進「優化點」，不影響 VERDICT。衝突時以主風格的列為準。
$$\text{大片四原則}\mapsto\texttt{epic-style}\;\text{Review}：①\text{能量鏈}\to E1,E2,E11；\;②\text{對比衝突}\to E3,E4,E5；\;③\text{名場面}\to E6,E7,E10,E13；\;④\text{技法載具}\to E8；\;⑤\text{主旨傳達}\to E9,E12；\;⑥\text{迭代}\to E14；\;\text{機械證據}=\texttt{epic\_lint.py}；\;\text{故事拍點}（\text{鉤子·伏筆回收·最低點→主動選擇·首尾鏡像}）\to\texttt{story-style}\;S5,S9,S10$$
## 輸出

```
VERDICT: PASS | FAIL
| # | 檢 | 結果 | 證據 | 修法（回哪個 skill 的哪一段） |
優化點（非阻擋，≤3 條）
```

- 產物審查寫 `{製作目錄}/qa/style-audit.md`；只審結構時直接回報，不落檔。
- 同一列在不同片 FAIL ≥ 3 次 → 建議改風格 skill 本文（styles-contract §8），列在報告末行。

---
$$\delta(\text{style-audit})=\text{Read}(s)\to\text{A1–A8}\to[(\text{Review}(s)\cup\text{Review}(base))\times p\;\oplus\;\text{Lend}(refs)\to\text{優化點}]\to\texttt{VERDICT}\to\text{回}\;s\;\text{迭代}$$
