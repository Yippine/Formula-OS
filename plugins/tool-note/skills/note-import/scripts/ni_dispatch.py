#!/usr/bin/env python3
"""ni_dispatch.py — note-import ext dispatcher (zero LLM).

Reuses ONLY the deterministic script layer of the ext owner skill
(frontmatter `extract:` — extract.py + convert.py pair, or a single script
`<script> <src> <out-md>` such as note-from-youtube/scripts/vtt2md.py; no extract = AI --twin);
never their LLM summary/typing layer. The ext -> owner table is generated at run time by
notes-contract/scripts/note_entry.py from each skill's frontmatter (entry/accepts/extract/priority,
EntryLaw); owner dirs come from XpkgLocateLaw (not cwd). md/txt stay note-import's own copy mode.

Usage:
  ni_dispatch.py <src-file> <out-md> [--assets-dir DIR] [--final-out MD] [--frontmatter] [--fm key=value]...
                 [--vlm M|none] [--vlm-cache D] [--sidecar F] [--vlm-url U] [--no-hybrid]   # PDF only
  ni_dispatch.py --add-frontmatter <src-file> <out-md> [--fm key=value]...
  ni_dispatch.py --media-twin <src-file> <out-md> [--fm key=value]...   # i02 P2：容器內照片／錄音／影片的登記孿生（不轉錄）
  ni_dispatch.py --locate <skill> <rel>   # 跨包定位（如 ai-core-contract scripts/media_plan.py）；找不到 exit 3
  ni_dispatch.py --list
  ni_dispatch.py --check <src...>
Body only is written by default. --frontmatter (implied by any --fm) also writes a
frontmatter block: title (html: <title> from extractor metadata, else stem), source,
transcribed_by, created + --fm keys (key ^[a-z_]+$, value YAML-escaped).
--add-frontmatter prepends the block to an existing body (AI-OCR twin written by
/note-from-image --twin); no-op merge if a block already exists.
PDF: note-from-pdf extract.py goes hybrid (L0 text layer + L1 OCR + L2 VLM + xcheck) when the
OCR venv exists; page/figure images -> assets dir (same rule as docx/pptx), stderr prints one
`PDF 判型：image a／hybrid b／text c；OCR：…；ocr_review N 筆` line for the Gate; body is structured
markdown (headings/lists/GFM tables, one anchor per page). When OCR ran, frontmatter gains
transcribed_by note-from-pdf/hybrid, ocr_engines, ocr_pages, ocr_review_count, ocr_sidecar and the
provenance + full ocr_review list go to the sidecar <assets dir>/{stem}.ocr.json (exempt from L6
AssetDirLaw like images). No venv => pdfplumber text (stderr prints the per-page type line).
i06: every page = `## 第 N 頁` + full-page image p{N}.jpg (assets dir) + text + `頁碼：N`; route-B
pages (image / image-dominant hybrid) get a provisional L0+L1 body and a `VisionPass 待做` stderr
line -> note-from-pdf VisionPass + twin_splice.py replace them (SSOT: note-from-pdf SKILL).
docx/pptx images: extracted to --assets-dir (default derived from out-md:
<C>/references/{sub}/{stem}.md -> <C>/resources/{sub}/{stem}); md image links
use os.path.relpath(final assets, final md dir). Dir is created only when images exist.
Stage (write to work dir, Commit later): pass --assets-dir <W>/stage/{stem} and
--final-out <C>/references/{sub}/{stem}.md; links point at the FINAL resources path, then
Commit moves the asset dir there.
NoAiPaths（敏感：零 AI；SSOT＝notes-contract/scripts/sensitivity.py）：路徑命中 → PDF 強制 NFP_VISION=0＋--vlm none（無 VisionPass、
無 VLM）、AI-mode（--twin 圖片抽取）拒絕 exit 4、輸出 md frontmatter 寫 `sensitivity: no-ai`（--media-twin／--add-frontmatter 同）。
Exit: 0 ok | 2 AI-mode (needs /note-from-image --twin) | 3 unsupported | 4 sensitive: AI-mode blocked | 1 error
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


# 跨包定位 notes-contract（core-note）的 note_entry.py——EntryLaw（skills-contract G5）：副檔名表由子 skill frontmatter
# 自宣告（entry／accepts／extract／priority），執行時掃描生成；本檔不再手寫 ALIAS／DIRECT／KNOWN_EXTS（i02 P1，261105）
# >>> XpkgStub v1（SSOT＝ai-core-contract/scripts/xpkg.py；fos_lint X4 逐字比對）
def _xpkg_dirs(name, root, kind="skills"):
    """XpkgLocateLaw 候選序（root＝包根：KC 為 .claude，外掛為 plugins/<包> 或 cache/<mkt>/<包>/<版>；kind＝skills｜hooks）：
    同根 {kind}/{name} → FOS 工作樹 plugins/*/{kind}/{name} → 快取同 marketplace 各包最高版；只回候選，不判存在。"""
    import re as _re
    from pathlib import Path as _P
    root = _P(root).resolve()
    vre = _re.compile(r"^\d+(?:\.\d+)+(?:[-+.][\w.]+)?$")
    out = [root / kind / name]
    if root.parent.name == "plugins":
        out += sorted(p for p in root.parent.glob("*/%s/%s" % (kind, name)) if p not in out)
    elif vre.match(root.name) and len(root.parents) >= 2:
        key = lambda p: tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.\-+]", p.parents[1].name))  # noqa: E731
        out += sorted((p for p in root.parents[1].glob("*/*/%s/%s" % (kind, name)) if vre.match(p.parents[1].name)),
                      key=key, reverse=True)
    return out
