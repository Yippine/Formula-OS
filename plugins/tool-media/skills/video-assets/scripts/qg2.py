#!/usr/bin/env python3
"""QG2 授權閘（渲染前跑；arch §7 LG0–LG13 之 QG2 掛載點：LG0/1/2/3/7/9/10/11，並含入帳側 LG4/5/6/8 複驗）。
LG14（261107 r4 S-6）：本人照一片一用，跨片同一張（t4_reuse.py 感知雜湊）＝fail，帳上 reuse_intent 聲明刻意回扣放行。

用法：qg2.py <video-dir> [--allow pexels,cc-by-sa,gsap,...] [--publish] [--comp comp] [--json-out qa/qg2.json]
exit：0 PASS／1 FAIL／2 用法錯誤。輸出 JSON 至 stdout（pass、mode、逐條 checks）。

掃描範圍：<video-dir>/<comp>/ 下 html/htm/css/js/mjs/svg（略過 vendor/、.hf/、node_modules/）。
引用抽取：src/href(link)/poster 屬性、url()、@import、fetch/import/new Image().src 與任何
以媒體副檔名結尾的字串字面量；樣板字串 `dir/${x}.png` 取靜態目錄前綴 → 該目錄下同副檔名檔全數須在帳上。
vendor/ 視為執行期依賴走 LG11（依賴名白名單），不算素材。
"""
import argparse, json, pathlib, re, sys, types
from urllib.parse import urlparse, parse_qs, unquote

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from license_class import classify, effective, parse_allow, norm, row_verdict, gen_model_verdict  # noqa: E402
from ledger import load, sha256_file  # noqa: E402

TEXT_EXT = {".html", ".htm", ".css", ".js", ".mjs", ".svg"}
MEDIA_EXT = {"png", "jpg", "jpeg", "gif", "webp", "avif", "svg", "bmp", "ico", "mp3", "wav", "ogg", "m4a", "aac",
             "flac", "mp4", "webm", "mov", "mkv", "woff", "woff2", "ttf", "otf", "eot", "lottie"}
FONT_EXT = {"woff", "woff2", "ttf", "otf", "eot"}
SKIP_DIRS = {"vendor", ".hf", "node_modules", ".git"}
IGNORE_HOSTS = {"www.w3.org", "w3.org", "www.w3c.org", "schema.org", "localhost", "127.0.0.1"}
GOOGLE_FONT_HOSTS = {"fonts.googleapis.com", "fonts.gstatic.com"}
# vendor 依賴白名單（arch §7.0 引擎／執行期）：名稱關鍵字 → (license_id, allow_key)
VENDOR_KNOWN = {
    "katex": "MIT", "anime": "MIT", "animejs": "MIT", "hyperframes": "Apache-2.0", "playwright": "Apache-2.0",
    "mathjax": "Apache-2.0", "d3": "ISC", "three": "MIT", "lottie": "MIT", "rough": "MIT", "chart": "MIT",
    "gsap": "GSAP-Standard", "edge-tts": "edge-tts",
}
# 子字串比對（小寫）。Apache-2.0：WAN 2.1／2.2（含 TI2V-5B）、lightx2v Lightning LoRA、Z-Image（Turbo）；
# Chatterbox（chatterbox-tts，MIT；voice-preset host-en/uu-en 的合成引擎，261120 i113 補列）；Real-ESRGAN BSD-3；rembg／u2net Apache-2.0。class O 服務（edge-tts）不在此列，走 gen_model_verdict 的 allow 分支。
GEN_MODEL_WHITELIST = ("qwen-image", "z-image", "zimage", "flux.1-schnell", "ace-step", "yue", "cosyvoice",
                       "breezyvoice", "gpt-sovits", "kokoro", "chatterbox", "birefnet", "make",
                       "wan2.1", "wan2.2", "wan-2.1", "wan-2.2", "wan 2.1", "wan 2.2", "lightx2v",
                       "real-esrgan", "realesrgan", "u2net", "rembg")

