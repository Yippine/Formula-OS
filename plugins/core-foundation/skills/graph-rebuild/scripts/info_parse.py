#!/usr/bin/env python3
"""info_parse：.info.md 的唯一解析器（InfoParseLaw；零 LLM）。graph-rebuild 抽邊與 info-* skill 共用，不得另寫正則。

語法（SSOT＝infos-contract/references/info-schema.formula.md §三）：
  完整行   `主語 -(關係詞)-> 受詞`
  延續行   `-(關係詞)-> 受詞`：沿用上一條完整行的主語；標題後與壞行後主語失效，首行必須完整
  標題、空行只排版；其他任何行都是壞行 → 報「檔:行」，不靜默略過
形狀檔（選配）.ai-core/info/_shape.info.md：`@關係詞 -(值型|值域|基數)-> …`；不算實體，掃描與計數一律排除

用法（在 repo 根執行，或 --root 指定）：
  info_parse.py triples [檔…]        投影成單軌（每行都有主語，供 grep）；無檔＝全部 active；--unconfirmed 只列未確認
  info_parse.py refs SLUG            誰指向 SLUG（檔:行: triple）
  info_parse.py predicates           關係詞頻率（RecallBeforeWrite）
  info_parse.py stats                每檔 JSON：triple_count、unconfirmed、in_degree
  info_parse.py check [檔…]          語法＋身份欄＋形狀驗證；懸空引用只警示
退出碼：0 通過（可含警示）｜1 有壞行或驗證錯誤｜2 參數誤用、檔案不存在
"""
import argparse
import collections
import datetime as dt
import json
import re
import sys
from pathlib import Path

SUFFIX = ".info.md"
SHAPE_NAME = "_shape.info.md"
UNCONFIRMED = "未確認"
VALUE_TYPES = ("ref", "date", "int", "text")
SHAPE_KEYS = ("值型", "值域", "基數")

_FULL = re.compile(r"^(@[^@]+?|[^\s@]\S*) -\(([^)]+)\)-> (\S.*)$")
_CONT = re.compile(r"^-\(([^)]+)\)-> (\S.*)$")
_FRONT = re.compile(r"\A---\r?\n.*?\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_INLINE = re.compile(r"-\([^)]+\)->")
_LIST = re.compile(r"[，、,]")
_KEBAB = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)+$")
_ENTITY = re.compile(r"^[^\s#]+$")

Triple = collections.namedtuple("Triple", "subject predicate object line")


def parse(text):
    """回傳 (triples, errors)；errors 元素＝(行號, 說明)。行號以整個檔案起算。"""
    m = _FRONT.match(text)
    offset = text[:m.end()].count("\n") if m else 0
    triples, errors, subject = [], [], None
    for n, raw in enumerate((text[m.end():] if m else text).splitlines(), offset + 1):
        line = raw.rstrip()
        if not line:
            continue
        if re.match(r"^#{1,6} ", line):
            subject = None
            continue
        full = _FULL.match(line)
        if full:
            subject = full[1]
            triples.append(Triple(full[1], full[2], full[3], n))
            continue
        cont = _CONT.match(line)
        if cont and subject:
            triples.append(Triple(subject, cont[1], cont[2], n))
        elif cont:
            errors.append((n, f"延續行沒有主語（標題後或壞行後的首行必須完整）：{line}"))
        else:
            errors.append((n, f"不是 triple：{line}"))
            subject = None      # 壞行後不沿用舊主語，免得把事實掛到錯的人身上
    return triples, errors


def split_object(obj):
    """回傳 (值, 是否未確認)。`未確認`→('', True)；`未確認:x`→('x', True)。"""
    if not obj.startswith(UNCONFIRMED):
        return obj, False
    return obj[len(UNCONFIRMED):].lstrip(":：").strip(), True


def read_text(path):
    """BOM 檔也認得 frontmatter。"""
    return Path(path).read_text(encoding="utf-8-sig", errors="replace")


def slug_of_ref(ref):
    return ref.split("#", 1)[0]


def slug_of_path(path):
    name = Path(path).name
    return name[:-len(SUFFIX)] if name.endswith(SUFFIX) else Path(name).stem


def is_info(path):
    return Path(path).name.endswith(SUFFIX) and Path(path).name != SHAPE_NAME


def is_active(rel):
    """info 目錄內、不在 archived/ 下的實體檔；封存檔不當引用目標（引用它＝懸空）。rel＝相對 repo 根。"""
    return in_info_dir(rel) and "archived" not in Path(rel).parts[2:-1]


def in_info_dir(rel):
    """只有 .ai-core/info/ 下的才是實體；任務目錄裡的草稿、實驗樣本不成邊。"""
    return is_info(rel) and Path(rel).parts[:2] == (".ai-core", "info")


