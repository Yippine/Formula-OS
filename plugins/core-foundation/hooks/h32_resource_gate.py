#!/usr/bin/env python3
"""h32 ResourceGate（PreToolUse：Bash；ResourceAdmissionLaw 第二道防線；SSOT＝self-management-contract/references/resgate.formula.md）

定義：擋「繞過腳本的裸重指令」與「紅燈時的任何重指令」，其餘放行。
規則：
  R1 主防線＝各重運算腳本內建 resgate 租約（render.py／qa.py／tts_segments.py／comfyui_generate.py／mix.py／qg6.py／stems.py／depth_layers.py／faces.py／upscale.py／vf_asr.py／vf_ocr.py／voice_extract.py／reframe_detect.py／reframe_render.py／redact.py／lyrics_align.py／asr_check.py／align_en.py／en_gate_align.py／hybrid_extract.py）；本 hook 為第二道
  R2 繞閘一律擋（不受 ALLOW 解除；pytest 內 DISABLE 例外）：指令或其 .sh 含 RESGATE_DISABLE=、hwguard、flock render.lock、外層 resgate wait＋內建閘腳本
  R3 放行：RESGATE_ALLOW=1；經 `resgate.py run` 包住
  R4 紅燈（~/.cache/fos-resgate/light.json 新鮮且 light=red）∧ 重指令 → 擋；重運算腳本只是被讀、被提到或只查 --help，且整條指令都認得（safe_shape.py）→ 不算重指令
  R5 裸重指令 → 擋：hyperframes render｜chrome/chromium headless｜ffmpeg 編碼（-c:v 非 copy／libx26x／nvenc／-filter_complex）
  R6 ComfyUI server 啟動（python_embeded … main.py）不擋
  R7 出錯一律放行
架構：PreToolUse matcher Bash；讀 light.json、被執行的 .sh；resgate.py；import safe_shape；test=test_h32_resource_gate.py
流程：δ = 繞閘→2；ALLOW∨run→0；紅燈∧重指令→2；裸重指令→2；其餘→0
"""
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import safe_shape
    safe_shape.writes_only_unprotected, safe_shape.parse
except Exception:  # noqa: BLE001  沒跟著進包或檔案壞掉 → 沿用舊判斷（紅燈時提到就擋）
    safe_shape = None

GATED_SCRIPTS = re.compile(r"\b(render|qa|tts_segments|comfyui_generate|mix|qg6|stems|depth_layers|faces|upscale|vf_asr|vf_ocr|voice_extract|reframe_detect|reframe_render|redact|lyrics_align|asr_check|align_en|en_gate_align|hybrid_extract)\.py\b")
WRAPPED = re.compile(r"\bresgate(\.py)?\s+run\b")
RAW_HEAVY = [
    ("hyperframes render", re.compile(r"\bhyperframes\b[^|;&\n]*\brender\b")),
    ("headless Chromium", re.compile(r"\b(chrome|chromium|chromium-browser|google-chrome|headless_shell)\b[^|;&\n]*--headless")),
    ("ffmpeg 編碼", re.compile(r"\bffmpeg\b(?=[^|;&\n]*(?:-c:v\s+(?!copy\b)\S+|-vcodec\s+(?!copy\b)\S+|libx26[45]|_nvenc\b|-filter_complex))")),
]
QUOTED_DOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?\n.*?\n\1\b", re.S)


