---
name: styles-contract
description: "風格家族憲法：{x}-style 定義影音風格（敘事骨架、畫面 look、前置閘、審查表），video／image 只留品質與載入掛點。"
user-invocable: false
layer: 0
blocked-by: []
blocks: []
references: [skills-contract, templates-contract, formula-contract]
related: [style-audit, teach-style, story-style, epic-style, fate-style, motion-explainer-style, dialogue-explainer-style, video-create, image-create, video-script-template, agent-role-teach-director, agent-role-epic-director]
type: contract
context-cost: light
iteration: converge
scope: tool
persona: fos
---

# styles-contract（風格家族憲法）
## 定義
$$\text{StylesContract}=\text{LayerLaw}+\text{NamingLaw}+\text{InterfaceLaw}+\text{StyleLoadLaw}+\text{MixLaw}+\text{SwapLaw}+\text{AuditLaw}+\text{演化}$$
$$\text{video／image skills 只著重品質·效率·性能，風格另成 skill}；\;\because\text{他人換風格不必動 video／image}$$
## 規則
## 1. LayerLaw（三層，比照 design tokens：primitive → semantic → component）
$$\text{成片}=\underbrace{\text{Engine}}_{\texttt{video-*}/\texttt{image-*}\;(\text{品質·效率·效能})}\circ\underbrace{\text{Style}}_{\{x\}\texttt{-style}\;(\text{長什麼樣、怎麼講})}\circ\underbrace{\text{Profile}}_{\texttt{creator-profile.md}\,+\,\texttt{cast-look-ledger}\;(\text{本人的值})}$$

| 層 | 放什麼 | 不放什麼 |
|---|---|---|
| Engine（video-create、image-create、video-plan、text-to-speech……） | 協定、渲染、QG 機械閘、效能、授權、揭露、掛點 | 敘事骨架、片種終點、某頻道的口徑、畫面 look |
| Style（`{x}-style`） | 敘事結構、五元素終點、前置閘（如教學 ContentFormulaGate）、畫面 look 選擇、審查表 | 本人姓名、頻道 ID、聲音配方等個人值；渲染程式 |
| Profile（`~/.ai-core/personas/ray/ledgers/creator-profile.md`、`cast-look-ledger`、`meme-ledger`） | 頻道表、語言、主持人、簽名、聲音、角色外型、梗庫 | 規則 |

> 判準：「換一個人用這套風格要不要改它？」要改 → Profile；「換一種風格要不要改它？」要改 → Style；兩者都不用 → Engine。

## 2. NamingLaw（`-style` 後綴統一；媒介靠前綴）
$$\text{name}=\begin{cases}\{genre\}\texttt{-style} & media=\{video,image\}\;(\text{兩邊都套})\\ \texttt{video-}\{genre\}\texttt{-style} & media=\{video\}\\ \texttt{image-}\{genre\}\texttt{-style} & media=\{image\}\end{cases}；\;\text{frontmatter}\;\texttt{type: style}+\texttt{media: [..]}\;\text{必填}$$
- 後綴固定 `-style`：業界最通用（Midjourney `--style`／`--sref`、Stable Diffusion style presets、Firefly style reference、出版 house style、設計系統 style guide）；`look` 只涵蓋畫面、`format`／`bible` 只涵蓋結構，`style` 兩者皆含。
- 前綴比照模板家族（`video-script-template`、`image-character-template`）：綁單一媒介才加實體前綴；跨媒介不加。
- 現役六支（含題材型 `fate-style`；口語點名「圖解風」「拍大片風」等由 `style_bind.py` 的 `ALIASES` 解析成 slug，新增風格須同步加別名）：`motion-explainer-style`（動態圖解風，簡稱圖解風、動態風｜Motion Explainer：純旁白講解片的畫面風格，旁白已定稿只做 UI）、`dialogue-explainer-style`（對談圖解風，簡稱對談風：客廳對談＋全螢幕圖解的長文講解片；blog 講解片的預設，其他題目由 AI 依 AtomStyleAskLaw 判定採用）、`teach-style`（教學；即使用者說的「mece＋truth 風格」）、`story-style`（故事）、`epic-style`（大片／史詩，口語「拍大片風」）。個人頻道另有自己的風格時，放在自己的 repo，由使用者層 `video_channels` 或 `--style` 指定。
- `{genre}` 取類型名，不取人名（例：不以創作者名字命名風格）：人名屬 Profile 層，風格要能換人沿用（LayerLaw 判準）；`epic` 同時對齊既有 `agent-role-epic-director`。

## 3. InterfaceLaw（每支 `{x}-style` 必有六段）