RE_ATTR = re.compile(r"""\b(src|poster|data-src|xlink:href)\s*=\s*(["'])(.*?)\2""", re.I | re.S)
RE_LINK = re.compile(r"""<link\b[^>]*?\bhref\s*=\s*(["'])(.*?)\1""", re.I | re.S)
RE_URL = re.compile(r"""url\(\s*(["']?)(.*?)\1\s*\)""", re.I | re.S)
RE_IMPORT = re.compile(r"""@import\s+(?:url\()?\s*(["'])(.*?)\1""", re.I)
RE_STR = re.compile(r"""(["'`])((?:(?!\1)[^\\\n]|\\.){2,300})\1""")
RE_ABS = re.compile(r"""https?://[^\s"'`)<>\\]+""", re.I)


def classify_ref(raw):
    """回 (kind, value)：kind in local|external|skip。"""
    s = raw.strip()
    if not s or s.startswith(("#", "javascript:", "mailto:", "tel:", "about:", "blob:")):
        return "skip", s
    if s.startswith("data:"):
        return "data", s[:30]
    if s.startswith("//") or re.match(r"^https?://", s, re.I):
        return "external", ("https:" + s if s.startswith("//") else s)
    return "local", s


def strip_query(s):
    return re.split(r"[?#]", s, 1)[0]


def ext_of(s):
    m = re.search(r"\.([A-Za-z0-9]{2,6})$", strip_query(s))
    return m.group(1).lower() if m else ""


def extract(text, fname):
    """回 list of (kind, ref, source) ；kind: attr|url|str。"""
    refs = []
    for m in RE_ATTR.finditer(text):
        refs.append(("attr", m.group(3), m.group(1)))
    for m in RE_LINK.finditer(text):
        refs.append(("attr", m.group(2), "link.href"))
    for m in RE_URL.finditer(text):
        refs.append(("url", m.group(2), "url()"))
    for m in RE_IMPORT.finditer(text):
        refs.append(("url", m.group(2), "@import"))
    for m in RE_STR.finditer(text):
        v = m.group(2)
        # 樣板 `${f + 1}` 內的空白不算（261106 i02 F12：幀序列樣板因此整串被略過）
        if " " in re.sub(r"\$\{[^}]*\}", "", v).strip() and not v.startswith(("http://", "https://")):
            continue
        if ext_of(v) in MEDIA_EXT or re.match(r"^https?://", v):
            refs.append(("str", v, "string"))
    return refs


def _stage_setup(a, S):
    vd = S.vd
    allow = parse_allow(a.allow)
    publish = a.publish
    mode = "publish" if publish else "draft"
    comp = vd / a.comp
    comp_top_only = not comp.is_dir()
    if comp_top_only:
        comp = vd

    checks = []

    def add(rule, status, msg, **extra):
        checks.append({"rule": rule, "status": status, "msg": msg, **extra})
    S.add = add
    S.allow = allow
    S.checks = checks
    S.comp = comp
    S.comp_top_only = comp_top_only
    S.mode = mode
    S.publish = publish


def _stage_ledger(a, S):
    vd = S.vd
    ledger = load(vd)
    rows = [r for r in ledger["rows"] if "rejected" not in (r.get("flags") or [])]
    by_path = {}
    by_sha = {}
    for r in rows:
        if r.get("path"):
            by_path[pathlib.PurePosixPath(r["path"]).as_posix()] = r
            if r["path"].startswith("/"):
                by_path[r["path"]] = r
        if r.get("sha256"):
            by_sha.setdefault(r["sha256"], r)

    def lookup(fp):
        rel = fp.resolve()
        try:
            key = rel.relative_to(vd).as_posix()
        except ValueError:
            key = str(rel)
        if key in by_path:
            return by_path[key]
        if rel.is_file():
            return by_sha.get(sha256_file(rel))
        return None
    S.lookup = lookup
    S.rows = rows


