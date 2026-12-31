#!/usr/bin/env python3
"""h30 PluginReloadNotice（SessionStart＋UserPromptSubmit；FOS 外掛更新提醒）

定義：FOS 外掛更新後，把「哪些已開視窗還跑舊版、請到該窗手動 /reload-plugins」寫進所屬中心的 hub 卷軸（SCROLL.md），不進對話。只能提醒不能代執行（i72_r01）：/reload-plugins 只接受使用者親手輸入。
規則：
  R1 ScrollOnly（i73）：恆不輸出 systemMessage／additionalContext，提醒只寫卷軸；fail-silent：例外 exit 0、無輸出
  R2 判定：current ≠ loaded 且該窗仍開著 → 待 reload；loaded＝SessionStart（startup／resume）版本快照，clear／compact 不覆寫；current＝/reload-plugins 會載入的版本：directory／file 來源 marketplace 讀 plugin.json／marketplace.json，其他讀 installed_plugins.json
  R3 sweep：關窗（~/.claude/sessions/{pid}.json 無存活 pid）→ 不列；reload（快照後 transcript 出現 <command-name>/reload-plugins</command-name>）→ 快照前移、不列；其餘依所屬中心分組，每中心一個單位
  R4 CenterOf：ccs → 綁定 ACS（claude_session_ids）→ 本身是中心即該中心｜否則接管它的中心（scroll_hub.hubs_of）≻ 視窗 repo 只出現在一個中心卡檔 → 該中心 ≻ 預設中心（personal）≻ 都沒有 → 只留 state
  R5 只用 sessions-contract 既有 API：單位檔＝{中心 ACS}/notices/plugin-reload-{yymmdd-hhmmss}-{sig4}.md；scroll.append(group=已回報)；內容變動 → scroll.rebuild(only=uid)；全部窗 reload／關閉 → scroll_hub.drop_child＋刪單位檔
  R6 Once＋WriteGuard：同批只寫一次，單位仍在卷軸時就地改寫；卷軸編輯中／安靜期不寫
  R7 MuteOnDelete：單位非本 hook 移出卻不在卷軸（使用者刪除／送出）→ 該中心 muted，不再貼；`--status` 可查，`--unmute [中心目錄]` 恢復
架構：SessionStart＋UserPromptSubmit；範圍＝本 hook 所屬 marketplace（${CLAUDE_PLUGIN_ROOT}）的外掛，無 CLAUDE_PLUGIN_ROOT → no-op，不套 fos_gate；狀態寫 ${CLAUDE_PLUGIN_DATA}/reload-notice（{sid}.json、_scroll.json）；單一 flock；import scroll、scroll_hub、session_views、aicore_paths；CLI：--sweep｜--status｜--unmute [中心目錄]；H30_SYNC=1 → 前景同步、不節流；test=test_h30_plugin_reload_notice.py
流程：δ = SessionStart 存快照｜UserPromptSubmit 補基準 → 踢背景 sweep（SWEEP_EVERY_S 節流；SessionStart 不節流）；sweep：掃快照 → 排除關窗／已 reload → CenterOf 分組 → 卷軸 append｜rewrite｜drop_child → exit 0
"""
import datetime
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

STATE_TTL_DAYS = 14