# <<< XpkgStub


PKG_ROOT = Path(__file__).resolve().parents[3]


def _locate_note_entry():
    cands = [d / "scripts" for d in _xpkg_dirs("notes-contract", PKG_ROOT)]
    for c in cands:
        if (c / "note_entry.py").is_file():
            return c
    old = next((c for c in cands if c.is_dir()), None)
    sys.stderr.write((f"notes-contract 版本過舊（{old} 缺 note_entry.py），請更新 core-note" if old
                      else "找不到 notes-contract/scripts（core-note 未安裝）") + "\n")
    raise SystemExit(2)


sys.path.insert(0, str(_locate_note_entry()))
import note_entry  # noqa: E402  EntryLaw 掃描器（SharedLiftLaw，contract 共用腳本）
import ni_sensitivity  # noqa: E402  NoAiPaths 敏感（零 AI）輔助
from ni_sensitivity import no_ai, strip_vlm as _strip_vlm  # noqa: E402,F401  相容舊名

COPY_EXTS = note_entry.COPY_EXTS
PAIR_EXTRACT = "extract.py"  # extract 檔名＝extract.py ⇒ extract＋convert 成對 JSON 契約；其他檔名 ⇒ 單腳本 <script> <src> <out-md>
_ENTRY_SKILLS = None


def entry_skills():
    """frontmatter 自宣告表（每行程掃一次）。"""
    global _ENTRY_SKILLS
    if _ENTRY_SKILLS is None:
        _ENTRY_SKILLS = note_entry.scan(PKG_ROOT)
    return _ENTRY_SKILLS


def known_exts():
    return sorted(note_entry.table(skills=entry_skills())["exts"]) + sorted(COPY_EXTS)


