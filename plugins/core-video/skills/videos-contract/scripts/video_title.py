#!/usr/bin/env python3
r"""video_title.py — TitleNameLaw／TitleGate 純函式與 CLI（videos-contract，i145）。

律文 SSOT＝videos-contract/references/title-name-law.formula.md。
$$name_{drive}=\texttt{\{yyMMdd\}-\{NNN\} - \{title\_zh\} | \{title\_en\}.mp4}（日期序號以 - 相接）；\;name_{local}=name_{drive}\,[\,|\to\text{｜}\,]；\;\text{所有影片一律帶序號}$$

用法：
  video_title.py name SLUG [--json]            印 Drive 檔名（主檔 frontmatter ≻ 帳本鏡像；有 serial → 帶序號）
  video_title.py slug NAME                     TitleName（可帶序號）→ 主檔 stem（反查；查無 exit 3）
  video_title.py lint SLUG | --zh 中 --en En   TitleGate 機械項（T1 長度＋T7 格式）；exit 0 過、4 不過
  video_title.py local SLUG                    本機／Windows 成品名（同 Drive 名，中英間 | → ｜）
  video_title.py safe NAME                     本機 Windows 相容名（| → ｜ 等）
"""
from contextlib import nullcontext
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video_channels as VC  # noqa: E402

ZH_MIN, ZH_MAX, EN_MAX, NAME_MAX = 8, 28, 70, 120
SMALL = {"a", "an", "the", "and", "but", "or", "nor", "for", "so", "yet", "of", "on", "in", "at", "to", "by",
         "up", "as", "vs", "via", "per", "with", "from", "into", "over", "off"}
WIN_BAD = {"|": "｜", ":": "：", "?": "？", "*": "＊", '"': "＂", "<": "＜", ">": "＞", "\\": "＼", "/": "／"}
# 261122 DateSerialName（使用者更正）：準發布＝`yyMMdd-NNN - 中 | En`；非準發布＝`yyMMdd - 中 | En`；無日期 `NNN - …`（FlatSerialName 期間誤改）仍可解析以便改回
NAME_RE = re.compile(r"^(?:(?P<date>\d{6})(?:[|-](?P<serial>\d{3}))?|(?P<serial_only>\d{3})) - (?P<zh>.+?) [|｜] (?P<en>[^|｜]+?)(?P<ext>\.[A-Za-z0-9]+)$")
NO_SERIAL_CHANNELS = VC.NO_SERIAL_NAME   # 尚未開始發片的個人頻道（使用者層 serial_name: false）→ 不出現序號檔名
CJK = re.compile(r"[㐀-鿿]")
VER = re.compile(r"(?:^|[\s._-])v\d+(?:$|[\s._-])|\.av1|\.post|\b\d{3}-", re.I)


def ai_core():
    return Path.home() / ".ai-core"


def fmt_serial(serial):
    """SerialName（261122）：整數或 "001" 字串 → "001"；空／非正整數 → None。"""
    try:
        n = int(str(serial).strip())
    except (TypeError, ValueError):
        return None
    return "%03d" % n if 0 < n < 1000 else None


def drive_name(date6, zh, en, ext=".mp4", serial=None):
    """UnifiedNameLaw（推翻同日早先的 `|` 相接）：Drive 檔名＝`{yyMMdd}-{NNN} - {中文標題} | {英文標題}.mp4`；日期與序號以連字號 `-` 相接（Windows 不能用 `|`）；所有影片一律帶序號，serial 缺只給 lint 預留長度，上傳端（drive_name_for）無號即不出名。"""
    s = fmt_serial(serial)
    return "%s%s - %s | %s%s" % (date6, "-" + s if s else "", zh.strip(), en.strip(), ext)


def local_name(date6, zh, en, ext=".mp4", serial=None):
    """本機／Windows 成品名：與 Drive 名完全一致，只把中英之間的 `|` 換成全形「｜」（local_safe）。"""
    return local_safe(drive_name(date6, zh, en, ext, serial))


