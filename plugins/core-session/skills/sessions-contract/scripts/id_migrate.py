#!/usr/bin/env python3
"""id_migrate.py — IdFormatLaw W4 回溯改名（261115 hub-system-unify；規則 SSOT＝references/id-format-law.formula.md）

既有 ACS `{yyMMdd}-{hhmmss}-{slug}` → `{yyMMdd}-{slug}`；無日期前綴 task → `{TASK.md created yyMMdd}-{name}`；
同卡 task 與 ACS slug 不同 → task 改用 ACS slug（日期仍取 task）。一次改完、不留別名。

子命令：
  plan      產 old→new 對照表（純讀；只寫 --out 對照檔）；預設順帶估算改動檔數
  apply     靜止閘 → (a) 全文替換 → (b) 檔名改名 → (c) 目錄改名 → git index 同步（git mv 等價）→ 寫 applied 紀錄
  rollback  依 applied 紀錄反向：目錄／檔名改回 → git index 改回 → 內容由備份逐檔還原（sha 比對）
  verify    掃舊 id 殘留（排除 id-migrate-* 對照檔與備份），回報數量與前 20 例

回滾不用「反向替換」：同卡同名後 ACS 與 task 新名可能相同、新名也可能早已出現在原文，反向替換不可逆；
活卡逐卡跳過（id-format-law.formula.md）：apply 預設先偵測活卡——
執行中 Claude 視窗（claude agents --json）綁定的 ACS（session-mode 檔／SESSION.md develop_ccs、discuss_ccs）、
10 分鐘內有寫入的 ACS／task 目錄、與活 ACS 同卡／同 SESSION task 的 task——這些本輪不改目錄名，
留到下次重跑（plan 只收舊格式，自然補上）；別的 id 的引用與檔名照常替換（含活卡目錄內）。歷次 applied 對照表進 carry，
重跑時一併替換殘留舊引用。--no-skip-live＝舊行為（全域靜止閘，任一視窗活著就整批拒絕）。
因此 apply 改每個檔前先備份原檔（--backup-dir，預設 ~/.cache/id-migrate/{ts}/），rollback 由備份還原。
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import id_format as idf  # noqa: E402

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

QUIET_SECONDS = 600
CACHE = Path(os.environ.get("ID_MIGRATE_CACHE") or (Path.home() / ".cache" / "id-migrate"))   # 備份＋紀錄只放這裡，禁進 repo
SKIP_DIRS = {".git", "node_modules", ".cache", "__pycache__", ".venv", "venv", ".next", ".tox"}
# CodeFixtureLaw（261116 交辦 033）：.claude 下測試資料與改名腳本本身的新舊 id 字面是刻意寫的，不替換
# （舊事故：test_guard_mapper_boundary 的舊 id 被換成新 id，測試變成 old==new 而失效）
CODE_FIXTURE_DIRS = {"tests", "fixtures"}
CODE_SELF_PREFIX = "id_migrate"
BIN_EXT = {
    "jpg", "jpeg", "png", "gif", "webp", "bmp", "ico", "tif", "tiff", "heic", "psd", "mp4", "mov", "mkv", "webm",
    "avi", "m4v", "mp3", "wav", "m4a", "flac", "ogg", "aac", "opus", "pdf", "zip", "gz", "tgz", "xz", "bz2", "7z",
    "rar", "tar", "db", "sqlite", "sqlite3", "db-wal", "db-shm", "docx", "xlsx", "pptx", "doc", "xls", "ppt", "xmind",
    "woff", "woff2", "ttf", "otf", "eot", "bin", "exe", "dll", "so", "class", "jar", "pyc", "npy", "npz", "pt", "onnx",
    "safetensors", "ckpt", "vhdx", "iso", "dmg", "key", "numbers", "pages",
}
MAX_TEXT = 32 * 1024 * 1024
OWN_PREFIX = "id-migrate-"          # 對照／紀錄檔一律此前綴，替換與 verify 皆排除
ACS_OLD_RE = re.compile(rb"(?<![0-9])\d{6}-\d{6}-[a-z0-9]+(?:-[a-z0-9]+)*")
ANNOT_RE = re.compile(r"\s*\[[^\]]*\]\s*$")
CREATED_RE = re.compile(r"^created:\s*[\"']?(\d{4})-(\d{2})-(\d{2})", re.M)
TASK_FIELD_RE = re.compile(r"^task:\s*(.*?)\s*$", re.M)


# ───────────────────────── 共用 ─────────────────────────
def now_ts():
    return dt.datetime.now().strftime("%y%m%d-%H%M%S")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def frontmatter(text):
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end > 0:
            return text[3:end]
    return ""


def read_text(p):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def default_kc_root():
    here = Path(__file__).resolve().parent
    try:
        common = subprocess.run(["git", "-C", str(here), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
        return str(Path(common).parent)
    except Exception:
        return str(here.parents[3])


def trie_pattern(words):
    """bytes 字詞集合 → 不回溯友善的 trie 交替正則（長詞自然優先）。"""
    trie = {}
    for w in words:
        node = trie
        for ch in w:
            node = node.setdefault(ch, {})
        node[None] = True

    def build(node):
        end = None in node
        alts = []
        for ch in sorted(k for k in node if k is not None):
            alts.append(re.escape(bytes([ch])) + build(node[ch]))
        if not alts:
            return b""
        body = alts[0] if len(alts) == 1 else b"(?:" + b"|".join(alts) + b")"
        if end:
            return b"(?:" + body + b")?"
        return body
    return build(trie)


# ───────────────────────── 掃描來源 ─────────────────────────
def list_acs(ai):
    out = []
    sdir = Path(ai) / "sessions"
    for where, base in (("active", sdir), ("archived", sdir / "archived")):
        if not base.is_dir():
            continue
        for d in sorted(base.iterdir()):
            if d.is_dir() and not d.is_symlink() and d.name != "archived" and not d.name.startswith("."):
                out.append({"name": d.name, "where": where, "path": str(d)})
    return out


def list_tasks(ai):
    out = []
    tdir = Path(ai) / "tasks"
    if not tdir.is_dir():
        return out
    for d in sorted(tdir.iterdir()):
        if d.is_dir() and not d.is_symlink() and d.name != "archived" and not d.name.startswith("."):
            out.append({"name": d.name, "where": "active", "path": str(d)})
    adir = tdir / "archived"
    if adir.is_dir():
        for day in sorted(adir.iterdir()):
            if not (day.is_dir() and re.fullmatch(r"\d{6}", day.name)):
                continue
            for d in sorted(day.iterdir()):
                if d.is_dir() and not d.is_symlink() and not d.name.startswith("."):
                    out.append({"name": d.name, "where": "archived/" + day.name, "path": str(d)})
    return out


def task_created(path):
    t = Path(path) / "TASK.md"
    if not t.is_file():
        return None, "無 TASK.md"
    m = CREATED_RE.search(frontmatter(read_text(t)))
    if not m:
        return None, "TASK.md 缺 created"
    return "%s%s%s" % (m.group(1)[2:], m.group(2), m.group(3)), None


def _names(v):
    if v is None:
        return []
    if isinstance(v, str):
        s = ANNOT_RE.sub("", v).strip().strip("\"'")
        return [s] if s else []
    if isinstance(v, dict):
        return [n for x in v.values() for n in _names(x)]
    if isinstance(v, list):
        return [n for x in v for n in _names(x)]
    return []


def load_cards(ai):
    """回 [{id, tasks[], acs[]}]；hub-cards*.yaml：{repo: {卡名: {Task, ACS, ...}}}。"""
    cards = []
    sdir = Path(ai) / "sessions"
    for f in sorted(sdir.glob("hub-cards*.yaml")):
        if yaml is None:
            raise SystemExit("需要 PyYAML 讀 hub cards")
        try:
            data = yaml.safe_load(read_text(f)) or {}
        except yaml.YAMLError as e:
            raise SystemExit("hub cards 解析失敗 %s：%s" % (f, e))
        for repo, cs in data.items():
            if not isinstance(cs, dict) or str(repo).startswith("_"):
                continue
            for name, fields in cs.items():
                if not isinstance(fields, dict):
                    continue
                cards.append({"id": "%s:%s/%s" % (f.name, repo, name),
                              "tasks": _names(fields.get("Task")), "acs": _names(fields.get("ACS"))})
    return cards


def session_task(path):
    m = TASK_FIELD_RE.search(frontmatter(read_text(Path(path) / "SESSION.md")))
    if not m:
        return None
    v = m.group(1).strip().strip("\"'")
    return v if v and v not in ("null", "~") else None


ENTITY_DIRS = ("projects", "schedule", "agents", "repos", "notes", "videos", "images", "info", "chat", "hubs",
               "personas", "templates", "plugins", "audio", "workflows")


def protected_words(kc_root, ai):
    """與 task 同名就只准路徑／欄位形式替換的識別字：KC skill／agent／hook 名＋.ai-core 其他實體名（深度 ≤ 4，略過 resources）。"""
    words = set()
    for base in (Path(kc_root) / ".claude" / "skills", Path(kc_root) / ".claude" / "agents",
                 Path(kc_root) / ".claude" / "hooks"):
        if base.is_dir():
            for p in base.iterdir():
                words.add(p.stem if p.is_file() else p.name)
    for d in ENTITY_DIRS:
        root = Path(ai) / d
        if not root.is_dir():
            continue
        depth0 = len(root.parts)
        for dp, dns, fns in os.walk(root):
            dns[:] = [x for x in dns if x not in SKIP_DIRS and x != "resources"]
            if len(Path(dp).parts) - depth0 >= 4:
                dns[:] = []
            for n in dns + fns:
                words.add(n.rsplit(".", 1)[0] if "." in n else n)
    return words


def references_dir(ai):
    return Path(ai) / "tasks" / "260101-demo-ef35c4" / "references"


def load_carry(ai):
    """歷次 complete 的 applied 紀錄 → 只做內容／檔名替換的舊→新對照（目錄已改過）。"""
    out, seen = [], set()
    for f in sorted(CACHE.glob("*/" + OWN_PREFIX + "applied-*.json")) if CACHE.is_dir() else []:
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if rec.get("status") != "complete":
            continue
        pl = rec.get("plan", {})
        for kind in ("acs", "tasks"):
            for e in pl.get(kind, []) + [x for x in pl.get("carry", []) if x.get("kind") == kind]:
                if e["old"] in seen:
                    continue
                seen.add(e["old"])
                out.append({"kind": kind, "old": e["old"], "new": e["new"], "match": e.get("match", "bare")})
    return out


# ───────────────────────── plan ─────────────────────────
def build_plan(ai, kc_root, extra=()):
    ai = str(Path(ai).resolve())
    plan = {"version": 1, "generated": dt.datetime.now().isoformat(timespec="seconds"), "ai_core": ai,
            "kc_root": str(kc_root), "extra_repos": [str(Path(e).resolve()) for e in extra],
            "acs": [], "tasks": [], "blocked": [], "manual": [], "multi_ref_tasks": [], "long_slugs": [],
            "card_slug_renames": 0, "already_new": {"acs": 0, "tasks": 0}, "carry": load_carry(ai)}

    # ── ACS
    acs_all = list_acs(ai)
    by_name = {}
    for a in acs_all:
        by_name.setdefault(a["name"], []).append(a)
    taken = {a["name"] for a in acs_all if not idf.OLD_ID_RE.match(a["name"])}
    acs_map = {}
    for name in sorted(by_name):
        copies = by_name[name]
        if not idf.OLD_ID_RE.match(name):
            plan["already_new"]["acs"] += len(copies)
            continue
        if len(copies) > 1:
            plan["blocked"].append({"kind": "acs-duplicate", "id": name, "paths": [c["path"] for c in copies],
                                    "why": "同一 ACS id 同時存在多份（active／archived），須人工判定留哪份後再跑"})
            continue
        slug = idf.slug_of(name)
        new = next(c for c in idf.candidates(slug, dt.datetime.strptime(name[:6], "%y%m%d")) if c not in taken)
        taken.add(new)
        acs_map[name] = new
        plan["acs"].append({"old": name, "new": new, "where": copies[0]["where"], "path": copies[0]["path"],
                            "collision": new != "%s-%s" % (name[:6], slug)})
        if len(slug) > idf.SLUG_MAX:
            plan["long_slugs"].append({"kind": "acs", "id": new, "len": len(slug)})

    # ── 同卡配對
    cards = load_cards(ai)
    task_cards, task_acs, acs_tasks = {}, {}, {}
    for c in cards:
        for t in c["tasks"]:
            task_cards.setdefault(t, set()).add(c["id"])
            for a in c["acs"]:
                task_acs.setdefault(t, set()).add(a)
                acs_tasks.setdefault(a, set()).add(t)
    for a in acs_all:
        t = session_task(a["path"])
        if t:
            task_acs.setdefault(t, set()).add(a["name"])
            acs_tasks.setdefault(a["name"], set()).add(t)

    # ── task
    tasks_all = list_tasks(ai)
    tby = {}
    for t in tasks_all:
        tby.setdefault(t["name"], []).append(t)
    renamed_names = set()
    proposals = []
    for name in sorted(tby):
        copies = tby[name]
        if len(copies) > 1:
            for c in copies:
                plan["manual"].append({"kind": "task", "name": name, "path": c["path"],
                                       "why": "同名多份（%d 份），全文替換無法區分" % len(copies)})
            continue
        t = copies[0]
        prefixed = bool(idf.PREFIX_RE.match(name))
        base = idf.slug_of(name)
        if not idf.SLUG_RE.match(base):
            if not prefixed:
                plan["manual"].append({"kind": "task", "name": name, "path": t["path"],
                                       "why": "名稱非英文 kebab-case，裸詞替換會誤傷正文"})
            continue
        # 同卡同名
        target_slug, reason, pair = base, "date", None
        cs, ac = task_cards.get(name, set()), task_acs.get(name, set())
        if len(cs) > 1 or len(ac) > 1:
            plan["multi_ref_tasks"].append({"task": name, "cards": sorted(cs), "acs": sorted(ac)})
        elif len(ac) == 1:
            a = next(iter(ac))
            if len(acs_tasks.get(a, ())) == 1:
                aslug = idf.slug_of(a)
                if aslug != base and idf.SLUG_RE.match(aslug):
                    target_slug, reason, pair = aslug, "card-slug", a
            else:
                plan["multi_ref_tasks"].append({"task": name, "cards": sorted(cs), "acs": sorted(ac),
                                                "why": "ACS 被多個 task 引用：%s" % sorted(acs_tasks[a])})
        if prefixed and reason == "date":
            plan["already_new"]["tasks"] += 1
            continue
        if prefixed:
            date = name[:6]
        else:
            date, why = task_created(t["path"])
            if not date:
                plan["manual"].append({"kind": "task", "name": name, "path": t["path"], "why": why})
                continue
        proposals.append((name, t, date, target_slug, reason, pair))
        renamed_names.add(name)

    ttaken = {n for n in tby if n not in renamed_names}
    for name, t, date, slug, reason, pair in proposals:
        cand = "%s-%s" % (date, slug)
        new = cand
        k = 2
        while new in ttaken:
            new = "%s-%d" % (cand, k)
            k += 1
        ttaken.add(new)
        plan["tasks"].append({"old": name, "new": new, "where": t["where"], "path": t["path"], "reason": reason,
                              "acs": pair, "collision": new != cand})
        if reason == "card-slug":
            plan["card_slug_renames"] += 1
        if len(slug) > idf.SLUG_MAX:
            plan["long_slugs"].append({"kind": "task", "id": new, "len": len(slug)})

    # ── 替換模式：無連字號或與 skill／agent 同名 → 只換 tasks/ 路徑形式
    prot = protected_words(kc_root, ai)
    for e in plan["tasks"]:
        e["match"] = "path" if ("-" not in e["old"] or e["old"] in prot) else "bare"
    return plan


# ───────────────────────── 替換引擎 ─────────────────────────
class Replacer:
    def __init__(self, plan):
        carry = plan.get("carry", [])
        acs = plan["acs"] + [c for c in carry if c["kind"] == "acs"]
        tasks = plan["tasks"] + [c for c in carry if c["kind"] == "tasks"]
        self.acs = {e["old"].encode(): e["new"].encode() for e in acs}
        self.task_all = {e["old"].encode(): e["new"].encode() for e in tasks}
        bare = [e["old"].encode() for e in tasks if e.get("match") == "bare"]
        self.task_re = None
        if self.task_all:
            all_p = trie_pattern(self.task_all)
            # 路徑／欄位形式（所有 task 皆換）：tasks/[archived/yyMMdd/]x、task:x、task: "x"、Task: x、task_name: x
            pre = rb"tasks/(?:archived/\d{6}/)?|(?<![A-Za-z0-9_])(?:task|Task|task_name)[\"']?:[ \t]*[\"']?"
            pat = rb"(?P<p>" + pre + rb")(?P<a>" + all_p + rb")(?![A-Za-z0-9_-])"
            if bare:
                pat += rb"|(?<![A-Za-z0-9_/.\-])(?P<b>" + trie_pattern(bare) + rb")(?![A-Za-z0-9_-])"
            self.task_re = re.compile(pat)

    def _acs_sub(self, m):
        s = m.group(0)
        cut = s
        while True:
            if cut in self.acs:
                return self.acs[cut] + s[len(cut):]
            i = cut.rfind(b"-")
            if i <= 13:          # 不可再短於 yyMMdd-hhmmss-x
                return s
            cut = cut[:i]

    def _task_sub(self, m):
        if m.group("a") is not None:
            return m.group("p") + self.task_all[m.group("a")]
        return self.task_all[m.group("b")]

    def sub(self, data):
        out = ACS_OLD_RE.sub(self._acs_sub, data) if self.acs else data
        if self.task_re is not None:
            out = self.task_re.sub(self._task_sub, out)
        return out

    def name_sub(self, name):
        """檔名／非主目錄名：只換嵌入的 ACS id（task 名不換檔名，避免誤傷）。"""
        b = name.encode("utf-8", "surrogateescape")
        nb = ACS_OLD_RE.sub(self._acs_sub, b) if self.acs else b
        return nb.decode("utf-8", "surrogateescape")


def scan_roots(plan, extra=()):
    """(root, 排除目錄 realpath 集合)；KC .claude 排除 worktrees。"""
    roots = [(plan["ai_core"], set())]
    kc_claude = Path(plan["kc_root"]) / ".claude"
    if kc_claude.is_dir():
        roots.append((str(kc_claude), {str((kc_claude / "worktrees").resolve())}))
    for e in list(plan.get("extra_repos", [])) + [str(Path(x).resolve()) for x in extra]:
        if Path(e).exists():
            roots.append((e, set()))
    return roots


def iter_files(roots, extra_excl=()):
    seen = set()
    excl_all = {str(Path(x).resolve()) for x in extra_excl}
    for root, excl in roots:
        excl = excl | excl_all
        code = os.path.basename(os.path.normpath(root)) == ".claude"
        for dp, dns, fns in os.walk(root, followlinks=False):
            dns[:] = [d for d in dns if d not in SKIP_DIRS and str(Path(dp, d).resolve()) not in excl
                      and not (code and d in CODE_FIXTURE_DIRS)]
            for fn in fns:
                p = os.path.join(dp, fn)
                if fn.startswith(OWN_PREFIX) or os.path.islink(p) or (code and fn.startswith(CODE_SELF_PREFIX)):
                    continue
                rp = os.path.realpath(p)
                if rp in seen:
                    continue
                seen.add(rp)
                yield p


def load_text(p):
    ext = p.rsplit(".", 1)[-1].lower() if "." in os.path.basename(p) else ""
    if ext in BIN_EXT or "graph.db" in os.path.basename(p):
        return None
    try:
        if os.path.getsize(p) > MAX_TEXT:
            return None
        with open(p, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if b"\x00" in data[:8192]:
        return None
    return data


def compute_changes(plan, extra=(), excl=(), name_excl=()):
    rep = Replacer(plan)
    roots = scan_roots(plan, extra)
    content = []
    for p in iter_files(roots, excl):
        data = load_text(p)
        if data is None:
            continue
        if rep.sub(data) != data:
            content.append(p)
    # 檔名／子目錄名（主目錄另計）；由下而上，計算時用原路徑
    primary = {e["path"] for e in plan["acs"]} | {e["path"] for e in plan["tasks"]}
    names = []
    seen = set()
    for root, rexcl in roots:
        rexcl = rexcl | {str(Path(x).resolve()) for x in list(excl) + list(name_excl)} | set(map(str, name_excl))
        for dp, dns, fns in os.walk(root, topdown=False, followlinks=False):
            if any(part in SKIP_DIRS for part in Path(dp).parts) or any(dp == x or dp.startswith(x + os.sep) for x in rexcl):
                continue
            for n in fns + dns:
                p = os.path.join(dp, n)
                if p in primary or n.startswith(OWN_PREFIX) or n in SKIP_DIRS:
                    continue
                nn = rep.name_sub(n)
                if nn != n and os.path.realpath(p) not in seen:
                    seen.add(os.path.realpath(p))
                    names.append((p, os.path.join(dp, nn)))
    dirs = [(e["path"], str(Path(e["path"]).with_name(e["new"]))) for e in plan["acs"] + plan["tasks"]]
    return content, names, dirs


# ───────────────────────── 靜止閘 ─────────────────────────
def _ts(s):
    try:
        t = dt.datetime.fromisoformat(str(s))
        return t.timestamp() if t.tzinfo else t.replace(tzinfo=None).timestamp()
    except (TypeError, ValueError):
        return None


def quiet_check(plan, now=None, per_card=False):
    """per_card＝True（活卡逐卡跳過）：session-mode 心跳不擋整批，改由 detect_live 逐卡跳過。"""
    now = now or dt.datetime.now().timestamp()
    busy = []
    state = Path(plan["kc_root"]) / ".claude" / "state"
    if state.is_dir():
        for f in ([] if per_card else state.glob("session-mode-*.json")):
            times = [f.stat().st_mtime]
            try:
                d = json.loads(read_text(f) or "{}")
                times += [x for x in (_ts(d.get(k)) for k in ("last_heartbeat", "enabled_at")) if x]
            except ValueError:
                pass
            if now - max(times) < QUIET_SECONDS:
                busy.append("session-mode 心跳：%s" % f.name)
        al = state / "attention-lock.json"
        if al.is_file():
            try:
                d = json.loads(read_text(al) or "{}")
                t = _ts(d.get("last_seen"))
                if per_card and d.get("mode") == "interactive":
                    t = None                          # 互動窗持鎖＝該窗的卡已由 detect_live 逐卡跳過
                if t and now - t < QUIET_SECONDS:
                    busy.append("attention-lock 使用中（last_seen %s）" % d.get("last_seen"))
            except ValueError:
                pass
        for f in list(state.glob("*.lock")) + list(state.glob("*.pidlock")):
            if now - f.stat().st_mtime < QUIET_SECONDS:
                busy.append("state 鎖檔 10 分鐘內有動：%s" % f.name)
    ai = Path(plan["ai_core"])
    for f in ("graph-rebuild.pidlock", "graph-dirty.lock"):
        p = ai / f
        if p.is_file():
            pid = re.search(r"\d+", read_text(p) or "")
            if (pid and Path("/proc", pid.group(0)).exists()) or now - p.stat().st_mtime < QUIET_SECONDS:
                busy.append(".ai-core 鎖：%s" % f)
    for r in {str(ai), plan["kc_root"]}:
        top = git_top(r)
        if top and Path(top, ".git", "index.lock").exists():
            busy.append("git index.lock：%s" % top)
    return busy


# ───────────────────────── 活卡逐卡跳過：見 id_migrate_live.py（SizeLaw 拆出）─────────────────────────
from id_migrate_live import CCS_RE, running_sessions, _recent, detect_live, split_live, live_dirs, load_hold, save_hold  # noqa: E402,F401


# ───────────────────────── git index（git mv 等價） ─────────────────────────
def git_top(path):
    try:
        r = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        return r.stdout.strip() or None if r.returncode == 0 else None
    except OSError:
        return None


def git_index_plan(ops):
    """ops＝依序 [(old, new)] 絕對路徑 → {toplevel: [(mode, sha, oldrel, newrel)]}。"""
    tops = {}
    for o, _ in ops:
        top = git_top(Path(o).parent if not Path(o).is_dir() else o)
        if top:
            tops.setdefault(top, [])
    out = {}
    for top in tops:
        r = subprocess.run(["git", "-C", top, "ls-files", "-s", "-z"], capture_output=True, check=True)
        rel_ops = []
        for o, n in ops:
            try:
                rel_ops.append((os.path.relpath(o, top), os.path.relpath(n, top)))
            except ValueError:
                continue
        rel_ops = [(o, n) for o, n in rel_ops if not o.startswith("..")]
        moves = []
        for rec in r.stdout.split(b"\x00"):
            if not rec:
                continue
            meta, path = rec.split(b"\t", 1)
            mode, sh, stage = meta.split()
            p0 = p = path.decode("utf-8", "surrogateescape")
            for o, n in rel_ops:
                if p == o or p.startswith(o + "/"):
                    p = n + p[len(o):]
            if p != p0:
                moves.append((mode.decode(), sh.decode(), p0, p))
        if moves:
            out[top] = moves
    return out


def git_index_apply(top, moves, reverse=False):
    lines = []
    for mode, sh, old, new in moves:
        src, dst = (new, old) if reverse else (old, new)
        lines.append("0 %s\t%s" % ("0" * len(sh), src))
        lines.append("%s %s\t%s" % (mode, sh, dst))
    data = ("\n".join(lines) + "\n").encode("utf-8", "surrogateescape")
    subprocess.run(["git", "-C", top, "update-index", "--index-info"], input=data, check=True)


# ───────────────────────── apply／rollback ─────────────────────────
def validate_plan(plan):
    errs = []
    for e in plan["acs"] + plan["tasks"]:
        if not Path(e["path"]).is_dir():
            errs.append("來源已不存在：%s" % e["path"])
        if Path(e["path"]).with_name(e["new"]).exists():
            errs.append("目標已存在：%s" % Path(e["path"]).with_name(e["new"]))
    return errs


def write_atomic(p, data):
    """原子寫入且保留原修改時間（261116 中心稽核：mtime 被刷新會讓卷軸把舊輪當新到檔重收）。"""
    st = os.stat(p)
    tmp = "%s.id-migrate-tmp" % p
    with open(tmp, "wb") as f:
        f.write(data)
    shutil.copymode(p, tmp)
    os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
    os.replace(tmp, p)


HUB_LEDGER_PREFIX = ("SCROLL", "hub-scroll", ".hub-")


def is_live_hub_ledger(path, ldirs):
    """活卡目錄內的卷軸帳本（SCROLL*、hub-scroll*、.hub-*）：中心窗持續讀寫，整個排除在內容替換外，等該卡不活時再補。"""
    if not os.path.basename(path).startswith(HUB_LEDGER_PREFIX):
        return False
    return any(path == d or path.startswith(d + os.sep) for d in ldirs)


def apply(plan, backup_dir, extra=(), force_quiet=False, record_dir=None, log=print, skip_live=False, live=None,
          busy_only=False):
    busy = quiet_check(plan, per_card=skip_live)
    if busy and not force_quiet:
        raise SystemExit("靜止閘拒絕（--force-quiet 才放行）：\n  " + "\n  ".join(busy[:30]))
    errs = validate_plan(plan)
    if errs:
        raise SystemExit("plan 已過期，請重跑 plan：\n  " + "\n  ".join(errs[:30]))
    deferred, ldirs = [], []
    if skip_live:
        live = live if live is not None else detect_live(plan, busy_only=busy_only)
        ldirs = live_dirs(plan, live)
        plan, deferred = split_live(plan, live)
    elif load_hold():
        plan, deferred = split_live(plan, {"acs": {}, "tasks": {}})          # HoldLaw：--no-skip-live 也不改 hold 卡
    backup_dir = Path(backup_dir)
    # 活卡目錄內「嵌入他卡 id」的檔名照改：內容（INBOX.marker）已換成新名，檔名不跟會斷指標（261116 實測 556 筆）
    content, names, dirs = compute_changes(plan, extra, excl=[backup_dir])
    skipped_ledgers = [c for c in content if is_live_hub_ledger(c, ldirs)]
    content = [c for c in content if c not in set(skipped_ledgers)]
    ops = names + dirs
    clash = [n for o, n in ops if os.path.lexists(n)]
    if clash:
        raise SystemExit("改名目標已存在，未動任何檔：\n  " + "\n  ".join(clash[:30]))
    gplan = git_index_plan(ops)

    (backup_dir / "files").mkdir(parents=True, exist_ok=True)
    rec = {"version": 1, "status": "partial", "started": dt.datetime.now().isoformat(timespec="seconds"),
           "plan": plan, "deferred": deferred, "skipped_live_ledgers": skipped_ledgers, "backup_dir": str(backup_dir), "content": [], "renames": [], "git": {}}
    rec_path = backup_dir / ("%sapplied-%s.json" % (OWN_PREFIX, backup_dir.name))
    try:
        rep = Replacer(plan)
        for i, p in enumerate(content):                                 # (a) 全文替換
            try:
                old = Path(p).read_bytes()
            except FileNotFoundError:                                  # 活窗暫存檔在掃描後被刪：略過
                continue
            new = rep.sub(old)
            if new == old:
                continue
            bk = backup_dir / "files" / ("%06d.bin" % i)
            bk.write_bytes(old)
            try:
                write_atomic(p, new)
            except FileNotFoundError:
                Path("%s.id-migrate-tmp" % p).unlink(missing_ok=True)
                continue
            rec["content"].append({"path": p, "backup": str(bk), "sha_before": sha(old), "sha_after": sha(new)})
        for kind, lst in (("file", names), ("dir", dirs)):              # (b) 檔名 (c) 目錄
            for o, n in lst:
                os.rename(o, n)
                rec["renames"].append({"kind": kind, "old": o, "new": n})
        for top, moves in gplan.items():                               # git mv 等價：只動 index 路徑
            git_index_apply(top, moves)
            rec["git"][top] = moves
        rec["status"] = "complete"
    finally:
        rec["finished"] = dt.datetime.now().isoformat(timespec="seconds")
        rec_path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    log("apply %s：改內容 %d 檔、檔名 %d、目錄 %d、git index %d 筆；活卡延後 %d；紀錄 %s" % (
        rec["status"], len(rec["content"]), len(names), len(dirs), sum(len(v) for v in rec["git"].values()),
        len(deferred), rec_path))
    for x in deferred[:60]:
        log("  延後 %s %s（%s）" % (x["kind"], x["old"], x["why"]))
    return rec_path


def reverse_pairs(rec, original):
    """(可安全反向的 [(new, old)], 不可反向的 new 清單)；長者先換。"""
    pl = rec.get("plan", {})
    ents = pl.get("acs", []) + pl.get("tasks", []) + pl.get("carry", [])
    rev, amb = [], []
    for e in ents:
        n, o = e["new"].encode(), e["old"].encode()
        if n in original:
            amb.append(n)
        else:
            rev.append((n, o))
    rev.sort(key=lambda x: -len(x[0]))
    return rev, amb


def rollback(rec_path, force=False, log=print):
    rec = json.loads(Path(rec_path).read_text(encoding="utf-8"))
    problems = []
    for top, moves in rec.get("git", {}).items():
        git_index_apply(top, moves, reverse=True)
    for r in reversed(rec["renames"]):
        if os.path.lexists(r["new"]) and not os.path.lexists(r["old"]):
            os.rename(r["new"], r["old"])
        else:
            problems.append("改名無法還原：%s" % r["new"])
    restored = 0
    for c in rec["content"]:
        p = c["path"]
        cur = Path(p).read_bytes() if Path(p).is_file() else None
        if cur is not None and sha(cur) == c["sha_before"]:
            continue
        if cur is not None and sha(cur) != c["sha_after"] and not force:
            # 活窗在 apply 後續寫（如中心 SCROLL.json）：不覆蓋其新內容，改做定點反向替換——
            # 只還原備份中原本 0 次出現的新 id（新 id 早已存在原文者不可逆，列問題）
            old = Path(c["backup"]).read_bytes()
            rev, amb = reverse_pairs(rec, old)
            fixed = cur
            for n_, o_ in rev:
                fixed = re.sub(rb"(?<![A-Za-z0-9])" + re.escape(n_) + rb"(?![A-Za-z0-9_-])", lambda _m, o=o_: o, fixed)
            if fixed != cur:
                write_atomic(p, fixed)
                restored += 1
            if any(fixed.count(a) > old.count(a) for a in amb):
                problems.append("活窗續寫且新 id 原文已存在，無法定點還原：%s" % p)
            continue
        old = Path(c["backup"]).read_bytes()
        if sha(old) != c["sha_before"]:
            problems.append("備份毀損：%s" % c["backup"])
            continue
        if cur is None:
            Path(p).write_bytes(old)
        else:
            write_atomic(p, old)
        restored += 1
    rec["status"] = "rolled_back"                                    # carry 只收 complete，回滾過的不可再當對照
    rec["rolled_back"] = dt.datetime.now().isoformat(timespec="seconds")
    Path(rec_path).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    log("rollback：還原內容 %d 檔、改名 %d 筆；問題 %d" % (restored, len(rec["renames"]), len(problems)))
    for x in problems[:30]:
        log("  " + x)
    return problems


# ───────────────────────── verify ─────────────────────────
def verify(plan, extra=(), excl=(), limit=20):
    rep = Replacer(plan)
    hits, examples = 0, []
    roots = scan_roots(plan, extra)
    for p in iter_files(roots, excl):
        data = load_text(p)
        if data is None:
            continue
        if rep.sub(data) == data:
            continue
        hits += 1
        if len(examples) < limit:
            for ln, line in enumerate(data.splitlines(), 1):
                if rep.sub(line) != line:
                    examples.append("%s:%d: %s" % (p, ln, line.decode("utf-8", "replace").strip()[:160]))
                    break
    names = []
    for root, rexcl in roots:
        for dp, dns, fns in os.walk(root, followlinks=False):
            dns[:] = [d for d in dns if d not in SKIP_DIRS and str(Path(dp, d).resolve()) not in rexcl]
            for n in fns + dns:
                if not n.startswith(OWN_PREFIX) and rep.name_sub(n) != n:
                    names.append(os.path.join(dp, n))
    old_dirs = [e["path"] for e in plan["acs"] + plan["tasks"] if Path(e["path"]).exists()]
    # 只換路徑／欄位形式的 task：裸詞提及不算殘留（可能是同名 skill／實體），列數量供人工抽查
    po = [e["old"].encode() for e in plan["tasks"] if e.get("match") == "path"]
    po_hits = {}
    if po:
        po_re = re.compile(rb"(?<![A-Za-z0-9_/.\-])(" + trie_pattern(po) + rb")(?![A-Za-z0-9_-])")
        for p in iter_files(roots, excl):
            data = load_text(p)
            if data is None:
                continue
            for m in po_re.finditer(data):
                k = m.group(1).decode()
                po_hits[k] = po_hits.get(k, 0) + 1
    return {"path_only_bare_mentions": po_hits,"files_with_old_ids": hits, "examples": examples, "filenames_with_old_ids": len(names),
            "filename_examples": names[:limit], "old_dirs_present": len(old_dirs), "old_dir_examples": old_dirs[:limit]}


# ───────────────────────── CLI ─────────────────────────
def summarize(plan):
    return {"acs_renames": len(plan["acs"]), "task_renames": len(plan["tasks"]),
            "task_date_only": sum(1 for e in plan["tasks"] if e["reason"] == "date"),
            "card_slug_renames": plan["card_slug_renames"], "manual": len(plan["manual"]),
            "blocked": len(plan["blocked"]), "multi_ref_tasks": len(plan["multi_ref_tasks"]),
            "long_slugs": len(plan["long_slugs"]), "task_path_only_match": sum(1 for e in plan["tasks"] if e["match"] == "path"),
            "already_new": plan["already_new"], "estimate": plan.get("estimate")}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    kc_default = default_kc_root()

    def common(p):
        p.add_argument("--extra-repo", action="append", default=[], help="外部 repo（或其 .ai-core）路徑，可多個")

    p = sub.add_parser("plan")
    p.add_argument("--kc-root", default=kc_default)
    p.add_argument("--ai-core", default=None)
    p.add_argument("--out", default=None)
    p.add_argument("--no-estimate", action="store_true")
    common(p)
    p = sub.add_parser("apply")
    p.add_argument("--plan", default=None)
    p.add_argument("--backup-dir", default=None)
    p.add_argument("--force-quiet", action="store_true")
    p.add_argument("--no-skip-live", action="store_true", help="舊行為：任一視窗活著就整批拒絕")
    p.add_argument("--idle-ok", action="store_true", help="閒置視窗不算活卡（IdleAutoLaw，自動補改用）")
    common(p)
    p = sub.add_parser("live")
    p.add_argument("--plan", default=None)
    p = sub.add_parser("hold", help="HoldLaw：指定卡延後改名（發片卡等渲染空檔、中心卡等定時點）")
    p.add_argument("op", choices=["add", "rm", "list"])
    p.add_argument("ids", nargs="*")
    p.add_argument("--why", default="手動延後")
    p = sub.add_parser("rollback")
    p.add_argument("applied")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("verify")
    p.add_argument("--plan", default=None)
    common(p)
    a = ap.parse_args(argv)

    def default_plan_path(ai):
        return references_dir(ai) / (OWN_PREFIX + "map.json")

    if a.cmd == "plan":
        ai = Path(a.ai_core or Path(a.kc_root) / ".ai-core").resolve()
        plan = build_plan(ai, a.kc_root, a.extra_repo)
        if not a.no_estimate:
            content, names, dirs = compute_changes(plan)
            plan["estimate"] = {"content_files": len(content), "filename_renames": len(names), "dir_renames": len(dirs),
                                "by_root": {}}
            for p in content:
                for root, _ in scan_roots(plan):
                    if p.startswith(root):
                        plan["estimate"]["by_root"][root] = plan["estimate"]["by_root"].get(root, 0) + 1
                        break
        out = Path(a.out) if a.out else default_plan_path(ai)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(summarize(plan), ensure_ascii=False, indent=1))
        print("plan → %s" % out)
    elif a.cmd == "apply":
        pp = Path(a.plan) if a.plan else default_plan_path(Path(default_kc_root(), ".ai-core").resolve())
        plan = json.loads(pp.read_text(encoding="utf-8"))
        bd = a.backup_dir or str(CACHE / now_ts())
        apply(plan, bd, a.extra_repo, a.force_quiet, record_dir=pp.parent, skip_live=not a.no_skip_live,
              busy_only=a.idle_ok)
        print("下一步：verify 通過後跑 event-sync `event_sync.py writeback --apply`，把改了編號的事件寫回 Google（LocalAheadGuard）")
    elif a.cmd == "live":
        pp = Path(a.plan) if a.plan else default_plan_path(Path(default_kc_root(), ".ai-core").resolve())
        plan = json.loads(pp.read_text(encoding="utf-8"))
        lv = detect_live(plan)
        _, deferred = split_live(plan, lv)
        print(json.dumps({"live_acs": lv["acs"], "live_tasks": lv["tasks"],
                          "deferred": [(x["kind"], x["old"], x["why"]) for x in deferred]}, ensure_ascii=False, indent=1))
    elif a.cmd == "hold":
        h = load_hold()
        if a.op == "add":
            h.update({i: a.why for i in a.ids})
        elif a.op == "rm":
            for i in a.ids:
                h.pop(i, None)
        if a.op != "list":
            save_hold(h)
        print(json.dumps(h, ensure_ascii=False, indent=1))
    elif a.cmd == "rollback":
        return 1 if rollback(a.applied, a.force) else 0
    elif a.cmd == "verify":
        pp = Path(a.plan) if a.plan else default_plan_path(Path(default_kc_root(), ".ai-core").resolve())
        d = json.loads(pp.read_text(encoding="utf-8"))
        plan = d.get("plan", d)                      # 也接受 applied 紀錄
        r = verify(plan, a.extra_repo)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if (r["files_with_old_ids"] or r["filenames_with_old_ids"] or r["old_dirs_present"]) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
