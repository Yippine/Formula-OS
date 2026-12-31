#!/usr/bin/env python3
"""schedule.py — schedule 登記簿＋同步器（schedule-* 六原子共用機械層）。

登記簿＝每筆排程一檔 `{root}/.ai-core/schedule/{slug}.md`（YAML frontmatter＋md 正文）。
雙層：global＝~/.ai-core/schedule/（AI Core 自身）；project＝{git 根}/.ai-core/schedule/
（兩者實體路徑相同時只算 global）。

子命令：
  list|sort   [--json] [--all|--archived] [--status S] [--platform P] [--live] [--check [--window HH:MM-HH:MM]]
              --check＝錯峰機械檢查（SlotLaw／JitterLaw／LedgerLaw，stagger_check.py），FAIL exit 1
  validate    [slug]                         schema＋cron＋平台可轉譯性
  new         slug --title T --platform P --os-ref R [--cron C|--every E] [--command ...] [--tier T]
              --weight L|M|H --p95 5min --idempotent|--no-idempotent [--catch-up-window 4h|--no-catch-up]
              [--blocked-by slug ...] [--follows-from slug] [--dry-run]；缺必填或格子衝突即擋（附建議時段）
  set         slug key=value ...             值以 YAML 解析；modified 自動更新
  link        slug target ...                RelationLaw 雙向；bot:{slug}／hook:{path} 走 drives 單向預留
  archive     slug [--yes]                   移至 archived/{yyMMdd}/，未 --yes 只預覽
  sync        [slug] [--apply]               observe→diff→plan；預設 dry-run，--apply 才動 OS
  reconcile   [--apply] [--source S] [--slug X [--force]] [--quiet]   補跑對帳；預設 dry-run，一次最多補一支
  wake-setup  [--apply]                      安裝叫醒來源（systemd｜crontab；Windows 只出管理員指令）
寫入規則：登記簿主檔經 entity_fm 核對原稿並署名（同其他 CRUD）；OS 排程只有 sync --apply 會動。
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cron_expr  # noqa: E402
import os_adapters  # noqa: E402
import reconcile as reconcile_mod  # noqa: E402
import stagger_check  # noqa: E402
import wake_setup  # noqa: E402
from entry_check import PLATFORMS, TIMED, diff, ledger_last, validate  # noqa: E402

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


GLOBAL_ROOT = Path.home() / ".ai-core"


def _locale_tz():
    """DEFAULTS.timezone：使用者層 locale.json ＞ TZ 環境變數 ＞ local。"""
    try:
        d = json.loads(_aic_cfg("locale.json", GLOBAL_ROOT, user=True).read_text(encoding="utf-8"))
        return (d.get("default") or {}).get("timezone") or os.environ.get("TZ") or "local"
    except (OSError, ValueError):
        return os.environ.get("TZ") or "local"


FIELDS = ["slug", "title", "status", "tier", "platform", "os_ref", "cron", "every", "trigger", "timezone",
          "command", "command_post", "cwd", "llm", "weight", "p95", "idempotent", "blocked_by", "follows_from", "catch_up_window", "wake_source", "jitter_waiver", "sla", "ledger",
          "drives",
          "created", "modified",
          "references", "related"]
DEFAULTS = {"status": "active", "tier": "global", "cron": None, "every": None, "trigger": {},
            "timezone": _locale_tz(), "command": "", "command_post": [], "cwd": "", "llm": False,
            "weight": None, "p95": None, "idempotent": None, "blocked_by": [], "follows_from": None, "catch_up_window": None,
            "sla": "soft", "ledger": {}, "drives": [], "references": [], "related": []}
ENTRY_FILE = {"tasks": "TASK.md", "projects": "PROJECT.md", "repos": "REPO.md",
              "sessions": "SESSION.md", "plugins": "PLUGIN.md"}


def now():
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


# ------------------------------------------------------------------ yaml io
class _Dumper(yaml.SafeDumper):
    pass


def _str_rep(d, s):
    # 鍵與 enum（active／global…）維持裸字；其餘字串一律雙引號（cron 的 * 開頭未加引號＝YAML alias 錯誤）
    plain = re.fullmatch(r"[a-z_][a-z0-9_-]*", s) and s not in ("yes", "no", "on", "off", "true", "false", "null", "y", "n")
    style = None if plain else ("'" if ("\\" in s or '"' in s) and "'" not in s else '"')
    return d.represent_scalar("tag:yaml.org,2002:str", s, style=style)


_Dumper.add_representer(str, _str_rep)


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


class Entry(dict):
    """原稿隨讀取結果傳遞，不寫進 YAML。"""

    def __init__(self, fields, original):
        super().__init__(fields)
        self.original = original


def _save(path, text, original=None, *, dest=None, preview=False):
    for root in _xpkg_dirs("ai-core-contract", Path(__file__).resolve().parents[3]):
        writer = root / "scripts" / "entity_fm.py"
        if writer.is_file():
            break
    else:
        raise SystemExit("缺少 entity_fm.py，請更新 core-foundation")
    action = "move" if dest else "replace" if original is not None else "create"
    with tempfile.TemporaryDirectory(prefix="aicore-schedule-") as tmp:
        draft, base = Path(tmp) / "draft", Path(tmp) / "base"
        draft.write_bytes(text.encode("utf-8"))
        args = [sys.executable, writer, action, path, "--input", draft]
        if not preview:
            args.append("--apply")
        if original is not None:
            base.write_bytes(original)
            args.extend(["--base", base])
        if dest:
            args.extend(["--to", dest])
        result = subprocess.run(args, capture_output=True, text=True)
        if result.returncode:
            raise SystemExit(result.stderr.strip() or "排程寫入失敗")


def read_entry(path):
    original = path.read_bytes()
    text = original.decode("utf-8").replace("\r\n", "\n")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        raise ValueError(f"{path}: 缺 YAML frontmatter")
    fm = yaml.safe_load(m.group(1)) or {}
    return Entry(fm, original), m.group(2)


def _render(fm, body):
    ordered = {k: fm[k] for k in FIELDS if k in fm}
    ordered.update({k: v for k, v in fm.items() if k not in ordered})
    head = yaml.dump(ordered, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=200)
    return f"---\n{head}---\n{body}"


def write_entry(path, fm, body, *, dest=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    _save(path, _render(fm, body), getattr(fm, "original", None), dest=dest)


# ------------------------------------------------------------------ roots
def roots():
    out = [("global", GLOBAL_ROOT / "schedule")]
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        top = ""
    if top:
        proj = Path(top) / ".ai-core" / "schedule"
        if (Path(top) / ".ai-core").resolve() != GLOBAL_ROOT.resolve():
            out.append(("project", proj))
    return out


def repo_root_for(e):
    """相對路徑（hook os_ref、ledger.path）解析基準：entry.cwd ＞ git 根 ＞ 當前目錄。"""
    if e.get("cwd"):
        return Path(e["cwd"])
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        top = ""
    return Path(top) if top else Path.cwd()


def iter_entries(include_archived=False, only_archived=False):
    seen = {}
    for layer, d in roots():
        files = []
        if d.exists() and not only_archived:
            files += sorted(d.glob("*.md"))
        if d.exists() and (include_archived or only_archived):
            files += sorted((d / "archived").glob("*/*.md"))
        for f in files:
            try:
                fm, body = read_entry(f)
            except (ValueError, yaml.YAMLError) as e:
                yield {"slug": f.stem, "_error": str(e), "_path": f, "_layer": layer}
                continue
            e = {**DEFAULTS, **fm, "_path": f, "_layer": layer, "_body": body}
            seen[e.get("slug")] = e  # project 層同 slug 覆蓋 global（project > global）
    yield from seen.values()


def find(slug, include_archived=False):
    for e in iter_entries(include_archived=include_archived):
        if e.get("slug") == slug:
            return e
    sys.exit(f"找不到 schedule 條目：{slug}（先 list；封存者加 --all）")


# ------------------------------------------------------------------ commands
SORT_KEY = {"active": 0, "paused": 1, "archived": 2}


def cmd_check(a):
    res = stagger_check.check(list(iter_entries()))
    win = None
    if a.window:
        lo, hi = (int(x[:2]) * 60 + int(x[3:5]) for x in a.window.split("-"))
        win = (lo, hi)
    text, nfail = stagger_check.report(res, win)
    print(text)
    sys.exit(1 if nfail else 0)


def cmd_list(a):
    if getattr(a, "check", False):
        return cmd_check(a)
    rows = []
    for e in iter_entries(include_archived=a.all, only_archived=a.archived):
        if "_error" in e:
            rows.append({"slug": e["slug"], "status": "error", "error": e["_error"]})
            continue
        if a.status and e["status"] != a.status or a.platform and e["platform"] != a.platform:
            continue
        r = {k: e.get(k) for k in ("slug", "title", "status", "tier", "platform", "os_ref", "cron", "every", "llm",
                                   "weight", "p95", "idempotent", "blocked_by", "follows_from", "sla", "drives", "related")}
        r["trigger"] = e.get("trigger") or {}
        r["layer"], r["path"] = e["_layer"], str(e["_path"])
        if a.live:
            rr = repo_root_for(e)
            r["ledger"] = ledger_last(e, rr)
            if e["platform"] in (*TIMED, "hook"):
                obs = os_adapters.observe(e, rr)
                r["observed"] = {k: obs.get(k) for k in ("exists", "enabled", "last_run", "next_run", "last_result")}
                r["sync"], r["issues"] = diff(e, obs)
        rows.append(r)
    rows.sort(key=lambda r: (SORT_KEY.get(r.get("status"), 9), r.get("platform") or "", r.get("slug") or ""))
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1, default=str))
        return
    print(f"schedule：{len(rows)} 筆（roots：{', '.join(f'{l}={d}' for l, d in roots())}）")
    for r in rows:
        when = r.get("cron") or (f"every {r['every']}" if r.get("every") else (r.get("trigger") or {}).get("event", "—"))
        line = f"  [{r.get('status')}] {r.get('slug'):28} {r.get('platform') or '':14} {when:22} {r.get('weight') or '?'} {r.get('title') or ''}"
        if a.live:
            led = (r.get("ledger") or {}).get("last")
            ob = r.get("observed") or {}
            line += f"\n      sync={r.get('sync', '-')}  last_run={ob.get('last_run')}  result={ob.get('last_result')}  ledger_last={led}"
            for i in r.get("issues") or []:
                line += f"\n      ⚠ {i}"
        print(line)


def cmd_validate(a):
    bad = 0
    for e in iter_entries(include_archived=False):
        if a.slug and e.get("slug") != a.slug:
            continue
        errs, warns = validate(e)
        tag = "FAIL" if errs else "PASS"
        bad += bool(errs)
        print(f"{tag} {e.get('slug')}")
        for x in errs:
            print(f"   ✗ {x}")
        for x in warns:
            print(f"   ⚠ {x}")
    sys.exit(1 if bad else 0)


def _create_gate(a, fm, path):
    """Create 必走：LedgerLaw 必填＋SlotLaw 衝突即擋（附可用時段）。"""
    miss = [flag for flag, v in (("--weight", a.weight), ("--p95", a.p95), ("--idempotent/--no-idempotent", a.idempotent)) if v is None]
    if miss:
        sys.exit("LedgerLaw 必填未給：" + "、".join(miss))
    cand = {**fm, "_path": path, "_layer": a.tier}
    others = [e for e in iter_entries() if e.get("slug") != a.slug]
    bad = stagger_check.conflicts_of(others + [cand], a.slug)
    if bad:
        tips = stagger_check.suggest(others, cand)
        sys.exit("SlotLaw 衝突，未寫入：\n  " + "\n  ".join(bad) + "\n可用時段建議（cron）：" + ("、".join(f'"{x}"' for x in tips) or "無（改時段或補 blocked_by／follows_from）"))


def cmd_new(a):
    layer = dict(roots()).get(a.tier) or GLOBAL_ROOT / "schedule"
    path = layer / f"{a.slug}.md"
    if path.exists():
        sys.exit(f"已存在：{path}（改用 schedule-update）")
    fm = {**DEFAULTS, "slug": a.slug, "title": a.title, "tier": a.tier, "platform": a.platform,
          "os_ref": a.os_ref or "", "cron": a.cron, "every": a.every,
          "command": wake_setup.wrap_hidden(a.command) if a.platform == "windows-task" else (a.command or ""),
          "cwd": a.cwd or "", "llm": a.llm, "weight": a.weight, "p95": a.p95, "idempotent": a.idempotent,
          "blocked_by": a.blocked_by or [], "follows_from": a.follows_from, "sla": a.sla, "created": now(), "modified": now()}
    if a.event:
        fm["trigger"] = {"event": a.event}
    if a.platform in TIMED and not a.event:
        fm["trigger"] = {"catch_up": not a.no_catch_up}
        fm["catch_up_window"] = None if a.no_catch_up else (a.catch_up_window or stagger_check.DEFAULT_WINDOW.get(a.weight, "4h"))
    _create_gate(a, fm, path)
    body = f"\n# {a.title}\n\n$$\\text{{{a.slug}}} = \\text{{{a.platform}}}({a.cron or a.every or a.event or '—'}) \\to \\text{{command}}$$\n\n## 備註\n\n- （人手補充：用途、失效影響、搬遷紀錄；frontmatter 不放註解）\n"
    e = {**fm, "_path": path, "_layer": a.tier}
    errs, warns = validate(e)
    if errs:
        sys.exit("validate 未過：\n  " + "\n  ".join(errs))
    if a.dry_run:
        print(f"[dry-run] 將寫入 {path}")
        print(yaml.dump(fm, Dumper=_Dumper, allow_unicode=True, sort_keys=False))
        return
    write_entry(path, fm, body)
    print(f"已建立 {path}")
    for w in warns:
        print(f"⚠ {w}")


def cmd_set(a):
    e = find(a.slug)
    fm, body = read_entry(e["_path"])
    for kv in a.pairs:
        k, _, v = kv.partition("=")
        if k in ("slug", "created"):
            sys.exit(f"{k} 不可改（Immutability）")
        val = yaml.safe_load(v) if v else None
        if k.startswith("trigger."):
            fm.setdefault("trigger", {})[k.split(".", 1)[1]] = val
        else:
            fm[k] = val
    fm["modified"] = now()
    errs, _ = validate({**DEFAULTS, **fm, "_path": e["_path"], "_layer": e["_layer"]})
    if errs:
        sys.exit("validate 未過，未寫入：\n  " + "\n  ".join(errs))
    write_entry(e["_path"], fm, body)
    print(f"已更新 {e['_path']}：{', '.join(a.pairs)}")
    bad = stagger_check.conflicts_of(list(iter_entries()), a.slug)
    if bad:
        print("⚠ SlotLaw 衝突（修好再 sync）：\n  " + "\n  ".join(bad))


def _target_entry_file(target):
    p = Path(target)
    if p.is_file():
        return p
    for key, fname in ENTRY_FILE.items():
        if f".ai-core/{key}/" in f"{target}/" and (p / fname).exists():
            return p / fname
    return None


def cmd_link(a):
    e = find(a.slug)
    fm, body = read_entry(e["_path"])
    src_rel = os.path.relpath(e["_path"], GLOBAL_ROOT.parent) if str(e["_path"]).startswith(str(GLOBAL_ROOT)) else str(e["_path"])
    done = []
    for target in a.targets:
        if not target.startswith(("bot:", "hook:", "skill:", "script:")):
            link = _target_entry_file(target)
            if link and link.samefile(e["_path"]):
                sys.exit("排程不可連結到自己")
    for t in a.targets:
        if t.startswith(("bot:", "hook:", "skill:", "script:")):  # 被發動對象：單向 drives（bot 實體未建時預留）
            if t not in (fm.get("drives") or []):
                fm.setdefault("drives", []).append(t)
                done.append(f"drives += {t}")
            continue
        tf = _target_entry_file(t)
        if not tf:
            print(f"⚠ 目標不存在：{t}（先建立；bot 未建請用 bot:{{slug}} 預留）")
            continue
        rel_t = os.path.relpath(tf.resolve(), GLOBAL_ROOT.resolve())
        rel_t = f".ai-core/{rel_t}"
        key = "references" if re.search(r"\.ai-core/(notes|memory|info)/", rel_t) else "related"
        if rel_t not in (fm.get(key) or []):
            fm.setdefault(key, []).append(rel_t)
            done.append(f"{key} += {rel_t}")
        if key == "related":
            original = tf.read_bytes()
            tfm_text = original.decode("utf-8").replace("\r\n", "\n")
            m = re.match(r"^---\n(.*?)\n---\n?(.*)$", tfm_text, re.S)
            if m:
                tfm = yaml.safe_load(m.group(1)) or {}
                back = src_rel if src_rel.startswith(".ai-core/") else f".ai-core/{src_rel}"
                rel = tfm.get("related") or []
                if back not in rel:
                    if not a.dry_run:
                        new_head = _append_related_line(m.group(1), back)
                        _save(tf, f"---\n{new_head}\n---\n{m.group(2)}", original)
                    done.append(f"{rel_t}.related += {back}")
    fm["modified"] = now()
    if a.dry_run:
        print("[dry-run]\n  " + "\n  ".join(done or ["無變更"]))
        return
    write_entry(e["_path"], fm, body)
    print("已連結：\n  " + "\n  ".join(done or ["無變更（皆已存在）"]))


def _append_related_line(head, item):
    """行級最小 patch：只改目標 frontmatter 的 related 欄，不重寫整檔（保留目標註解）。"""
    lines = head.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^related:\s*\[\s*\]\s*$", line):
            lines[i] = f"related:\n  - {item}"
            return "\n".join(lines)
        if re.match(r"^related:\s*\[(.+)\]\s*$", line):
            inner = re.match(r"^related:\s*\[(.+)\]\s*$", line).group(1)
            lines[i] = f"related: [{inner}, {item}]"
            return "\n".join(lines)
        if re.match(r"^related:\s*$", line):
            j = i + 1
            while j < len(lines) and re.match(r"^\s+-\s", lines[j]):
                j += 1
            lines.insert(j, f"  - {item}")
            return "\n".join(lines)
    lines.append(f"related:\n  - {item}")
    return "\n".join(lines)


def cmd_archive(a):
    e = find(a.slug)
    dest = e["_path"].parent / "archived" / datetime.now().strftime("%y%m%d") / e["_path"].name
    print(f"封存 {e['_path']} → {dest}（移動非刪除；OS 端排程不會被移除，需另行 sync／手動停用）")
    if e["platform"] in TIMED:
        print("⚠ 此條目仍對應 OS 排程：封存只動登記簿。若要停用 OS 端，先 schedule-update status=paused 並 sync --apply")
    if not a.yes:
        print("[preview] 加 --yes 執行")
        return
    fm, body = read_entry(e["_path"])
    fm["status"], fm["modified"] = "archived", now()
    dest.parent.mkdir(parents=True, exist_ok=True)
    write_entry(e["_path"], fm, body, dest=dest)
    print("已封存")


def _print_plan(p):
    print("    ── plan ──")
    if p["kind"] == "powershell":
        print("    " + p["script"].replace("\n", "\n    "))
    elif p["kind"] == "systemd":
        for f, content in p["files"].items():
            print(f"    # {f}\n    " + content.replace("\n", "\n    "))
        print("    $ " + "\n    $ ".join(p["after"]))
    elif p["kind"] == "systemd-system":
        for f, content in p["files"].items():
            print(f"    # sudo tee {f}\n    " + content.replace("\n", "\n    "))
        print("    $ " + "\n    $ ".join(p["after"]))
    else:
        print(f"    crontab：{p['marker']}\n    {p['line']}")


def _apply_crontab(p):
    cur = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout.splitlines()
    out, skip = [], False
    for line in cur:
        if skip or line.strip() == p["marker"]:
            skip = not skip
            continue
        out.append(line)
    out += [p["marker"], p["line"]]
    subprocess.run(["crontab", "-"], input="\n".join(out) + "\n", text=True, check=False)


def _apply_plan(e, p):
    if p["kind"] == "powershell":
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", p["script"]], capture_output=True, text=True)
        print(f"{e['slug']}: powershell exit {r.returncode} {r.stderr.strip()[:200]}")
    elif p["kind"] == "systemd":
        for f, content in p["files"].items():
            Path(f).write_text(content, encoding="utf-8")
        for c in p["after"]:
            subprocess.run(shlex.split(c), check=False)
        print(f"{e['slug']}: systemd 單元已寫入並 enable")
    elif p["kind"] == "systemd-system":
        print(f"{e['slug']}: systemd 系統層需 sudo，不自動 apply；照上方計畫交使用者執行")
    elif p["kind"] == "crontab":
        _apply_crontab(p)
        print(f"{e['slug']}: crontab 已更新")


def cmd_sync(a):
    plans = []
    for e in iter_entries():
        if a.slug and e.get("slug") != a.slug or "_error" in e or e.get("status") != "active":
            continue
        errs, _ = validate(e)
        obs = os_adapters.observe(e, repo_root_for(e))
        state, issues = diff(e, obs) if not errs else ("invalid", errs)
        print(f"● {e['slug']} [{e['platform']}] → {state}")
        for i in issues:
            print(f"    ⚠ {i}")
        if state not in ("drift", "missing") or e["platform"] not in TIMED:
            continue
        try:
            p = os_adapters.plan(e, cron_expr.parse(e["cron"]) if e.get("cron") else None)
        except cron_expr.CronError as err:
            print(f"    ✗ 無法產生計畫：{err}")
            continue
        if p:
            plans.append((e, p))
            _print_plan(p)
    if not a.apply:
        print(f"\n[dry-run] {len(plans)} 筆待同步；加 --apply 才會改 OS 排程")
        return
    for e, p in plans:
        _apply_plan(e, p)


def _ledger_ts(e):
    last = ledger_last(e, repo_root_for(e)) or {}
    return last.get("last")


def cmd_reconcile(a):
    entries = list(iter_entries())
    rows = reconcile_mod.read_rows()
    env = reconcile_mod.main_env(rows, _ledger_ts, os_adapters)
    if a.force and not a.slug:
        sys.exit("--force 只能搭配 --slug（手動補指定一支）")
    if a.apply and a.source == "session":
        wake_setup.refresh_launcher(Path(__file__).resolve())
    reconcile_mod.run(entries, datetime.now().astimezone(), env, os_adapters.run_now, source=a.source, apply=a.apply,
                      only=a.slug, force=a.force, quiet=a.quiet)


def _print_wake_plan(p):
    print(f"launcher：{p['launcher']}")
    if p.get("hidden_launcher"):
        print(f"隱藏啟動器（Windows 工作不冒視窗）：{p['hidden_launcher']}")
    if p["pulse"] and p["pulse"]["kind"] == "systemd":
        print("每小時叫醒：systemd user timer " + "、".join(p["pulse"]["files"]))
    elif p["pulse"]:
        print(f"每小時叫醒：crontab {p['pulse']['line']}")
    if p["windows"]:
        print("── 以系統管理員 PowerShell 執行一次（AI 不代跑）──\n" + p["windows"])
    for n in p["notes"]:
        print(f"※ {n}")


def _apply_wake(p):
    # 在碰 OS 前先確認共用寫入器、宿主身分與登記稿。
    pending = []
    for fm in p["entries"]:
        path = GLOBAL_ROOT / "schedule" / f"{fm['slug']}.md"
        if not path.exists():
            entry = {**DEFAULTS, **fm, "created": now(), "modified": now()}
            body = f"\n# {fm['title']}\n\n由 `schedule.py wake-setup` 產生；叫醒來源（wake_source）不佔格子、不被補跑，只負責叫醒對帳器。\n"
            text = _render(entry, body)
            _save(path, text, preview=True)
            pending.append((path, text))
    p["launcher"].parent.mkdir(parents=True, exist_ok=True)
    p["launcher"].write_text(p["launcher_text"], encoding="utf-8")
    p["launcher"].chmod(0o755)
    if p.get("hidden_launcher"):
        wake_setup.ensure_hidden_launcher()
    pulse = p["pulse"]
    if pulse and pulse["kind"] == "systemd":
        for f, content in pulse["files"].items():
            Path(f).parent.mkdir(parents=True, exist_ok=True)
            Path(f).write_text(content, encoding="utf-8")
        for c in pulse["after"]:
            subprocess.run(["systemctl", "--user", *c], check=False, capture_output=True)
    elif pulse:
        _apply_crontab(pulse)
    for path, text in pending:
        path.parent.mkdir(parents=True, exist_ok=True)
        _save(path, text)
        print(f"已登記 {path}")


def cmd_wake_setup(a):
    p = wake_setup.plan(Path(__file__).resolve())
    _print_wake_plan(p)
    if not a.apply:
        print("[dry-run] 加 --apply 才寫 launcher、裝每小時叫醒並登記")
        return
    _apply_wake(p)
    print("已安裝")


def main():
    ap = argparse.ArgumentParser(description="schedule 登記簿＋同步器")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "sort"):
        s = sub.add_parser(name)
        s.add_argument("--json", action="store_true")
        s.add_argument("--all", action="store_true")
        s.add_argument("--archived", action="store_true")
        s.add_argument("--status")
        s.add_argument("--platform")
        s.add_argument("--live", action="store_true", help="附 OS 實況＋帳本最後一次（唯讀）")
        s.add_argument("--check", action="store_true", help="錯峰機械檢查 SlotLaw／JitterLaw（FAIL exit 1）")
        s.add_argument("--window", help="--check 時間軸只顯示 HH:MM-HH:MM")
        s.set_defaults(fn=cmd_list)
    s = sub.add_parser("validate")
    s.add_argument("slug", nargs="?")
    s.set_defaults(fn=cmd_validate)
    s = sub.add_parser("new")
    s.add_argument("slug")
    s.add_argument("--title", required=True)
    s.add_argument("--platform", required=True, choices=PLATFORMS)
    s.add_argument("--os-ref")
    s.add_argument("--cron")
    s.add_argument("--every")
    s.add_argument("--event")
    s.add_argument("--command")
    s.add_argument("--cwd")
    s.add_argument("--tier", default="global", choices=("global", "project"))
    s.add_argument("--llm", action="store_true")
    s.add_argument("--sla", default="soft", choices=("soft", "hard"))
    s.add_argument("--weight", choices=("L", "M", "H"))
    s.add_argument("--p95")
    s.add_argument("--idempotent", action=argparse.BooleanOptionalAction, default=None)
    s.add_argument("--blocked-by", nargs="*", help="前者做完才跑（同 task blocked_by）")
    s.add_argument("--follows-from", help="排在誰後面、不等它（備援；同 task follows_from）")
    s.add_argument("--catch-up-window", help="補試時間範圍，如 4h；未給依體量預設（L 4h／M 6h／H 12h）")
    s.add_argument("--no-catch-up", action="store_true", help="錯過不補（trigger.catch_up=false）")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_new)
    s = sub.add_parser("set")
    s.add_argument("slug")
    s.add_argument("pairs", nargs="+")
    s.set_defaults(fn=cmd_set)
    s = sub.add_parser("link")
    s.add_argument("slug")
    s.add_argument("targets", nargs="+")
    s.add_argument("--dry-run", action="store_true")
    s.set_defaults(fn=cmd_link)
    s = sub.add_parser("archive")
    s.add_argument("slug")
    s.add_argument("--yes", action="store_true")
    s.set_defaults(fn=cmd_archive)
    s = sub.add_parser("sync")
    s.add_argument("slug", nargs="?")
    s.add_argument("--apply", action="store_true")
    s.set_defaults(fn=cmd_sync)
    s = sub.add_parser("reconcile", help="補跑對帳（預設 dry-run）")
    s.add_argument("--apply", action="store_true")
    s.add_argument("--source", default="manual")
    s.add_argument("--slug")
    s.add_argument("--force", action="store_true", help="搭配 --slug：不看 due 手動補一支")
    s.add_argument("--quiet", action="store_true")
    s.set_defaults(fn=cmd_reconcile)
    s = sub.add_parser("wake-setup", help="安裝叫醒來源（預設 dry-run）")
    s.add_argument("--apply", action="store_true")
    s.set_defaults(fn=cmd_wake_setup)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