def unsupported(ext):
    """查無擁有者的提示：影音指向入口（/note-from-video／/note-from-audio），其餘指向孵化。"""
    ents = note_entry.ext_entities(ext)
    hint = " 或 ".join(f"/note-from-{k}" for k in ("video", "audio", "image") if k in ents)
    if hint:
        zh = "／".join({"image": "圖片", "audio": "音訊", "video": "影片"}[k] for k in sorted(ents) if k != "note")
        return f".{ext} 屬{zh}：note-import 不轉錄，僅落 resources；轉筆記請用 {hint}"
    return (f"找不到 .{ext} 的轉換子 skill：僅落 resources，references 暫缺；"
            f"建議孵化 /skill-create note-from-{{來源}}（frontmatter 宣告 entry＋accepts: [{ext}]）")


FM_KEY = re.compile(r"^[a-z_]+$")


# L6 AssetDirLaw（261005 收窄）：同主幹目錄只在「內容全為圖片（ASSET_EXTS）＋系統垃圾檔」時視為資產；
# 打包子目錄 note-to-notebooklm/、舊制 note-from-*/ 整棵視為附屬；含任何其他檔 ⇒ mixed（納入匯入＋Gate 警告）
ASSET_EXTS = {"png", "jpg", "jpeg", "webp", "gif", "svg", "bmp", "tif", "tiff", "heic", "emf", "wmf"}
JUNK_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}
SIDECAR_SUFFIX = ".ocr.json"  # PDF OCR provenance sidecar（note-from-pdf convert --ocr-json），與頁圖同居資產目錄


def asset_dir_kind(dirpath, name, sibling_stems):
    """回傳 'assets'（略過）／'mixed'（同主幹但含非附屬檔：照常匯入並警告）／None（一般目錄）。"""
    if name.endswith(".assets"):
        return "assets"
    if name not in sibling_stems:
        return None
    for _, subs, fns in os.walk(os.path.join(dirpath, name)):
        subs[:] = [d for d in subs if d != "note-to-notebooklm" and not d.startswith("note-from-")]
        if any(fn not in JUNK_FILES and ext_of(fn) not in ASSET_EXTS and not fn.endswith(SIDECAR_SUFFIX)
               for fn in fns):
            return "mixed"
    return "assets"


def ext_of(p):
    return Path(p).suffix.lstrip(".").lower()


def owner(ext):
    """副檔名 → note_entry 擁有者 info（只取 note-from-* 入口成員；argmin priority）或 None。"""
    ext = ext.lower().lstrip(".")
    sk = entry_skills()
    for o in note_entry.owners(sk, ext):
        if any(e.startswith("note-from-") for e in sk[o]["entry"]):
            return note_entry._info(sk, o)
    return None


def single_script(info):
    """單腳本 CLI（extract 檔名≠extract.py）→ Path；成對契約或 AI 模式 → None。"""
    x = info and info.get("extract")
    return Path(x) if x and Path(x).name != PAIR_EXTRACT else None


def classify(ext):
    """-> (mode, transcriber, note). mode in script|ai|copy|none"""
    ext = ext.lower().lstrip(".")
    if ext in COPY_EXTS:
        return "copy", "direct-copy", "正文逐字複製"
    info = owner(ext)
    if not info:
        return "none", "-", unsupported(ext)
    name = info["skill"]
    if info["extract"] and Path(info["extract"]).is_file():
        s = single_script(info)
        return "script", name, (f"{s.name}（單腳本逐字轉錄）" if s else "extract.py+convert.py")
    if not info["extract"]:
        return "ai", f"/{name}", "verbatim-OCR（--twin，僅轉錄可見文字，禁摘要）"
    return "none", "-", unsupported(ext)


def dispatch_table():
    return {e: classify(e) for e in known_exts()}


def annotate(ext):
    """One-line label for Gate trees."""
    mode, tr, note = classify(ext)
    if mode == "none":
        return "unsupported → " + note
    return f"{mode}: {tr} ({note})"


def _run(cmd, stdin=None):
    r = subprocess.run(cmd, input=stdin, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:500])
    return r.stdout