# 261123 i241：繞閘（環境變數關閘、自寫 hwguard、全機 render.lock 自鎖）與「外層 wait 疊內建租約腳本」機械擋；寫進 .sh 再執行也掃檔內容
_SEG = r"(?:^|[;&|(]\s*|\bexport\s+|\benv\s+)(?:\w+=\S*\s+)*"
BYPASS = [
    ("RESGATE_DISABLE 關閘", re.compile(_SEG + r"RESGATE_DISABLE=(?!0\b)[^\s;&|]", re.M)),
    ("全機 render.lock 自鎖", re.compile(r"\bflock\b[^|;&\n]*render\.lock")),
    ("自寫 hwguard", re.compile(r"(?:^|[;&|(]\s*|\b(?:bash|sh|source)\s+|\.\s+)\S*hwguard(?:\.sh)?\b", re.M)),
]
RESGATE_WAIT = re.compile(r"\bresgate(?:\.py)?\s+wait\b")
SH_RUN = re.compile(r"(?:\b(?:bash|sh|zsh|source)\s+(?:-\w+\s+)*|(?:^|[;&|(]\s*)(?:nohup\s+|setsid\s+)?)((?:\.{0,2}/|~/)?[^\s;&|'\"]+\.sh)\b", re.M)
PYTEST = re.compile(r"\bpytest\b")


def bypass_of(c):
    """指令文字（或 .sh 內容）→ 繞閘名稱｜None。pytest 指令內的 RESGATE_DISABLE 不算（測試直通）。"""
    for name, rx in BYPASS:
        if rx.search(c) and not (name.startswith("RESGATE_DISABLE") and PYTEST.search(c)):
            return name
    if RESGATE_WAIT.search(c) and GATED_SCRIPTS.search(c):
        return "外層 resgate wait 疊在內建租約腳本上（雙重排隊）"
    return None


def scripts_bypass(c, cwd=None, max_bytes=256 * 1024):
    """指令執行的 .sh 檔 → (檔名, 繞閘名稱)｜None。讀不到／過大略過。"""
    for m in SH_RUN.finditer(c):
        f = Path(os.path.expanduser(m.group(1)))
        if not f.is_absolute() and cwd:
            f = Path(cwd) / f
        try:
            if f.is_file() and f.stat().st_size <= max_bytes:
                b = bypass_of(strip_noise(f.read_text(encoding="utf-8", errors="replace")))
                if b:
                    return str(f), b
        except OSError:
            continue
    return None


FRAMES = re.compile(r"(?<![\w-])-(?:frames:v|vframes)\s+(\d+)\b")


def drop_light_ffmpeg(c, max_frames=10):
    """單幀／少量幀抽圖（-frames:v N≤10）視為輕量：只拿掉該 ffmpeg 段，同行其他指令仍照判。"""
    def seg(m):
        t = m.group(0)
        f = FRAMES.search(t)
        return "" if re.search(r"\bffmpeg\b", t) and f and int(f.group(1)) <= max_frames else t
    return re.sub(r"[^|;&\n]+", seg, c)


def light(sd=None, max_age=30):
    sd = Path(sd or os.environ.get("RESGATE_STATE_DIR") or Path.home() / ".cache" / "fos-resgate")
    try:
        d = json.loads((sd / "light.json").read_text(encoding="utf-8"))
        if time.time() - float(d.get("ts", 0)) <= max_age:
            return d.get("light", "green"), d.get("reasons") or []
    except (OSError, ValueError):
        pass
    return "green", []


def strip_noise(c):
    """去掉 heredoc 內容與 echo／printf／git commit -m 的引號字串，避免文字裡提到指令被誤擋。"""
    c = QUOTED_DOC.sub("", c)
    return re.sub(r"\b(echo|printf|git\s+commit\b[^\n]*?-m)\s+(\"[^\"]*\"|'[^']*')", r"\1 ''", c)


SUBCOMMAND = re.compile(r"[a-z][a-z0-9_-]*")


def help_exits(script, bases):
    """`腳本 --help` 印完說明就結束：檔案用 argparse；不存在也算（跑不起來）。自己拆 sys.argv 的腳本會照常開跑 → False。"""
    for f in {Path(b) / os.path.expanduser(script) for b in bases}:
        if f.exists():
            t = f.read_text(encoding="utf-8", errors="replace")
            if "ArgumentParser(" not in t or re.search(r"add_help\s*=\s*False|parse_known", t):
                return False
    return True


