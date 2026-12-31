#!/usr/bin/env python3
"""lamp_watch（LampRouteLaw）：ScopeLaw／LedgerLaw 燈號有新內容才送一次給負責的卡。

定義：h13 開窗時背景呼叫 → 跑 scope_lint／ledger_lint → 與上次已送達的項目比對 → 新項目送負責卡並建待辦。
規則：
  R1 只送「新出現」的項目；沒變、變少都不送（變少只記帳）；熄滅滿 48 小時後再亮＝新項目，再送
     （不同 repo 的狀態目錄與外掛版本不同，項目會短暫消失，未滿 48 小時不當成熄滅）。
  R2 收件＝config/lamp-owner.json：{"ScopeLaw": acs, "LedgerLaw": acs, "S6": acs…}（閘名 ≻ 燈名）；
     S6／S7／S8 缺設定 → 項目所屬中心；其餘缺設定 → 第一個有卡的中心。中心卡缺 acs＝無收件者。
  R3 送達才算數：投遞失敗不記為已送，下次重試；失敗原因留帳，h13 印一行。
  R4 同一收件卡 24 小時內最多送一次（期間新項目併入下次），避免教練稽核逐則叫人。
  R5 出錯要出聲：設定檔格式不對、檢查程式丟例外 → 記一列 failed（沿用上次已送清單），不改送別張卡。
架構：帳本＝{aicore}/self/lamp-watch.ndjson（每次有變化追加一列）；送件＝session_views.py send；待辦＝tasklist_io.py。
流程：δ = 鎖 → 節流 → 收集項目 → 比對 → 投遞＋待辦＋響鈴 → 追加帳列
用法：lamp_watch.py [--apply] [--throttle 秒] [--no-ring] ；lamp_watch.py failed（列未送達）
"""
import argparse, fcntl, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scope_entities as se  # noqa: E402

GAP_SEC = 24 * 3600
ABSENT_SEC = 48 * 3600
BODY_MAX = 3500   # session_views send 單段上限 4000 字，超過會被拒收
HUB_GATES = ("S6", "S7", "S8")
LEDGER_REL = "self/lamp-watch.ndjson"


def load_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def rows(ai):
    out = []
    try:
        for line in (Path(ai) / LEDGER_REL).read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict):
                out.append(r)
    except OSError:
        pass
    return out


def append(ai, rec):
    p = Path(ai) / LEDGER_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def scope_items(ai):
    """→ [(燈, 閘, 說明)]"""
    import scope_lint as sl
    r = sl.lint(Path(ai), sl.code_root())
    return [("ScopeLaw", k, str(x)) for k in sl.NAMES for x in r[k]]


def ledger_items(ai):
    import ledger_lint as ll
    r = ll.lint(Path(ai), ll.default_state(), Path("~/.claude/state").expanduser())
    out = []
    for k, (v, lt, det) in r["gates"].items():
        if lt == "G":
            continue
        # 逐項閘（G1–G4、G6、G8、G12、G13）逐項列；總量閘只看燈色，數字小幅變動不算新內容
        if k in ("G1", "G2", "G3", "G4", "G6", "G8", "G12", "G13") and isinstance(det, list):
            out += [("LedgerLaw", k, str(x)) for x in det]
        else:
            out.append(("LedgerLaw", k, "%s燈" % {"R": "紅", "Y": "黃"}[lt]))
    return out + [("LedgerLaw", "stale", s.split(" ")[0]) for s in r["stale"]]


def hub_acs(ai):
    out = {}
    for h in se.hub_names(ai):
        a = se.hub_card(ai, h).get("acs")
        a = a[0] if isinstance(a, list) and a else a   # 中心卡 acs 可為清單，取第一張
        if a and isinstance(a, str):
            out[h] = a
    return out


