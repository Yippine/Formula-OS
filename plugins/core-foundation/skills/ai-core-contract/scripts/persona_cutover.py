#!/usr/bin/env python3
"""persona_cutover.py — 人格中心資料切換（i30；r4 §十、§十一、r4.1 §16.3／§16.5 TransitionReadLaw）。

$$\\text{Cutover}=\\text{前提}(\\text{全部 repo 已更新到含 PersonaPorts 新址分支的版本})\\to\\forall s\\in\\text{steps}:\\text{複製}\\to\\text{驗證}\\to\\text{刪舊}；\\;\\text{預設乾跑}$$

為什麼分開跑：KC 的 hook 直接跑 .claude/hooks（改了即生效），其他 repo 跑外掛快取，要等每小時全域更新才換新。
程式（讀取口「新址優先、舊址退回」）先發佈；全部 repo 都更新後才跑本腳本搬資料；下一次發佈再刪讀取口的舊址分支。

步驟（--step 可只跑其一；預設全部）：
  secrets  config/.env、config/*.local.json → personas/fos/secrets/（同檔案系統 os.replace；值不讀不印）；
           產 .env.example（只有變數名）；驗 git check-ignore（.env 必被忽略、.example 必不被忽略）與 git ls-files。
  indexes  graph.db（＋-wal／-shm）、graph-dirty.list／.lock、graph-rebuild.pidlock、graph-viz*.html、index.json
           → personas/fos/indexes/（gitignored，可刪可重建）。
  hubs     config/hubs/{hub}.json → personas/hub-{hub}/ledgers/hub-settings.yaml（設定型 YAML：type／sv／updated／rev／values）；
           讀回逐鍵相同才刪舊檔與 hubs/{hub}/HUB.json 捷徑。ledger.ndjson／*-notices.ndjson 暫留（P8 併入 CHANGELOG）。
  cards    sessions/hub-cards-{hub}.yaml → personas/hub-{hub}/ledgers/hub-cards.yaml（逐位元組搬移，讀回相同）。
           新舊目標帳本衝突時，乾跑列出路徑，--apply 須先核對。
  types    帳本／模板型別 catalog → personas/ledgers、personas/templates（ledgers-contract ledger_types_sync.py；只覆寫 origin: package）。
  ledgers  人格 md 帳本塊 → YAML 現值檔（ledger_migrate.py：逐字比對＋h34 注入前後相同才搬；md 留 ledgers/archived/、舊 CHANGELOG 改名 .legacy）。
  templates 模板實例 templates/{type}-{hub}.md → personas/hub-{hub}/templates/{type}.md（逐位元組搬；frontmatter 不動）。
  registries 舊帳本登記簿（ledgers/*.yaml、config/ledger-registry.yaml）→ personas/archived/legacy-ledger-defs/（lint 改由型別 legacy_* 欄還原）。
用法：persona_cutover.py [--root ~/.ai-core] [--step secrets|indexes|hubs|cards|types|ledgers|registries|templates] [--apply]
退出碼：0 成功（或乾跑完成）｜3 前提不符（目標已存在等）｜4 驗證失敗（已回滾本步）。
"""
import argparse
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path

INDEX_NAMES = ["graph.db", "graph.db-wal", "graph.db-shm", "graph-dirty.list", "graph-dirty.lock",
               "graph-rebuild.pidlock", "index.json"]
INDEX_GLOBS = ["graph-viz*.html"]
ENV_KEY_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def ignored(root, rel):
    return git(root, "check-ignore", "-q", rel).returncode == 0


def plan_secrets(root):
    src = [root / "config" / ".env"] + sorted((root / "config").glob("*.local.json"))
    dst_dir = root / "personas" / "fos" / "secrets"
    return [(s, dst_dir / s.name) for s in src if s.is_file()], dst_dir


def plan_indexes(root):
    dst_dir = root / "personas" / "fos" / "indexes"
    names = [n for n in INDEX_NAMES if (root / n).exists()]
    for g in INDEX_GLOBS:
        names += sorted(p.name for p in root.glob(g))
    return [(root / n, dst_dir / n) for n in names], dst_dir


