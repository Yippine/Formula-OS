#!/usr/bin/env python3
"""模型帳本讀取（ModelChoiceLaw，SSOT＝ai-core-contract/references/model-fit.formula.md）。

  resolved() → FOS 預設 references/model-choice.json ⊕ personas/fos ⊕ personas/ray ⊕ 本窗人格（overlay：只蓋有寫的鍵，classes 逐類合併）
  CLI：model_choice.py show [--persona P]      印出合併後的帳本
       model_choice.py check MODEL CLASS        印出該類別應用模型與是否相符（exit 0 相符／1 不符）
       model_choice.py pick CLASS [--hub 中心] [--avoid 家,家] 這類工作現在該派誰：第一個能用的（家、型號、強度、ModelFit 行）＋備援；自己看額度，用完或停派的家會略過（JSON；沒有可派 exit 1）
       有效管法的 prefer 只重排該類既有候選，未列的家同順位排在後面；中心決定可否用預留額度。
       平均用時，未封頂的 idle 外家與落後目標 BEHIND 點以上的家先派，其次照 prefer，再照落後幅度；fixed_order 類別略過這一步。
       agy 的 Gemini 與 Claude 型號各看自己那一組；額度讀不到、缺用量或目標，差距算 0；順序有變會寫入 quota_note。
       外家均不可用而回到 Claude 時，fallback_reason 記錄具體原因。
       model_choice.py ext MODEL CLASS          外部模型是否可接此類別（exit 0 可／1 不可）
       model_choice.py pick-parallel CLASS [CLASS ...] [--hub 中心]   可獨立執行的工作依序編號，平均用時各可用的 idle 或落後外家先接一件，由 task-run 實派
       model_choice.py route                    給人看的總表：三家座位／每類工作派誰／換家對照／每個型號／免費路由
       model_choice.py audit                    帳本與本機實際型號清單比對：新上架、已下架、強度不符（有差 exit 1）
出錯一律回 FOS 預設（hook 不可卡主流程）。"""
import json
import os
import sys
from math import isfinite
from pathlib import Path
from shlex import join

HERE = Path(__file__).resolve()
DEFAULTS = HERE.parents[1] / "references" / "model-choice.json"
TYPE_ID = "model-choice"


def _load_yaml(p):
    try:
        import yaml
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def _aicore_root():
    try:
        import xpkg

        hooks = xpkg.locate("aicore_paths.py", kind="hooks")
        if hooks:
            sys.path.insert(0, str(hooks.parent))
        import aicore_paths
        return Path(aicore_paths.resolve_aicore_root())
    except Exception:
        return Path(os.environ.get("AI_CORE_ROOT") or "~/.ai-core").expanduser()


def _window_persona(root):
    try:
        import persona_paths
        return persona_paths.current_persona(root)
    except Exception:
        return None


def merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        if k.startswith("_"):
            continue
        if k == "classes" and isinstance(v, dict):
            cls = {kk: dict(vv) for kk, vv in (out.get("classes") or {}).items()}
            for ck, cv in v.items():
                if cv is None:
                    cls.pop(ck, None)
                elif isinstance(cv, dict):
                    cls[ck] = {**cls.get(ck, {}), **cv}
            out["classes"] = cls
        elif k == "models" and isinstance(v, dict):   # 逐家逐型號合併，只改一個型號不會洗掉整家
            out[k] = {p: rows for p, rows in (out.get(k) or {}).items()}
            for p, rows in v.items():
                if isinstance(rows, dict):
                    mine = dict(out[k].get(p) or {})
                    for m, row in rows.items():
                        mine[m] = {**mine.get(m, {}), **row} if isinstance(row, dict) and isinstance(mine.get(m, {}), dict) else row
                    rows = mine
                out[k][p] = rows
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = {**out[k], **v}
        else:
            out[k] = v
    return out