def _stage_collect(a, S):
    add, comp, comp_top_only = S.add, S.comp, S.comp_top_only
    # ---- 收集檔案 ----
    files = []
    if comp_top_only:
        files = [p for p in comp.iterdir() if p.is_file() and p.suffix.lower() in TEXT_EXT]
    else:
        for p in comp.rglob("*"):
            if p.is_file() and p.suffix.lower() in TEXT_EXT and not (set(p.relative_to(comp).parts[:-1]) & SKIP_DIRS):
                files.append(p)
    if not files:
        add("LG1", "warn", "comp 內找不到 html/css/js 頁面可掃描")
    S.files = files


def _stage_scan(a, S):
    add, comp, files, vd = S.add, S.comp, S.files, S.vd
    used = {}     # ledger row id -> row
    local_seen = {}   # abs path -> list of source
    ext_urls = {}  # url -> sources
    data_uris = 0
    unresolved = []
    for f in sorted(files):
        text = f.read_text(encoding="utf-8", errors="replace")
        for kind, ref, src in extract(text, f.name):
            k, v = classify_ref(ref)
            if k == "skip":
                continue
            if k == "data":
                data_uris += 1; continue
            if k == "external":
                if urlparse(v).hostname in IGNORE_HOSTS:
                    continue
                ext_urls.setdefault(v, []).append(f.name); continue
            # local
            clean = unquote(strip_query(v))
            if kind == "str" and "${" not in clean and ext_of(clean) not in MEDIA_EXT:
                continue
            if "${" in clean or "{{" in clean:
                prefix = re.split(r"\$\{|\{\{", clean, 1)[0]
                suffix = clean.rsplit("}", 1)[-1] if "}" in clean else ""
                ext = ext_of(suffix) or ext_of(clean)
                d = (f.parent / prefix).resolve() if prefix.endswith("/") else (f.parent / pathlib.Path(prefix).parent).resolve()
                stem_prefix = "" if prefix.endswith("/") else pathlib.Path(prefix).name
                if d.is_dir() and ext:
                    for q in sorted(d.iterdir()):
                        if q.is_file() and q.suffix.lower() == "." + ext and q.name.startswith(stem_prefix):
                            local_seen.setdefault(q, []).append(f"{f.name}:template {clean}")
                elif kind != "str":
                    unresolved.append({"ref": v, "file": f.name})
                continue
            p = (f.parent / clean).resolve() if not clean.startswith("/") else (comp / clean.lstrip("/")).resolve()
            if clean.startswith("/") and not p.exists():
                p = (vd / clean.lstrip("/")).resolve()
            if p.is_dir():
                continue
            if p.exists():
                if ext_of(clean) in MEDIA_EXT or kind in ("attr", "url"):
                    if p.suffix.lower() in TEXT_EXT and p in files:
                        continue  # 自家 css/js/html 頁，不是素材
                    local_seen.setdefault(p, []).append(f"{f.name}:{src}")
            elif kind in ("attr", "url") and ext_of(clean) in MEDIA_EXT:
                unresolved.append({"ref": v, "file": f.name})
            elif kind == "str" and ext_of(clean) in MEDIA_EXT:
                add("LG1", "warn", f"字串字面量疑似素材但檔案不存在（可能非引用）：{v}（{f.name}）")
    S.data_uris = data_uris
    S.ext_urls = ext_urls
    S.local_seen = local_seen
    S.unresolved = unresolved
    S.used = used


