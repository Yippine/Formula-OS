---
name: cast-look-generate
description: "拍片角色新一波姿勢／動作表情圖：讀造型帳圖庫判哪類不足→產下一批 prompt＋參考圖上傳包；含轉面、雙人同框、背面、跳舞等類型與節慶造型旗標。"
argument-hint: "[next | status | scaffold --char C --sheet pose|actexp|duo [--theme T | --festival ID] | festival-due | festivals] [--pool DIR]"
persona: fos
layer: 5
type: tool
user-invocable: true
blocked-by: [cast-look-ledger]
blocks: []
references: [cast-look-ledger, image-character-template]
related: [image-create, video-thumbnail]
context-cost: light
iteration: eternal
scope: core
plugin: core-image
---

# cast-look-generate（角色造型圖生成規劃）
## 定義
> 歸屬包＝`core-image`（與 `cast-look-ledger` 同包）。角色私有設定（版型、參考圖、既有清單）放**圖庫目錄**的 `cast-pool.yaml`，不進包；包內只有類型分類 `references/taxonomy.yaml`、節慶旗標 `references/festivals-tw.yaml`、做法 `references/practice.md`。

## 規則
$$\text{Pool}=\texttt{--pool}\succ\texttt{env CAST\_LOOK\_POOL\_DIR}\succ\text{使用者人格 frontmatter }\texttt{cast\_look\_pool\_dir}\;(\texttt{persona\_paths.user\_setting})\succ\text{情境}(\text{tasks｜projects｜notes 容器 }\texttt{references/cast-look-pool})$$

$$\text{SufficiencyGate}:\;\text{theme 依 priority}\;(\text{daily}\to\text{turnaround}\to\text{duo}\to\text{back}\to\text{dance}\to\text{sport}\to\text{quirky}\to\text{cosplay})\;\text{第一個 }deficit>0\to\text{下一批}；\;\forall\,deficit=0\to\text{FreeChoice（AI 自選）}$$

$$\text{Count}=\text{legacy}\cup\text{prompt slots}\;(\text{generated}\Leftarrow status\vee\text{gallery 已登記}；\;\text{planned}=\text{draft｜ready})\setminus\text{rejected}；\;view{=}back\to\text{back}（\text{turnaround 格不計}）；\;festival\to\text{不計 theme}$$

$$\text{FestivalQuota}:\;(\text{節慶},\text{角色})\to\le 1\,\text{pose}+1\,\text{actexp}；\;\text{跨年沿用，換新}\;\texttt{--renew}；\;\text{生成窗}=[\text{造型期首日}-14,\,-7]$$

$$\neg\;\text{外型寫文字描述取代「與參考圖 100\% 一致」（真人角色）}；\;\text{參考圖沿用}\;\texttt{anchors/},\;\neg\text{另生}$$

$$\neg\;\text{把角色私有名稱、路徑寫進本包檔案（放圖庫}\;\texttt{cast-pool.yaml}\text{）}$$

## 架構：版型（固定，寫在 cast-pool.yaml）
| 角色 | pose | actexp |
|---|---|---|
| 主持人（真人） | 3 站＋3 坐，單排全身 | 左 2×2 動作半身＋右 2×3 表情特寫 |
| 吉祥物（小隻） | 2 站＋2 坐＋2 趴，單排全身 | 2×5 全半身：左 4 動作＋右 6 表情 |

轉面（turnaround）：pose 格位改為同一中性站姿的 front／three-quarter／side／back 均分，actexp 為同一中性表情的頭部轉面；其 back 格不計入背面類型。
雙人同框（duo）：跨角色 sheet，鍵＝`host+uu`（cast-pool.yaml `pairs` 區，refs 帶兩角色錨圖），以張數計、門檻 1 張；`scaffold --char host+uu --sheet duo`。

版型格數不可改；動作／表情比例只有 back 類型的 actexp 可改（`--split 6,4`；動作 4～8、表情 2～6，背面表情靠轉頭回望）。

## 流程
### 執行

```bash
G="${CLAUDE_SKILL_DIR}/scripts/cast_gen.py"
python3 "$G" where                                   # 圖庫目錄＋來源
python3 "$G" next                                    # 每角色下一批（gap｜free）＋建議指令
python3 "$G" status [--char C]                       # theme×kind：門檻｜已生｜待生｜缺
python3 "$G" scaffold --char C --sheet pose|actexp [--theme turnaround|back|dance|…] [--split 6,4]
python3 "$G" scaffold --char host+uu --sheet duo     # 雙人同框比例（pairs 區）
python3 "$G" scaffold --char C --sheet pose|actexp --festival christmas [--year 2026] [--renew]
python3 "$G" check {prompt} --mark-ready             # TODO 清空、格數＝版型、標籤不重複 → ready
python3 "$G" desk {prompt} [--new-wave]              # 桌面上傳包：{序}-{參考圖}＋prompt
python3 "$G" festival-due [--horizon 45]             # 接下來該先生的節慶＋每角色配額
python3 "$G" festivals [--year Y]                    # 節慶總表：主日｜造型期｜連假｜生成窗
```

### Steps

1. **Read**：`cast-look-ledger show {角色人格}`（外型審美、已否決）＋ `next`＋ `festival-due`；生成窗中或已過窗的節慶優先於日常。
2. **Scaffold**：每角色、每 sheet 一檔（一波通常 4 檔：兩角色 × pose／actexp）；scaffold 印出同類既有標籤；節慶換年度版才加 `--renew`。
3. **Fill**：AI 填 TODO——`slots.label` 中文短名（不得與既有清單同義）、各格英文描述（姿勢＋臉部肌肉細節：眉、眼、嘴；每格表情明確不同；動作格臉保持平靜）；主題段譯成英文具體化。
4. **Gate**：`check --mark-ready` 通過才 `desk`（第一檔加 `--new-wave` 開新一波）。
5. **生圖後**：成圖放 `results/`，prompt 改 `status: generated`＋`result`；`cast-look-ledger gallery … --theme T [--festival ID]` 登記；剔除格在 prompt `slots` 該格加 `rejected: true`。

$$\delta(\text{cast-look-generate})=\text{Pool}\to\text{Count}\to\text{SufficiencyGate}\oplus\text{FestivalDue}\to\text{scaffold}\to\text{AI 填}\to\text{check}\to\text{desk}\to\text{生圖}\to\text{gallery 登記}$$