def overlay_chain(root, persona=None):
    chain = ["fos", "ray"]
    p = persona if persona is not None else _window_persona(root)
    if p and p not in chain:
        chain.append(p)
    return chain


def resolved(persona=None, root=None):
    try:
        data = json.loads(DEFAULTS.read_text(encoding="utf-8"))
    except Exception:
        data = {"default": "sonnet", "classes": {}}
    try:
        root = Path(root) if root else _aicore_root()
        name = "%s.yaml" % TYPE_ID
        for slug in overlay_chain(root, persona):
            ledgers = root / "personas" / slug / "ledgers"
            # 限定帳號的層放 accounts/{帳號}/：舊版只讀 ledgers/ 直屬檔，不會誤套給別人
            for f in [ledgers / name, *sorted(ledgers.glob("accounts/*/" + name))]:
                if not f.is_file():
                    continue
                doc = _load_yaml(f)
                values = doc.get("values", doc) if isinstance(doc, dict) else {}
                if not isinstance(values, dict):
                    continue
                if f.parent != ledgers:
                    values = {**values, "only_account": f.parent.name}
                if "only_account" in values:
                    try:
                        allowed = _sibling("ledgers-contract", "ledger_account").applies(values)
                    except Exception:
                        allowed = False
                    if not allowed:
                        continue
                    # 本人視窗開放外家時，派工另須核對同一帳號路由
                    if isinstance(values.get("ext"), dict) and values["ext"].get("auto"):
                        data["_external_account"] = values["only_account"]
                    values = {k: v for k, v in values.items() if k != "only_account"}
                data = merge(data, values)
    except Exception:
        pass
    return data


def class_model(data, cls):
    c = (data.get("classes") or {}).get(cls)
    return c.get("model") if isinstance(c, dict) else None


PROVIDERS = ("claude", "codex", "agy")


def parse_ref(ref):
    """'codex:gpt-6.2-sol@high' → ('codex', 'gpt-6.2-sol', 'high')；沒寫家或強度的部分＝None。"""
    head, _, effort = str(ref).partition("@")
    prov, sep, model = head.partition(":")
    return (prov, model, effort or None) if sep else (None, head, effort or None)


def split_model(data, model):
    """外部型號 → (家, 帳上型號, 型號名自帶的強度)；agy 把強度寫在尾碼（gemini-4-neon-high）。"""
    prov, name, effort = parse_ref(model)
    prov = prov or ("codex" if name.startswith("gpt-") else "agy")
    book = (data.get("models") or {}).get(prov) or {}
    if prov == "agy" and name not in book and "-" in name:
        base, tail = name.rsplit("-", 1)
        if base in book:
            return prov, base, tail
    return prov, name, effort


def ext_check(data, model, cls, effort=None):
    """外部模型能不能接這類工作 → (ok, 理由)；model＝auto 只看類別。"""
    ext = data.get("ext") or {}
    if cls in (ext.get("forbidden") or []):
        return False, "類別 %s 不外包給外部模型（ext.forbidden）" % cls
    if cls not in (ext.get("allowed") or []):
        return False, "類別 %s 不在 ext.allowed %s" % (cls, ext.get("allowed"))
    models = data.get("models") or {}
    prov, name, tail = split_model(data, model)
    eff = effort or tail
    if eff and eff in (models.get("_effort_manual") or []):   # 先查強度：沒寫型號也可能帶 ultra
        return False, "強度 %s 用量不可預期，使用者點名才用" % eff
    if name == "auto":   # 沒寫型號＝跑帳號預設，不知道是哪一個 → 這類有型號禁派時要寫明
        barred = [k for k, v in (models.get(prov) or {}).items() if parse_ref(model)[0] and isinstance(v, dict)
                  and v.get("status", "active") == "active" and cls in (v.get("not_for") or [])]
        return (False, "%s 類有型號不可派（%s），要寫明型號" % (cls, "、".join(barred))) if barred else (True, None)
    row = (models.get(prov) or {}).get(name) if prov != "claude" else None
    if not isinstance(row, dict):
        return False, "型號 %s 不在帳本 models.%s（新型號先跑 model_choice.py audit 再補帳）" % (model, prov)
    if row.get("status", "active") != "active":
        return False, "型號 %s 在帳上是 %s，不主動派；使用者點名才用" % (name, row.get("status"))
    if cls in (row.get("not_for") or []):
        return False, "型號 %s 不可派 %s 類（帳本 not_for）" % (name, cls)
    if eff and row.get("efforts") and eff not in row["efforts"]:
        return False, "型號 %s 沒有強度 %s，只有 %s" % (name, eff, row["efforts"])
    return True, None


