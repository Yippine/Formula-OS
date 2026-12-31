#!/usr/bin/env python3
"""review_lessons — 跨片審片律帳本（review-lessons，ReviewLessonLaw 261127）唯一寫入入口。

帳本（261129 KindLaw 拆兩本）：規則帳 ~/.ai-core/videos/review-lessons.yaml（rules：≤12 條 when→then，refs 指向案例 id）＋
案例流水帳 review-lesson-cases（ledger_store 解析 fos 人格 ledgers/review-lesson-cases.ndjson；一列一事件，同 cid 取最後一列）。
逐條對帳單位仍是案例 id X{nn}（審稿包 XL:X{nn}；讀者＝review_pack_gate L0–L5、lesson_gate）。
預設寫入 → ledger_store.append（有 CHANGELOG 可 undo）；--file 指向含 items 的舊式 yaml＝相容模式（文字層插行），寫前後 lint 不比原本多錯才落檔。

處置三分（list 的「處置」欄）：
  閘 {gate}   帳本條寫 gate＝已有機械閘（audit_all 閘名、Illustrate／VoiceLang 子閘、Lesson:LGn＝lesson_gate.py）
  L4 抽查     有 forbid／require regex（review_pack_gate L4）
  逐條對帳    只能人判，審稿包 review.md `## 審片帳對照` 逐條寫判定

用法（--file 可換帳本路徑，測試用）：
  review_lessons.py list [--all] [--channel C] [--genre lesson|story] [--slug S] [--json]
  review_lessons.py add --rule R --quote Q --source S [--at yyMMdd] [--channels a,b] [--genres lesson,story]
                        [--from-slug S] [--except a,b] [--forbid RX] [--require RX] [--gate G]      id 自動遞增
  review_lessons.py retire ID (--by NEWID | --reason 理由)        作廢：retired: true＋superseded_by（衝突以新為準）
  review_lessons.py promote ID --gate G                           升格：補 gate 欄（G 須為已知閘）
  review_lessons.py lint [--json]                                 exit 0 乾淨／1 有錯
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
LESSONS = Path.home() / ".ai-core" / "videos" / "review-lessons.yaml"
ID_RE = re.compile(r"^X(\d+)$")
ITEM_RE = re.compile(r"^- id:\s*(\S+)\s*$", re.M)
GENRES = {"lesson", "story"}
SUB_GATES = {"Illustrate": "ReviewPack", "VoiceLang": "Route", "Lesson": "ReviewPack"}   # 子閘 → 所屬 audit_all／審稿包閘
LESSON_CODES = {"LG1", "LG2", "LG3"}
REQUIRED = ("id", "rule", "quote", "source", "at")
FIELD_ORDER = ("id", "at", "rule", "quote", "source", "channels", "genres", "from_slug", "except", "forbid", "require", "gate", "when")


def known_gates() -> set:
    src = (HERE / "audit_all.py").read_text(encoding="utf-8")
    block = src.split("GATES = {", 1)[1].split("\n}\n", 1)[0]
    return set(re.findall(r'^\s{4}"([A-Z]\w+)":', block, re.M)) | set(SUB_GATES)


def gate_ok(g: str, gates: set | None = None) -> str | None:
    """→ 錯誤訊息或 None。允許 `Name` 或 `Lesson:LGn`。"""
    name, _, code = str(g).partition(":")
    if name not in (gates or known_gates()):
        return "gate「%s」不是已知閘（audit_all GATES ∪ %s）" % (g, "／".join(SUB_GATES))
    if name == "Lesson" and code not in LESSON_CODES:
        return "gate「%s」須寫 Lesson:{%s}" % (g, "|".join(sorted(LESSON_CODES)))
    return None


CASES = "review-lesson-cases"   # 案例流水帳型別（KindLaw 261129）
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

# ledgers-contract 屬 core-foundation 包（XpkgLocateLaw 定位）
LS_DIR = next((x / "scripts" for x in _xpkg_dirs("ledgers-contract", HERE.parents[2])
               if (x / "scripts" / "ledger_store.py").is_file()), HERE.parents[1] / "ledgers-contract" / "scripts")
LOG_BY = "mech:review_lessons"


def _ls():
    if str(LS_DIR) not in sys.path:
        sys.path.insert(0, str(LS_DIR))
    import ledger_store as LS
    return LS


def _log_ctx():
    LS = _ls()
    ctx = LS.Ctx(persona="fos", by=LOG_BY)
    t, _, _ = LS.load(ctx, CASES)
    return LS, ctx, LS.resolve(ctx, t)["path"]


def log_items():
    """案例流水帳 → items（同 cid 取最後一筆 add／obs；被 undo／expire 的列略過；順序＝首次出現）；實例不存在 → None。"""
    try:
        LS, _, path = _log_ctx()
    except Exception:  # noqa: BLE001 — 型別／引擎不在（非 FOS 機器）→ 退回舊式 yaml
        return None
    if not path.exists():
        return None
    rows = LS.event_rows(path)
    dead = {r.get("target") for r in rows if r.get("op") in ("undo", "expire")}
    cur = {}
    for r in rows:
        v = r.get("v") or {}
        if r["id"] in dead or r.get("op") not in ("add", "obs") or not v.get("cid"):
            continue
        cur[str(v["cid"])] = v
    return [dict({"id": cid}, **{k: x for k, x in v.items() if k != "cid"}) for cid, v in cur.items()]


def is_log_mode(path: Path) -> bool:
    return Path(path).expanduser() == LESSONS and log_items() is not None


def load(path: Path) -> tuple:
    """→ (舊式 yaml 全文或 "", items)。預設帳本路徑且案例流水帳在 → 讀流水帳；否則讀 yaml 的 items（相容）。"""
    if is_log_mode(path):
        return "", log_items()
    text = path.read_text(encoding="utf-8")
    return text, (yaml.safe_load(text) or {}).get("items") or []


def put_case(old_items: list, x: dict, op: str) -> list:
    """案例一列 → 流水帳（op=add 新增｜obs 修訂，v＝整條）；lint 不比原本多錯才寫。"""
    new = [y for y in old_items if str(y.get("id")) != str(x["id"])] + [x]
    new_errs = set(lint(new)) - set(lint(old_items))
    if new_errs:
        raise SystemExit("✖ 寫後 lint 新增錯誤，未落檔：\n  " + "\n  ".join(sorted(new_errs)))
    LS, ctx, _ = _log_ctx()
    v = dict({"cid": str(x["id"])}, **{k: val for k, val in x.items() if k != "id" and val not in (None, [])})
    LS.append(ctx, CASES, v=v, op=op, ref=LOG_BY)
    return new


def disposition(x: dict) -> str:
    if x.get("retired"):
        return "作廢→%s" % (x.get("superseded_by") or "—")
    if x.get("gate"):
        return "閘 %s" % x["gate"]
    if x.get("forbid") or x.get("require"):
        return "L4 抽查"
    return "逐條對帳"


def lint(items: list) -> list:
    errs, seen, gates = [], set(), known_gates()
    ids = {str(x.get("id")) for x in items}
    for x in items:
        i = str(x.get("id"))
        if not ID_RE.match(i):
            errs.append("%s：id 須為 X{數字}" % i)
        if i in seen:
            errs.append("%s：id 重複" % i)
        seen.add(i)
        for k in REQUIRED:
            if not str(x.get(k) or "").strip():
                errs.append("%s：缺 %s" % (i, k))
        if x.get("at") and not re.fullmatch(r"\d{6}", str(x["at"])):
            errs.append("%s：at 須為 yyMMdd" % i)
        if set(x.get("genres") or []) - GENRES:
            errs.append("%s：genres 只收 %s" % (i, "／".join(sorted(GENRES))))
        for k in ("channels", "genres", "except"):
            if x.get(k) is not None and not isinstance(x[k], list):
                errs.append("%s：%s 須為清單" % (i, k))
        for k in ("forbid", "require"):
            if x.get(k):
                try:
                    re.compile(x[k])
                except re.error as e:
                    errs.append("%s：%s regex 錯：%s" % (i, k, e))
        if x.get("gate") and (e := gate_ok(x["gate"], gates)):
            errs.append("%s：%s" % (i, e))
        if x.get("retired"):
            sb = x.get("superseded_by")
            if not sb and not x.get("retired_reason"):
                errs.append("%s：作廢須寫 superseded_by 或 retired_reason" % i)
            if sb and str(sb) not in ids:
                errs.append("%s：superseded_by %s 不在帳" % (i, sb))
            elif sb and next((y for y in items if str(y.get("id")) == str(sb)), {}).get("retired"):
                errs.append("%s：superseded_by %s 本身已作廢" % (i, sb))
        elif x.get("superseded_by"):
            errs.append("%s：有 superseded_by 卻沒 retired: true" % i)
    return errs


def ys(v) -> str:
    """單行 YAML 值。"""
    if isinstance(v, list):
        return yaml.safe_dump(v, allow_unicode=True, default_flow_style=True, width=10 ** 6).strip()
    if isinstance(v, bool):
        return "true" if v else "false"
    s = yaml.safe_dump(v, allow_unicode=True, width=10 ** 6).strip()
    return s[:-4].rstrip() if s.endswith("\n...") else s


def _block(text: str, iid: str) -> tuple:
    """→ (start, end) 該條在全文的字元區間；查無 → KeyError。"""
    ms = list(ITEM_RE.finditer(text))
    for k, m in enumerate(ms):
        if m.group(1) == iid:
            end = ms[k + 1].start() if k + 1 < len(ms) else len(text)
            return m.start(), end
    raise KeyError(iid)


def set_fields(text: str, iid: str, kv: dict) -> str:
    a, b = _block(text, iid)
    blk = text[a:b]
    tail = blk[len(blk.rstrip("\n")):]
    lines = blk.rstrip("\n").split("\n")
    for k, v in kv.items():
        line = "  %s: %s" % (k, ys(v))
        idx = next((j for j, ln in enumerate(lines) if re.match(r"^  %s:" % re.escape(k), ln)), None)
        if idx is None:
            lines.append(line)
        else:
            lines[idx] = line
    return text[:a] + "\n".join(lines) + (tail or "\n") + text[b:]


def infer_when(rule: str, path: Path = LESSONS) -> tuple:
    """WhenRequiredLaw（261129）：案例 when 必填 → 規則帳 rules 的 when 最近比對（字詞 Jaccard ≥0.3）；比不到以案例摘要生成。→ (when, 提示)。"""
    if str(LS_DIR) not in sys.path:
        sys.path.insert(0, str(LS_DIR))
    import ledger_view as V
    rules = []
    try:
        rules = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("rules") or []
    except (OSError, yaml.YAMLError, AttributeError):
        rules = []
    q = V.bigrams(rule)
    best = max(((V.jaccard(V.bigrams(str(r.get("when") or "")), q), r) for r in rules if isinstance(r, dict) and r.get("when")),
               key=lambda x: x[0], default=(0, None))
    if best[1] is not None and best[0] >= 0.3:
        return str(best[1]["when"]), "when 取自規則 %s" % best[1].get("id")
    head = re.split(r"[：:。；;，,！!？?\n]", str(rule).strip(), maxsplit=1)[0].strip()[:24]
    return head, "未比到既有情境，when 以案例摘要生成「%s」；同情境請改帶 --when" % head


def next_id(items: list) -> str:
    nums = [int(m.group(1)) for x in items if (m := ID_RE.match(str(x.get("id"))))]
    return "X%02d" % ((max(nums) if nums else 0) + 1)


def write(path: Path, old_items: list, new_text: str) -> list:
    """解析＋lint 不比原本多錯才落檔；→ 新 items。"""
    try:
        items = (yaml.safe_load(new_text) or {}).get("items") or []
    except yaml.YAMLError as e:
        raise SystemExit("✖ 寫後 YAML 解析失敗，未落檔：%s" % e)
    new_errs = set(lint(items)) - set(lint(old_items))
    if new_errs:
        raise SystemExit("✖ 寫後 lint 新增錯誤，未落檔：\n  " + "\n  ".join(sorted(new_errs)))
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(new_text, encoding="utf-8")
    tmp.replace(path)
    return items


def applies(x: dict, ch: str | None, genre: str | None, slug: str | None) -> bool:
    if ch and x.get("channels") and ch not in x["channels"]:
        return False
    if genre and x.get("genres") and genre not in x["genres"]:
        return False
    if slug and ((x.get("from_slug") and slug < str(x["from_slug"])) or slug in (x.get("except") or [])):
        return False
    return True


def _csv(s):
    return [t.strip() for t in s.split(",") if t.strip()] if s else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="review_lessons.py", description=__doc__.split("\n")[0])
    ap.add_argument("--file", default=str(LESSONS))
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("list")
    p.add_argument("--all", action="store_true", help="含作廢條")
    p.add_argument("--channel")
    p.add_argument("--genre", choices=sorted(GENRES))
    p.add_argument("--slug")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("add")
    p.add_argument("--rule", required=True)
    p.add_argument("--quote", required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--at", default=time.strftime("%y%m%d"))
    for k in ("channels", "genres", "except"):
        p.add_argument("--" + k)
    p.add_argument("--from-slug")
    p.add_argument("--forbid")
    p.add_argument("--require")
    p.add_argument("--gate")
    p.add_argument("--when", help="案例情境鍵（必填；省略則比對規則 when／摘要生成）")
    p = sp.add_parser("retire")
    p.add_argument("id")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--by")
    g.add_argument("--reason")
    p = sp.add_parser("promote")
    p.add_argument("id")
    p.add_argument("--gate", required=True)
    p = sp.add_parser("lint")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    path = Path(a.file).expanduser()
    if not path.is_file():
        print("✖ 找不到帳本：%s" % path, file=sys.stderr)
        return 2
    log = is_log_mode(path)
    text, items = load(path)

    def revise(iid, kv):
        if log:
            put_case(items, dict(next(y for y in items if str(y.get("id")) == iid), **kv), "obs")
        else:
            write(path, items, set_fields(text, iid, kv))

    if a.cmd == "list":
        rows = [x for x in items if (a.all or not x.get("retired")) and applies(x, a.channel, a.genre, a.slug)]
        if a.json:
            print(json.dumps([{"id": x["id"], "disposition": disposition(x), "rule": x.get("rule")} for x in rows], ensure_ascii=False, indent=1))
        else:
            for x in rows:
                print("%s｜%s｜%s" % (x["id"], disposition(x), str(x.get("rule") or "")[:40]))
            c = {}
            for x in rows:
                d = disposition(x).split(" ")[0]
                c[d] = c.get(d, 0) + 1
            print("共 %d 條：%s" % (len(rows), "、".join("%s %d" % kv for kv in sorted(c.items()))))
        return 0

    if a.cmd == "lint":
        errs = lint(items)
        if a.json:
            print(json.dumps({"ok": not errs, "errors": errs}, ensure_ascii=False, indent=1))
        else:
            print("review-lessons lint %s（%d 條）" % ("PASS" if not errs else "FAIL", len(items)))
            for e in errs:
                print("  ✖ " + e)
        return 0 if not errs else 1

    if a.cmd == "add":
        for k in ("forbid", "require"):
            if getattr(a, k):
                re.compile(getattr(a, k))
        if a.gate and (e := gate_ok(a.gate)):
            print("✖ " + e, file=sys.stderr)
            return 1
        iid = next_id(items)
        x = {"id": iid, "at": str(a.at), "rule": a.rule, "quote": a.quote, "source": a.source,
             "channels": _csv(a.channels), "genres": _csv(a.genres), "from_slug": a.from_slug, "except": _csv(getattr(a, "except")),
             "forbid": a.forbid, "require": a.require, "gate": a.gate}
        x["when"], why = (a.when.strip(), None) if (a.when or "").strip() else infer_when(a.rule)
        if why:
            print("  ⚠ " + why)
        if log:
            put_case(items, {k: x[k] for k in FIELD_ORDER if x.get(k) not in (None, [])}, "add")
        else:
            blk = "\n".join(("- id: %s" if k == "id" else "  %s: %%s" % k) % ys(x[k]) for k in FIELD_ORDER if x.get(k) not in (None, []))
            new = text.rstrip("\n") + "\n" + blk + "\n"
            write(path, items, new)
        print("✔ 新增 %s｜%s" % (iid, disposition(x)))
        return 0

    ids = {str(x.get("id")) for x in items}
    if a.id not in ids:
        print("✖ 帳本查無 %s" % a.id, file=sys.stderr)
        return 1
    if a.cmd == "retire":
        if a.by and (a.by not in ids or a.by == a.id):
            print("✖ 取代方 %s 不在帳或等於自身" % a.by, file=sys.stderr)
            return 1
        kv = {"retired": True, **({"superseded_by": a.by} if a.by else {"retired_reason": a.reason})}
        revise(a.id, kv)
        print("✔ %s 作廢%s" % (a.id, "，由 %s 取代" % a.by if a.by else "：%s" % a.reason))
        return 0
    if a.cmd == "promote":
        if (e := gate_ok(a.gate)):
            print("✖ " + e, file=sys.stderr)
            return 1
        revise(a.id, {"gate": a.gate})
        print("✔ %s 升格閘 %s" % (a.id, a.gate))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