def ref_target(triple, exists, shape):
    """受詞若是實體引用 → 目標 slug，否則 None。exists(slug)→bool。
    引用 ⇔ 已有該 slug 的檔 ∨ 形狀宣告 ref ∨ 小寫含連字號 slug（尚未建檔的懸空引用）。"""
    value, _ = split_object(triple.object)
    slug = slug_of_ref(value)
    if not slug or not _ENTITY.match(slug) or (" " in value):
        return None
    declared = shape.get(triple.predicate, {}).get("值型")
    if declared and declared != "ref":
        return None
    if exists(slug) or declared == "ref" or _KEBAB.match(slug):
        return slug
    return None


# ── 形狀檔 ───────────────────────────────────────────────
def load_shape(info_dir):
    """回傳 (shape, errors)；無檔＝({}, [])。"""
    path = Path(info_dir) / SHAPE_NAME
    if not path.is_file():
        return {}, []
    triples, errors = parse(read_text(path))
    errors = list(errors)
    shape = collections.defaultdict(dict)
    for t in triples:
        if not t.subject.startswith("@"):
            errors.append((t.line, f"形狀檔主語須為 @關係詞：{t.subject}"))
        elif t.predicate not in SHAPE_KEYS:
            errors.append((t.line, f"形狀檔只認 {'／'.join(SHAPE_KEYS)}：{t.predicate}"))
        elif t.predicate == "值型" and t.object not in VALUE_TYPES:
            errors.append((t.line, f"值型只認 {'／'.join(VALUE_TYPES)}：{t.object}"))
        elif t.predicate == "基數" and not re.fullmatch(r"[1-9]\d*", t.object):
            errors.append((t.line, f"基數須為正整數：{t.object}"))
        elif t.predicate in shape[t.subject[1:]]:
            errors.append((t.line, f"重複宣告 {t.subject} 的{t.predicate}"))
        else:
            shape[t.subject[1:]][t.predicate] = t.object
    return dict(shape), errors


def _type_ok(kind, value):
    if kind == "int":
        return re.fullmatch(r"[+-]?\d+", value) is not None
    if kind == "date":
        try:
            dt.date.fromisoformat(value)
            return len(value) == 10
        except ValueError:
            return False
    if kind == "ref":
        return _ENTITY.match(slug_of_ref(value)) is not None and " " not in value
    return True


# ── 檢查 ─────────────────────────────────────────────────
def check_identity(text, slug):
    m = _FRONT.match(text)
    if not m:
        return [(1, "缺 frontmatter")]
    keys = dict(re.findall(r"^([A-Za-z_]+):[ \t]*(.*?)[ \t]*$", m[0], re.M))
    out = [(1, f"frontmatter 缺 {k}") for k in ("slug", "title", "status", "created", "modified") if not keys.get(k)]
    if "type" in keys:
        out.append((1, "frontmatter 不得有 type（分類寫成 -(是)->）"))
    if keys.get("slug") and keys["slug"].strip("\"'") != slug:
        out.append((1, f"slug 與檔名不符：{keys['slug']} ≠ {slug}"))
    return out


def check_triples(triples, slug, exists, shape):
    """回傳 (errors, warnings)。"""
    errors, warnings = [], []
    subjects = {t.subject for t in triples}
    seen, groups = set(), collections.defaultdict(list)
    for t in triples:
        if slug_of_ref(t.subject) != slug:
            errors.append((t.line, f"一檔一主語：{t.subject} 不屬於 {slug}"))
        if t[:3] in seen:
            warnings.append((t.line, f"重複：{t.subject} -({t.predicate})-> {t.object}"))
        seen.add(t[:3])
        groups[t.subject, t.predicate].append(t)
        value, unconfirmed = split_object(t.object)
        rule = shape.get(t.predicate, {})
        if _INLINE.search(t.object):
            warnings.append((t.line, f"疑似一行兩條，請拆行：{t.object}"))
        parts = [x.strip() for x in _LIST.split(value)]
        if len(parts) > 1 and all(_KEBAB.match(slug_of_ref(x)) or exists(slug_of_ref(x)) for x in parts):
            warnings.append((t.line, f"疑似逗號多值，請一值一行：{value}"))
        if not unconfirmed:
            if "值型" in rule and not _type_ok(rule["值型"], value):
                errors.append((t.line, f"值型應為 {rule['值型']}：-({t.predicate})-> {value}"))
            if "值域" in rule and value not in [x.strip() for x in rule["值域"].split("|")]:
                errors.append((t.line, f"值域外（{rule['值域']}）：-({t.predicate})-> {value}"))
        target = ref_target(t, exists, shape)
        if target == slug:
            if "#" in value and value not in subjects:
                errors.append((t.line, f"中介節點沒有定義行：{value}"))
        elif target and not exists(target):
            warnings.append((t.line, f"懸空引用（尚無檔）：{target}"))
    for (subject, predicate), items in groups.items():
        limit = shape.get(predicate, {}).get("基數")
        if limit and len(items) > int(limit):
            errors.append((items[-1].line, f"基數上限 {limit}：{subject} -({predicate})-> 有 {len(items)} 筆"))
    return errors, warnings