| 段 | 內容 | 掛到哪個 engine 步驟 |
|---|---|---|
| `Scope` | 適用頻道、片種（`types.yaml` slug）、媒介 | video-create StyleLoad 判定 |
| `PreGates` | 生成前要停的閘（無則寫「無」） | video-create Step 0.2 |
| `Script` | 導演 role＋`video-script-template` 變體＋結構律；含該風格的片尾「預告對話段 OutroBlock」（無對話的風格寫「無」）；梗一律由 engine 的 MemeHook 提供候選（`meme-ledger pick`，剛好接得上才用），風格 skill 不設梗欄 | video-create Step 0.8；渲染掛 `video-endcard-template` |
| `Look` | 畫面 look（`references/style-templates.md` 哪組）、鏡頭卡偏好 | Step 0.8 鏡頭卡、image-create |
| `Review` | 審查表（每列＝可判定的一問） | `style-audit`、QG7 |
| `δ` | 一行公式 | — |
| `Lend`（選填） | 被別的風格以 `style-refs` 參考時，可借出的項目與對應 Review 列；不借出的閘要寫明 | §5 MixLaw、`style-audit` A8 |

$$\text{frontmatter 組合欄（選填）}：\texttt{style-base: [..]}（\text{預設組合，對方的 Review 一併生效}）、\texttt{style-refs: [..]}（\text{預設參考，只借對方 Lend}）$$
$$\text{共用素材}：\texttt{references/five-elements.formula.md}（\text{故事／教學共用五元素}）、\texttt{references/style-templates.md}（\text{生圖 look S1／S2／C1}）\;\text{屬本契約，風格 skill 引用不複製}$$
## 4. StyleLoadLaw（engine 側掛點，唯一入口）
$$style=\texttt{--style}\;(\text{覆寫})\;\vee\;\text{DefaultBind}(type,ch)\;\vee\;\text{AutoPick}(\text{brief})\;\vee\;\varnothing$$

| 片種／情境（DefaultBind） | 主風格 | 組合 |
|---|---|---|
| 故事：`cinematic`、`picturebook`、brief 為故事 | `story-style` | `style-base: [epic-style]`（大片，必綁） |
| blog 技術文講解片（`variant=blog` 或 tags 含 `blog`；先於教學判定） | `dialogue-explainer-style`（對談圖解風） | `style-base: [motion-explainer-style]`＋`style-refs: [teach-style]`（只借 UI 律 Lend；CFG／片長閘不生效） |
| 純旁白就夠的講解片（AI 判 `depth=visual`，或點名「動態圖解風」） | `motion-explainer-style` | `style-refs: [teach-style]` |
| 教學：`explainer`、`lecture` | `teach-style`（＝mece＋truth） | `style-refs: [epic-style]`（只借能量、對比，不受史詩閘約束） |
| 心靈科學教學片（`channel=mind-science`／`variant=mind`）、故事＋教學混合片（如〈夢鴿同行線〉） | `teach-style` | `style-refs: [epic-style]`＋**Craft 子集自動加載**（畫面要動、冷開場、關鍵處 AI 影片；不套 EpicGate、不改主風格）；解析器＝`scripts/style_bind.py` |
| 八字／命理題材（tags 含 `八字`／`bazi`／`命理`／`fate`／`命運`） | 依上列判定 | 另加 `style-refs: [fate-style]`（八字命運能量法則：接近 truth、上下限、知命再造命、四象限）；`style_bind.py` 自動加載 |
| 個人頻道：使用者層 `creator-profile` 的 `video_channels` 或 brief 點名 | 該頻道指定的風格 | 無 |
| 零素材程式大片：`procedural`；預告、形象片、brief 明說「大片／史詩」 | `epic-style` | 無（R_7 `epic_lint` 閘照跑） |
| 其餘 | AutoPick：AI 依 brief 的終點判（要史詩感→epic、要豁然開朗→teach），判不出＝$\varnothing$（engine 預設） | — |

- **AtomStyleAskLaw**：AI 大腦講解片（`explainer`／`lecture`／`blog`，未點名風格、非故事混合）開拍前，AI 自己從三類挑一類，結果以 `--style` 帶入：

  | 依序問 | `depth` | 風格 |
  |---|---|---|
  | ⓪ 有 2 張以上架構圖／流程圖？（先問；圖數帶 `diagrams=N`） | 不必判 | 教學動態風 `dialogue-explainer-style`；純旁白稿（`visual`）才用 `motion-explainer-style` |
  | ① 只講一個想法，幾分鐘講得完？ | `idea` | 教學風 `teach-style` |
  | ② 複雜、學術、大理論、大思想，觀眾會卡住、會反駁？ | `theory` | 教學動態風＝對談圖解風 `dialogue-explainer-style` |
  | ③ 剩下的：重點在看懂結構、流程、數據，沒有要辯的觀念？ | `visual` | 動態風＝動態圖解風 `motion-explainer-style` |

  blog 文章不問 ①（文章必是長文）；講稿已定稿時跟著稿走（兩人對白稿＝`theory`、純旁白稿＝`visual`），②③ 拿不定時用 `theory`（blog 預設）。AI 判完在 FUG 寫一行「風格＋理由」就**直接照做，不停下來等使用者回**；使用者反對才改，改後同片以使用者選的為準。判定＝`style_bind.py variant=explainer channel=ai-brain depth=theory`（`depth` 照上表換；三個參數缺一就拿不到建議）→ `advice.apply=true` 就採用 `advice.style`，理由抄 `advice.why`。命理題材三類都加 `+fate-style`，例 `--style dialogue-explainer-style+fate-style`（`--style` 會略過預設綁定，不寫就漏掉命理條文）。