def default_assets_dir(out):
    """<C>/references/{sub}/{stem}.md -> <C>/resources/{sub}/{stem}/ (L6, 261004: same-stem dir, no .assets suffix); None if out is not under references/."""
    out = Path(os.path.abspath(out))
    for anc in out.parents:
        if anc.name == "references":
            rel = out.parent.relative_to(anc)
            return anc.parent / "resources" / rel / out.stem
    return None


def parse_fm(pairs):
    fm = {}
    for p in pairs:
        if "=" not in p:
            raise ValueError(f"--fm 需 key=value：{p}")
        k, v = p.split("=", 1)
        if not FM_KEY.match(k):
            raise ValueError(f"--fm key 不合法（須 ^[a-z_]+$）：{k}")
        fm[k] = v
    return fm


def yq(v):
    """YAML-safe scalar: JSON double-quoted string (valid YAML; escapes quotes/newlines/backslashes).
    list／dict ⇒ JSON flow（亦為合法 YAML），如 ocr_engines、ocr_review。"""
    if isinstance(v, (list, dict)) or (isinstance(v, int) and not isinstance(v, bool)):
        return json.dumps(v, ensure_ascii=False)
    return json.dumps(str(v), ensure_ascii=False)


def frontmatter_block(title, source, transcribed_by, fm):
    d = {"title": title, "source": source, "transcribed_by": transcribed_by,
         "created": datetime.date.today().isoformat()}
    d.update(fm)  # caller-supplied keys win
    return "---\n" + "".join(f"{k}: {yq(v)}\n" for k, v in d.items()) + "---\n\n"


def merge_frontmatter(body, block_dict_text, fm):
    """body may already start with a frontmatter block: inject missing keys before closing ---."""
    if not body.startswith("---\n"):
        return block_dict_text + body
    end = body.find("\n---", 4)
    if end < 0:
        return block_dict_text + body
    head = body[4:end]
    have = {ln.split(":", 1)[0].strip() for ln in head.split("\n") if ":" in ln}
    add = "".join(f"{k}: {yq(v)}\n" for k, v in fm.items() if k not in have)
    return body[:4] + head + ("\n" if head and not head.endswith("\n") else "") + add.rstrip("\n") + body[end:] if add else body


def _tr_label(mode, tr, ext=None):
    if mode == "ai":
        return "ai-ocr"
    s = single_script(owner(ext)) if mode == "script" and ext else None
    return f"{tr}/{s.stem}" if s else tr


def _run_pdf(py, src, extra, sensitive=False):
    """PDF：stderr 直通（OCR 進度／降級訊息即時可見），stdout 取 JSON。sensitive ⇒ NFP_VISION=0（無 VisionPass）。"""
    env = {**os.environ, "NFP_VISION": "0"} if sensitive else None
    r = subprocess.run([sys.executable, str(py), str(src), *extra], stdout=subprocess.PIPE, text=True, env=env)
    if r.returncode != 0:
        raise RuntimeError(f"extract.py exit {r.returncode}")
    return r.stdout


