#!/usr/bin/env python3
"""ledger_to_note — 帳本 → 給人讀的筆記 md（note-from-ledger；r5 §6.1 RenderLaw：帳本目錄不放 md，人看的樣子落成筆記）。

$$\\text{Note}=\\text{read}([slug{:}]type)\\to\\text{Render}(\\text{state 帳本塊}=\\text{render\\_state}\\mid\\text{state}\\mid\\text{event}\\mid\\text{config}\\mid\\text{snapshot})\\to\\text{frontmatter}\\to\\text{落 notes/\\{domain\\}/references}$$

- 原記錄逐筆保留 ref（＋quote／since／ts），不摘要、不改寫；只讀，不寫帳本。
- 讀取經 ledgers-contract 引擎 ledger_store.read（同名鏈本人格 → fos；前綴＝跨人格、受 audience）。
用法：ledger_to_note.py [slug:]TYPE [--root R] [--persona P] [--since ISO] [--until ISO] [--item ID] [--domain work|life|learning]
                       [--out PATH] [--print]
退出碼：0 成功（印落檔路徑）｜3 型別或實例不存在｜4 被擋（audience）。
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path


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
# <<< PersonaPortsLoader

ENGINE = Path(PP.__file__).resolve().parents[1] / "skills" / "ledgers-contract" / "scripts"
if not (ENGINE / "ledger_store.py").is_file():
    raise ImportError("XPKG_MISSING skills/ledgers-contract/scripts/ledger_store.py（core-foundation 過舊 → /formula-os-deploy）")
sys.path.insert(0, str(ENGINE))
import ledger_core as C  # noqa: E402
import ledger_store as S  # noqa: E402
import ledger_view as V  # noqa: E402


def meta_of(x, keys=("since", "ts", "ref", "quote", "valid_from", "valid_to")):
    parts = []
    for k in keys:
        v = x.get(k)
        if v not in (None, ""):
            parts.append("quote: 「%s」" % v if k == "quote" and v != "—" else "%s: %s" % (k, v))
    return ("   〔%s〕" % "；".join(parts)) if parts else ""


def body_of(r, item=None):
    """帳本 → 本文行（state 帳本塊與 ledger-read／h34 同一渲染；其餘逐筆列、保留 ref）。"""
    shape = r.get("shape")
    if shape == "state" and r.get("sections") is not None:
        doc = dict(r, items=[x for x in r.get("items") or [] if not item or x.get("id") == item])
        return C.PV().render_state(doc).rstrip("\n").splitlines()
    if shape == "state":
        return ["- [%s] %s%s" % (x.get("id"), V._summ(x), meta_of(x)) for x in r.get("items") or []
                if not item or x.get("id") == item]
    if shape == "event":
        out = []
        for x in r.get("records") or []:
            mark = "" if x.get("_status", "active") == "active" else "（%s）" % x["_status"]
            out.append("- %s [%s] %s%s%s" % (x.get("ts"), x.get("op"), V._summ(x.get("v")), mark,
                                             meta_of(x, ("ref", "quote", "valid_from", "valid_to"))))
        return out
    if shape == "config":
        return ["- %s: %s" % (k, json.dumps(v, ensure_ascii=False)) for k, v in (r.get("values") or {}).items()]
    return ["```json", json.dumps(r.get("data"), ensure_ascii=False, indent=1), "```"]


def render_note(ctx, ref, since=None, until=None, item=None, domain=None):
    r = S.read(ctx, ref, since=since, until=until)
    if not r.get("path"):
        raise C.LedgerError(C.EXIT_MISSING, "%s 尚無實例（先查 archived/：三態 active／archived／missing）" % ref)
    t, _, _ = C.load_type(ctx.root, r["type"])
    holder = r.get("holder") or ctx.persona
    domain = domain or ("work" if holder == "hub-work" else "life")
    today = dt.date.today()
    n = len(r.get("items") or r.get("records") or r.get("values") or [])
    title = "%s 帳本：%s（%s）" % (holder, t.get("title") or r["type"], r["type"])
    fm = {"title": title, "persona": PP.current_persona(ctx.root), "domain": domain, "tags": ["ledger", r["type"], holder],
          "status": "published", "created": today.isoformat(),
          "source": "ledger:%s:%s" % (holder, r["type"]), "source_path": str(Path(r["path"]).relative_to(ctx.root.parent))
          if str(r["path"]).startswith(str(ctx.root.parent)) else r["path"]}
    head = "---\n%s---\n" % C.yaml_dump(fm)
    lines = ["# %s" % title, "",
             "> %s。形狀 %s、%s %s 筆%s；產生於 %s，原記錄逐筆保留出處（ref／quote），不摘要。" % (
                 r.get("desc") or t.get("desc") or "", r.get("shape"), "rev %s、" % r["rev"] if r.get("rev") is not None else "",
                 n, "（篩選：%s）" % "、".join(x for x in (since and "since " + since, until and "until " + until,
                                                            item and "item " + item) if x) if (since or until or item) else "",
                 C.now_iso()), ""]
    return head + "\n".join(lines + body_of(r, item)) + "\n", domain, holder, r["type"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="帳本 → 給人讀的筆記 md（note-from-ledger）")
    ap.add_argument("ref", help="[slug:]TYPE")
    for f in ("--root", "--persona", "--since", "--until", "--item", "--out"):
        ap.add_argument(f)
    ap.add_argument("--domain", choices=["work", "life", "learning"])
    ap.add_argument("--print", action="store_true", help="只印到 stdout，不落檔")
    a = ap.parse_args(argv)
    try:
        ctx = S.Ctx(a.root, a.persona)
        text, domain, holder, tid = render_note(ctx, a.ref, a.since, a.until, a.item, a.domain)
    except C.LedgerError as e:
        print("✗ " + e.msg, file=sys.stderr)
        return e.code
    if a.print:
        sys.stdout.write(text)
        return 0
    out = Path(a.out) if a.out else ctx.root / "notes" / domain / "references" / (
        "%s-%s-%s-ledger.md" % (dt.date.today().strftime("%y%m%d"), holder, tid))
    C.atomic_write(out, text)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