def _stage_lg1(a, S):
    add, comp, comp_top_only, data_uris, local_seen, lookup, unresolved, used, vd = S.add, S.comp, S.comp_top_only, S.data_uris, S.local_seen, S.lookup, S.unresolved, S.used, S.vd
    # ---- LG1 ----
    unreg = []
    for p, srcs in sorted(local_seen.items()):
        row = lookup(p)
        try:
            shown = p.relative_to(vd).as_posix()
        except ValueError:
            shown = str(p)
        if row is None:
            unreg.append({"path": shown, "refs": srcs[:3]})
        else:
            used[row["id"]] = row
            if row.get("sha256") and p.is_file() and sha256_file(p) != row["sha256"]:
                add("LG1", "fail", f"帳上 sha256 與檔案不符（檔案被改過？須重新入帳）：{shown}", row=row["id"])
    for u in unreg:
        add("LG1", "fail", f"未登記素材（沒登記不准進渲染）：{u['path']}", refs=u["refs"])
    for u in unresolved:
        add("LG1", "fail", f"引用的本地檔不存在：{u['ref']}（{u['file']}）")
    if not unreg and not unresolved:
        add("LG1", "pass", f"{len(local_seen)} 個本地素材引用全數對上帳")
    # 漏掃保險（261106 i02 F4/F12）：comp 下實體媒體檔沒有任何引用命中 → 可能是字串拼接載入，掃描看不到
    if comp.is_dir() and not comp_top_only:
        orphan = [q for q in comp.rglob("*") if q.is_file() and ext_of(q.name) in MEDIA_EXT - FONT_EXT
                  and not (set(q.relative_to(comp).parts[:-1]) & SKIP_DIRS) and q.resolve() not in local_seen]
        orphan = [q for q in orphan if lookup(q) is None]
        if orphan:
            add("LG1", "warn", f"comp 下 {len(orphan)} 個媒體檔未被掃到引用且不在帳上（字串拼接路徑掃不到；"
                f"請改 `dir/${{k}}_${{n}}.jpg` 樣板或逐檔入帳）：{[q.relative_to(comp).as_posix() for q in orphan[:5]]}")
    if data_uris:
        add("LG1", "warn", f"{data_uris} 個 data: URI 內嵌資源無法對帳，請確認來源（建議改檔案＋入帳）")


def _stage_lg9(a, S):
    add, ext_urls, rows = S.add, S.ext_urls, S.rows
    # ---- LG9 外部 URL ----
    ledger_urls = [r["source_url"] for r in rows if r.get("source_url")]
    gf_families = set()
    bad_ext = []
    for u, srcs in sorted(ext_urls.items()):
        host = urlparse(u).hostname or ""
        if host in GOOGLE_FONT_HOSTS:
            for fam in parse_qs(urlparse(u).query).get("family", []):
                for part in fam.split("|"):
                    gf_families.add(part.split(":")[0].replace("+", " "))
            continue
        if any(u == lu or u.startswith(lu.rstrip("/")) or lu.startswith(u.rstrip("/")) for lu in ledger_urls):
            continue
        bad_ext.append({"url": u, "domain": host, "files": sorted(set(srcs))})
    for b in bad_ext:
        add("LG9", "fail", f"外部請求不在白名單（非 Google Fonts／帳上無此 source_url）：{b['url']}", domain=b["domain"], files=b["files"])
    if not bad_ext:
        add("LG9", "pass", "外部請求皆在白名單" + (f"（Google Fonts: {', '.join(sorted(gf_families))}）" if gf_families else "；無外部請求"))
    if gf_families:
        add("LG8", "pass", "Google Fonts 字型（OFL／Apache）：" + ", ".join(sorted(gf_families)) + "；注意渲染期需連網，離線環境請改本地 OFL 字型檔並入帳")


def _stage_rows(a, S):
    add, allow, publish, rows, vd = S.add, S.allow, S.publish, S.rows, S.vd
    # ---- 逐列規則（全帳，略過 rejected）----
    for r in rows:
        rid, lid = r.get("id"), r.get("license_id")
        for c in row_verdict(rid, lid, allow):  # LG2／LG2N／LG0（N 類預設關閉，使用者主動要求才放行，i39）
            add(*c, row=rid)
        low = norm(lid)
        flags = r.get("flags") or []
        if "share_alike" in flags or low.startswith("cc-by-sa"):
            add("LG3", "warn", f"{rid} share_alike：整支片可能被傳染為 SA（{lid}）", row=rid)
        if ("identifiable_person" in flags or "trademark_visible" in flags) and not (r.get("consent") or "").strip():
            add("LG7", "fail" if publish else "warn", f"{rid} 可辨識人物／商標但無 consent", row=rid)
        if r.get("origin") == "gen":
            g = r.get("gen") or {}
            m = (g.get("model") or "").lower()
            if not any(w in m for w in GEN_MODEL_WHITELIST):
                add(*gen_model_verdict(rid, g.get("model"), allow), row=rid)
        prov = (r.get("provider") or "").lower()
        if prov == "heygen" or norm(lid).startswith("heygen"):
            add("LG10", "fail" if publish else "warn", f"{rid} HeyGen 素材條款未核（視同 UNKNOWN）", row=rid)
        if r.get("kind") == "font" or ext_of(r.get("path") or "") in FONT_EXT:
            if not (low.startswith("ofl") or low.startswith("apache")):
                add("LG8", "fail", f"{rid} 字型只准 OFL／Apache：{lid}", row=rid)
        if r.get("origin") != "make" and r.get("path") and not r["path"].startswith("/"):
            fp = vd / r["path"]
            if not fp.exists():
                add("LG1", "warn", f"{rid} 帳上檔案不存在：{r['path']}", row=rid)
    # LG5 sha 重複
    seen = {}
    for r in rows:
        if r.get("sha256"):
            if r["sha256"] in seen:
                add("LG5", "warn", f"sha256 重複：{seen[r['sha256']]} 與 {r.get('id')}（可合併）")
            seen[r["sha256"]] = r.get("id")


