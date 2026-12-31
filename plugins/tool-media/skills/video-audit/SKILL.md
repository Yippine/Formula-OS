---
name: video-audit
description: "影片發布前把關：ProfileLoad → 軌別檢查表（micro/short/long）＋通用閘（敏感複檢/字幕/視覺律/CTA/metadata）→ audit-report + pass/fail。教你怎麼寫的歸 video-plan，判你能不能發的歸本 skill。"
argument-hint: "[video-slug|path] [--track micro|short|long] [--fix]"
layer: 1
user-invocable: true
blocked-by: []
blocks: []
references: [videos-contract, ai-core-contract, references/complete-gate.formula.md, videos-contract/references/source-law.formula.md, videos-contract/references/bilingual-layout-law.formula.md]
related: [video-plan, video-create, video-package, video-update, video-sort]
type: audit
context-cost: medium
scope: tool
---

# Video Audit

## 定義

發布前把關（規劃導引歸 video-plan）：影片製作目錄 → 軌別檢查表＋通用閘 → `audit-report.md` ＋ PASS／FAIL verdict（只判與派，不親寫稿）。

$$\text{VideoAudit} = \text{TargetResolve} \to \text{ProfileLoad} \to \text{TrackGate} \to \text{CommonGate} \to \text{AuditAll} \to \text{ReportWrite} \to \text{Verdict}$$

## 規則

$$R_1:\;\text{本 skill 內不生成／改寫分鏡或逐字稿（歸 video-plan）}；\;\text{∵ 判與寫分離才不自審自過｜執 自律}$$
$$R_2:\;\text{PASS 只驗結構性可檢項，不摻主觀內容品質評分（歸 user 與留存數據）；CompleteGate 真理三判準只驗有宣告、有唸出、有證據行，人工核定寫進 report 不改 verdict}；\;\text{∵ verdict 須機械可重現｜執 各 gate 腳本}$$
$$R_3:\;\text{無 Profile 時不得靜默套用預設（必須提示一次）}；\;\text{∵ 審核基準 SSOT 缺席須讓使用者知情｜執 自律}$$
$$R_4:\;\text{渲前可判的閘（PreRenderAuditLaw 分側表 }G_{pre}\text{）不留到渲後才第一次判；預檢不過的片不排進渲染佇列}；\;\text{∵ 渲染成本高｜執 }\texttt{audit\_all.py --prerender}$$

## 架構

`scripts/audit_all.py` 編排各閘、`scripts/facets.py` 五面向、`references/*.formula.md` 與 `references/audit-all-laws.md`（Step 4.5 附屬律全文）；讀 `creator-profile.md`，輸出 `audit-report.md`、`work/audit-stamp.json`。

## 流程

## Step 1: TargetResolve

- slug｜製作目錄 → `video_paths.py resolve`（`videos-contract/scripts`）→ Read md＋`work/storyboard.md`＋存在的 work/ 成品與字幕檔；路徑 → 直接讀取；無 args → video-sort 列出 status ∈ {rough-cut, dubbed, packaged} → 使用者選擇
- Track＝`--track`，未給取 md.track

## Step 2: ProfileLoad

`.ai-core/personas/ray/ledgers/creator-profile.md` 存在 → 載入（審核基準 SSOT）；不存在 → skill 內建預設值，並提示「未設定 creator-profile，採通用基準」。

## Step 3: TrackGate（軌別檢查表）

| 軌 | 項 | 過 | Profile 欄 |
|---|---|---|---|
| micro／short | OpeningLaw | 第 1 秒畫面即結果（無 logo／自我介紹）；第 3 秒懸念成立 | opening_discipline |
| micro／short | DurationLaw | micro 目標 15-40s；short ≤ 60s 硬上限 | track_defaults |
| micro／short | FlowLaw | 結尾導流指向明確（指定長片） | cta_conventions |
| micro／short | GapLaw | 刻意資訊缺口存在（釣鉤不自我完結） | |
| long | HookLaw | 開頭 30s 內痛點／情境成立，非架構圖開場 | teaching_pattern |
| long | DurationLaw | 依片種：teach-style 原子教學片＝AtomLengthLaw（CompleteGate C5 判）；其他講述型 8-15min（甜蜜點 10min）；電影短片／歌詞 MV 等依 video-create types.yaml 宣告 | |
| long | RevealLaw | 逐步揭露：首幀無完整架構圖；資訊逐項出現 | |
| long | CTALaw | 集尾下集鉤＋repo star | cta_conventions |

## Step 4: CommonGate（全軌通用）

| 項（人判） | 過 | Profile 欄 |
|---|---|---|
| SensitivityRecheck | plan 後人工改稿防漏：無客戶名／人名／標案／內部代號 | forbidden |
| SubtitleLaw | bilingual 軌完整、burned-in 首字即現、術語中英並排、不做整句雙語 | terminology, language_strategy |
| VisualLaw | 影片內文無高密度靜圖（image 2.0 僅縮圖／結尾總覽／社群） | visual_rules |
| AudienceLaw | 服務 A 型受眾、無 B 型泛用軌漂移 | audience |
| MetadataLaw | 標題（hook 3 選 1 已定）／縮圖／platforms 欄齊備 | |

腳本閘的參數為 `{製作目錄|vN}`，另註者除外；判準全文在 SSOT：