- `--style` 語法：`--style A`（只換主風格，組合照 A 的 frontmatter）、`--style A+B[+C]`（A 主、其餘臨時參考）、`--style none`（不套）。
- 判定寫進 `first-gate.md` 閘頂一行「風格：{主}＋{base/refs}（理由：DefaultBind｜AutoPick｜--style）」，使用者可改。
$$\text{Engine}\;\text{只做}：\text{Read}(P\cup B\cup R\;\texttt{SKILL.md})\to\text{依序執行}\;PreGates\to Script\to Look\to Review；\;\text{engine 內}\neg\text{寫死任何一種風格的條文（敘事、終點、口徑或 look 一律搬進對應 \{x\}-style；video-*／image-* 皆同）}$$
## 5. MixLaw（風格可混用）
$$\text{Mix}=\underbrace{P}_{\text{主風格，唯一}}+\underbrace{B}_{\texttt{style-base}\;(\text{綁定})}+\underbrace{R}_{\texttt{style-refs}\;(\text{參考})}；\;\text{生效}=PreGates(P)+\{Script,Look,Review\}(P\cup B)\;\oplus\;\text{Lend}(R)$$

| 規則 | 內容 |
|---|---|
| 主風格唯一 | 終點、講稿變體、片尾 OutroBlock、PreGates 只聽主風格 P |
| base＝綁定 | B 的條文與 Review 全部生效、算阻擋列（例：story-style 的 base epic-style，E1–E14 都要過） |
| refs＝參考 | R 只借 Lend 段列出的項目；R 的閘（如 epic 的 EpicGate）不生效；R 的列只當優化點，不擋片 |
| 衝突 | P ≻ B ≻ R；同層衝突以後寫者為準並在 `first-gate.md` 記一行 |
| 深度 | base 不再遞迴展開 base（一層）；禁循環 |
| 新組合 | 臨時組合用 `--style A+B`；同一組合過 QG8 ≥ 2 支 → 寫進 A 的 frontmatter（§8） |

## 6. SwapLaw（可替換）
$$\text{換風格}=\text{新增}\;\{x\}\texttt{-style}\;\vee\;\texttt{--style}\;\text{指定}；\;\neg\text{Edit}(\texttt{video-*},\texttt{image-*})$$
## 7. AuditLaw
$$\forall\,\{x\}\texttt{-style}:\;\texttt{/style-audit \{x\}-style [產物]}\to\{\text{結構檢}（\text{六段齊}）,\;\text{產物檢}（Review\;\text{表逐列判}）\}\to\text{不符}\Rightarrow\text{回原風格 skill 迭代}$$
## 8. 演化

- `iteration: eternal`：使用者否決同一條 ≥ 3 次 → 改該風格 skill 本文（比照 templates-contract DriftLaw），不在單片硬改。
- 新風格門檻：已用同一套結構做出 ≥ 2 支過 QG8 的片，才立新 `{x}-style`（使用者點名並核可名稱與方案者可先立，第一支成片後必回頭修一輪）；之前寫在最接近的風格內「實驗」段。
- 風格 ≠ 帳本：不做 CRUD／link／sort；風格清單＝`ls .claude/skills/*-style`。

## 架構
scripts：`style_bind.py`、`tests`；references：`five-elements.formula.md`、`style-templates.md`；連線：skills-contract、templates-contract、formula-contract。
## 流程
$$\text{流程}=\text{依各律 }R_i\text{ 執行；由 skill 與 hook 消費，不單獨執行}$$
---
$$\delta(\text{styles-contract})=\text{Engine}\circ\text{Style}\circ\text{Profile}；\;\{x\}\texttt{-style}\;(\texttt{media}\;\text{前綴})\times\text{六段介面}\to\text{StyleLoad}(\text{DefaultBind}\succ\text{AutoPick})\to\text{Mix}(P+B+R)\to\texttt{style-audit}\;\text{迭代}$$