def _sibling(skill, name):
    """載入別的 skill 的 scripts/{name}.py（位置由 xpkg 找）；沒裝 → None。"""
    import importlib
    sys.path.insert(0, str(HERE.parent))
    import xpkg
    f = xpkg.locate(skill, "scripts/%s.py" % name)
    if not f:
        return None
    sys.path.insert(0, str(f.parent))
    return importlib.import_module(name)


def _find_exe(prov):
    """執行檔位置，與真正派工的 agy-delegate 同一套找法（背景窗的 PATH 常沒有 nvm）；沒裝 agy-delegate 才只看 PATH 與常見目錄。"""
    import shutil
    try:
        core, driver = _sibling("agy-delegate", "agy_core"), _sibling("agy-delegate", "codex_driver")
        if core and driver:
            return driver.find_bin(core.load_provider(prov))
    except Exception:
        pass
    more = (Path.home() / d / prov for d in (".npm-global/bin", ".local/bin"))
    return shutil.which(prov) or next((str(p) for p in more if os.access(p, os.X_OK)), None)


def _account_ready(prov, account):
    """共用機只採信派工當下同一目錄的同名路由，不探測全機預設登入。"""
    try:
        core = _sibling("agy-delegate", "agy_core")
        spec = core.load_provider(prov)
        if not core.scoped_route(spec, os.getcwd(), account):
            return "外家路由或登入與本窗帳號不符"
        return None if _find_exe(prov) else "本機沒裝 %s" % prov
    except Exception:
        return "無法確認本窗帳號路由"


def _ready(prov):
    """這一家在本機能不能派 → None＝能；否則原因。只看有沒有裝、有沒有登入；額度由 quota_state 管。"""
    import subprocess
    home = Path.home()
    if prov == "claude":
        return None
    exe = _find_exe(prov)
    if not exe:
        return "本機沒裝 %s" % prov
    if prov == "codex":
        ok = (home / ".codex/auth.json").is_file() or any((home / ".codex-accounts").glob("*/auth.json"))
        return None if ok else "Codex 還沒登入"
    if any((home / ".agy-accounts").glob("*")):
        return None   # 多帳號各自登入，由 agy_delegate 依目錄選帳號時再查
    try:
        rc = subprocess.run([exe, "login", "--status"], stdin=subprocess.DEVNULL, capture_output=True, timeout=20).returncode
    except Exception as e:
        return "agy 登入狀態查不到（%s）" % type(e).__name__
    return None if rc == 0 else "agy 還沒登入"


FIVE_FULL = 95   # 5 小時窗用到這裡就不再派新工作：一件工作通常會用掉好幾個百分點，派了也做不完


def _quota_row(quota, prov, model):
    """agy 分兩組：Gemini 型號看頂層，Claude、GPT 型號看 other；沒有 other → 當讀不到。"""
    row = quota.get(prov)
    if isinstance(row, dict) and prov == "agy" and not model.startswith("gemini-"):
        row = row.get("other")
    return row if isinstance(row, dict) else {}


def _window_hub():
    root = _aicore_root()
    try:
        import persona_paths
        return persona_paths.window_hub(root)
    except (ImportError, AttributeError):
        return None


