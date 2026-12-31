#!/usr/bin/env python3
"""h14 SecretGuard（PreToolUse：Write | Edit | MultiEdit | Bash；SecretHygieneLaw L2 機械閘；Regex SSOT 與 ~/.config/gitleaks/gitleaks.toml 同步維護）

定義：寫入內容或 Bash 命令含真實金鑰／密碼，或繞過 git 閘門 → exit 2 deny，否則放行；與 ~/.githooks/pre-commit、gitleaks CI 三層冗餘。
規則：
  R1 Write／Edit／MultiEdit 新內容含真實金鑰／密碼（acme_key_prod_…、Frappe OAuth client_secret 等）→ deny，改佔位符／環境變數
  R2 Bash 含 `git commit／push … --no-verify｜-n`、解除 core.hooksPath、heredoc 內嵌金鑰 → deny；例外 `git config --local --unset core.hooksPath`
  R3 放行：.env／.env.*／*.local／site_config.json／common_site_config.json；佔位符（YOUR_／REDACTED／xxx／<…>／${VAR}／$(…)／os.environ）不算
  R4 fail-silent：異常 exit 0，命中 exit 2
架構：PreToolUse（Write | Edit | MultiEdit | Bash）；記 STATE_DIR/secret-guard.jsonl；fos_gate.exit_if_unmanaged；test=test_fos_gate.py
流程：δ = regex 比對（排除放行檔與佔位符）→ 命中記 jsonl ⊕ exit 2｜其餘 exit 0
"""
if __name__ == "__main__":  # FOS ManagedGate（i65）：未掛 .ai-core 的 repo → 全域外掛 hook no-op
    try:
        import fos_gate; fos_gate.exit_if_unmanaged()
    except ImportError:
        pass
import json, os, re, sys
from datetime import datetime
from pathlib import Path

_pd = os.environ.get("CLAUDE_PROJECT_DIR")
STATE_DIR = (Path(_pd).expanduser() / ".claude" / "state") if _pd else Path(__file__).resolve().parents[1] / "state"

RULES = [
    ("my_clinic-vendor-api-key", re.compile(r"acme_key_(?:prod|dev)_[A-Za-z0-9_\-]{16,}")),
    ("frappe-token-auth-header", re.compile(r"(?i)token\s+[a-f0-9]{10,24}:[A-Za-z0-9]{10,24}")),
    ("project-secret-assignment", re.compile(
        r"(?i)\b(api_secret|client_secret|PROD_API_SECRET|PROD_API_KEY|FHIR_GATEWAY_CLIENT_SECRET|VENDOR_API_KEY|"
        r"ADMIN_PASSWORD|DB_ROOT_PASSWORD|demo-project_ACCOUNT_PASSWORD|HAPI_DB_PASSWORD|LINE_CHANNEL_SECRET|"
        r"LINE_CHANNEL_ACCESS_TOKEN|CLOUDFLARE_TUNNEL_TOKEN|AWS_SECRET_ACCESS_KEY)\b[\"']?\s*[=:]\s*[\"']?([A-Za-z0-9+/_\-\.]{10,})")),
    ("private-key-block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b")),
]
ALLOW_LINE = re.compile(r"(?i)(YOUR_|REDACTED|xxx+|change_me|changeme|example|placeholder|dummy|<[A-Za-z_ ]+>|\$\{|\$\(|os\.environ|getenv|frappe\.conf|get_value|generate_hash|\*{3,}|\.{3}|…)")
ALLOW_WEAK = re.compile(r"(?i)(secret|password|key)\s*[=:]\s*[\"']?(admin|Administrator|admin123|frappe123|root|password)[\"']?\s*$")
ALLOW_FILE = re.compile(r"(^|/)(\.env(\..*)?|[^/]*\.local|site_config\.json|common_site_config\.json|\.gitleaks\.toml|gitleaks\.toml|h14_secret_guard\.py)$")
BASH_BYPASS = re.compile(r"git\s+(?:[^|;&\n]*\s)?(commit|push)\b[^|;&\n]*\s(--no-verify|-n)\b|core\.hooksPath\s+(''|\"\"|/dev/null)|(?<!--local )--unset(-all)?\s+core\.hooksPath|git\s+-c\s+core\.hooksPath=")

def scan(text: str):
    hits = []
    for ln in text.splitlines():
        if ALLOW_LINE.search(ln) or ALLOW_WEAK.search(ln):
            continue
        for rid, rx in RULES:
            if rx.search(ln):
                hits.append((rid, ln.strip()[:80]))
                break
    return hits

def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    tool = d.get("tool_name", ""); ti = d.get("tool_input", {}) or {}
    texts, path = [], ""
    if tool == "Write":
        path = ti.get("file_path", ""); texts = [ti.get("content", "")]
    elif tool == "Edit":
        path = ti.get("file_path", ""); texts = [ti.get("new_string", "")]
    elif tool == "MultiEdit":
        path = ti.get("file_path", ""); texts = [e.get("new_string", "") for e in ti.get("edits", [])]
    elif tool == "Bash":
        cmd = ti.get("command", "")
        if BASH_BYPASS.search(cmd):
            sys.stderr.write("✖ [secret-guard] 禁止以 --no-verify / 解除 core.hooksPath 繞過 secret gate。若 gitleaks 誤報，請修 ~/.config/gitleaks/gitleaks.toml allowlist 而非繞過。\n")
            return 2
        # scan only literal content that would land in files (heredoc / echo > file); skip commands that merely read env
        if re.search(r"<<\s*['\"]?\w+|>\s*\S", cmd):
            texts = [cmd]
        path = ""
    else:
        return 0
    if path and ALLOW_FILE.search(path):
        return 0
    hits = []
    for t in texts:
        hits += scan(t or "")
    if not hits:
        return 0
    try:
        logp = STATE_DIR / "secret-guard.jsonl"
        logp.parent.mkdir(parents=True, exist_ok=True)
        with open(logp, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), "tool": tool, "path": path,
                                "rules": sorted({h[0] for h in hits}), "agent": d.get("agent_id") or "main"}, ensure_ascii=False) + "\n")
    except Exception:
        pass
    sys.stderr.write("✖ [secret-guard] 拒絕寫入：內容含疑似真實金鑰/密碼字面值（規則：%s）。\n" % ", ".join(sorted({h[0] for h in hits})))
    sys.stderr.write("   請改寫為佔位符（YOUR_API_KEY / <REDACTED> / ****）或環境變數引用；驗證證據一律遮罩 secret/token。\n")
    sys.stderr.write("   本機機密只能放 .env / *.local / site_config.json（gitignored）。若確為誤報，調整 ~/.config/gitleaks/gitleaks.toml allowlist。\n")
    return 2

if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