def pdf_summary(data):
    """逐頁判型統計（取代 image-heavy WARN）→ stderr 一行供 Gate；回傳 hybrid frontmatter 鍵。"""
    pages = data.get("pages", [])
    cnt = {t: sum(1 for p in pages if p.get("type") == t) for t in ("image", "hybrid", "text")}
    head = f"PDF 判型：image {cnt['image']}／hybrid {cnt['hybrid']}／text {cnt['text']}"
    h = data.get("hybrid") or {}
    if data.get("extractor") != "note-from-pdf/hybrid":
        tail = (f"；OCR 未啟用：{cnt['image']} 頁 image 文字層稀疏（{h.get('reason', '')}）" if cnt["image"]
                else "；OCR 未啟用")
        sys.stderr.write(head + tail + "\n")
        return {}
    rv = h.get("ocr_review", [])
    eng = "＋".join(h.get("engines", [])) or "無"
    sys.stderr.write(f"{head}；OCR：{eng}（{h.get('seconds')} 秒）；ocr_review {len(rv)} 筆\n")
    for d in h.get("degraded", []):
        sys.stderr.write(f"WARN: {d}\n")
    vb = (h.get("vision") or {}).get("pages_b") or []
    if vb:  # i06 混合路線：B 頁待 note-from-pdf VisionPass（SSOT 在 note-from-pdf SKILL）
        sys.stderr.write(f"VisionPass 待做：路線 B {len(vb)} 頁（p{', p'.join(map(str, vb))}）"
                         "→ note-from-pdf VisionPass＋twin_splice.py\n")
    fm = {"transcribed_by": "note-from-pdf/hybrid"}
    if h.get("engines") or h.get("ocr_pages"):
        # i04：ocr_review 全表與逐行 provenance 移到 sidecar（{stem}.ocr.json），frontmatter 只留計數與路徑
        fm.update({"ocr_engines": h.get("engines", []), "ocr_pages": h.get("ocr_pages", []),
                   "ocr_review_count": len(rv)})
    if h.get("degraded"):
        fm["ocr_degraded"] = "；".join(h["degraded"])
    return fm


def _ocr_sidecar_args(pdf_fm, extra, out, final_out):
    """OCR 有跑 ⇒ 寫 provenance sidecar（資產目錄內；無資產目錄 ⇒ md 旁）；回 convert 追加參數並補 pdf_fm.ocr_sidecar。"""
    if "ocr_engines" not in pdf_fm:
        return []
    fin = Path(os.path.abspath(final_out or out))
    side_dir = Path(extra[1]) if extra else out.parent
    side_final = (default_assets_dir(fin) or side_dir) if extra else fin.parent
    side_name = (Path(extra[1]).name if extra else out.stem) + SIDECAR_SUFFIX
    side_dir.mkdir(parents=True, exist_ok=True)
    pdf_fm["ocr_sidecar"] = os.path.relpath(side_final / side_name, fin.parent)
    return ["--ocr-json", str(side_dir / side_name)]


def transcribe(src, out, assets_dir=None, with_fm=False, fm=None, final_out=None, pdf_opts=None):
    src, out = Path(src), Path(out)
    fm = fm or {}
    pdf_fm = {}
    ext = ext_of(src)
    mode, tr, note = classify(ext)
    if mode == "none":
        print(note)
        return 3
    rc, sens, fm, pdf_opts, with_fm = ni_sensitivity.gate(src, mode, tr, fm, pdf_opts, with_fm)
    if rc is not None:
        return rc
    if mode == "ai":
        print(f"AI-MODE: 需調用 {tr} \"{src}\" --twin \"{out}\"（{note}）；完成後 "
              f"ni_dispatch.py --add-frontmatter \"{src}\" \"{out}\"（transcribed_by: ai-ocr）→ {src}")
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)
    title = src.stem
    if mode == "copy":
        body = src.read_text(encoding="utf-8")
    elif single_script(owner(ext)):
        script = single_script(owner(ext))
        try:
            _run([sys.executable, str(script), str(src), str(out)])
        except Exception as e:  # noqa: BLE001
            print(f"ERROR: {tr} failed: {e}", file=sys.stderr)
            return 1
        body = out.read_text(encoding="utf-8")
    else:
        name = tr.replace("note-from-", "")
        sdir = Path(owner(ext)["dir"])
        assets_made = None
        try:
            extra, prefix = (), ""
            if name in ("docx", "pptx", "pdf"):
                fin = Path(os.path.abspath(final_out or out))
                final_assets = default_assets_dir(fin)
                assets = Path(assets_dir) if assets_dir else final_assets
                if assets is not None:
                    assets_made = not assets.exists()
                    extra = ("--image-dir", str(assets))
                    prefix = os.path.relpath(final_assets or assets, fin.parent)
            if name == "pdf":
                extra = extra + tuple(pdf_opts or ())
            py = sdir / "scripts" / "extract.py"
            js = _run_pdf(py, src, extra, sens) if name == "pdf" else _run([sys.executable, str(py), str(src), *extra])
            data = json.loads(js)
            if "error" in data:
                raise RuntimeError(data["error"])
            if name == "pdf":
                pdf_fm = pdf_summary(data)
            elif data.get("image_heavy"):
                sys.stderr.write("WARN: image-heavy PDF, text layer sparse (consider OCR)\n")
            title = (data.get("metadata") or {}).get("title") or title
            conv = sdir / "scripts" / "convert.py"
            if name == "pdf":
                cmd = [sys.executable, str(conv), "-"] + (["--link-prefix", prefix] if prefix else [])
                cmd += _ocr_sidecar_args(pdf_fm, extra, out, final_out)
            else:
                cmd = [sys.executable, str(conv), "-"] + ([prefix] if prefix else [])
            body = _run(cmd, stdin=js).rstrip() + "\n"
            if assets_made and extra and Path(extra[1]).is_dir() and not any(Path(extra[1]).iterdir()):
                Path(extra[1]).rmdir()  # only create the assets dir when images exist
        except Exception as e:  # noqa: BLE001
            print(f"ERROR: {tr} failed: {e}", file=sys.stderr)
            return 1
    if with_fm or fm:
        trl = _tr_label(mode, tr, ext)
        if pdf_fm:
            trl = pdf_fm.pop("transcribed_by", trl)
            fm = {**pdf_fm, **fm}  # 呼叫端 --fm 優先
        block = frontmatter_block(title, src.name, trl, fm)
        body = merge_frontmatter(body, block, fm) if mode == "copy" else block + body
    out.write_text(body, encoding="utf-8")
    return 0