def quota_state(hub=None, *, parallel=False):
    """→ {家: 額度判讀}＋管法 even、prefer。資料來自 statusline-sync；沒登記方案仍套用優先順序。"""
    prefer = []
    try:
        guard, pace = _sibling("statusline-sync", "quota_guard"), _sibling("statusline-sync", "quota_pace")
        if not guard or not pace:
            return {}
        mode = guard.rules()
        if parallel and (mode.get("mode") != "even" or
                         (mode.get("wait") and (not hub or hub in mode["wait"]))):
            return {}
        prefer = mode.get("prefer") or []
        out = {r["provider"]: r for r in pace.report(**({"hub": hub} if hub else {}))}   # 兩包版本不同步：舊版不收 hub
        return {**out, "even": mode.get("mode") == "even", "prefer": prefer} if out or prefer else {}
    except Exception as e:
        return {"prefer": prefer, "error": "額度判讀出錯（%s），這次沒看額度" % type(e).__name__}


def quota_block(quota, prov, model):
    """純函式：這一家現在該不該略過 → (略過原因, 提醒)。
    略過：每週用完、5 小時窗快滿、已到派工上限、平均用的管法下用得比節奏快。five_hour 是空的＝沒有 5 小時限制。
    讀不到額度 → 不略過，只提醒：略過會悄悄把工作全推給 Claude；照派最多是那一家自己回報額度不足，再換備援。
    Claude 不略過：它是最後的備援，本窗自己也在用；要避開用 --avoid。agy 內的 Claude 型號看 agy 另一組的數字。"""
    if quota.get("error"):
        return None, quota["error"]
    r = _quota_row(quota, prov, model)
    if prov == "claude" or not r:
        return None, None
    import time
    clock = time.strftime("%m/%d %H:%M", time.localtime(r["resets_at"])) if r.get("resets_at") else "？"
    if r.get("state") == "unknown":
        return None, "%s 額度讀不到（%s），照派；失敗就換備援" % (prov, r.get("why"))
    if r.get("state") == "full":
        return "每週額度用完，%s 重置" % clock, None
    if (r.get("five_hour") or 0) >= FIVE_FULL:
        return "5 小時額度已用 %g%%" % r["five_hour"], None
    if r.get("capped"):
        cap = r.get("cap")
        return ("已到派工額度上限（%g%%）" % cap if cap is not None else "已到派工額度上限"), None
    if r.get("state") == "ahead" and quota.get("even"):
        try:
            return "停派中：每週已用 %g%%，照節奏該到 %g%%" % (r["used"], r["target"]), None
        except (KeyError, TypeError):
            return "停派中：每週用量已超過節奏", None
    return None, None


BEHIND = 10               # 落後目標這麼多點就蓋過 prefer；同 quota_pace 的偏離門檻


def _quota_gap(quota, prov, model):
    """每週已用減目標；讀不到或額度另計時算 0。"""
    row = _quota_row(quota, prov, model)
    if row.get("state") == "unknown":
        return 0
    try:
        gap = row["used"] - row["target"]
        return gap if isfinite(gap) else 0
    except (KeyError, TypeError, OverflowError):
        return 0


def _pace_order(quota, prov, model):
    """回傳（是否優先、用量差距）。idle 即使目標為 0 也是優先候選。"""
    gap = _quota_gap(quota, prov, model)
    row = _quota_row(quota, prov, model)
    idle = prov in ("codex", "agy") and row.get("state") == "idle"
    return idle or gap <= -BEHIND, gap


def _delegate_args(route, name, hub, account):
    args = ["--provider", route["provider"], "--model", name]
    if hub:
        args += ["--hub", hub]
    if account:
        args += ["--require-account", account]
    if route["effort"] and route["provider"] != "agy":
        args += ["--effort", route["effort"]]
    return join(args)