def env_example(env_path):
    """只取變數名（值不讀進記憶以外的任何地方、不輸出）。"""
    keys = []
    for line in env_path.read_text(encoding="utf-8").splitlines():
        m = ENV_KEY_RE.match(line)
        if m and m.group(1) not in keys:
            keys.append(m.group(1))
    return "# 由 persona_cutover.py 產生：只有變數名，值在同目錄 .env（gitignored）\n" + "".join("%s=\n" % k for k in keys)


def move_all(pairs, dst_dir, apply):
    for s, d in pairs:
        if d.exists():
            print("✖ 目標已存在：%s（不覆寫；請先人工比對）" % d.relative_to(dst_dir.parents[2]))
            return 3
    if not apply:
        for s, d in pairs:
            print("  乾跑：%s → %s" % (s.name, d))
        return 0
    dst_dir.mkdir(parents=True, exist_ok=True)
    done = []
    try:
        for s, d in pairs:
            os.replace(s, d)      # 同檔案系統原子搬移（先複製再刪舊的語意由 os.replace 一步完成）
            done.append((s, d))
    except OSError as e:
        for s, d in reversed(done):
            os.replace(d, s)
        print("✖ 搬移失敗已回滾：%s" % e)
        return 4
    return 0


def step_secrets(root, apply):
    pairs, dst = plan_secrets(root)
    print("■ secrets：%d 檔 → %s" % (len(pairs), dst))
    if not pairs:
        print("  無檔可搬（可能已切換）")
        return 0
    rc = move_all(pairs, dst, apply)
    if rc or not apply:
        return rc
    env = dst / ".env"
    if env.is_file():
        (dst / ".env.example").write_text(env_example(env), encoding="utf-8")
    rel = os.path.relpath(dst, root)
    bad = [p.name for p in dst.iterdir() if p.name != ".env.example" and not ignored(root, os.path.join(rel, p.name))]
    ex_ign = ignored(root, os.path.join(rel, ".env.example"))
    tracked = git(root, "ls-files", rel).stdout.split()
    if bad or ex_ign or any(not t.endswith(".example") for t in tracked):
        for s, d in pairs:
            if d.exists():
                os.replace(d, s)
        print("✖ gitignore 驗證失敗已回滾：未忽略 %s；.example 被忽略=%s；已追蹤 %s" % (bad, ex_ign, tracked))
        return 4
    print("  ✓ 已搬；check-ignore 與 ls-files 驗證通過（值未讀出、未輸出）")
    return 0


def step_indexes(root, apply):
    pairs, dst = plan_indexes(root)
    print("■ indexes：%d 檔 → %s" % (len(pairs), dst))
    rc = move_all(pairs, dst, apply)
    if rc or not apply:
        return rc
    dst.mkdir(parents=True, exist_ok=True)   # 目錄存在＝index_path 改走新址（即使本次無檔）
    print("  ✓ 已搬；之後 graph-rebuild／omega_index 寫新址（舊址追蹤檔請另行 git rm --cached 後 commit）")
    return 0


def _load_pp():
    import importlib.util
    here = Path(__file__).resolve()
    for c in [here.parents[3] / "hooks" / "persona_paths.py"] + sorted(here.parents[4].glob("*/hooks/persona_paths.py")):
        if c.is_file():
            spec = importlib.util.spec_from_file_location("persona_paths", str(c))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    raise ImportError("找不到 hooks/persona_paths.py")


