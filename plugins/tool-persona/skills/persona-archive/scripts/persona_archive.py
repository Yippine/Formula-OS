#!/usr/bin/env python3
"""persona_archive.py — 封存一個人格（全部檢查通過才搬；預設只預覽，--apply 才動手）。

用法：persona_archive.py {slug} [--root ~/.ai-core] [--apply]   → 單行 JSON；拒絕＝exit 1、不動任何檔

目標：personas/{slug}/ 、personas/{slug}.formula.md、personas/{slug}.md 中實際存在者 → personas/archived/ 同名；人格檔 status 改 archived。
拒絕條件（ArchiveGuard）：
  slug 不合法或查不到人格類別；class＝fos（系統）或 user（使用者本人）；中心本體人格而查無該中心已封存的證據；仍被當成座位；中心資料讀不到；
  目標是符號連結；
  archived/ 任一目標已存在（先全查再搬，不留半套）；
  原本被 git 忽略的檔（金鑰、行事曆設定、本機狀態）搬過去會變成不忽略，或 git 查不出來。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml


# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


class Refuse(Exception):
    pass


def targets(root, slug):
    base = PP.personas_dir(root)
    return [base / n for n in (slug, slug + ".formula.md", slug + ".md") if os.path.lexists(base / n)]


def _names(v):
    """任意值裡出現的 slug 樣字詞（"persona:x"、"personas/x/" 都認得到 x）。"""
    if isinstance(v, dict):
        return set().union(*(_names(x) for x in v.values()))
    if isinstance(v, (list, tuple)):
        return set().union(*(_names(x) for x in v))
    return set(re.split(r"[^A-Za-z0-9_-]+", str(v))) if v is not None else set()


def _load(path, parse):
    """設定檔 → dict；不存在 → {}；讀不到或不是 dict → 拒絕（查不出來不當作沒有）。"""
    if not os.path.lexists(path):
        return {}
    try:
        d = parse(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError) as e:
        raise Refuse("讀不到，無法確認中心：%s（%s）" % (path, type(e).__name__))
    if not isinstance(d, dict):
        raise Refuse("讀不到，無法確認中心：%s" % path)
    return d


def _ids(rows):
    return {str(e["id"]) for e in rows or [] if isinstance(e, dict) and e.get("id")}


def _owned_hubs(root, slug, cls):
    bound = PP.persona_binds(root, slug).get("hub")
    own = {bound} if bound else set()
    if slug.startswith("hub-") and slug[4:]:
        hub = slug[4:]
        if cls == "hub" or os.path.lexists(PP.hub_settings_new_path(root, hub)):
            own.add(hub)
    return own


def _references(row):
    """排除中心綁定的類型、代號與 ACS。解析失敗保留原有保守檢查。"""
    try:
        data = yaml.load(row, Loader=yaml.BaseLoader)
    except yaml.YAMLError:
        return _names(re.sub(r"#.*", "", row))
    if isinstance(data, dict) and isinstance(data.get("binds"), dict):
        for key in ("kind", "hub", "acs"):
            data["binds"].pop(key, None)
    return _names(data)


def check_unused(root, slug, cls):
    """仍有中心在用這個人格 → 拒絕。
    本體人格（class=hub、有 binds.hub、或持有中心設定）：要有「該中心已封存」的證據且沒有同名中心在用才放行；
    中心可以只登記在 SESSION.md、binds、帳本或卡檔任一處，逐一列舉必有漏，所以查無證據一律拒絕。
    借坐（任何人格）：中心卡 seats／persona／persona_dir／user、on-track 中心段 persona、其他人格檔 seats／binds 引用人格即拒絕。"""
    used, live = set(), set()
    for f in PP.hub_entity_files(root) + PP.hub_settings_files(root):
        d, h = PP.read_hub_settings_file(f), PP.hub_of_card_file(f)
        if not isinstance(d, dict) or not d:
            raise Refuse("中心卡讀不到，無法確認座位：%s" % f)
        live.add(h)
        if slug in _names([d.get(k) for k in ("seats", "persona", "persona_dir", "user")]):
            used.add(h)
    led = _load(PP.hub_ledger_path(root), yaml.safe_load)
    live |= _ids(led.get("hubs"))
    gone = _ids(led.get("archived"))
    own = _owned_hubs(root, slug, cls)
    gone |= {h for h in own if any(os.path.lexists(dst) for _, dst in PP.hub_archive_pairs(root, h))}
    gone -= live
    if cls == "hub" and not own:
        raise Refuse("中心人格查不到屬於哪個中心，先補 binds：%s" % slug)
    if own - gone:
        raise Refuse("這是中心 %s 的本體人格，查無該中心已封存的紀錄；要先用 hub-archive 封存中心" % "、".join(sorted(own - gone)))
    track = _load(Path(root) / "config" / "on-track.json", json.loads)
    used |= {h for h, v in track.items() if isinstance(v, dict) and h not in gone and slug in _names(v.get("persona"))}
    base = PP.personas_dir(root)
    for f in [*base.glob("*/PERSONA.md"), *base.glob("*.md")]:
        name = f.parent.name if f.name == "PERSONA.md" else f.name.split(".")[0]
        if name == slug or name in PP.RESERVED_PERSONA_SLUGS:
            continue
        m = re.match(r"---\n(.*?\n)---", f.read_text(encoding="utf-8"), re.S)
        rows = re.findall(r"(?m)^(?:seats|binds):.*(?:\n(?:[ \t-].*)?)*", m.group(1) if m else "")
        if any(slug in _references(row) for row in rows):
            used.add(name)
    if used:
        raise Refuse("%s 還把這個人格當座位，先用 hub-link 換掉" % "、".join(sorted(used)))


def _ignored(root, rels):
    """→ rels 中被 git 忽略者；不在 git repo → None。"""
    if not rels:
        return set()
    try:
        r = subprocess.run(["git", "-C", str(root), "check-ignore", "--no-index", "-z", "--stdin"],
                           input="\0".join(rels).encode(), capture_output=True, env=dict(os.environ, LC_ALL="C"))
    except OSError as e:
        raise Refuse("git 無法執行，不能確認忽略規則：%s" % e)
    if r.returncode == 128 and b"not a git repository" in r.stderr:
        return None
    if r.returncode not in (0, 1):
        raise Refuse("git 查忽略規則失敗：%s" % r.stderr.decode(errors="replace").strip()[:200])
    return {x for x in r.stdout.decode().split("\0") if x}


def exposed(root, moves):
    """→ 搬過去後不再被忽略的檔（新位置的相對路徑）。"""
    pair = {}
    for src, dst in moves:
        files = [src] if src.is_symlink() or not src.is_dir() else [
            p for p in src.rglob("*") if p.is_symlink() or not p.is_dir()]
        for p in files:
            new = dst / p.relative_to(src) if p != src else dst
            pair[str(p.relative_to(root))] = str(new.relative_to(root))
    old = _ignored(root, list(pair))
    if old is None:
        return []
    want = [pair[o] for o in old]
    return sorted(set(want) - (_ignored(root, want) or set()))


def plan(root, slug):
    if not SLUG_RE.match(slug) or slug in PP.RESERVED_PERSONA_SLUGS:
        raise Refuse("不是人格 slug：%s" % slug)
    src = targets(root, slug)
    if not src:
        raise Refuse("查無人格：%s" % slug)
    cls = PP.persona_class(root, slug)
    if cls is None:
        raise Refuse("查不到人格類別，先補人格檔的 class：%s" % slug)
    if cls in ("fos", "user"):
        raise Refuse("class=%s 不可封存（系統或使用者本人的人格）：%s" % (cls, slug))
    check_unused(root, slug, cls)
    link = [str(p) for p in src if p.is_symlink()]
    if link:
        raise Refuse("是符號連結，搬走會斷，請先處理連結：%s" % "、".join(link))
    arc = PP.personas_dir(root) / "archived"
    moves = [(p, arc / p.name) for p in src]
    hit = [str(d) for _, d in moves if os.path.lexists(d)]
    if hit:
        raise Refuse("archived/ 已有同名，未搬動任何檔：%s" % "、".join(hit))
    bad = exposed(root, moves)
    if bad:
        raise Refuse("這些檔搬過去後不再被 git 忽略，先在 .gitignore 補 personas/archived/ 對應規則：%s" % "、".join(bad))
    return cls, moves


def archived_text(path):
    """人格檔 → (原文, status 改 archived 後的全文)；不是人格檔（無 frontmatter）→ None。"""
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?\n)---\n", text, re.S)
    if not m:
        return None
    fm = m.group(1)
    new, n = re.subn(r"(?m)^status:.*$", "status: archived", fm, count=1)
    return text, "---\n" + (new if n else fm + "status: archived\n") + text[m.end(1):]


def _write(path, text):
    """暫存檔＋替換：寫到一半失敗時原檔不變。"""
    tmp = path.with_name(".%s.tmp%d" % (path.name, os.getpid()))
    try:
        tmp.write_text(text, encoding="utf-8")
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def apply(moves):
    """搬移＋改 status 視為一件事：任一步失敗 → 全部還原再拒絕。"""
    undo = []
    try:
        marks = [(d / "PERSONA.md" if s.is_dir() else d, archived_text(s / "PERSONA.md" if s.is_dir() else s)) for s, d in moves]
        moves[0][1].parent.mkdir(parents=True, exist_ok=True)
        for s, d in moves:
            os.rename(s, d)
            undo.append((os.rename, d, s))
        for f, t in marks:
            if t:
                _write(f, t[1])
                undo.append((_write, f, t[0]))
    except (OSError, ValueError) as e:
        left = []
        for fn, a, b in reversed(undo):
            try:
                fn(a, b)
            except OSError as e2:
                left.append("%s（%s）" % (a, e2))
        raise Refuse("封存失敗，%s：%s" % ("這些沒能還原，請手動處理 " + "、".join(left) if left else "已全部還原", e))


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("slug")
    a.add_argument("--root", type=Path, default=Path.home() / ".ai-core")
    a.add_argument("--apply", action="store_true")
    o = a.parse_args(argv)
    root = o.root.expanduser().resolve()
    try:
        cls, moves = plan(root, o.slug)
        if o.apply:
            apply(moves)
    except (Refuse, OSError, ValueError) as e:
        print(json.dumps({"result": "refused", "slug": o.slug, "reason": str(e)}, ensure_ascii=False))
        return 1
    print(json.dumps({"result": "archived" if o.apply else "preview", "slug": o.slug, "class": cls,
                      "moves": [[str(s.relative_to(root)), str(d.relative_to(root))] for s, d in moves]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
