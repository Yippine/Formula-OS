---
persona: fos
---

# IntegrityGate：成品完整性閘

> ∵ cast 空殼（`{"img":{},"card":{}}`）與聽不到的配樂都曾讓 QG 全 pass；案例見 `resources/ledgers/cases.ndjson`。K1–K11 見 `references/audit-all-laws.md` §4。

$$\text{IntegrityGate}=\text{CastGate}\wedge\text{SubCoverageGate}\wedge\text{BedAudibleGate}；\;\text{任一 FAIL}\Rightarrow\neg\text{上傳 Drive}$$

| 閘 | 判定 | 輸入 |
|---|---|---|
| CastGate | `cast.js` img／card 皆空＝空殼 FAIL；host、pet 各需中英介紹卡＋至少一張素材；有 `bg: sofa` 幕需 `{role}-sit*` | `comp/data/cast.js`、`design/spec.py` |
| SubCoverageGate | 人聲字詞中點不在任何字幕 cue（±0.15 s）內，連續 > 0.5 s＝FAIL；有人聲但 word-timeline 為 `[]`＝FAIL「字時間軸為空」（不再 SKIP；修法＝`align_en.py`，中文逐字對時）；正片 clauses、下一步卡與收尾卡 `outro.cues.json` 都算覆蓋 | `audio/voice/word-timeline.json`、`subs/*.clauses.json`、`design/outro.cues.json` |
| BedAudibleGate | 人聲停頓 ≥ 0.6 s 處 RMS 中位 ≥ 人聲中位 −12 dB；停頓處 < −50 dBFS＝無 bed 軌 FAIL；字時間軸為空改用 `audio/mix/loudness.json` 的 `voice_active_s` 反推停頓窗。CleanPauseLaw：停頓窗扣掉 `voice_active_s` 人聲活動窗（∵ 字尾常早於實際音訊 0.2–0.4 s，原窗含人聲尾巴＝量測污染；扣完為空退回原口徑）。混音階段 `mix.py` 以同口徑預檢（餘裕 < 2 dB 自動 `--bed-ride 6` → 仍不足再於真停頓窗逐窗補差額至 +3 dB、上限 +10 dB、說話時段不動 → 仍不足 exit 4）| `out/*.mp4`（最新） |

$$\text{機制}:\;\text{`scripts/integrity_gate.py DIR [--only cast,sub,bed]`}；\;\text{`audit_all.py` 閘名 `Integrity`}；\;\text{缺輸入＝SKIP 不擋}；\;\text{前移：kit `build_v6.py` 讀 cast 後同一套 CastGate 直接中止（不產空殼片），`cast.md` 一律由 `cast.template.md` 複製}$$
$$\text{修補 route}:\;\text{CastGate→重抄 cast 樣板重組片}；\;\text{SubCoverage→重跑 `clause_cues`／`outro_cues`}；\;\text{BedAudible→`mix_v6 --bed` 調高（片長改過要重檢 bed 高潮對位）}$$