# ── 路徑 ──────────────────────────────────────────────
def plugins_home(env):
    v = env.get("CLAUDE_CODE_PLUGIN_CACHE_DIR")
    if v:
        return Path(v).expanduser()
    return Path(env.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser() / "plugins"


def state_dir(env):
    d = env.get("CLAUDE_PLUGIN_DATA")
    base = Path(d).expanduser() if d else Path("~/.cache/fos-reload-notice").expanduser()
    return base / "reload-notice"


def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None


def _real(p):
    try:
        return os.path.realpath(str(Path(p).expanduser()))
    except Exception:
        return str(p)


# ── 本 hook 所屬 marketplace ──────────────────────────
def marketplace_of(plugin_root, env):
    """→ 'formula-os' 等 marketplace 名；就地載入：往上找 .claude-plugin/marketplace.json 的 name；
    cache 複製：{plugins}/cache/{mkt}/{plugin}/{ver}。"""
    root = Path(plugin_root)
    cache = Path(_real(plugins_home(env) / "cache"))
    rr = Path(_real(root))
    try:
        rel = rr.relative_to(cache)
        if len(rel.parts) >= 1:
            return rel.parts[0]
    except ValueError:
        pass
    for up in [rr] + list(rr.parents)[:4]:
        m = _load(up / ".claude-plugin" / "marketplace.json")
        if isinstance(m, dict) and m.get("name"):
            return m["name"]
    return None


# ── 現在 /reload-plugins 會載入的版本 ──────────────────
def _enabled_map(project, env):
    """user < project < local 的 enabledPlugins 合併（managed 不讀；缺鍵＝視為啟用）。"""
    out = {}
    user = Path(env.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser() / "settings.json"
    for p in (user, Path(project) / ".claude" / "settings.json", Path(project) / ".claude" / "settings.local.json"):
        s = _load(p)
        if isinstance(s, dict) and isinstance(s.get("enabledPlugins"), dict):
            out.update(s["enabledPlugins"])
    return out


def _applicable(rec, project):
    sc = rec.get("scope")
    if sc == "user":
        return True
    if sc in ("project", "local"):
        return _real(rec.get("projectPath") or "") == _real(project)
    return False


def _dir_versions(install_location):
    """directory 來源：marketplace.json 各 plugin 來源目錄的 plugin.json version（缺則用 entry version）。"""
    base = Path(install_location)
    m = _load(base / ".claude-plugin" / "marketplace.json")
    out = {}
    if not isinstance(m, dict):
        return out
    for e in m.get("plugins") or []:
        name = e.get("name")
        if not name:
            continue
        ver = e.get("version")
        src = e.get("source")
        if isinstance(src, str) and src.startswith("./"):
            pj = _load(base / src / ".claude-plugin" / "plugin.json")
            if isinstance(pj, dict) and pj.get("version"):
                ver = pj["version"]
        out[name] = str(ver) if ver is not None else ""
    return out


def current_versions(mkt, project, env):
    """→ {plugin: version}：本 marketplace、適用本專案且未停用的已安裝外掛。"""
    home = plugins_home(env)
    inst = _load(home / "installed_plugins.json") or {}
    known = _load(home / "known_marketplaces.json") or {}
    enabled = _enabled_map(project, env)
    kinfo = known.get(mkt) if isinstance(known, dict) else None
    src = (kinfo or {}).get("source") or {}
    in_place = isinstance(src, dict) and src.get("source") in ("directory", "file")
    dirv = _dir_versions((kinfo or {}).get("installLocation") or src.get("path") or "") if in_place else {}
    out = {}
    for pid, recs in (inst.get("plugins") or {}).items():
        name, _, m = pid.rpartition("@")
        if m != mkt or enabled.get(pid) is False:
            continue
        recs = [r for r in (recs or []) if isinstance(r, dict) and _applicable(r, project)]
        if not recs:
            continue
        if in_place and name in dirv:
            out[name] = dirv[name]
        else:
            # 多筆適用（user＋project）→ 取最近更新者
            recs.sort(key=lambda r: r.get("lastUpdated") or r.get("installedAt") or "")
            out[name] = str(recs[-1].get("version") or "")
    return out


def diff(loaded, current):
    changed = []
    for k in sorted(set(loaded) | set(current)):
        a, b = loaded.get(k), current.get(k)
        if a != b:
            changed.append((k, a, b))
    return changed


def _fmt(changes, limit=6):
    parts = []
    for k, a, b in changes[:limit]:
        if a is None:
            parts.append(f"{k} 新增 {b}")
        elif b is None:
            parts.append(f"{k} 已停用或移除")
        else:
            parts.append(f"{k} {a}→{b}")
    if len(changes) > limit:
        parts.append(f"等 {len(changes)} 包")
    return "、".join(parts)


# ── 狀態 ──────────────────────────────────────────────
LEDGER = "_scroll.json"
SWEEP_STAMP = "_sweep.stamp"
SWEEP_LOCK = "_sweep.lock"
SWEEP_EVERY_S = 30
CENTER_TTL_S = 600
TRANSCRIPT_TAIL_B = 4 * 1024 * 1024
RELOAD_MARK = "<command-name>/reload-plugins</command-name>"
NOTICE_DIR = "notices"
NOTICE_PREFIX = "plugin-reload-"


def _state_path(env, sid):
    safe = "".join(c for c in (sid or "nosession") if c.isalnum() or c in "-_")[:80] or "nosession"
    return state_dir(env) / f"{safe}.json"


def _gc(d):
    try:
        cutoff = time.time() - STATE_TTL_DAYS * 86400
        for p in d.glob("*.json"):
            if not p.name.startswith("_") and p.stat().st_mtime < cutoff:
                p.unlink()
    except Exception:
        pass


def _save(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def kick(env, force=False):
    """踢背景 sweep；全機 SWEEP_EVERY_S 秒節流（stamp 檔 mtime）。H30_SYNC=1 → 前景同步（測試）。"""
    d = state_dir(env)
    stamp = d / SWEEP_STAMP
    sync = env.get("H30_SYNC") == "1"
    try:
        if not force and not sync and time.time() - stamp.stat().st_mtime < SWEEP_EVERY_S:
            return None
    except OSError:
        pass
    d.mkdir(parents=True, exist_ok=True)
    stamp.write_text(str(int(time.time())), encoding="utf-8")
    if sync:
        return sweep(env)
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "--sweep"], env=dict(env), cwd=str(d),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return None


def run(payload, env):
    """hook 主體 → 恆回 None（ScrollOnly：不進對話）。"""
    root = env.get("CLAUDE_PLUGIN_ROOT")
    if not root:
        return None
    project = env.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd()
    mkt = marketplace_of(root, env)
    if not mkt:
        return None
    event = payload.get("hook_event_name") or ""
    sid = payload.get("session_id")
    sp = _state_path(env, sid)
    st = _load(sp)
    snap = {"marketplace": mkt, "sid": sid, "project": str(project), "transcript": payload.get("transcript_path") or "",
            "at": int(time.time())}
    if event == "SessionStart":
        if payload.get("source") in ("clear", "compact") and isinstance(st, dict):
            kick(env)
            return None  # 不重載外掛 → 保留原快照
        snap["loaded"] = current_versions(mkt, project, env)
        _save(sp, snap)
        _gc(sp.parent)
        kick(env, force=True)
        return None
    if event != "UserPromptSubmit":
        return None
    if not isinstance(st, dict) or not isinstance(st.get("loaded"), dict):
        snap["loaded"] = current_versions(mkt, project, env)  # 本 hook 晚於視窗啟動才裝上：以現況為基準
        _save(sp, snap)
    elif payload.get("transcript_path") and not st.get("transcript"):
        st["transcript"] = payload["transcript_path"]
        _save(sp, st)
    kick(env)
    return None


# ── sweep（背景）────────────────────────────────────────
def live_sessions(env):
    """~/.claude/sessions/{pid}.json 且 pid 存活 → {sessionId: {name, cwd}}（同 session_views.live_from_sessions）。"""
    d = Path(env.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser() / "sessions"
    out = {}
    for f in d.glob("*.json"):
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
            os.kill(int(j["pid"]), 0)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if j.get("sessionId"):
            out[j["sessionId"]] = {"name": j.get("name") or "", "cwd": j.get("cwd") or ""}
    return out


def _iso_epoch(v):
    try:
        return datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def reloaded_since(transcript, since):
    """transcript 尾段在 since（epoch）之後有使用者輸入的 /reload-plugins → True。"""
    if not transcript:
        return False
    try:
        with open(transcript, "rb") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - TRANSCRIPT_TAIL_B))
            raw = f.read().decode("utf-8", "replace")
    except OSError:
        return False
    for line in raw.splitlines():
        if RELOAD_MARK not in line:
            continue
        try:
            j = json.loads(line)
        except ValueError:
            continue
        t = _iso_epoch(j.get("timestamp"))
        if t is not None and t >= since:
            return True
    return False


def _win_name(name, sid):
    n = re.sub(r"\s*\|\s*\d+%\s*$", "", name or "").strip()   # 去尾端 context 百分比（會變動）
    return (n or (sid or "")[:8]).replace("|", "｜")


def _sv_mods():
    """→ (scroll, scroll_hub, session_views) 或 None（core-session 未裝）。"""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import aicore_paths
        p = aicore_paths.sessions_script("scroll.py")
    except Exception:
        return None
    if not p or not Path(p).is_file():
        return None
    sys.path.insert(0, str(Path(p).parent))
    import scroll as sc
    import scroll_hub as sh
    import session_views as sv
    return sc, sh, sv


def center_of(sid, cwd, mods):
    """CenterOf → (中心 ACS 目錄 str, 依據) 或 (None, 依據)。"""
    if not mods:
        return None, "no-core-session"
    sc, sh, sv = mods
    try:
        acs = sv.acs_of_ccs(sid)
    except Exception:
        acs = None
    if acs:
        d = sh._child_dir("", acs)
        try:
            if d is not None and sv.hub_name(sv.read_session_fm(d)):
                return str(d), "acs-is-center"
        except Exception:
            pass
        try:
            hubs = sh.hubs_of(acs)
            if hubs:
                return str(sh.resolve_center(hubs[0])[0]), "takeover:%s" % acs
        except Exception:
            pass
    repo = None
    try:
        r = subprocess.run(["git", "-C", cwd or ".", "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=5)
        repo = os.path.basename(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except Exception:
        pass
    try:
        paths = sv.hub_cards_paths()
    except Exception:
        paths = {}
    if repo:
        hits = [h for h, p in paths.items() if isinstance(sv.load_cards(p).get(repo), dict)]
        if len(hits) == 1:
            try:
                return str(sh.resolve_center(hits[0])[0]), "repo:%s" % repo
            except Exception:
                pass
    try:
        return str(sh.resolve_center(sv.DEFAULT_HUB)[0]), "default"
    except Exception:
        return None, "no-center"


def notice_md(rows, mkt, now=None):
    t = time.strftime("%Y-%m-%d %H:%M", time.localtime(now or time.time()))
    out = ["# 🔄 外掛有新版：以下視窗請手動 /reload-plugins", "",
           "[%s] 外掛已在磁碟更新，下列已開視窗仍跑舊版（skills 清單、agents、hooks 註冊）" % mkt, "",
           "- 到該視窗親手輸入 `/reload-plugins`（或關窗重開）即套用，AI 無法代為執行",
           "- reload 或關窗後本塊自動更新或移除；不想看可整塊刪除，刪除後本中心不再貼此類通知", "",
           "| 視窗 | ccs | 有新版的包 |", "|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["name"], r["sid"])):
        out.append("| %s | `%s` | %s |" % (r["name"], r["sid"][:8], _fmt(r["changes"], limit=8)))
    out += ["", "（h30 PluginReloadNotice 自動產生，更新於 %s）" % t, ""]
    return "\n".join(out)


def _keys(rows):
    return sorted("%s|%s|%s" % (r["sid"], k, b) for r in rows for k, _a, b in r["changes"])


def _sig(rows):
    return hashlib.sha1(json.dumps(_keys(rows), ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def publish(center_dir, rows, led, mkt, mods, now=None):
    """一個中心的卷軸單位對齊 rows → 回傳新 led（None＝帳可刪）＋動作字串。"""
    sc, sh, _sv = mods
    cdir = Path(center_dir)
    led = dict(led or {})
    written = set(led.get("written") or [])
    data = sc.load(cdir)
    by = {e["uid"]: e for e in data.get("entries") or []}
    uid = led.get("uid")
    ent = by.get(uid) if uid else None
    present = bool(ent) and not ent.get("dismissed")
    fpath = cdir / NOTICE_DIR / os.path.basename(led["file"]) if led.get("file") else None
    act = "noop"
    if uid and not present and not led.get("muted"):
        # MuteOnDelete：單位是本 hook 寫的、本 hook 沒移出（移出時會清 uid），卻已不在卷軸 → 你刪掉／送出了
        led.update(muted=int(now or time.time()), muted_uid=uid)
    if led.get("muted"):
        if fpath and fpath.exists() and not ent:
            fpath.unlink()
        _prune_files(cdir, by, keep=None)
        keep = {k: led[k] for k in ("muted", "muted_uid") if k in led}
        keep["written"] = sorted(written | set(_keys(rows)))
        return keep, "muted"
    if not rows:
        if ent:
            if sc.hold(cdir, data):
                return led, "deferred"
            r = sh.drop_child(cdir.name, [uid], True)
            if r.get("result") == "deferred" or r.get("preserved"):
                return led, "kept:%s" % (r.get("why") or "preserved")
            act = "dropped"
        if fpath and fpath.exists():
            fpath.unlink()
        _prune_files(cdir, by, keep=None)
        # 清帳但保留已寫批次：之後同一落差（同窗×包×目標版）再出現也不重貼
        return ({"written": sorted(written)} if written else None), act if ent else "cleared"
    sig = _sig(rows)
    keys = set(_keys(rows))
    if present:
        if led.get("sig") == sig:
            return led, "same"
        if sc.hold(cdir, data):
            return led, "deferred"
        fpath.write_text(notice_md(rows, mkt, now), encoding="utf-8")
        r = sc.rebuild(cdir, apply=True, only=[uid])
        if r.get("result") == "deferred":
            return led, "deferred"
        led.update(sig=sig, written=sorted(written | keys), at=int(now or time.time()))
        return led, "updated"
    if not (keys - written):
        return led, "once"   # 同批你已刪掉／送出 → 不補回
    if sc.hold(cdir, data):
        return led, "deferred"
    stamp = time.strftime("%y%m%d-%H%M%S", time.localtime(now or time.time()))
    fpath = cdir / NOTICE_DIR / ("%s%s-%s.md" % (NOTICE_PREFIX, stamp, sig[:4]))   # uid 恆新：送出過的 uid 會被 SentLedger 判看過
    fpath.parent.mkdir(parents=True, exist_ok=True)
    fpath.write_text(notice_md(rows, mkt, now), encoding="utf-8")
    r = sc.append(cdir, [{"group": "已回報", "path": sc.rel_of(cdir, fpath)}], apply=True)
    units = r.get("units") or []
    if not units:
        fpath.unlink()
        return led, "append-failed:%s" % r.get("result")
    _prune_files(cdir, by, keep=fpath.name)
    return {"uid": units[0], "file": fpath.name, "sig": sig, "written": sorted(written | keys),
            "at": int(now or time.time())}, "added"


def _prune_files(cdir, by, keep):
    """卷軸已無單位引用的舊通知檔刪掉（只碰 notices/plugin-reload-*.md）。"""
    used = {os.path.basename(e.get("path") or "") for e in by.values()}
    for f in (cdir / NOTICE_DIR).glob(NOTICE_PREFIX + "*.md"):
        if f.name != keep and f.name not in used:
            try:
                f.unlink()
            except OSError:
                pass


def sweep(env, now=None):
    """背景執行體：→ 結果 dict（測試／--status 用）。全機單一 flock，搶不到即略過。"""
    d = state_dir(env)
    d.mkdir(parents=True, exist_ok=True)
    lockf = open(d / SWEEP_LOCK, "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return {"result": "busy"}
    now = now or time.time()
    root = env.get("CLAUDE_PLUGIN_ROOT")
    mkt = marketplace_of(root, env) if root else None
    if not mkt:
        return {"result": "no-marketplace"}
    live = live_sessions(env)
    mods = None
    pend, closed, reloaded = [], [], []
    for p in sorted(d.glob("*.json")):
        if p.name.startswith("_"):
            continue
        st = _load(p)
        if not isinstance(st, dict) or not isinstance(st.get("loaded"), dict) or st.get("marketplace") != mkt:
            continue
        sid = st.get("sid") or p.stem
        if sid not in live:
            closed.append(sid)
            continue
        cur = current_versions(mkt, st.get("project") or env.get("CLAUDE_PROJECT_DIR") or ".", env)
        changes = diff(st["loaded"], cur)
        if not changes:
            continue
        if reloaded_since(st.get("transcript"), float(st.get("at") or 0)):
            st.update(loaded=cur, at=int(now), reloaded=int(now))
            _save(p, st)
            reloaded.append(sid)
            continue
        if not st.get("center_at") or now - st["center_at"] > CENTER_TTL_S:
            if mods is None:
                mods = _sv_mods() or False
            st["center"], st["center_by"] = center_of(sid, live[sid]["cwd"] or st.get("project"), mods or None)
            st["center_at"] = int(now)
            _save(p, st)
        pend.append({"sid": sid, "name": _win_name(live[sid]["name"], sid), "changes": changes,
                     "center": st.get("center"), "center_by": st.get("center_by")})
    ledger = _load(d / LEDGER) or {}
    centers = dict(ledger.get("centers") or {})
    groups = {}
    for r in pend:
        if r["center"]:
            groups.setdefault(r["center"], []).append(r)
    acts = {}
    if groups or centers:
        if mods is None:
            mods = _sv_mods() or False
        if mods:
            for c in sorted(set(groups) | set(centers)):
                if not Path(c, "SESSION.md").is_file():
                    centers.pop(c, None)
                    continue
                try:
                    led, act = publish(c, groups.get(c) or [], centers.get(c), mkt, mods, now)
                except Exception as e:  # noqa: BLE001 — 單一中心失敗不影響其他
                    led, act = centers.get(c), "error:%r" % (e,)
                acts[c] = act
                if led:
                    centers[c] = led
                else:
                    centers.pop(c, None)
    ledger.update(centers=centers, unrouted=[r for r in pend if not r["center"]], swept_at=int(now))
    _save(d / LEDGER, ledger)
    return {"result": "ok", "pending": pend, "closed": closed, "reloaded": reloaded, "actions": acts}


def status(env):
    led = _load(state_dir(env) / LEDGER) or {}
    return {"state_dir": str(state_dir(env)), **led}


def unmute(env, center=None):
    """解除 MuteOnDelete：center＝中心目錄（省略＝全部中心）→ 回傳被解除的中心清單。"""
    p = state_dir(env) / LEDGER
    led = _load(p) or {}
    centers = dict(led.get("centers") or {})
    done = []
    for c, v in list(centers.items()):
        if isinstance(v, dict) and v.get("muted") and (not center or _real(c) == _real(center)):
            v.pop("muted", None)
            v.pop("muted_uid", None)
            v.pop("uid", None)
            v.pop("file", None)
            v.pop("sig", None)
            done.append(c)
    if done:
        led["centers"] = centers
        _save(p, led)
    return done


def main():
    if "--unmute" in sys.argv[1:]:
        rest = [a for a in sys.argv[1:] if a != "--unmute"]
        print(json.dumps({"unmuted": unmute(os.environ, rest[0] if rest else None)}, ensure_ascii=False))
        return
    if "--sweep" in sys.argv[1:]:
        sweep(os.environ)
        return
    if "--status" in sys.argv[1:]:
        print(json.dumps(status(os.environ), ensure_ascii=False, indent=1))
        return
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        payload = {}
    run(payload, os.environ)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