def add_frontmatter(src, out, fm):
    src, out = Path(src), Path(out)
    mode, tr, _ = classify(ext_of(src))
    fm = ni_sensitivity.tag(src, fm)
    body = out.read_text(encoding="utf-8")
    block = frontmatter_block(src.stem, src.name, _tr_label(mode, tr, ext_of(src)), fm)
    out.write_text(merge_frontmatter(body, block, fm), encoding="utf-8")
    return 0


def locate_script(skill, rel):
    """跨包定位兄弟 skill 腳本（XpkgLocateLaw 三佈局）→ Path；找不到 → None（呼叫端報 XPKG_MISSING）。"""
    for d in _xpkg_dirs(skill, PKG_ROOT):
        if (d / rel).is_file():
            return d / rel
    return None


def load_module(skill, rel):
    """import 兄弟 skill 的 stdlib 腳本（media_plan／image_entity）；找不到 → SystemExit(3)。"""
    import importlib.util
    f = locate_script(skill, rel)
    if not f:
        sys.stderr.write(f"XPKG_MISSING: {skill}/{rel}（包未安裝或版本過舊 → /formula-os-deploy）\n")
        raise SystemExit(3)
    spec = importlib.util.spec_from_file_location(Path(rel).stem, f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[Path(rel).stem] = mod
    spec.loader.exec_module(mod)
    return mod


def media_twin(src, out, fm=None, note=None):
    """MediaTwin（i02 P2）：task／project 容器內的照片／錄音／影片不分實體，孿生＝登記 md（中繼資料＋逐字稿待辦），
    不做 OCR／轉錄（照片之文字為主者仍走 /note-from-image --twin）。"""
    src, out = Path(src), Path(out)
    mp = load_module("ai-core-contract", "scripts/media_plan.py")
    k = mp.kind(src)
    meta = mp._probe_image(src) if k == "image" else mp._probe_av(src) if k in ("audio", "video") else {}
    d = {"media_kind": k, **{x: meta[x] for x in ("taken_at", "camera", "width", "height", "duration", "creation_time")
                             if meta.get(x) is not None}}
    if k in ("audio", "video"):
        d["transcript"] = "pending"
    d.update(fm or {})
    d = ni_sensitivity.tag(src, d)
    head = frontmatter_block(src.stem, src.name, "note-import/media-twin", d)
    rel = os.path.relpath(src, out.parent) if src.exists() else src.name
    body = [f"# {src.stem}", "", f"原檔：[{src.name}](<{rel}>)", ""]
    if k == "audio":
        body += ["## 逐字稿", "", "（pending：要逐字稿時跑 audio-create Step 7 voice-transcribe，或封存挖寶升格 audio 實體時補）", ""]
    elif k == "video":
        body += ["## 逐字稿", "", "（pending：note-from-video 本機影片轉換由 video-fetch 卡建置中）", ""]
    if note:
        body += [note, ""]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(head + "\n".join(body), encoding="utf-8")
    return 0


def _parse_opts(argv):
    """CLI 選項解析 -> (pos, fm_raw, assets, final_out, with_fm, pdf_opts)。"""
    pos, fm_raw, assets, final_out, with_fm, i = [], [], None, None, False, 0
    pdf_opts = []
    while i < len(argv):
        a = argv[i]
        if a in ("--vlm", "--vlm-cache", "--sidecar", "--vlm-url") and i + 1 < len(argv):
            pdf_opts += [a, argv[i + 1]]; i += 2
        elif a == "--no-hybrid":
            pdf_opts.append(a); i += 1
        elif a == "--fm" and i + 1 < len(argv):
            fm_raw.append(argv[i + 1]); i += 2
        elif a.startswith("--fm="):
            fm_raw.append(a[5:]); i += 1
        elif a == "--assets-dir" and i + 1 < len(argv):
            assets = argv[i + 1]; i += 2
        elif a == "--final-out" and i + 1 < len(argv):
            final_out = argv[i + 1]; i += 2
        elif a == "--frontmatter":
            with_fm = True; i += 1
        else:
            pos.append(a); i += 1
    return pos, fm_raw, assets, final_out, with_fm, pdf_opts


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    if argv[0] == "--locate" and len(argv) >= 3:   # 跨包定位兄弟腳本（SKILL 指令用；找不到 exit 3）
        f = locate_script(argv[1], argv[2])
        if not f:
            sys.stderr.write(f"XPKG_MISSING: {argv[1]}/{argv[2]}（包未安裝或版本過舊 → /formula-os-deploy）\n")
            return 3
        print(f)
        return 0
    if argv[0] == "--media-twin" and len(argv) >= 3:
        fm = parse_fm([argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--fm"])
        return media_twin(argv[1], argv[2], fm)
    if argv[0] == "--list":
        print(f"{'ext':6} {'mode':7} {'transcriber':20} note")
        for e, (m, t, n) in dispatch_table().items():
            print(f"{e:6} {m:7} {t:20} {n}")
        print("*     none    -                    " + unsupported("{ext}"))
        return 0
    if argv[0] == "--check":
        for s in argv[1:]:
            e = ext_of(s)
            m, t, n = classify(e)
            tag = {"script": f"supported(script) {t} [{n}]",
                   "copy": "supported(script) direct-copy",
                   "ai": f"supported(AI: needs skill invocation) {t} [{n}]",
                   "none": "unsupported — " + n}[m]
            print(f"{s}: {tag}" + ni_sensitivity.check_suffix(s))
        return 0
    add_only = argv[0] == "--add-frontmatter"
    if add_only:
        argv = argv[1:]
    pos, fm_raw, assets, final_out, with_fm, pdf_opts = _parse_opts(argv)
    if len(pos) != 2:
        print(__doc__)
        return 1
    try:
        fm = parse_fm(fm_raw)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    if add_only:
        return add_frontmatter(pos[0], pos[1], fm)
    return transcribe(pos[0], pos[1], assets, with_fm, fm, final_out, pdf_opts)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
