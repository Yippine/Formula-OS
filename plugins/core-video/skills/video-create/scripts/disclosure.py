"""QG8 DisclosureLaw: disclosure.md = f(render.manifest.json, assets.ledger.json, qa/*.json) — machine-generated only.
AI must not hand-edit rows; a missing source field keeps the gate closed (exit 2).
usage: disclosure.py <video_dir>"""
import collections, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from fa_common import load_json
from manifest_media import infer, merge  # 口白／字幕／配樂機械推導（261106：不再依賴人填 manifest）

vd = pathlib.Path(sys.argv[1]).resolve()
man = load_json(vd / "render.manifest.json"); led = load_json(vd / "assets.ledger.json", {"rows": []}) or {"rows": []}
missing = [k for k in ("engine", "spec", "out") if not (man or {}).get(k)]
if missing:
    print("gate closed: manifest missing %s" % missing); sys.exit(2)
rows = [r for r in led.get("rows", []) if "rejected" not in (r.get("flags") or [])]
man = merge(dict(man), infer(vd, man.get("audio") and (vd / man["audio"])))
eng, spec = man["engine"], man["spec"]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "video-assets/scripts"))
from license_class import classify  # SSOT for class B/O/N/X (video-assets)


def cls(r):
    return classify(r.get("license_id", "UNKNOWN"))[0]


non_b = [r for r in rows if cls(r) != "B"]
non_c = [r for r in rows if cls(r) == "N"]  # 非商用預設關閉；使用者主動要求而用到時揭露表恆明示責任（i39）
heygen = sum(1 for r in rows if (r.get("provider") or "").lower() == "heygen")
livefx = eng["name"] == "livefx"  # 實拍逐幀合成（references/live-action-fx.md）：非 HTML 引擎，不算降級
deg = [r for r in rows if r.get("degraded_from")] + [{"id": "engine", "degraded_from": "hyperframes", "degrade_reason": eng["fallback"]["reason"]}] * bool((eng.get("fallback") or {}).get("used") and not livefx)
def used(r, k):
    u = r.get("used_in") or []
    return k in ([u] if isinstance(u, str) else u)


bgm = [r for r in rows if used(r, "bgm") or r.get("kind") == "bgm"]
sfx = [r for r in rows if used(r, "sfx") or r.get("kind") == "sfx"]
voice = man.get("voice") or {"mode": "off"}
gates = man.get("gates", {})
lint = load_json(vd / "qa/lint.json", {}) or {}; qa = load_json(vd / "qa/qa-report.json", {}) or {}
qg2 = load_json(vd / "qa/qg2.json", {}) or {}; qg6 = load_json(vd / "qa/qg6.json", {}) or load_json(vd / "audio/mix/qg6.json", {}) or {}   # qg6 預設輸出在 audio/mix
fr = (vd / "qa/final-review.md")  # 主線收件後由 final-review.r{N}.md 複製而來（QG7 RoundFileLaw）
rounds = sorted((vd / "qa").glob("final-review.r*.md"), key=lambda p: int(re.sub(r"\D", "", p.stem.split(".r")[-1]) or 0))
qg7 = "未執行"
if fr.exists() or rounds:
    head = (fr if fr.exists() else rounds[-1]).read_text(encoding="utf-8")[:400]
    qg7 = "PASS" if "VERDICT: PASS" in head else ("FAIL" if "VERDICT: FAIL" in head else "見 qa/final-review.md")
    qg7 += "（%d 輪）" % len(rounds) if rounds else ""
    if not fr.exists():
        qg7 += "；⚠ 主線尚未收件（只有 %s）" % rounds[-1].name
credits = vd / "out/credits.txt"
orig = [r for r in rows if not r.get("derived_from")]
n_der = len(rows) - len(orig)
origin = collections.Counter(r.get("origin", "?") for r in orig)
prov = collections.Counter(r.get("provider") or r.get("source") or "?" for r in orig if r.get("origin") == "take")
# 程式手刻場景（無素材檔，不入帳）：scenes.json assets_needed 以 "make" 開頭者
sc = (load_json(vd / "scenes.json", {}) or {}).get("scenes", [])
make_sc = [x.get("id") for x in sc if any(str(a).lower().startswith("make") for a in (x.get("assets_needed") or []))]
# 本機模型（非生成式工具，如深度分層）：帳上 flags "model:<name>@<license>"
gen_models = sorted({(r.get("gen") or {}).get("model") for r in rows if (r.get("gen") or {}).get("model")})
gen_low = [m.lower() for m in gen_models]
models = sorted({f.split(":", 1)[1] for r in rows for f in (r.get("flags") or []) if f.startswith("model:")
                 and not any(f.split(":", 1)[1].split("@")[0].lower() in gm for gm in gen_low)})
qg2_tool = qg2.get("tool_path") or ""
qg2_local = bool(qg2_tool) and not qg2_tool.endswith("/skills/video-assets/scripts/qg2.py")


def g(name, rep):
    if not rep:
        gv = gates.get(name)   # 報告檔缺時退回 manifest gates（qg2／qg6 執行時已寫回）
        if gv in ("pass", "fail"):
            return "%s %s" % (name, gv.upper())
        return "%s 未執行" % name
    p = rep.get("pass")
    return "%s %s" % (name, "PASS" if p else "FAIL")


