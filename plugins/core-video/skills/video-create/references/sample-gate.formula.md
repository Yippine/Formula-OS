---
persona: fos
title: SampleGate（先出樣片律 SampleFirstLaw）
law: SampleFirstLaw ⊃ SampleForm ⊃ SampleVerdict ⊃ SampleExempt
source: video-create/resources/ledgers/cases.ndjson（law＝SampleFirstLaw）
impl: video-create/scripts/sample_verdict.py（唯一判定處：check＋coverage；render.py full 進場呼叫，exit 6）
---

# SampleGate（先出樣片律）

> 原話與出處見 `video-create/resources/ledgers/cases.ndjson`（law＝SampleFirstLaw）；同段回饋見 `motion-explainer-style/resources/ledgers/cases.ndjson`。
> 名詞：本檔的「樣片」＝**某一部新片在整支正式渲染前，交使用者審的代表性片段**；不是 drive-upload／video_slate 裡「帳本查無、放實驗頻道」的實驗樣片（ExperimentKindLaw），兩者無關。

## 定義

$$\text{SampleFirstLaw}:\;\forall\,v\in\text{video-create 全片種的新片}:\;\text{Render}_{full}(v)\Leftarrow\text{SampleVerdict}(v)\in\{approved,waived\}\;\vee\;\text{SampleExempt}(v)$$

$$\text{SampleGate}=\underbrace{\text{SampleForm}}_{\text{樣片長怎樣（全片縮影）}}\to\underbrace{\text{使用者審}}_{\text{停等}}\to\underbrace{\text{SampleVerdict}}_{\texttt{design/sample-verdict.json}}\xrightarrow{\texttt{render.py full}}\text{整支正式渲染}$$

## 規則

$$R_1:\;\text{SampleForm（樣片內容形式，唯一替換點）}:\text{樣片}=\underbrace{\text{可代表全片怎麼演的短片段}}_{\text{同引擎、同畫質、含配樂與音效}}+\underbrace{\text{全鏡定格表}}_{\texttt{render.py stills auto}\to\texttt{qa/contact-stills.jpg}}；\;\text{片段}=\text{全片縮影（開場定場＋第 1 段實速講解＋其餘每段 1 個關鍵鏡＋收尾），長度由開發端依片長決議（不固定）}；∵\;\text{樣片要看得出整支怎麼演，不是只看前 1/10；縮影鏡頭用正式畫質做、整支直接沿用不白做}；\;\text{執行者}=\text{開發端（Opus）}$$

| 欄 | 暫定值 | 狀態 |
|---|---|---|
| 片段 | 全片縮影：開場定場（explainer＝全貌地圖）→第 1 段實速講解一小段→其餘每段 1 個關鍵鏡（WOW 或記憶錨，帶該鏡旁白句）→收尾；段間用連續轉場串起；`render.py full <vd> --sample [--only ids]`；缺段由 R4 涵蓋閘機械擋 | 已定 |
| 片段長度 | 不固定，由開發端依片長與段數決議；參考：長片（≥ 3 分）約 60–75 s、短片（< 60 s）＝開頭約 10 s 實速＋WOW 鏡 | 已定 |
| 全鏡定格表 | 全片每鏡一格，標鏡號、旁白句、演出、要秀的實物；`render.py stills <vd> auto` 出格後拼表 | 已定 |
| 聲音 | 樣片含配樂墊底與音效（motion-explainer-style R8 SoundLaw；其他風格照其聲音律） | 已定 |
| 交付 | 傳閱版 ≤ 25 MB＋母版（DeliverLaw），路徑逐行回報 | 已定（既有律） |
| 各片種代表段 | explainer＝地圖定場＋第 1 區＋每段關鍵鏡（對談圖解風＝客廳開場＋地圖，且客廳、圖解、互切都要出現）；hype＝開頭＋第一個 drop；cinematic／procedural＝冷開場＋每幕關鍵鏡＋高潮；footage-fx＝開頭＋最炸裂一段；Shorts＝開頭約 10 s＋WOW | 已定（全片種適用） |