def parse_name(name):
    m = NAME_RE.match(Path(name).name)
    if not m:
        return None
    d = m.groupdict()
    so = d.pop("serial_only")
    if so:
        d["serial"] = so
    return d


def local_safe(name):
    return "".join(WIN_BAD.get(c, c) for c in name)


def _disp_len(s):
    return len(re.sub(r"\s", "", s))


def lint(zh, en, date6="000000"):
    """→ errors（空＝過 T1＋T7）。"""
    errs = []
    zh, en = (zh or "").strip(), (en or "").strip()
    if not zh or not en:
        return ["缺 title_zh 或 title_en"]
    if not CJK.search(zh):
        errs.append("T7 title_zh 需含漢字")
    if not ZH_MIN <= _disp_len(zh) <= ZH_MAX:
        errs.append("T1 title_zh 長度 %d（須 %d–%d 字）" % (_disp_len(zh), ZH_MIN, ZH_MAX))
    if len(en) > EN_MAX:
        errs.append("T1 title_en 長度 %d（須 ≤ %d）" % (len(en), EN_MAX))
    if CJK.search(en):
        errs.append("T7 title_en 不得含漢字")
    for t, lab in ((zh, "title_zh"), (en, "title_en")):
        if "|" in t or "/" in t or "\\" in t:
            errs.append("T7 %s 不得含 | / \\" % lab)
        if VER.search(t):
            errs.append("T7 %s 不得含版號／編碼／序號字樣" % lab)
        if t != t.strip() or "  " in t:
            errs.append("T7 %s 多餘空白" % lab)
    if re.search(r"[A-Za-z]-[A-Za-z]", en):
        errs.append("T7 title_en 單字以空格分隔，不用連字號")
    words = re.findall(r"[A-Za-z][A-Za-z']*", en)
    for i, w in enumerate(words):
        if w.lower() in SMALL and 0 < i < len(words) - 1:
            continue
        if w[0].islower():
            errs.append("T7 title_en 非 Title Case：%s" % w)
            break
    if len(drive_name(date6, zh, en, serial=999)) > NAME_MAX:   # 預留序號 -NNN（準發布後才補，不因此超長）
        errs.append("T1 Drive 檔名超過 %d 字元" % NAME_MAX)
    return errs


# ── 主檔 frontmatter 讀寫（單行欄位；published 寫單行 flow list） ──────────────────────

def main_md(slug, root=None):
    base = Path(root or ai_core()) / "videos"
    for p in sorted(base.glob("*/references/%s.md" % slug)):
        if "/archived/" not in p.as_posix():
            return p
    return None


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


def _entity_writer():
    for directory in _xpkg_dirs("ai-core-contract", Path(__file__).resolve().parents[3]):
        if (directory / "scripts" / "entity_fm.py").is_file():
            scripts = str(directory / "scripts")
            if scripts not in sys.path:
                sys.path.insert(0, scripts)
            import entity_fm
            return entity_fm
    raise ImportError("XPKG_MISSING: ai-core-contract/scripts/entity_fm.py")


def read_fm(md):
    return _parse_fm(Path(md).read_text(encoding="utf-8"))


def _parse_fm(t):
    import yaml
    import yaml_fast
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", t, re.S)
    try:
        return (yaml_fast.safe_load(m.group(1)) or {}) if m else {}
    except yaml.YAMLError:
        return {}


def _yq(v):
    if isinstance(v, (list, dict)):
        return json.dumps(v, ensure_ascii=False)
    return json.dumps(str(v), ensure_ascii=False)


def set_fm(md, key, value, after="title"):
    """改／補單行欄位（值經 JSON 引號，YAML 相容）；缺欄插在 after 欄之後（無則 frontmatter 末）。"""
    return _entity_writer().update(md, lambda text: _patch(text, md, key, value, after), strict=True)


def update_fm(md, fields):
    """在同一把鎖內解析最新主檔，依序套用 fields(fm) 回傳的 (key, value, after)。"""
    with stage_fm(md, fields) as changed:
        return changed


def read_main(md):
    text = Path(md).read_text(encoding="utf-8")
    return _entity_writer().parse_fm(_header(text, md)[0])


