#!/usr/bin/env python3
"""meme-ledger：梗與流行用語帳（型別 meme，實例 ray:meme）薄包裝。寫入一律經 ledger_store.py（L8 SingleWrite）。

  show   [--all] [--lang zh|en] [--channel CH]        渲染成表（預設不列 expired）
  pick   --brief "主題／講稿關鍵字" [--lang] [--channel] [--top 5]   寫稿前找「剛好接得上」的候選；零命中＝這片不用梗
  add    --section own|net --text 梗 --meaning 意思 [--use-when 情境] [--channel CH] [--lang zh] [--heat hot]
         [--source 出處] [--date YYYY-MM-DD] [--ref ACS:NNN --quote 原話]   （own 必帶 ref＋quote）
  used   ITEM --video SLUG                              回寫用過的片（附加，不重複）
  expire ITEM [--note 理由]                             標過期（heat=expired＋until 今天；不刪）
"""
import argparse, datetime, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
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


def _store_path():
    for d in _xpkg_dirs("ledgers-contract", HERE.parents[2]):
        q = d / "scripts" / "ledger_store.py"
        if q.exists():
            return q
    sys.exit("XPKG_MISSING: skills/ledgers-contract（core-foundation 未安裝或過舊 → /formula-os-deploy）")


STORE = _store_path()
TYPE, PERSONA = "meme", "ray"
PREFIX = {"own": "U", "net": "M"}
TITLE = {"own": "自家梗（使用者說過的）", "net": "網路迷因與流行語"}
KEYS = ("section", "text", "meaning", "source", "date", "use_when", "channels", "lang", "heat", "used_in", "until")


def store(*args):
    r = subprocess.run([sys.executable, str(STORE), *args, "--json"], capture_output=True, text=True)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        sys.exit(r.stderr or r.stdout)
    if not out.get("ok"):
        sys.exit("✗ " + str(out.get("error")))
    return out["result"]


def load():
    res = store("read", TYPE, "--persona", PERSONA)
    path = res.get("path")
    if not path:
        return {"rev": 0, "items": []}
    import yaml
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {"rev": 0, "items": []}


def cell(s):
    return (s or "").replace("|", "／").replace("\n", " ")


def live(doc, a):
    out = []
    for i in doc.get("items", []):
        if not getattr(a, "all", False) and (i.get("heat") == "expired" or i.get("until")):
            continue
        if a.lang and i.get("lang") not in (a.lang, "mix", None):
            continue
        if a.channel and i.get("channels") and a.channel not in i["channels"]:
            continue
        out.append(i)
    return out


def table(rows):
    print("| id | 梗 | 意思 | 適用情境 | 頻道 | 語言 | 熱度 | 出處 | 用過 |\n|---|---|---|---|---|---|---|---|---|")
    for i in rows:
        print("| %s |" % i["id"] + " %s |" * 8 % tuple(cell(i.get(k)) for k in
              ("text", "meaning", "use_when", "channels", "lang", "heat", "source", "used_in")))


def show(a):
    doc = load()
    rows = live(doc, a)
    if not rows:
        print("（meme 帳目前沒有符合的條目）")
        return
    print("# 梗帳（ray:meme，rev %s）\n" % doc.get("rev"))
    for sec in ("own", "net"):
        r = [i for i in rows if i.get("section") == sec]
        if r:
            print("## %s\n" % TITLE[sec])
            table(r)
            print()


def _grams(s):
    s = (s or "").lower()
    toks = set(re.findall(r"[a-z0-9]+", s))
    cjk = re.sub(r"[^一-鿿]", "", s)
    return toks | {cjk[k:k + 2] for k in range(len(cjk) - 1)}


def pick(a):
    q = _grams(a.brief)
    scored = []
    for i in live(load(), a):
        g = _grams(" ".join(str(i.get(k) or "") for k in ("text", "meaning", "use_when")))
        hit = len(q & g)
        if hit:
            scored.append((hit, i))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    if not scored:
        print("（零命中：這片不用梗，照常寫稿）")
        return
    print("候選（只在講稿某處『剛好接得上』才用；接不上就一個都不用）：\n")
    table([i for _, i in scored[:a.top]])


def write(item_id, data, ref=None, quote=None):
    doc = load()
    args = ["set", TYPE, "--persona", PERSONA, "--item", item_id, "--rev", str(doc.get("rev", 0)),
            "--data", json.dumps({k: v for k, v in data.items() if v}, ensure_ascii=False)]
    if ref:
        args += ["--ref", ref, "--quote", quote or ""]
    store(*args)
    print("✓ ray:meme %s" % item_id)


def get(item_id):
    doc = load()
    for i in doc.get("items", []):
        if i["id"] == item_id:
            return i
    sys.exit("✗ 查無 %s（先 show --all）" % item_id)


def keep(i):
    return {k: i.get(k) for k in KEYS}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("show", "pick"):
        p = sp.add_parser(name); p.add_argument("--lang"); p.add_argument("--channel")
        if name == "show":
            p.add_argument("--all", action="store_true")
        else:
            p.add_argument("--brief", required=True); p.add_argument("--top", type=int, default=5)
    p = sp.add_parser("add")
    p.add_argument("--section", required=True, choices=["own", "net"]); p.add_argument("--text", required=True)
    p.add_argument("--meaning", required=True); p.add_argument("--use-when"); p.add_argument("--channel")
    p.add_argument("--lang", choices=["zh", "en", "mix"], default="zh")
    p.add_argument("--heat", choices=["hot", "evergreen", "fading"], default="hot")
    p.add_argument("--source"); p.add_argument("--date"); p.add_argument("--ref"); p.add_argument("--quote")
    p.add_argument("--item")
    p = sp.add_parser("used"); p.add_argument("item"); p.add_argument("--video", required=True)
    p = sp.add_parser("expire"); p.add_argument("item"); p.add_argument("--note")
    a = ap.parse_args()
    if a.cmd == "show":
        return show(a)
    if a.cmd == "pick":
        return pick(a)
    if a.cmd == "add":
        if a.section == "own" and not (a.ref and a.quote):
            sys.exit("✗ own（使用者自己的梗）必帶 --ref {acs}:{NNN} --quote 原話")
        doc = load()
        n = [int(i["id"][1:]) for i in doc.get("items", []) if i["id"][:1] == PREFIX[a.section] and i["id"][1:].isdigit()]
        item = a.item or "%s%d" % (PREFIX[a.section], max(n + [0]) + 1)
        data = {"section": a.section, "text": a.text, "meaning": a.meaning, "use_when": a.use_when,
                "channels": a.channel, "lang": a.lang, "heat": a.heat, "source": a.source,
                "date": a.date or datetime.date.today().isoformat()}
        return write(item, data, a.ref, a.quote)
    i = get(a.item)
    data = keep(i)
    if a.cmd == "used":
        used = [x for x in (i.get("used_in") or "").split(",") if x]
        if a.video not in used:
            used.append(a.video)
        data["used_in"] = ",".join(used)
    else:
        data["heat"] = "expired"
        data["until"] = datetime.date.today().isoformat()
        if a.note:
            data["use_when"] = ((i.get("use_when") or "") + "（過期：%s）" % a.note)[:120]
    write(a.item, data, i.get("ref"), i.get("quote"))


if __name__ == "__main__":
    main()