# ── CLI ──────────────────────────────────────────────────
class Corpus:
    def __init__(self, root):
        self.root = Path(root)
        self.info = self.root / ".ai-core" / "info"
        self.files = sorted(p for p in self.info.rglob("*" + SUFFIX)
                            if is_active(p.relative_to(self.root)))
        self.slugs = {slug_of_path(p) for p in self.files}
        self.shape, self.shape_errors = load_shape(self.info)
        self.bad = 0

    def exists(self, slug):
        return slug in self.slugs

    def rel(self, path):
        try:
            return str(Path(path).relative_to(self.root))
        except ValueError:
            return str(path)

    def report(self, path, items, level="錯誤"):
        for line, msg in sorted(items):
            print(f"{self.rel(path)}:{line}: {level}：{msg}", file=sys.stderr)
        if level == "錯誤":
            self.bad += len(items)

    def read(self, path):
        triples, errors = parse(read_text(path))
        self.report(path, errors)
        return triples


def fmt(t):
    return f"{t.subject} -({t.predicate})-> {t.object}"


def cmd_triples(c, args):
    for path in args.files or c.files:
        for t in c.read(path):
            if not args.unconfirmed or split_object(t.object)[1]:
                print(fmt(t))


def cmd_refs(c, args):
    for path in c.files:
        if slug_of_path(path) == args.slug:
            continue
        for t in c.read(path):
            if slug_of_ref(split_object(t.object)[0]) == args.slug:
                print(f"{c.rel(path)}:{t.line}: {fmt(t)}")


def cmd_predicates(c, args):
    count = collections.Counter(t.predicate for p in c.files for t in c.read(p))
    for name, n in sorted(count.items(), key=lambda x: (-x[1], x[0])):
        print(f"{n}\t{name}")


def cmd_stats(c, args):
    parsed = {p: c.read(p) for p in c.files}
    in_degree = collections.Counter()
    for p, triples in parsed.items():
        in_degree.update({r for t in triples if (r := ref_target(t, c.exists, c.shape))} - {slug_of_path(p)})
    print(json.dumps([{
        "path": c.rel(p), "slug": slug_of_path(p), "triple_count": len(ts),
        "unconfirmed": sum(split_object(t.object)[1] for t in ts), "in_degree": in_degree[slug_of_path(p)],
    } for p, ts in parsed.items()], ensure_ascii=False, indent=2))


def cmd_check(c, args):
    c.report(c.info / SHAPE_NAME, c.shape_errors)
    warned = unconfirmed = total = 0
    files = args.files or c.files
    same_slug = collections.defaultdict(list)
    for path in c.files:
        same_slug[slug_of_path(path)].append(path)
    for path in files:
        slug = slug_of_path(path)
        triples = c.read(path)
        c.report(path, check_identity(read_text(path), slug))
        errors, warnings = check_triples(triples, slug, c.exists, c.shape)
        c.report(path, errors)
        others = [c.rel(p) for p in same_slug[slug] if p.resolve() != Path(path).resolve()]
        if others:      # slug 全庫唯一；重複時圖無法決定指向誰，引用變未解析
            warnings.append((1, f"slug 重複，引用無法決定指向誰：{'、'.join(others)}"))
        c.report(path, warnings, "警示")
        warned += len(warnings)
        total += len(triples)
        unconfirmed += sum(split_object(t.object)[1] for t in triples)
    print(f"{'FAIL' if c.bad else 'PASS'}：{len(files)} 檔 {total} 條，錯誤 {c.bad}、警示 {warned}、未確認 {unconfirmed}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="info 單一解析器：投影、反查、統計、檢查")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=".", help="repo 根（預設目前目錄）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("triples", parents=[common])
    p.add_argument("files", nargs="*")
    p.add_argument("--unconfirmed", action="store_true")
    sub.add_parser("refs", parents=[common]).add_argument("slug")
    sub.add_parser("predicates", parents=[common])
    sub.add_parser("stats", parents=[common])
    sub.add_parser("check", parents=[common]).add_argument("files", nargs="*")
    args = ap.parse_args(argv)
    if not (Path(args.root) / ".ai-core").is_dir():
        ap.error(f"{args.root} 下沒有 .ai-core，請在 repo 根執行或給 --root")
    missing = [f for f in getattr(args, "files", []) if not Path(f).is_file()]
    if missing:
        ap.error(f"檔案不存在：{'、'.join(missing)}")
    corpus = Corpus(args.root)
    globals()[f"cmd_{args.cmd}"](corpus, args)
    return 1 if corpus.bad else 0


if __name__ == "__main__":
    sys.exit(main())