def _header(text, md):
    fm, end = _entity_writer().split_fm(text)
    if fm is None:
        raise ValueError("無 frontmatter：%s" % md)
    return fm, end


def stage_fm(md, fields):
    """先備妥主檔，再讓呼叫端改帳本。缺主檔沿用只改帳本的流程。"""
    if not md:
        return nullcontext(False)
    writer = _entity_writer()

    def change(text):
        for key, value, after in fields(writer.parse_fm(_header(text, md)[0])):
            text = _patch(text, md, key, value, after)
        return text

    return writer.staged_update(md, change)


def _patch(text, md, key, value, after):
    writer = _entity_writer()
    head, end = _header(text, md)
    encoded = _yq(value)
    if writer.fm_span(head, key):
        return writer.fm_set(text, key, encoded)
    anchor = writer.fm_span(head, after)
    pos = end - len(head) + anchor[1] if anchor else end
    newline = "\r\n" if text.startswith("\r\n", end) else "\n"
    return text[:pos] + newline + key + ": " + encoded + text[pos:]


def ledger_entry(slug, root=None):
    """發片帳本 slate 條目（查無 → {}）。"""
    try:
        import yaml_fast
        d = yaml_fast.load_file(Path(root or ai_core()) / "personas" / "ray" / "ledgers" / "video-slate.yaml")
        for x in d.get("items") or []:
            if x.get("section") == "slate" and x.get("video") == slug:
                return x
    except Exception:
        pass
    return {}


def ledger_titles(slug, root=None):
    x = ledger_entry(slug, root)
    return x.get("title_zh"), x.get("title_en")


def seq_of(slug, root=None):
    """SeqPrefixLaw：發片帳本 `release_seq`（頻道×片種各自一條、非日期）；僅供實驗區（無 serial）檔名前綴，讓審片時看得出發片順序。
    UniformNameLaw（實驗測試與尚未發片的頻道也統一 `{yyMMdd}-{NNN} - 中 | En`、全扁平）：免序號頻道（NO_SERIAL_CHANNELS）
    仍不出 serial（未發片），但有發片序就照樣帶 `-NNN` 前綴；無 serial 也無發片序 → 退 `{yyMMdd} - …`（不捏造序號）。"""
    le = ledger_entry(slug, root)
    n = fmt_serial(le.get("release_seq"))
    if n:
        return n
    md = main_md(slug, root)   # 帳本查無的樣片（實驗測試）：主檔 frontmatter `release_seq`（實驗頻道×片種各自一條，一次定號不重編）
    return fmt_serial(read_fm(md).get("release_seq")) if md else None


def face_owner(slug, root=None):
    """FaceOwnerLaw（261123）：主檔 frontmatter `face_owner`（self｜other｜none；缺＝未標）。`other`＝他人臉為主（他人真人素材或 AI 虛構人臉）→ Drive 一律進 `0 - 實驗測試`，不論狀態。"""
    base = Path(root or ai_core()) / "videos"
    for cand in (slug, re.sub(r"-v\d+$", "", slug)):
        mds = [p for p in sorted(base.glob("*/references/%s.md" % cand)) + sorted(base.glob("*/references/%s-v[0-9]*.md" % cand))
               if "/archived/" not in p.as_posix()]
        for md in mds:
            v = read_fm(md).get("face_owner")
            if v:
                return str(v).strip().lower()
    return None


def serial_of(slug, root=None):
    """ReleaseSerialLaw／SerialName（261122）：主檔 frontmatter `serial` ≻ 發片帳本同片 `serial`；皆無 → None（非準發布）。
    免序號頻道（NO_SERIAL_CHANNELS：尚未發片）→ 一律 None，主檔／帳本殘留舊序號忽略。"""
    md = main_md(slug, root)
    fm, le = (read_fm(md) if md else {}), ledger_entry(slug, root)
    if (le.get("channel") or fm.get("channel")) in NO_SERIAL_CHANNELS:
        return None
    return fmt_serial(fm.get("serial")) or fmt_serial(le.get("serial"))


