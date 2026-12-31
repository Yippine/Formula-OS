---
persona: fos
---

# PreRenderAuditLaw：渲前完整預檢＋audit 通過才入渲染佇列

> ∵ 渲完才被 `audit_all` 擋或才在 outro_cues 失敗，每次白渲約 13 分；案例見 `resources/ledgers/cases.ndjson`。

## 記號

$V$＝版本目錄 `vN/`；$G$＝`audit_all.py` 的閘集（`GATES`）；$G_{pre}$＝只靠講稿／spec／配音／組片資料（`comp/data/*.js`、`work/build.json`）就能判的閘與子碼；$G_{post}$＝看得到成片／混音才能判者；$Q$＝渲染佇列（任何鏈的 queue 檔、runner、看守）；$\sigma_{pre}$＝`V/work/prerender-stamp.json`（渲前戳記；不取代上傳閘用的 `audit-stamp.json`）。

## 律

$$\text{PR1（入口）}:\;V \in Q \Leftarrow \text{precheck}(V)\wedge\text{ASR}(V)\wedge\text{build}(V)\wedge\text{audit\_all}_{pre}(V)=\text{PASS}；\;\text{不過}\Rightarrow V\notin Q\;\wedge\;\text{拒絕原因寫 log}；\;\text{手動 append 佇列檔繞過入佇列腳本}=\text{違規（runner 取片時再驗並擋回擱置）}$$
$$\text{PR2（後盾）}:\;\text{run\_v6.sh}:\;\text{build}\to\text{audit\_all --prerender}\to\text{混音}\to\text{render}；\;\text{不過 exit 7}，\text{理由}\to V/\text{work/precheck.fail}$$
$$\text{PR3（分側）}:\;G_{pre}=G\setminus G_{post}；\;\forall g\in G_{pre}:\;g\;\text{必在渲前判}，\text{不准留到渲後才第一次判}$$
$$\text{PR4（意見帳）}:\;\exists\,r\in\text{review-notes}:\;r.\text{status}=\text{open}\;\vee\;\text{F0 未登帳}\Rightarrow\text{渲前擋}（\text{帶著 F1 待修、ASR／NameReading／K2–K9 不過者不得排渲，「渲完再看」違規}）；\;r.\text{status}=\text{fixed}\Rightarrow\text{渲前放行（待新版驗證）}$$
$$\text{PR5（渲後只留成片閘）}:\;G_{post}=\{\text{BedAudible},\;\text{K1 渲染時間},\;\text{SubCoverage},\;\text{SR5},\;\text{F2},\;\text{F3}_{\text{渲染產物}},\;\text{post\_render(qg2·lint·qa·qg6·disclosure)},\;\text{抽幀}\}$$
$$\text{PR6（等驗≠失敗）}:\;\text{渲後 audit 只剩 Feedback F2}\Rightarrow\text{AWAIT\_VERIFY}（\text{成片保留，verify 後 --upload-only}），\text{不記 ONE\_FAIL、不重渲（記成失敗並重渲＝違規）}$$

SubCoverage 與 SR5 只在缺 `design/outro.cues.json`（或舊於字幕 clauses）時才留渲後；佇列入口會先產 outro cues，故一般在渲前就判。

## 渲前／渲後分側表

| 閘 | 渲前（`--prerender`） | 渲後 | 判定依據 |
|---|---|---|---|
| Complete（C1–C5） | ✅（C5 片長取組片 `comp/page.meta.json` 秒數） | 同 | 講稿／clauses／組片 |
| Pool／Source／Barrier／Depth／Recall／Stance／Route／Card／Persona；Bilingual／Pace／NameReading；Hook／Ui／StoryRoom SR1–SR4 | ✅ | 同 | 講稿／來源池／帳本；clauses／配音／speech-stats；spec／組片資料 |
| StoryRoom SR5 | ✅（有新 outro cues 時） | 補判 | `design/outro.cues.json` |
| Integrity Cast | ✅ | 同 | `comp/data/cast.js` |
| Integrity K2–K9（KitContentGate） | ✅（`--only content`，K5 視為已定格） | 併入 KitRuleGate | room／spec／timeline.js |
| Integrity SubCoverage | ✅（有新 outro cues 時） | 補判 | word-timeline＋clauses＋outro cues |
| Integrity K1（渲染時間早於 kit 規則） | — | ✅ | 成片時間 |
| Integrity BedAudible | — | ✅ | 成片音軌 |
| Feedback F0／F1 | ✅ 擋 | ✅ 擋 | review-notes.json |
| Feedback F2 | 放行 | ✅（AWAIT_VERIFY） | 要新版成片當證據 |
| Feedback F3 | 只驗非渲染產物路徑 | ✅ 全驗 | regress path |
| ASR 回聽（asr_gate）／Pace·Bilingual·Card 預檢（precheck_v6） | ✅ | — | 配音 |
| K8 卡片停留（k8_dry 自動修補） | ✅ | — | build_v6 |
| post_render（qg2·lint·qa·qg6·disclosure） | — | ✅ | 成片／混音 |

## 執行

$$\text{入口}:\;\text{`audit_all.py --prerender <vN>`（不寫 audit-stamp}；\;\text{完整跑寫 `work/prerender-stamp.json`，末行 `PRERENDER_PASS`／`PRERENDER_FAIL 片：閘 理由`）}$$
$$\text{kit}:\;\text{`run_v6.sh` 自動在 build 後跑（`V6_PRE_AUDIT=0` 略過須回報}；\;\text{`V6_MIX=preview` 自動略過）}；\;\text{`V6_PRECHECK_ONLY=1` ＝預檢＋ASR＋build＋渲前 audit 即止，供佇列入口}$$
$$\text{鏈}:\;\text{入佇列一律經鏈的入佇列腳本（預檢不過寫擱置檔＋原因、不入佇列）}；\;\text{runner 取片時再驗一次（防手動 append 繞過）}$$
$$\text{新閘}:\;\text{註冊進 `GATES` 時同輪判定渲前可否：可者不需動（預設同指令渲前也跑）}；\;\text{只能渲後者在 `PRERENDER_ARGV` 給渲前版或寫入本表 $G_{post}$}$$