| 閘 | 腳本 | 過 | SSOT |
|---|---|---|---|
| DepthLaw（教學片） | `teach-style/scripts/depth_engine.py {講稿}` | verdict ≠ 過薄（片長·機制層原來如此·演化鏈 D8，量化可檢非主觀） | 腳本 |
| OutroSigLaw | `scripts/outro_sig_gate.py <製作目錄> --channel CH` | 結尾語逐字＝Profile 頻道簽名；下一步卡＋收尾卡有版權聲明（`#copyright`，中英對照） | 本表下註 |
| CompleteGate（教學片） | `scripts/complete_gate.py` | C1–C5：主題卡·真理三判準·深度·語速·片長；FAIL 附慢因與過長分診 | `references/complete-gate.formula.md` |
| PoolGate | `scripts/pool_gate.py` | P1–P4：來源池·要點全交代·無憑空事實·口播量 | `references/pool-gate.formula.md` |
| SourceGate | `scripts/source_gate.py` | `publish/sources.md` 有說明欄複製區＋查證表；主來源 L1／L2（L3 註最高可得；L4／L5 只作輔助）；講稿事實行全覆蓋；無待查／錯誤；主來源 URL 全進複製區；查日 ≤ 30 天（警告）；查出說錯 → FixNow 當輪改講稿、重渲另派 | `videos-contract/references/source-law.formula.md` |
| RecallLaw | `videos-contract/scripts/video_recall.py check design/script.md` | 口說回顧 ≤ 1 處·≤ 2 行·≤ 片長 5%；引用片在帳本已 published 且有 url（發布前重驗排程中者）；同水道連 3 部 ≤ 2、同片 5 部內口說 ≤ 1；無未登記的回顧句 | videos-contract RecallLaw |
| BarrierGate（教學片） | `scripts/barrier_gate.py` | 講稿 `## 前備鋪陳` 每個概念 ∈ {觀眾基準, 已發片（序號在前）, 本片講解（行號，≤ 3 行；超過＝先拍前備片）, 入口預告（T-x 已入帳＋預告句）}；帳本本片 prereqs 全進表；入口片 `## 架構節點` 每節點已入帳 | `videos-contract/references/no-barrier-law.formula.md` |
| CardGate（全部教學片） | `cc_card.py check {卡}`＋`cc_card.py match {卡} {講稿}` | 講稿 frontmatter `concept_card:` 指向的概念卡欄位 v2 齊；M1 有演化鏈·M2 誕生年份唸出·M3 前身一致·M4 接手一致 | `note-concept-card/references/concept-card.formula.md` |
| ReviewPackGate | `scripts/review_pack_gate.py check {review-* 或製作目錄} [--require]` | 審閱包與審閱規則全碼（含 lesson_gate.py LG1–LG3）；審片帳寫入＝`review_lessons.py` | `references/review-pack-gate.formula.md` |
| BilingualGate | `scripts/bilingual_gate.py` | L1 字幕不以標點開頭·L2 每語一行（實測寬 ≤ 1240 px，超界碼 SUB-OVERFLOW）·L3／L3b 人聲語言在上（json order＋srt 首行）·L4 片尾小卡／標語／版權依人聲語言、標語中英逐句亮·N1 無 forbid_terms（署名只用頻道名）·Q1 pits＝3（1 須 pits_core）·Q2 next-questions.md 展開 ≥ 5·Q3 UU 收尾句非套句且跨片相似 < 0.8 | `videos-contract/references/bilingual-layout-law.formula.md` |

OutroSigLaw FAIL：講稿／字幕／收尾卡出現舊版標語，或缺版權聲明；他頻道標語殘留、區塊與 tagline_lines 不符 → `OUTRO_SIG_STALE`。檢法：`grep -E '靈魂|內在' design/script*.md subs/*.srt out/*-html/config.js`。

## Step 4.5: AuditAll（總 audit 入口）

$$\texttt{scripts/audit\_all.py \{製作目錄…\}}\to\text{各閘（SSOT 不變，只編排；清單＝GateList）}\to\text{❌ 列}\to\text{依 route 串修補 skill}\to\text{重跑}\circlearrowleft\text{直到全 ✅}$$

都用本入口，不逐閘手跑（R4）。附屬律全文（閘清單、降級、豁免、戳記與上傳閘、渲前預檢、各單閘判準；鏈 log 必帶報告末行 `AUDIT_FAIL 片：閘 原因`；新閘先全庫乾跑）→ `references/audit-all-laws.md`。

## Step 5: ReportWrite

寫入 `{Target}/audit-report.md`：逐項 ✅/❌/⚠ + 命中證據（時間碼/分鏡段）+ 修正建議。`--fix` → 對可機修項（metadata 欄位、字幕格式）直接修正並標注。

## Step 6: Verdict

```
🔍 Video audit: {slug}  Track: {track}  Profile: {loaded | 內建預設}

TrackGate:  {n}/{N} pass    CommonGate: {m}/{M} pass
Verdict:    PASS → 可發布（video-package/publish） | FAIL → 列 ❌ 項，修正後重跑
```

$$\delta(\text{video-audit}) = \text{Step}_{1..6}：\text{Target}\to\text{Profile}(\text{缺}\to\text{預設＋提示})\to\text{TrackGate}\to\text{CommonGate}\to\text{AuditAll}\circlearrowleft\to\texttt{audit-report.md}(\texttt{--fix}\to\text{機修項})\to\{\text{PASS},\text{FAIL}\}$$