def titles_of(slug, root=None):
    md = main_md(slug, root)
    fm = read_fm(md) if md else {}
    zh, en = fm.get("title_zh"), fm.get("title_en")
    if not (zh and en):
        lz, le = ledger_titles(slug, root)
        zh, en = zh or lz, en or le
    return zh, en


def resolve_slug(slug, root=None):
    """slug（可帶序號／版號／編碼變體）→ 有中英標題的主檔 stem；查無 → None。
    候選序：去序號去版號 ≻ 原 slug（舊片主檔 stem 本身帶 -v2）。"""
    slug = re.sub(r"\.(av1|post|raw)$", "", slug)
    nos = re.sub(r"^(\d{6})-\d{3}-", r"\1-", slug)
    for cand in dict.fromkeys([re.sub(r"-v\d+$", "", nos), nos]):
        zh, en = titles_of(cand, root)
        if zh and en and re.match(r"^\d{6}", cand):
            return cand
    return None


def drive_name_for(slug, ext=".mp4", root=None):
    """slug → TitleName；無標題或無序號 → None（呼叫端退回工作檔名並警告）。"""
    cand = resolve_slug(slug, root)
    if not cand:
        return None
    zh, en = titles_of(cand, root)
    n = serial_of(cand, root) or seq_of(cand, root)
    if not n:
        return None   # UniformDriveName：無序號不出 Drive 名（補號：帳本片 `video_slate.py seq SLUG`；帳本查無的樣片＝主檔 `release_seq`）
    return drive_name(cand[:6], zh, en, ext, n)


def local_name_for(slug, ext=".mp4", root=None):
    """slug → 本機／Windows 成品名（Drive 名的 `|`→`｜`）；無名 → None。"""
    n = drive_name_for(slug, ext, root)
    return local_safe(n) if n else None


def slug_of_name(name, root=None):
    """TitleName（可帶序號）→ 主檔 stem（反查：同日期前綴＋title_zh／title_en 全等）；查無 → None。供 SupersedeLaw／audit 辨同一支影片。"""
    pn = parse_name(name)
    if not pn:
        return None
    base = Path(root or ai_core()) / "videos"
    for p in sorted(base.glob("*/references/%s-*.md" % (pn["date"] or "[0-9]" * 6))):
        if "/archived/" in p.as_posix():
            continue
        fm = read_fm(p)
        if (fm.get("title_zh"), fm.get("title_en")) == (pn["zh"], pn["en"]):
            return p.stem
    return None


def main(argv):
    if not argv or argv[0] not in ("name", "local", "lint", "safe", "slug"):
        print(__doc__, file=sys.stderr)
        return 2
    cmd, rest = argv[0], argv[1:]
    if cmd == "safe":
        print(local_safe(rest[0]))
        return 0
    if cmd == "slug":
        s = slug_of_name(rest[0]) if rest else None
        print(s or "")
        return 0 if s else 3
    zh = rest[rest.index("--zh") + 1] if "--zh" in rest else None
    en = rest[rest.index("--en") + 1] if "--en" in rest else None
    slug = next((x for x in rest if not x.startswith("--") and x not in (zh, en)), None)
    if cmd == "local":
        n = local_name_for(slug) if slug else None
        print(n or "")
        return 0 if n else 3
    if cmd == "name":
        n = drive_name_for(slug) if slug else None
        key = (resolve_slug(slug) or slug) if slug else None   # serial／seq 與 name 同一候選解析（帶序號／版號的本機檔名也能判準發布）
        print(json.dumps({"slug": slug, "name": n, "serial": serial_of(key) if key else None, "seq": seq_of(key) if key else None}, ensure_ascii=False) if "--json" in rest else (n or ""))
        return 0 if n else 3
    if slug and not (zh and en):
        zh, en = titles_of(slug)
    errs = lint(zh, en, (slug or "000000")[:6])
    print("\n".join("✖ " + e for e in errs) if errs else "✔ TitleGate 機械項過：%s" % drive_name((slug or "yyMMdd")[:6], zh, en, serial=serial_of(slug) if slug else None))
    return 4 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