def light_segment(c, bases):
    """這一段不會跑到重運算腳本：唯讀指令；`python3 腳本 [子命令] --help`；參數沒提到重運算腳本的其他 python 腳本。"""
    if c.body is not None or not safe_shape.quiet_redirs(c):
        return False
    if safe_shape.is_reader(c):
        return True
    a = c.argv
    if a[0] == "timeout" and len(a) > 2 and a[1].isdigit():
        a = a[2:]
    if not safe_shape.literal(c.argv) or c.before == "|" or a[0] != "python3" or len(a) < 2 or not re.fullmatch(r"[\w./~][\w./~-]*\.py", a[1]):
        return False
    if a[-1] in ("--help", "-h") and (len(a) == 3 or len(a) == 4 and SUBCOMMAND.fullmatch(a[2])):
        return help_exits(a[1], bases)
    return not any(GATED_SCRIPTS.search(x) for x in a)


def only_mentions(cmd, cwd=None):
    """整條指令都認得，且重運算腳本只是被讀、被提到或查說明 → True；認不出或出錯 → False（照舊擋）。"""
    try:
        cwd = cwd or os.getcwd()
        cmds = safe_shape.parse(cmd)
        cmds, base = safe_shape.leading_cd(cmds, cwd) if cmds else (None, cwd)
        return bool(cmds) and all(light_segment(c, (cwd, base)) for c in cmds)
    except Exception:  # noqa: BLE001
        return False


BYPASS_MSG = ("h32 ResourceGate：偵測到繞閘（%s%s）。重活一律經資源閘排隊：內建租約的腳本直接跑、不加外層 wait；"
              "裸指令包 `resgate.py run --class … --`；不設 RESGATE_DISABLE、不自寫 hwguard／render.lock（RESGATE_ALLOW 不解除本項）。"
              "規則：self-management-contract/references/resgate.formula.md BypassLaw")


def decide(cmd, lt=("green", []), cwd=None):
    """→ (ok, reason)。繞閘檢查先於 RESGATE_ALLOW 逃生。"""
    if not cmd:
        return True, ""
    c = strip_noise(cmd)
    b = bypass_of(c)
    if b:
        return False, BYPASS_MSG % (b, "")
    sb = scripts_bypass(c, cwd)
    if sb:
        return False, BYPASS_MSG % (sb[1], "，於 " + sb[0])
    if "RESGATE_ALLOW=1" in cmd:
        return True, ""
    if WRAPPED.search(c):
        return True, ""
    c = drop_light_ffmpeg(c)
    raw = next((name for name, rx in RAW_HEAVY if rx.search(c)), None)
    gated = bool(GATED_SCRIPTS.search(c)) and not (lt[0] == "red" and only_mentions(cmd, cwd))
    if lt[0] == "red" and (raw or gated):
        return False, ("h32 ResourceGate：資源紅燈（%s）→ 暫停所有重指令；等轉綠（resgate.py status 查看）或 RESGATE_ALLOW=1 逃生"
                       % (",".join(lt[1]) or "red"))
    if raw:
        return False, ("h32 ResourceGate：裸跑重指令（%s）未經全機資源閘。改用內建閘的腳本（render.py／qa.py 等），或包成 "
                       "`python3 <skills>/self-management-contract/scripts/resgate.py run --class ffmpeg|render|browser --mem 2G -- <指令>`；"
                       "確認無妨時加 RESGATE_ALLOW=1。規則：self-management-contract/references/resgate.formula.md" % raw)
    return True, ""


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        return 0
    if d.get("tool_name") != "Bash":
        return 0
    ok, reason = decide((d.get("tool_input") or {}).get("command") or "", light(), d.get("cwd"))
    if ok:
        return 0
    sys.stderr.write(reason + "\n")
    return 2


if __name__ == "__main__":
    try:
        import fos_gate
        fos_gate.exit_if_unmanaged()
    except SystemExit:
        raise
    except Exception:
        pass
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        sys.exit(1 if os.environ.get("FOS_FAIL_CLOSED") else 0)   # agy：出錯要擋（fos_gate R7）
