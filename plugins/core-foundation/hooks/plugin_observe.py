#!/usr/bin/env python3
"""plugin_observe — Tier3→Tier2 觀察期採樣器

定義：tier=="3" 且 observe_started_at != "" 的候選包（.ai-core/plugins/*/PLUGIN.md，排除 archived/）→ 採樣 JSON append 至 .ai-core/plugins/{slug}/OBSERVE.jsonl。
規則：
  R1 零人工全自動：由 heartbeat_gate 第 6 條 due 判準（plugin_observe_due）於 dream mode 週期觸發
  R2 零候選 → 靜默跳過 exit 0，不寫 log、不報錯
  R3 採樣維度只取做得到的：schema_ok（PLUGIN.md 必填欄位齊備）、version_ok（合法 SemVer）、secret_hit（對 includes 全內容做 PrivatePatterns 字面掃描）、maintenance（僅候選有本地 repo 路徑才取近 90 天 `git log` commit 數，否則標 "n/a" 不計入分母）
  R4 明確排除外部安裝量／下載量／star 數：單機環境無 telemetry（plugins-contract ObservationPeriodLaw）
  R5 90 天到期（now − observe_started_at ≥ 90d）在該筆採樣加註 "recommend": true，僅建議、不自動改 tier，待人工於 plugin-audit／plugin-update 裁決
  R6 fail-silent：任一候選讀取／採樣異常 → 跳過該候選，不中止整輪
架構：被 heartbeat_gate 呼叫（--due）；讀 PLUGIN.md frontmatter，寫 OBSERVE.jsonl；test=test_plugin_observe.py
流程：δ = 掃候選(R2) → 採樣(R3) → append OBSERVE.jsonl ⊕ 到期加註(R5)
"""
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import aicore_paths

HOOKS_DIR = Path(__file__).resolve().parent
AI_CORE = aicore_paths.resolve_aicore_root()
PLUGINS_DIR = AI_CORE / "plugins"
OBSERVE_WINDOW_DAYS = 90

SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
REQUIRED_FIELDS = ["name", "slug", "description", "version", "scope"]   # plugins-contract Schema 沒有 status 欄


def _now():
    return datetime.now().astimezone()


def _parse_frontmatter(text: str) -> dict:
    """極簡 YAML frontmatter 解析（僅取本腳本需要的純量欄位，非泛用 YAML parser）。"""
    fm = {}
    if not text.startswith("---"):
        return fm
    end = text.find("\n---", 3)
    if end == -1:
        return fm
    block = text[3:end]
    for line in block.splitlines():
        line = line.split(" #", 1)[0].rstrip()  # 去行內註解
        m = re.match(r'^([a-zA-Z_]+):\s*"?([^"]*)"?\s*$', line)
        if m:
            key, val = m.group(1), m.group(2).strip()
            fm[key] = val
    return fm


def _find_candidates():
    """掃 .ai-core/plugins/*/PLUGIN.md（排除 archived/），回傳 tier==3 且已進入觀察期者。"""
    candidates = []
    if not PLUGINS_DIR.exists():
        return candidates
    for plugin_dir in sorted(PLUGINS_DIR.iterdir()):
        if not plugin_dir.is_dir() or plugin_dir.name == "archived":
            continue
        pmd = plugin_dir / "PLUGIN.md"
        if not pmd.exists():
            continue
        try:
            fm = _parse_frontmatter(pmd.read_text(encoding="utf-8"))
        except Exception:
            continue
        if fm.get("tier") == "3" and fm.get("observe_started_at"):
            candidates.append((plugin_dir, fm))
    return candidates


def _schema_ok(fm: dict) -> bool:
    return all(fm.get(f) for f in REQUIRED_FIELDS)


def _version_ok(fm: dict) -> bool:
    v = fm.get("version", "")
    return bool(SEMVER_RE.match(v))


def _private_patterns() -> list:
    path = PLUGINS_DIR / "private-patterns.md"
    if not path.exists():
        return []
    patterns = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            patterns.append(line)
    return patterns


def _secret_hit(plugin_dir: Path, patterns: list) -> bool:
    if not patterns:
        return False
    try:
        for p in plugin_dir.rglob("*"):
            if p.is_file():
                try:
                    content = p.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                for pat in patterns:
                    if pat and pat in content:
                        return True
    except Exception:
        pass
    return False


def _maintenance_activity(fm: dict) -> str:
    """僅本地可追蹤 repo 可測；否則 'n/a'（不計分母，i32_r02 修正建議）。"""
    repo = fm.get("repo", "")
    if not repo or repo.startswith("$"):
        return "n/a"
    repo_path = Path(repo)
    if not repo_path.exists() or not (repo_path / ".git").exists():
        return "n/a"
    try:
        r = subprocess.run(
            ["git", "-C", str(repo_path), "log", "--since=90.days", "--oneline"],
            capture_output=True, text=True, timeout=15,
        )
        if r.returncode != 0:
            return "n/a"
        return str(len([l for l in r.stdout.splitlines() if l.strip()]))
    except Exception:
        return "n/a"


def _sample_one(plugin_dir: Path, fm: dict, now) -> dict:
    patterns = _private_patterns()
    sample = {
        "ts": now.isoformat(timespec="seconds"),
        "slug": fm.get("slug", plugin_dir.name),
        "schema_ok": _schema_ok(fm),
        "version_ok": _version_ok(fm),
        "secret_hit": _secret_hit(plugin_dir, patterns),
        "maintenance_commits_90d": _maintenance_activity(fm),
    }
    try:
        started = datetime.fromisoformat(fm["observe_started_at"])
        if started.tzinfo is None:
            started = started.replace(tzinfo=now.tzinfo)
        elapsed_days = (now - started).total_seconds() / 86400
        sample["elapsed_days"] = round(elapsed_days, 1)
        if elapsed_days >= OBSERVE_WINDOW_DAYS:
            sample["recommend"] = True
    except Exception:
        pass
    return sample


def _append_observe_log(plugin_dir: Path, sample: dict):
    log_path = plugin_dir / "OBSERVE.jsonl"
    try:
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(sample, ensure_ascii=False) + "\n")
    except Exception:
        pass


def run_all() -> int:
    """對所有候選採樣一輪。零候選 → 靜默跳過（不印任何內容、exit 0）。"""
    now = _now()
    candidates = _find_candidates()
    if not candidates:
        return 0  # 零候選律：靜默跳過，不報錯
    results = []
    for plugin_dir, fm in candidates:
        try:
            sample = _sample_one(plugin_dir, fm, now)
            _append_observe_log(plugin_dir, sample)
            results.append(sample)
        except Exception:
            continue  # fail-silent：單一候選異常不影響其餘
    if results:
        print(json.dumps({"sampled": len(results), "results": results}, ensure_ascii=False))
    return 0


def due() -> bool:
    """唯讀 due 檢查，供 heartbeat_gate.py 消費：存在候選即 due。"""
    try:
        return len(_find_candidates()) > 0
    except Exception:
        return False


def main() -> int:
    if "--due" in sys.argv:
        return 0 if due() else 1
    return run_all()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)  # fail-silent：任何未預期例外，不中止心跳