def step_hubs(root, apply):
    pp = _load_pp()
    legacy = sorted((root / "config" / "hubs").glob("*.json")) if (root / "config" / "hubs").is_dir() else []
    print("■ hubs：%d 張中心卡 → personas/hub-*/ledgers/hub-settings.yaml" % len(legacy))
    plan = []
    for f in legacy:
        hub = f.stem
        new = pp.hub_settings_new_path(root, hub)
        if not new.parent.parent.is_dir():
            print("✖ 中心人格目錄不存在：personas/hub-%s（先 persona-create）" % hub)
            return 3
        if new.exists():
            print("✖ 目標已存在：%s" % new.relative_to(root))
            return 3
        plan.append((hub, f, new))
        print("  %s：%s → %s" % ("搬" if apply else "乾跑", f.relative_to(root), new.relative_to(root)))
    if not apply:
        return 0
    for hub, f, new in plan:
        d = json.loads(f.read_text(encoding="utf-8"))
        pp.write_hub_settings(root, hub, d, path=new)
        if pp.read_hub_settings_file(new) != d:
            new.unlink()
            print("✖ 讀回不一致，已回滾：%s" % hub)
            return 4
        link = pp.hub_entity_path(root, hub)
        f.unlink()
        if link.is_symlink() or link.exists():
            link.unlink()
        print("  ✓ %s" % hub)
    return 0


def step_cards(root, apply):
    pp = _load_pp()
    files = pp.hub_cards_files(root)
    with ExitStack() as locks:
        if apply:
            for hub in sorted(pp.hub_of_cards_path(f) for f in files if f.parent == root / "sessions"):
                fd = os.open(pp.hub_monitor_lock_path(root, hub), os.O_RDWR | os.O_CREAT, 0o644)
                locks.callback(os.close, fd)
                fcntl.flock(fd, fcntl.LOCK_EX)
            files = pp.hub_cards_files(root)
        return _cutover_cards(root, apply, pp, files)


def _cutover_cards(root, apply, pp, files):
    pending = [f for f in files if f.parent == root / "sessions"]
    print("■ cards：%d 份卡檔 → personas/hub-*/ledgers/hub-cards.yaml" % len(pending))
    conflict = False
    for f in files:
        hub = pp.hub_of_cards_path(f)
        new, old = pp.hub_monitor_paths(root, hub, cards_path=pp.hub_cards_new_path(root, hub))
        if not (new.is_file() and old.is_file()):
            continue
        try:
            new_data = json.loads(new.read_text(encoding="utf-8"))
            old_data = json.loads(old.read_text(encoding="utf-8"))
            if isinstance(new_data, dict) and new_data == old_data:
                continue
        except (OSError, ValueError):
            pass
        conflict = True
        print("✖ 目標帳本衝突，請先核對：%s ↔ %s" % (old.relative_to(root), new.relative_to(root)))
    if conflict and apply:
        return 3
    plan = []
    for f in pending:
        hub = pp.hub_of_cards_path(f)
        if not hub:
            continue
        new = pp.hub_cards_new_path(root, hub)
        if not new.parent.parent.is_dir():
            print("✖ 中心人格目錄不存在：personas/hub-%s" % hub)
            return 3
        if new.exists():
            print("✖ 目標已存在：%s" % new.relative_to(root))
            return 3
        plan.append((f, new))
        print("  %s：%s → %s" % ("搬" if apply else "乾跑", f.relative_to(root), new.relative_to(root)))
    if not apply:
        return 0
    for f, new in plan:
        before = f.read_bytes()
        new.parent.mkdir(parents=True, exist_ok=True)
        os.replace(f, new)
        if new.read_bytes() != before:
            os.replace(new, f)
            print("✖ 讀回不一致，已回滾：%s" % f.name)
            return 4
    print("  ✓ 已搬")
    return 0


LEDGER_SCRIPTS = Path(__file__).resolve().parents[2] / "ledgers-contract" / "scripts"


def _ledger_script(name, root, apply, *extra):
    f = LEDGER_SCRIPTS / name
    if not f.is_file():
        print("✖ 找不到 %s（core-foundation 過舊 → /formula-os-deploy）" % f)
        return 3
    r = subprocess.run([sys.executable, str(f), "--root", str(root), *extra] + (["--apply"] if apply else []),
                       capture_output=True, text=True)
    print("\n".join("  " + x for x in (r.stdout + r.stderr).strip().splitlines()))
    return r.returncode