$$R_2:\;\text{SampleVerdict}:\texttt{design/sample-verdict.json}=\{verdict\in\{approved,rejected,waived\},\,at,\,src=\{acs\}/\{turn\},\,quote,\,sample?\}；\;\text{只由 }\texttt{sample\_verdict.py approve｜reject｜waive}\text{ 寫}，\texttt{--src}\wedge\texttt{--quote}\text{ 必填}；\;\text{AI 無使用者原話}\Rightarrow\neg\text{寫 approved}；\;waived=\text{使用者明說本片免樣片（原話入檔）}；\;rejected\Rightarrow\text{改完重出樣片再送審}；∵\;\text{核可必須可回溯到使用者原話，閘才不會被 AI 自己放行}；\;\text{執行者}=\texttt{sample\_verdict.py}$$

$$R_3:\;\text{SampleExempt（舊片不追溯）}:\text{豁免}\iff\underbrace{\text{製作目錄建立日}<\text{SINCE（2026-12-17，}\texttt{sample\_verdict.SINCE}\text{）}}_{\text{目錄名 yyMMdd 前綴}\succ\text{骨架檔最早 mtime}}\;\vee\;\underbrace{\exists\,\text{任一版 }\texttt{out/*.mp4}}_{\text{重渲既有片：修字幕、換版、單幕修}}\;\vee\;\underbrace{\text{PublishedFreezeLaw state}\in\{frozen,scheduled\}}_{\text{帳本既有紀錄：已排程／已公開}}；\;∵\;\text{每日一部準時發片}\succ\text{單片流程更新（PublishedFreezeLaw 原則）；已在產線上的片若被新閘擋下會斷檔；重渲既有片的內容使用者已看過成片}；\;\text{執行者}=\texttt{sample\_verdict.check}$$

$$R_4:\;\text{MechGate}:\underbrace{\texttt{render.py full}\;(\neg\texttt{--sample}\wedge\neg\texttt{--only})\to\texttt{sample\_verdict.check}\to\neg ok\Rightarrow\text{exit 6}}_{\text{核可閘}}；\;\underbrace{\texttt{render.py full --sample}\;[\texttt{--only}]\;[\texttt{--film}]\to\texttt{sample\_verdict.coverage}\to\text{Parts}(F)\setminus\text{Covered}(S)\neq\varnothing\Rightarrow\text{exit 6（列缺段＋本律出處）}；\;\texttt{approve}\text{ 前同 coverage 重算}\to\text{缺段}\vee(\text{全片有段落}\wedge\text{找不到 }\texttt{work/sample.manifest.json})\Rightarrow\text{拒寫 approved}}_{\text{SampleForm 涵蓋閘}}；\;F=\texttt{--film}\succ\texttt{design/sample-form.json}.film\succ\{名\}\texttt{-sample}\text{ 兄弟}\succ S；\;\text{Parts}=\texttt{design/parts.json}\succ\texttt{timeline.json}\text{ shots.part（轉場 gap 不算）}\succ\texttt{script.json}\text{ part，首段＝開場、末段＝收尾}；\;\text{Covered}=\text{motion-log scenes.part}\succ S\text{ 自己的段落}\succ\texttt{--only}\text{ 幕中點落段}\succ\text{整支 comp}\succ\texttt{sample-form.json}.parts；\;\text{無段落資料}\Rightarrow\text{只警告}；\;\text{判不出}\Rightarrow\text{擋}；\;\text{越過}=\texttt{sample\_verdict.py partial <F> --src --quote}\text{（使用者明說只看部分段落，原話入 }\texttt{design/sample-form-waiver.json}\text{）}，\text{無 AI 自放旗標}；\;\texttt{--sample}\to\texttt{work/\{slug\}.sample.mp4}（\neg\texttt{out/}，manifest＝\texttt{work/sample.manifest.json}\text{ 含 }sample\_form）；\;\texttt{--only}\neg\texttt{--sample}\text{（單幕修）兩閘都不擋}；\;\text{不走 }\texttt{render.py full}\text{ 的出片路徑（procedural }\texttt{finish.py}\text{、livefx 合成器、video-clip、剪輯類）}=\text{同律自律＋QG8 前查 }\texttt{sample\_verdict.py check}，\text{其樣片 approve 時驗不到 manifest 即被擋}\Rightarrow\text{改走 }\texttt{render.py --sample}\vee\texttt{partial}；\;\text{不另設 hook}（∵\text{ffmpeg 等旁路無法從指令判定是否在出樣片，誤擋面大；approve 是唯一必經點已兜底}）；∵\;\text{程式擋不靠自律；FUG D 區 previz 檔次之上恆有本閘（FORCED，不可在 FUG 勾掉）}$$

$$R_5:\;\text{SeriesWaive（同系列連過 3 支後免審樣片）}:\text{同一系列最近 3 支樣片皆有 }\texttt{approved}\text{（使用者看過並明說通過）}\Rightarrow\text{下一支起不送樣片審，直接做成片送審}；\;\text{同一系列}=\text{同風格且發片帳本同 }\texttt{series}\text{（無則 }\texttt{playlist\_class}\text{）}；\;\text{沒看、沒回、}waived\neq\text{通過（不套沉默即同意）}；\;\text{換系列或換風格}\vee\text{成片被退件}\Rightarrow\text{重新從 0 算、恢復審樣片}；\;\text{套用時}=\texttt{sample\_verdict.py waive}\text{，}\texttt{--quote}\text{ 用使用者核可本律的原話，回報列出所據的 3 支}；\;∵\;\text{使用者審樣片很挑，只有實際看過的通過才算風格已穩定}；\;\text{執行者}=\text{開發端自律}$$

## 架構

| 項 | 位置 |
|---|---|
| 判定與寫入 | `video-create/scripts/sample_verdict.py`（`check`／`coverage`／`approve`／`reject`／`waive`／`partial`；exit 6＝擋） |
| 機械閘 | `video-create/scripts/render.py` full 進場（PublishedFreeze → CFG → **SampleGate**；`--sample` → **SampleForm 涵蓋閘**）；`sample_verdict.py approve` 前重算涵蓋 |
| 樣片渲染 | `render.py full <vd> --sample [--only ids]`＋`render.py stills <vd> auto` |
| 紀錄 | 製作目錄（或 `vN/`）`design/sample-verdict.json`（approve 附 `sample_form`）；部分樣片豁免 `design/sample-form-waiver.json`；樣片 `work/sample.manifest.json` 的 `sample_form` |
| 測試 | `video-create/scripts/tests/test_sample_gate.py` |
| 引用 | `video-create/SKILL.md`（定義、R2 SampleFirstLaw、架構、Step 3.5）、`motion-explainer-style/SKILL.md` 流程 |

## 流程

$$\text{Compose（代表段先做到成品畫質）}\to\texttt{render.py full --sample}＋\texttt{stills auto}\to\text{交使用者（傳閱版＋定格表）}\to\text{停等}\to\begin{cases}\text{OK}&\to\underbrace{\text{涵蓋重算}}_{\text{缺段拒寫}}\to\texttt{sample\_verdict.py approve <vd> --src \{acs\}/\{turn\} --quote 原話}\to\text{Compose 全片}\to\texttt{render.py full}\\\text{意見}&\to\texttt{reject}\to\text{改}\to\text{重出樣片}\\\text{「這部免樣片」}&\to\texttt{waive}\end{cases}$$

$$\text{短片豁免}：\text{發片帳本 }format\in\{short,micro\}\Rightarrow\texttt{check}\text{ 放行（短片整支即樣片，讀否決紀錄之前判；}\texttt{videos-contract/references/ok-flow-law.formula.md}\text{）}$$