def pick(data, cls, avoid=(), ready=_ready, quota=None, *, hub=None):
    """從 classes.route 選第一個能派的候選，依平均用的優先候選、prefer、週額度差距、帳本原序排序。
    fixed_order 只略過差距排序；略過 avoid、未開放自動派、未安裝或登入、額度不該再派的家。"""
    quota, notes = quota or {}, []
    c = (data.get("classes") or {}).get(cls)
    if not isinstance(c, dict):
        return {"class": cls, "pick": None, "why": "帳本沒有這個類別，可用：%s" % "、".join(data.get("classes") or {})}
    # 人格覆寫只改了 model 時，Claude 那一格跟著 model 走
    want = c.get("model") or data.get("default", "sonnet")
    usable, skipped, state = [], [], {}
    route = c.get("route") or ["claude:%s" % want]
    rank = {p: i for i, p in enumerate(quota.get("prefer") or [])}
    if rank:
        route = sorted(route, key=lambda ref: rank.get(parse_ref(ref)[0], len(rank)))
    if quota.get("even") and not c.get("fixed_order"):
        def quota_order(ref):
            prov, model, _ = parse_ref(ref)
            priority, gap = _pace_order(quota, prov, model)
            return not priority, rank.get(prov, len(rank)), gap

        balanced = sorted(route, key=quota_order)
        if balanced != route:
            notes.append("已依每週用量和目標調整派工順序，明顯落後的家先派，idle 外家也列為優先。")
        route = balanced
    for ref in route:
        prov, model, effort = parse_ref(ref)
        if prov == "claude" and model != want:
            model = want
        full = "%s:%s" % (prov, model) + ("@%s" % effort if effort else "")
        why = "這次指定避開" if prov in avoid else None
        if not why and prov != "claude":
            if prov not in ((data.get("ext") or {}).get("auto") or []):
                why = "未開放自動派（ext.auto）"
            else:
                why = ext_check(data, model, cls, effort)[1]
        if not why:
            if prov not in state:
                account = data.get("_external_account")
                state[prov] = (_account_ready(prov, account) if account and prov != "claude" and ready is _ready
                               else ready(prov))
            why = state[prov]
        if not why:
            why, note = quota_block(quota, prov, model)
            if note and note not in notes:
                notes.append(note)
        if why:
            skipped.append({"ref": full, "why": why})
        else:
            usable.append({"ref": full, "provider": prov, "model": model, "effort": effort})
    out = {"class": cls, "pick": usable[0] if usable else None, "fallback": [u["ref"] for u in usable[1:]], "skipped": skipped, "why": c.get("why") or c.get("desc")}
    if notes:
        out["quota_note"] = notes
    if usable:
        u = usable[0]
        name = u["model"]
        if u["provider"] == "claude" and all(v["provider"] == "claude" for v in usable):
            reasons = ["%s：%s" % (s["ref"], s["why"]) for s in skipped if parse_ref(s["ref"])[0] != "claude"]
            out["fallback_reason"] = "；".join(reasons) if reasons else "類別 %s 的路由沒有外家候選" % cls
        if u["provider"] == "agy" and u["effort"]:
            _, base, _ = split_model(data, u["ref"])
            name = "%s-%s" % (base, u["effort"])
        out["model_fit"] = "ModelFit: %s%s｜%s｜{理由}" % ("" if u["provider"] == "claude" else "ext:", name, cls)
        if u["provider"] != "claude":
            out["args"] = _delegate_args(u, name, hub, data.get("_external_account"))
    return out


def pick_parallel(data, classes, quota, ready=_ready, *, hub=None):
    """同一批共用額度快照，已接單的家本批先避開。未分配的節點沿用原流程。"""
    if not quota.get("even") or quota.get("error"):
        return []
    assigned, jobs = set(), []
    for index, cls in enumerate(classes, 1):
        c = (data.get("classes") or {}).get(cls)
        if not isinstance(c, dict) or c.get("fixed_order"):
            continue
        eligible = {(prov, model) for prov, model, _ in map(parse_ref, c.get("route") or [])
                    if prov in ("codex", "agy") and prov not in assigned and _pace_order(quota, prov, model)[0]}
        if not eligible:
            continue
        route = pick(data, cls, avoid=assigned, ready=ready, quota=quota, hub=hub)
        first = route["pick"]
        if first and (first["provider"], first["model"]) in eligible:
            jobs.append({"index": index, **route})
            assigned.add(first["provider"])
    return jobs