def step_types(root, apply):
    """r5 L3：FOS 出貨型別 catalog → personas/ledgers、personas/templates（只覆寫 origin: package）。"""
    print("■ types：帳本／模板型別展開到 personas/ledgers、personas/templates")
    return _ledger_script("ledger_types_sync.py", root, apply)


def step_ledgers(root, apply):
    """r5 L3：人格 md 帳本塊 → state YAML（逐字比對＋h34 注入前後相同才搬；md 留 ledgers/archived/）。"""
    print("■ ledgers：人格 md 帳本塊 → YAML 現值檔")
    rc = _ledger_script("ledger_migrate.py", root, apply)
    if rc == 3 and (LEDGER_SCRIPTS / "ledger_migrate.py").is_file():   # 3＝沒有任何 md 帳本塊：無事可搬，不擋後面步驟
        return 0
    return rc


def step_registries(root, apply):
    """r5 L3：舊帳本登記簿退場（{root}/ledgers/*.yaml、config/ledger-registry.yaml → personas/archived/legacy-ledger-defs/）；
    之後 lint 由型別 legacy_* 欄還原同一份條目（scope_entities.catalog_ledgers）。"""
    dst = root / "personas" / "archived" / "legacy-ledger-defs"
    src = [p for p in (root / "ledgers", root / "config" / "ledger-registry.yaml") if p.exists()]
    print("■ registries：%d 處舊登記簿 → %s" % (len(src), dst.relative_to(root)))
    for p in src:
        print("  %s：%s" % ("搬" if apply else "乾跑", p.relative_to(root)))
    if not apply or not src:
        return 0
    if dst.exists():
        print("✖ 目標已存在：%s" % dst.relative_to(root))
        return 3
    dst.mkdir(parents=True)
    for p in src:
        os.replace(p, dst / p.name)
    print("  ✓ 已封存")
    return 0


def step_templates(root, apply):
    """r5 L4：使用者層模板實例 templates/{type}-{hub}.md → personas/hub-{hub}/templates/{type}.md（逐位元組搬、讀回相同；
    frontmatter 不動 → template_lint 判定不變；daily_plan 讀取口已新址優先）。"""
    src = sorted(p for p in (root / "templates").glob("*-*.md")) if (root / "templates").is_dir() else []
    plan = []
    for f in src:
        typ, _, hub = f.stem.rpartition("-")
        d = root / "personas" / ("hub-%s" % hub)
        if typ and d.is_dir():
            plan.append((f, d / "templates" / ("%s.md" % typ)))
    print("■ templates：%d 份模板實例 → personas/hub-*/templates/" % len(plan))
    for f, new in plan:
        if new.exists():
            print("✖ 目標已存在：%s" % new.relative_to(root))
            return 3
        print("  %s：%s → %s" % ("搬" if apply else "乾跑", f.relative_to(root), new.relative_to(root)))
    if not apply:
        return 0
    for f, new in plan:
        before = f.read_bytes()
        new.parent.mkdir(parents=True, exist_ok=True)
        os.replace(f, new)
        if new.read_bytes() != before:
            os.replace(new, f)
            print("✖ 讀回不一致，已回滾：%s" % f.name)
            return 4
    print("  ✓ 已搬")
    return 0


STEPS = {"secrets": step_secrets, "indexes": step_indexes, "hubs": step_hubs, "cards": step_cards,
         "types": step_types, "ledgers": step_ledgers, "registries": step_registries, "templates": step_templates}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(Path.home() / ".ai-core"))
    ap.add_argument("--step", choices=sorted(STEPS))
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).expanduser().resolve()
    steps = [a.step] if a.step else ["secrets", "indexes", "hubs", "cards", "types", "ledgers", "registries", "templates"]
    if not a.apply:
        print("（乾跑；確認全部 repo 已更新到含新址讀取口的版本後，加 --apply）")
    for st in steps:
        rc = STEPS[st](root, a.apply)
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