def _stage_outputs(a, S):
    add, publish, rows, vd = S.add, S.publish, S.rows, S.vd
    # LG8 成品包不附字型
    outd = vd / "out"
    if outd.is_dir():
        fonts = [p.name for p in outd.rglob("*") if p.is_file() and p.suffix.lower().lstrip(".") in FONT_EXT]
        if fonts:
            add("LG8", "fail", f"out/ 內夾帶字型檔（成品包不得附字型）：{fonts[:5]}")

    # LG4 credits
    need_credit = [r for r in rows if "attribution_required" in (r.get("flags") or []) or norm(r.get("license_id")).startswith("cc-by")]
    cr = vd / "out" / "credits.txt"
    if need_credit:
        if cr.exists() and cr.stat().st_size > 0:
            add("LG4", "pass", f"{len(need_credit)} 筆需署名，credits.txt 已存在")
        else:
            add("LG4", "fail" if publish else "warn", f"{len(need_credit)} 筆需署名，缺 out/credits.txt（跑 ledger.py credits {a.video_dir}）")


def _stage_vendor(a, S):
    add, allow, vd = S.add, S.allow, S.vd
    # LG11 vendor
    vendor_dirs = [p for p in vd.rglob("vendor") if p.is_dir() and ".hf" not in p.parts and "node_modules" not in p.parts]
    vnames = set()
    for vdir in vendor_dirs:
        for ch in vdir.iterdir():
            vnames.add(ch.name.lower())
    for n in sorted(vnames):
        hit = next((k for k in VENDOR_KNOWN if k in n), None)
        if hit is None:
            if f"vendor:{n}" in allow or n in allow:
                add("LG11", "pass", f"vendor/{n} 經 --allow 放行")
            else:
                add("LG11", "fail", f"vendor/{n} 不在執行期依賴白名單（需確認授權後 --allow vendor:{n}）")
            continue
        lic = VENDOR_KNOWN[hit]
        e = effective(lic, allow)
        if e["class"] == "B" or (hit in allow) or (e["allow_key"] in allow):
            add("LG11", "pass", f"vendor/{n} → {lic}（{e['class']}）")
        else:
            add("LG11", "fail", f"vendor/{n} → {lic} 非基準，需 --allow {hit}")


def _stage_lg14(a, S):
    add, vd = S.add, S.vd
    # LG14 本人照一片一用（OnePhotoOneFilmLaw，261107 r4 S-6）：帳上本人照與同影片根其他片感知雜湊相同 → fail；reuse_intent 聲明刻意回扣 → pass
    try:
        from t4_reuse import find_reuse
        for h in find_reuse(vd):
            if h["intent"]:
                add("LG14", "pass", f"{h['row']} 與 {h['other_film']} 共用本人照（刻意回扣：{h['intent']}）", row=h["row"])
            else:
                add("LG14", "fail", f"{h['row']} {h['path']} 與 {h['other_film']}/{h['other_path']} 是同一張本人照（dHash 距離 {h['dist']}）："
                                    "一張只用於一部片；刻意回扣請在帳上該列寫 reuse_intent", row=h["row"])
    except ImportError as e:  # PIL 缺件不擋整個 QG2
        add("LG14", "warn", f"無法比對本人照跨片共用：{e}")