def audit(data, codex_models=None, agy_models=None):
    """帳本 vs 本機實際清單 → 差異清單。codex_models＝{型號: [強度]}；agy_models＝[型號-強度]；None＝這一家沒查到。"""
    book, out = data.get("models") or {}, []
    if codex_models is not None:
        mine = {k: v for k, v in (book.get("codex") or {}).items() if v.get("status") != "retired"}
        out += ["codex 新型號未入帳：%s" % k for k in codex_models if k not in mine]
        out += ["codex 帳上型號已下架：%s" % k for k in mine if k not in codex_models]
        out += ["codex %s 強度不符：帳 %s，實際 %s" % (k, mine[k].get("efforts"), v) for k, v in codex_models.items()
                if k in mine and sorted(mine[k].get("efforts") or []) != sorted(v)]
    if agy_models is not None:
        mine = {"%s-%s" % (k, e) if e else k for k, v in (book.get("agy") or {}).items() if v.get("status") not in ("retired", "unverified") for e in v.get("efforts") or [""]}
        got = {x for x in agy_models if x.startswith(("gemini-", "claude-"))}
        out += ["agy 新型號未入帳：%s" % x for x in sorted(got - mine)] + ["agy 帳上型號查不到：%s" % x for x in sorted(mine - got)]
    return out