def owner_conf(ai):
    """設定檔不存在＝空；存在但格式不對 → 丟例外（由 main 記成 failed），不靜默改送中心。"""
    p = Path(ai) / "config/lamp-owner.json"
    if not p.exists():
        return {}
    c = load_json(p)
    if not isinstance(c, dict) or not all(isinstance(v, str) for v in c.values()):
        raise ValueError("config/lamp-owner.json 格式不對，須為 {燈名或閘名: 卡名}")
    return c


def owner_of(item, conf, hubs):
    lamp, gate, text = item
    own = conf.get(gate)
    if not own and gate in HUB_GATES:
        own = next((a for h, a in hubs.items() if text.startswith((h + " ", h + "："))), None)
    return own or conf.get(lamp) or next(iter(hubs.values()), None)


def key(item):
    lamp, gate, text = item
    if gate == "S3":
        text = re.sub(r":\d+ ", " ", text, count=1)   # 行號會隨上方增刪而變，不算新內容
    return "｜".join((lamp, gate, text))


def body(items):
    lines = ["## 規則範圍／帳本檢查出現新的紅黃燈（系統自動送出，非使用者原話）",
             "- 只有內容有變化才送這一次，之後同一項不再提醒；請修正，或在回覆寫明不修的理由。"]
    size, n = sum(map(len, lines)) + 200, 0   # 200＝結尾兩行與換行
    for i in items[:20]:
        ln = "- %s %s：%s" % (i[0], i[1], i[2][:240])
        if size + len(ln) + 1 > BODY_MAX:
            break
        lines.append(ln)
        size, n = size + len(ln) + 1, n + 1
    if len(items) > n:
        lines.append("- 其餘 %d 項見檢查程式輸出" % (len(items) - n))
    lines.append("- 明細：scope_lint.py、ledger_lint.py（self-management-contract/scripts）")
    return "\n".join(lines) + "\n"


def _script(skill, rel):
    try:
        import aicore_paths
        p = aicore_paths.skill_path(skill, rel)
    except Exception:
        p = HERE.parents[1] / skill / rel
    return Path(p) if p and Path(p).is_file() else None