def _stage_report(a, S):
    allow, checks, ext_urls, files, local_seen, mode, rows, vd = S.allow, S.checks, S.ext_urls, S.files, S.local_seen, S.mode, S.rows, S.vd
    # 彙總
    fails = [c for c in checks if c["status"] == "fail"]
    warns = [c for c in checks if c["status"] == "warn"]
    passed = [c for c in checks if c["status"] == "pass"]
    # 規則層摘要
    rules = {}
    for c in checks:
        cur = rules.get(c["rule"], "pass")
        rules[c["rule"]] = "fail" if c["status"] == "fail" else ("warn" if c["status"] == "warn" and cur != "fail" else cur)
    result = {"pass": not fails, "mode": mode, "allow": sorted(allow), "video_dir": str(vd),
              "scanned_files": [p.relative_to(vd).as_posix() for p in sorted(files)],
              "ledger_rows": len(rows), "local_refs": len(local_seen), "external_urls": sorted(ext_urls),
              "rules": rules, "fail_count": len(fails), "warn_count": len(warns), "checks": checks,
              # 揭露表據此標「本機副本」（261106 i02 F19：繞過版 qg2 結果與原版不可混為一談）
              "tool_path": str(pathlib.Path(__file__).resolve()), "tool_sha": sha256_file(pathlib.Path(__file__).resolve())[:12]}
    out = json.dumps(result, ensure_ascii=False, indent=2)
    if a.json_out:
        jo = pathlib.Path(a.json_out)  # 絕對路徑或含影片目錄名＝相對 cwd；否則相對影片目錄
        pj = jo if (jo.is_absolute() or vd.name in a.json_out) else vd / jo
        pj.parent.mkdir(parents=True, exist_ok=True)
        pj.write_text(out, encoding="utf-8")
    record_gate(vd, "QG2", result["pass"], out)   # 揭露表（disclosure.py）據此顯示：寫回 manifest gates＋預設 qa/qg2.json
    print(out)
    return 0 if not fails else 1



def record_gate(vd, gate, passed, report_text=None):
    """閘結果寫回 render.manifest.json 的 gates（有 manifest 才寫）；有報告文字且 qa/{gate}.json 不存在時一併落檔。失敗只警告不擋閘。"""
    try:
        mp = pathlib.Path(vd) / "render.manifest.json"
        if not mp.is_file():
            return
        man = json.loads(mp.read_text(encoding="utf-8"))
        man.setdefault("gates", {})[gate] = "pass" if passed else "fail"
        mp.write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        qp = pathlib.Path(vd) / "qa" / (gate.lower() + ".json")
        if report_text and not qp.exists():
            qp.parent.mkdir(parents=True, exist_ok=True)
            qp.write_text(report_text, encoding="utf-8")
    except Exception as e:  # noqa: BLE001
        print("WARN record_gate %s：%s" % (gate, e), file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video_dir")
    ap.add_argument("--allow", default="")
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--comp", default="comp", help="頁面目錄（相對 video-dir；不存在則掃 video-dir 頂層）")
    ap.add_argument("--json-out")
    a = ap.parse_args()
    vd = pathlib.Path(a.video_dir).resolve()
    if not vd.is_dir():
        print("video-dir 不存在", file=sys.stderr); return 2
    S = types.SimpleNamespace(vd=vd)
    _stage_setup(a, S)
    _stage_ledger(a, S)
    _stage_collect(a, S)
    _stage_scan(a, S)
    _stage_lg1(a, S)
    _stage_lg9(a, S)
    _stage_rows(a, S)
    _stage_outputs(a, S)
    _stage_vendor(a, S)
    _stage_lg14(a, S)
    return _stage_report(a, S)


if __name__ == "__main__":
    sys.exit(main())