fmt = lambda c: "、".join("%s %d" % (k, v) for k, v in c.items()) or "無"
mb = eng.get("motion_blur") or {}
eng_row = ("實拍逐幀合成 livefx（%s）" % eng["version"] if livefx else "HyperFrames %s（GPU：%s）" % (eng["version"], eng["gpu_mode"]) if eng["name"] == "hyperframes"
           else ("⚠ 已降級：Playwright 後備（%s）；原因：%s" % (eng["version"], eng["fallback"]["reason"][:160]) if eng["fallback"]["used"]
                 else "Playwright（%s，動態模糊 %d 子幀；HF 無子幀 API，刻意非降級）" % (eng["version"], mb["samples"]) if mb.get("samples", 1) > 1
                 else "Playwright（%s，--engine playwright 指定）" % eng["version"]))
if eng.get("splices"):
    eng_row += "；單幕回寫 %d 次（%s）" % (len(eng["splices"]), "、".join(",".join(x["ids"]) for x in eng["splices"][-4:]))
lines = [
    "🎬 成片驗收：%s   %s（%.1fs · %d×%d · %dfps）" % (vd.name, man["out"], spec["dur_s"], spec["w"], spec["h"], spec["fps"]), "",
    "| 項目 | 本次 |", "|---|---|",
    "| 渲染引擎 | %s |" % eng_row,
    "| 是否使用 HyperFrames | 引擎：%s；GSAP：未使用（frame-source 時鐘）；HeyGen 素材：%s |" % ("是" if eng["name"] == "hyperframes" else "否", ("使用 %d 件" % heygen) if heygen else "未啟用（預設）"),
    "| 授權基準 | %s |" % ("全部符合「免費∧開源∧可商用∧可二次開發」" if not non_b else "⚠ 非基準 %d 件：%s" % (len(non_b), "、".join("%s(%s)" % (r.get("id"), r.get("license_id")) for r in non_b[:6]))),
    *(["| ⚠ 非商用授權 | %d 件：%s；**此素材／模型禁止商用，責任由使用者承擔**（使用者主動要求） |" % (len(non_c), "、".join("%s(%s)" % (r.get("id"), r.get("license_id")) for r in non_c[:6]))] if non_c else []),
    "| 素材來源 | 原始 %d 件%s：%s；公開取用來源：%s%s |" % (len(orig), "（另衍生 %d 件：裁切／調色／分層，授權繼承原圖）" % n_der if n_der else "", fmt(collections.Counter({"user": origin.get("user", 0), "程式自製": origin.get("make", 0), "公開取用": origin.get("take", 0), "本機生成": origin.get("gen", 0)})), fmt(prov), "；程式手刻場景 %d 幕（%s）" % (len(make_sc), "、".join(make_sc)) if make_sc else ""),
    "| 是否降級 | %s |" % ("否" if not deg else "是，%d 件：%s" % (len(deg), "；".join("%s %s→（%s）" % (d.get("id"), d.get("degraded_from"), d.get("degrade_reason")) for d in deg[:5]))),
    "| 口白 | %s |" % ({"off": "無"}.get(voice.get("mode"), "%s（%s%s）" % (voice.get("engine"), voice.get("license_id"), "；微軟線上朗讀服務合成" if "edge" in str(voice.get("license_id", "")).lower() else ""))),
    "| 配樂 | %s |" % ("；".join("%s — %s（%s，%s%s）" % (r.get("title") or r.get("id"), r.get("creator"), r.get("source"), r.get("license_id"), "，需署名" if "attribution_required" in (r.get("flags") or []) else "") for r in bgm) or ("原片音軌（%s）" % man["audio"] if man.get("audio") and livefx else "無")),
    "| 音效 | %s |" % ("%d 件（%s）" % (len(sfx), fmt(collections.Counter(r.get("license_id") for r in sfx))) if sfx else "無"),
    "| 字幕 | %s |" % man.get("subtitle", "off"),
    "| AI 生成成分 | %s；生成式素材 %d 件%s%s%s |" % ("畫面：原片實拍＋Claude 撰寫之特效／剪輯合成程式" if livefx else "畫面程式碼：Claude 撰寫（FOS Scene Protocol）", origin.get("gen", 0),
        "（生成模型：%s）" % "、".join(gen_models) if gen_models else "",
        "；AI 語音：%s" % voice.get("engine") if voice.get("mode") == "tts" else "",
        "；本機模型（非生成式，用於影像處理）：%s" % "、".join(models) if models else ""),
    "| 授權閘 | %s%s；署名清單：%s |" % (g("QG2", qg2), "（⚠ 以本機副本 %s 執行）" % qg2_tool if qg2_local else "", "out/credits.txt" if credits.exists() else "無需署名" if not any("attribution_required" in (r.get("flags") or []) for r in rows) else "⚠ 缺 credits.txt"),
    "| 自動閘 | %s（錯 %s／警 %s） · %s · %s · QG7 獨立終檢 %s |" % (g("QG3", lint), lint.get("errors", "-"), lint.get("warnings", "-"), g("QG5", qa), g("QG6", qg6), qg7),
    "| 響度 | %s |" % ("I %.1f LUFS · TP %.1f dBTP · LRA %.1f LU" % (qa["loudness"]["I"], qa["loudness"]["TP"], qa["loudness"]["LRA"]) if qa.get("loudness") else "未量測"),
    "| 渲染牆鐘 | %.1fs（片長 %.1fs，比值 %.2f×）%s |" % (eng["wall_s"], spec["dur_s"], eng["wall_s"] / spec["dur_s"], "；⚠ >4× 可考慮取得顯卡權限" if eng["wall_s"] > 4 * spec["dur_s"] else ""),
    "| 平台 AI 標示建議 | 畫面由 AI 撰寫程式生成：上架時建議勾選平台「AI 生成／修改內容」標示（條款待 i14 核） |",
    "| 需要你親自判斷（AI 聽不到） | 配樂氣質是否合片、卡點是否舒服、整體節奏 |",
]
(vd / "disclosure.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