def live_models():
    """本機看得到的型號：Codex 讀它自己快取的服務端清單，agy 用 agy models（沒登入＝None）。"""
    import re
    import subprocess
    codex = agy = None
    try:
        rows = json.loads((Path.home() / ".codex/models_cache.json").read_text(encoding="utf-8"))["models"]
        codex = {m["slug"]: [e["effort"] for e in m.get("supported_reasoning_levels") or []] for m in rows if m.get("visibility") == "list"}
    except Exception:
        pass
    if _ready("agy") is None:
        try:
            r = subprocess.run([_find_exe("agy"), "models"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
            agy = sorted(set(re.findall(r"^(?:gemini|claude)-[\w.-]+", r.stdout, re.M))) or None
        except Exception:
            pass
    return codex, agy


def guide(data):
    rows = ["%s→%s" % (k, v.get("model")) for k, v in (data.get("classes") or {}).items()]
    return "模型帳本類別：" + "、".join(rows) + "；未列＝%s。" % data.get("default", "sonnet")


def _claude_seats(roles):
    """以開窗的設定解析全域座位。某個角色讀不到時，留給總表使用帳本值。"""
    try:
        sv = _sibling("sessions-contract", "session_views")
        if sv is None:
            return {}
        cfg = sv.load_config()
    except Exception:
        return {}

    seats = {}
    for role in roles:
        try:
            model = sv.role_models(cfg, role)[0]
            effort = sv.role_effort(cfg, role)
            if model:
                seats[role] = "%s@%s" % (model, effort) if effort else str(model)
        except Exception:
            continue
    return seats


def route(data):
    """給人看的總表：三家座位、每類工作依序派誰、換家對照、每個型號、免費路由。"""
    ext = data.get("ext") or {}
    lines = ["# 座位（開窗）：角色｜Claude｜Codex｜agy"]
    seats = {role: v for role, v in (data.get("seats") or {}).items() if not role.startswith("_")}
    effective = _claude_seats(seats) if seats else {}
    for role, v in seats.items():
        book = v.get("claude") or "—"
        claude = effective.get(role, book)
        if claude != book:
            claude = "%s（帳本 %s）" % (claude, book)
        lines.append("%s｜%s｜%s｜%s" % (role, claude, v.get("codex") or "—", v.get("agy") or "—"))
    lines.append("# 每類工作依序派誰（前面不能用才換後面）；不用點名就能派的外部家：%s" % ("、".join(ext.get("auto") or []) or "無"))
    for k, v in (data.get("classes") or {}).items():
        lines.append("%s｜%s｜%s" % (k, " → ".join(v.get("route") or ["claude:%s" % v.get("model")]), v.get("desc", "")))
    lines.append("default｜claude:%s" % data.get("default", "sonnet"))
    lines.append("# 換家對照：Claude 等級｜Codex｜agy")
    tm = ext.get("tier_map") or {}
    for t in ("haiku", "sonnet", "opus", "fable"):
        lines.append("%s｜%s｜%s" % (t, (tm.get("codex") or {}).get(t, "—"), (tm.get("agy") or {}).get(t, "—")))
    lines.append("# 型號：狀態｜起手強度｜用途")
    for p in PROVIDERS:
        for k, v in ((data.get("models") or {}).get(p) or {}).items():
            lines.append("%s:%s｜%s｜%s｜%s" % (p, k, v.get("status", "active"), v.get("effort", "—"), v.get("use", "")))
    lines.append("# 規則：使用者點名型號 ≻ workflow 節點 ≻ 類別 ≻ default；不繼承主窗")
    free = data.get("free_routes") or {}
    if isinstance(free, dict) and free:
        lines.append("# 免費路由：名稱｜入口｜額度｜資料用途｜狀態｜適用工作｜可用性｜實測日期｜備註")
        if free.get("_doc"):
            lines.append(str(free["_doc"]))
        for key, row in free.items():
            if not key.startswith("_") and isinstance(row, dict):
                fields = ("name", "cmd", "limit", "training", "status", "use", "availability", "probed", "note")
                lines.append("｜".join(str(row.get(field) or "—") for field in fields))
    return "\n".join(lines)


def main(argv):
    if argv and argv[0] == "route":
        print(route(resolved()))
        return 0
    if not argv or argv[0] == "show":
        persona = argv[argv.index("--persona") + 1] if "--persona" in argv else None
        print(json.dumps(resolved(persona), ensure_ascii=False, indent=2))
        return 0
    if argv[0] == "pick-parallel":
        import argparse
        parser = argparse.ArgumentParser(prog="model_choice.py pick-parallel")
        parser.add_argument("classes", nargs="+")
        parser.add_argument("--hub")
        a = parser.parse_args(argv[1:])
        hub = a.hub or _window_hub()
        jobs = pick_parallel(resolved(), a.classes, quota_state(hub=hub, parallel=True), hub=hub)
        print(json.dumps(jobs, ensure_ascii=False, indent=1))
        return 0
    if argv[0] == "pick" and len(argv) >= 2:
        avoid = argv[argv.index("--avoid") + 1].split(",") if "--avoid" in argv[:-1] else []
        hub = argv[argv.index("--hub") + 1] if "--hub" in argv[:-1] else _window_hub()
        out = pick(resolved(), argv[1], avoid, quota=quota_state(hub=hub), hub=hub)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out["pick"] else 1
    if argv[0] == "audit":
        codex, agy = live_models()
        diff = audit(resolved(), codex, agy)
        print(json.dumps({"checked": {"codex": codex is not None, "agy": agy is not None}, "diff": diff}, ensure_ascii=False, indent=1))
        return 1 if diff else 0
    if argv[0] == "ext" and len(argv) >= 3:
        ok, why = ext_check(resolved(), argv[1], argv[2])
        print(json.dumps({"model": argv[1], "class": argv[2], "ok": ok, "why": why}, ensure_ascii=False))
        return 0 if ok else 1
    if argv[0] == "check" and len(argv) >= 3:
        d = resolved()
        want = class_model(d, argv[2])
        print(json.dumps({"class": argv[2], "want": want, "got": argv[1], "ok": want == argv[1]}, ensure_ascii=False))
        return 0 if want == argv[1] else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