def send(ai, acs, items, ring=True):
    """→ (ok, 說明)。待辦建不成不擋（中心卡沒有同名 task，開發端進場照 IntakeLaw 自己登記）。"""
    sv = _script("sessions-contract", "scripts/session_views.py")
    if sv is None:
        return False, "找不到 session_views.py"
    env = {**os.environ, "RELAY_ROLE_GATE": "machine"}
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(body(items))
    try:
        p = subprocess.run([sys.executable, str(sv), "send", acs, "--from-file", f.name, "--writer", "lamp-watch", "--role", "discuss",
                            "--to", "develop", "--no-notify", "--apply"], capture_output=True, text=True, timeout=60, env=env)
    finally:
        os.unlink(f.name)
    try:
        got = json.loads(p.stdout)
        got = got[0] if isinstance(got, list) and got else got
    except ValueError:
        got = None
    if p.returncode != 0 or not isinstance(got, dict) or got.get("status") == "錯誤" or not got.get("paths"):
        return False, ((got or {}).get("error") if isinstance(got, dict) else None) or (p.stderr or p.stdout)[-200:]
    # 到這裡已送達：待辦、響鈴失敗只記備註，不可回報失敗（否則下次會重送同一件）
    note = "待辦未建"
    try:
        note = _add_todo(acs, items, got) or note
    except Exception as e:
        note += "（%s）" % type(e).__name__
    if ring:
        try:
            subprocess.Popen([sys.executable, str(sv), "notify-run", acs, "--to", "develop"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except Exception as e:
            note += "；未響鈴（%s）" % type(e).__name__
    return True, note


def _add_todo(acs, items, got):
    tl = _script("task-update", "scripts/tasklist_io.py")
    if tl:
        t = subprocess.run([sys.executable, str(tl), acs, "add", "--title", "紅黃燈新內容 %d 項（%s；交辦 %s）" % (
            len(items), "、".join(sorted({i[1] for i in items})), Path(str(got["paths"][0])).name)], capture_output=True, text=True, timeout=60)
        return "待辦已建" if t.returncode == 0 else None


def run(ai, items, now=None, apply=False, act=send, ring=True):
    now = now or time.time()
    hist = rows(ai)
    last = hist[-1] if hist else {}
    current = {key(i): i for i in items}
    done = {}   # 已送達項目 → 從何時起不見（None＝仍亮著）
    for k, gone in (last.get("done") or {}).items():
        gone = None if k in current else (gone or now)
        if gone is None or now - gone < ABSENT_SEC:
            done[k] = gone
    conf = owner_conf(ai)
    hubs = hub_acs(ai)
    groups = {}
    for k, i in current.items():
        if k not in done:
            groups.setdefault(owner_of(i, conf, hubs), []).append(i)
    sent_at = {}
    for r in hist:
        for s in r.get("sent", []):
            sent_at[s["to"]] = r["ts"]
    sent, failed, held = [], [], []
    for acs, its in groups.items():
        if acs is None:
            failed.append({"to": None, "n": len(its), "why": "沒有負責的卡也沒有中心"})
        elif now - sent_at.get(acs, float("-inf")) < GAP_SEC:
            held.append({"to": acs, "n": len(its)})
        elif not apply:
            held.append({"to": acs, "n": len(its), "dry": True})
        else:
            try:
                ok, why = act(ai, acs, its, ring)
            except Exception as e:
                ok, why = False, "%s: %s" % (type(e).__name__, e)
            (sent if ok else failed).append({"to": acs, "n": len(its), "why": why})
            if ok:
                done.update({key(i): None for i in its})
    rec = {"ts": now, "items": sorted(current), "done": done, "sent": sent, "failed": failed}
    if apply and (sent or rec["items"] != last.get("items", []) or done != last.get("done", {}) or failed != last.get("failed", [])):
        append(ai, rec)
    return {**rec, "held": held}


def log_error(ai, e):
    """檢查本身出錯：沿用上一列的 items／done 記 failed，h13 才印得出來；同一錯誤不重複記。"""
    h = rows(ai)
    last = h[-1] if h else {}
    failed = [{"to": "檢查程式出錯", "n": 0, "why": "%s: %s" % (type(e).__name__, str(e)[:200])}]
    if failed != last.get("failed"):
        append(ai, {"ts": time.time(), "items": last.get("items", []), "done": last.get("done", {}), "sent": [], "failed": failed})


def main(argv=None):
    ap = argparse.ArgumentParser(description="紅黃燈有新內容才送負責的卡（預設乾跑）")
    ap.add_argument("cmd", nargs="?", choices=["run", "failed"], default="run")
    ap.add_argument("--aicore")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--no-ring", action="store_true")
    ap.add_argument("--throttle", type=int, default=0)
    a = ap.parse_args(argv)
    ai = Path(a.aicore).expanduser().resolve() if a.aicore else se.default_aicore()
    if a.cmd == "failed":
        h = rows(ai)
        for x in (h[-1].get("failed") if h else None) or []:
            print("%s｜%d 項｜%s" % (x["to"] or "無收件者", x["n"], x["why"]))
        return 0
    (ai / "self").mkdir(parents=True, exist_ok=True)
    with open(ai / "self/.lamp-watch.lock", "a+", encoding="utf-8") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0   # 別窗正在跑
        if a.apply and a.throttle:
            lk.seek(0)
            try:
                prev = float(lk.read() or 0)
            except ValueError:
                prev = 0
            if time.time() - prev < a.throttle:
                return 0
            lk.seek(0); lk.truncate(); lk.write(str(time.time())); lk.flush()
        try:
            out = run(ai, scope_items(ai) + ledger_items(ai), apply=a.apply, ring=not a.no_ring)
        except (Exception, SystemExit) as e:
            if a.apply:
                log_error(ai, e)
            print("%s: %s" % (type(e).__name__, e), file=sys.stderr)
            return 1
        print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
