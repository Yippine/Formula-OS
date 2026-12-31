#!/usr/bin/env python3
"""hub_init.py — 一個指令建好一個可用的中心（第一個中心也適用）。

建立（每一項已存在就跳過，重跑無變化；既有內容不改值，on-track.json 與中心帳本只增補一段、重新排版不留註解）：
  1 personas/{user}/PERSONA.md             使用者人格（已有 class: user 人格 → 沿用）
  2 sessions/{yyMMdd}-hub-{hub}/           中心 ACS（SESSION.md hub 欄＝中心名）
  3 personas/hub-{hub}/PERSONA.md          中心人格（含 binds）
  4 config/hubs/{hub}.json＋hubs/{hub}/HUB.json（連結）   中心卡（鍵集合＝種子 ∪ 既有中心）
  5 config/on-track.json 的 {hub} 段        主線設定（目標空白待填；偏離詞空＝不提醒）
  6 sessions/hub-cards-{hub}.yaml          卡檔（檔頂 _takeover＋中心自己的卡）
  7 sessions/hub-ledger.yaml               中心帳本（系統 hub＋本中心）
  8 config/hubs/*-notices.ndjson           範本與設定的初始指紋（否則 scope_lint 一開始就亮紅）
  9 {專案}/.ai-core → 使用者層連結         只在給 --mount 時；專案沒有它，人格注入等 hook 刻意不動作（fos_gate R3）
種子＝../references/seed/（只有佔位字，不含任何人的資料）。

用法：hub_init.py [HUB=main] [--title T] [--user SLUG] [--goal G] [--keyword K]… [--takeover all|select|none] [--mount 專案目錄] [--root DIR] [--apply]
預設乾跑；輸出單一 JSON：{hub, root, acs, created[], skipped[], mounted, next}。exit 2＝拒絕（名稱不合、既有檔壞掉…）。
"""
import argparse
import copy
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hub_ledger as hl  # noqa: E402  （同時把 sessions-contract/scripts 放進 sys.path）
import acs_create  # noqa: E402

sv, PP, cw = hl.sv, hl.PP, hl.cw
SEED = Path(__file__).resolve().parents[1] / "references" / "seed"
SLUG_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
NOT_HUB = ("levels", "lesson_cues", "body_cues", "updated", "default_hub")   # on-track.json 頂層的非中心鍵，中心不可同名
HOME_KEY = "Home"   # 卡檔 repo 鍵：使用者層 ~/.ai-core（不是某個 repo）


def seed_json(name):
    return json.loads((SEED / name).read_text(encoding="utf-8"))


def fill(name, **kw):
    text = (SEED / name).read_text(encoding="utf-8")
    for k, v in kw.items():
        text = text.replace("{%s}" % k, str(v))
    return text


def empty_like(v):
    if isinstance(v, bool):
        return False
    return [] if isinstance(v, list) else {} if isinstance(v, dict) else "" if isinstance(v, str) else None


def mirror(base, others):
    """ScopeLaw 對稱：既有中心有、種子沒有的鍵補空值（值不照抄，那是別的中心的內容）。"""
    out = copy.deepcopy(base)
    for o in others:
        for k, v in o.items():
            if not str(k).startswith("_") and k not in out:
                out[k] = empty_like(v)
    return out


def read_json(p):
    """缺檔 → None；壞檔 → 拒絕（不覆寫使用者的檔）。"""
    if not p.is_file():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:   # 含非 UTF-8（UnicodeDecodeError）
        raise hl.LedgerError("%s 不是合法 JSON，未寫入任何檔：%s" % (p, e))
    if not isinstance(d, dict):
        raise hl.LedgerError("%s 頂層須為物件，未寫入任何檔" % p)
    return d


def dumps(d):
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def find_acs(root, hub, entry):
    """已有的中心 ACS：帳本 ≻ 人格綁定／SESSION.md hub 欄；都沒有 → None。"""
    a = (entry or {}).get("acs")
    if a and (root / "sessions" / str(a) / "SESSION.md").is_file():
        return str(a)
    got = PP.formal_hubs_scan(root).get(hub) or []
    if got:
        return got[0]
    # 上次在「建好 ACS、還沒寫 hub 欄」之間中斷 → 沿用那張，不再多建一張
    half = sorted(p.parent.name for p in (root / "sessions").glob("*-hub-%s/SESSION.md" % hub.replace("_", "-"))
                  if re.fullmatch(r"\d{6}-hub-.+", p.parent.name) and not PP.fm_scalar(p.read_text(encoding="utf-8"), "hub"))
    return half[-1] if half else None


def default_user(root):
    """使用者人格名：既有 ≻ 建人格前設定檔已落腳的那個目錄（config_new_path 的退回值，換名會讀不到設定）≻ me。"""
    have = PP.user_personas(root)
    if have:
        return have[0]
    d = PP.config_new_path(root, "locale.json").parent
    return d.parent.name if d.is_dir() else "me"


def mount_check(root, project):
    """回 (專案根, 是否已掛載)；不合條件在寫任何檔前就拒絕。"""
    p = Path(project).expanduser().resolve()
    if not p.is_dir():
        raise hl.LedgerError("--mount 目錄不存在：%s" % p)
    if p == Path.home().resolve() or p == root.resolve() or root.resolve() in p.parents:
        raise hl.LedgerError("--mount 須為專案目錄，不可是家目錄或 .ai-core 本身：%s" % p)
    link = p / ".ai-core"
    if link.is_symlink() and not link.exists():
        raise hl.LedgerError("%s 是失效連結，請先處理" % link)
    if link.exists() and not link.is_dir():
        raise hl.LedgerError("%s 已存在且不是目錄，請先處理" % link)
    if link.exists() and link.resolve() != root.resolve():
        raise hl.LedgerError("%s 已是另一份 .ai-core（%s），不是 %s，請先處理" % (link, link.resolve(), root))
    try:
        (p / ".gitignore").is_file() and (p / ".gitignore").read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise hl.LedgerError("%s 不是 UTF-8，無法補忽略行，請先轉檔" % (p / ".gitignore"))
    return p, link.exists()


def ignored(p):
    gi = p / ".gitignore"
    return gi.is_file() and any(x.strip() in (".ai-core", "/.ai-core") for x in gi.read_text(encoding="utf-8").splitlines())


def mount(root, p):
    """建連結＋（git 專案，含 repo 子目錄）.gitignore 補一行；個人資料不進專案版控。回是否改了 .gitignore。"""
    changed = False
    if any((d / ".git").exists() for d in (p, *p.parents)):   # 先忽略再建連結，中途失敗也不會讓個人資料可被加入版控
        gi = p / ".gitignore"
        t = gi.read_text(encoding="utf-8") if gi.is_file() else ""
        if not ignored(p):
            with open(gi, "a", encoding="utf-8") as f:
                f.write(("" if not t or t.endswith("\n") else "\n") + ".ai-core\n")
            changed = True
    os.symlink(root.resolve(), p / ".ai-core", target_is_directory=True)
    return changed


def check_names(root, hub, title, user):
    """名稱與人格驗證（寫檔前）；回 (標題, 既有或預設使用者人格名)。"""
    if hub == hl.SYSTEM_HUB or hub in NOT_HUB or not PP.HUB_NAME_RE.fullmatch(hub):
        raise hl.LedgerError("中心名須為小寫英數＋-_，且不可用保留字 %s：%s" % ("、".join((hl.SYSTEM_HUB,) + NOT_HUB), hub))
    if user and not SLUG_RE.fullmatch(user):
        raise hl.LedgerError("使用者人格名須為小寫英數＋-：%s" % user)
    title = (title or "%s 中心" % hub).strip()
    if not title or "\n" in title:
        raise hl.LedgerError("--title 須為單行文字")
    own = default_user(root)
    if user and user != own and user not in PP.user_personas(root) and (PP.user_personas(root) or own != "me"):
        raise hl.LedgerError("已有使用者人格或設定在 personas/%s，改用 %s 會讀不到原本的語言與偏好；請拿掉 --user" % (own, user))
    return title, own


def on_track(ot_path, ot, hub, title, goal, apply):
    """主線設定補本中心一段；已有該段 → True（跳過）。"""
    if ot is not None and isinstance(ot.get(hub), dict):
        return True
    doc = ot if ot is not None else {"_doc": "各中心一段：目標、主線層級、偏離詞；h34 讀本檔",
                                     "levels": {"strong_at": 3, "severe_at": 6}, "default_hub": hub,
                                     "_coach_audit_since": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    drop = set((doc.get("_legacy") or {}).get("keys") or []) | set(doc.get("_asym") or {})
    peers = [{k: x for k, x in v.items() if k not in drop} for h, v in doc.items()
             if isinstance(v, dict) and h not in NOT_HUB and not h.startswith("_")]
    sec = mirror(seed_json("on-track-section.json"), peers)
    sec.update({"label": title, "goal": goal})
    doc[hub] = sec
    if apply:
        hl.write_atomic(ot_path, dumps(doc))
    return False


def register(root, hub, title, acs, takeover, keywords, ledger, entry, apply, created, skipped):
    """中心帳本登記；已登記只補缺的 ACS。"""
    if entry:
        skipped.append("sessions/hub-ledger.yaml#%s" % hub)
        if apply and not entry.get("acs"):
            hl.set_center_acs(entry, acs)
            hl.write_atomic(PP.hub_ledger_path(root), hl.dump(ledger))
            created.append("sessions/hub-ledger.yaml#%s.acs" % hub)
    else:
        created.append("sessions/hub-ledger.yaml#%s" % hub)
        if apply:
            d = ledger or {"version": 1, "hubs": hl.derive(root), "archived": []}
            e = hl.entry(d, hub)
            if e is None:
                e = {"id": hub, "system": False}
                d["hubs"].append(e)
            e.update({"title": title, "cards": PP.hub_cards_name(hub), "acs": acs, "takeover": takeover,
                      "collect": {"desc": "卡檔列名之卡；新卡依 keywords 路由（hub_route）", "keywords": list(keywords)}})
            hl.write_atomic(PP.hub_ledger_path(root), hl.dump(d))


def run(root, hub, title=None, user=None, goal="", keywords=(), takeover="all", apply=False, project=None):
    root = Path(root)
    title, own = check_names(root, hub, title, user)
    today = datetime.date.today().isoformat()
    # 先把會讀到的既有檔全部驗過，壞檔在寫任何東西之前就拒絕
    try:
        ledger = hl.load_raw(root)
    except UnicodeDecodeError:
        raise hl.LedgerError("%s 不是 UTF-8，未寫入任何檔" % PP.hub_ledger_path(root))
    entry = hl.entry(ledger, hub) if ledger else None
    ot_path = root / "config" / "on-track.json"
    ot = read_json(ot_path)
    legacy = PP.hub_settings_legacy_path(root, hub)
    settings = PP.hub_card_path(root, hub)
    if settings and settings.suffix == ".yaml":
        if PP.read_hub_settings_file(settings, strict=True) is None:
            raise hl.LedgerError("%s 不是合法的中心卡，未寫入任何檔" % settings)
    elif settings:
        read_json(settings)
    head = "_takeover: all\n" if takeover == "all" else "# %s 卡檔\n" % hub
    cw.add_card(head, HOME_KEY, title, {"ACS": ["000000-hub"]})   # 試算：卡名不合格或像機敏值，寫檔前就拒絕
    proj, mounted = mount_check(root, project) if project else (None, None)
    created, skipped = [], []

    def step(path, exists, write):
        rel = str(Path(path).relative_to(root))
        if exists:
            skipped.append(rel)
            return
        created.append(rel)
        if apply:
            write()

    # 1 使用者人格
    user = user or own
    pu = PP.persona_dir(root, user) / "PERSONA.md"
    step(pu, PP.persona_file(root, user) is not None, lambda: hl.write_atomic(pu, fill("persona-user.md", user=user, today=today)))

    # 2 中心 ACS
    acs = find_acs(root, hub, entry)
    if acs:
        skipped.append("sessions/%s" % acs)
    else:
        r = acs_create.create("hub-" + hub.replace("_", "-"), title, tags=["hub"], root=root, apply=apply, no_task="中心卡")
        acs = r["acs"]
        created.append("sessions/%s" % acs)
    if apply:
        sm = root / "sessions" / acs / "SESSION.md"
        with hl.sv.session_lock(sm.parent):
            t = sm.read_text(encoding="utf-8")
            if not PP.fm_scalar(t, "hub"):
                hl.write_atomic(sm, PP.fm_set_scalar(t, "hub", hub))

    # 3 中心人格
    ph = PP.persona_dir(root, "hub-" + hub) / "PERSONA.md"
    step(ph, ph.is_file(), lambda: hl.write_atomic(ph, fill(
        "persona-hub.md", hub=hub, acs=acs, user=user, today=today, title=json.dumps(title, ensure_ascii=False))))

    # 4 中心卡（新中心預設釘選自己的卡；使用者取消釘選後由 UnpinLaw 移出，不會再加回）
    slug = "hub-" + hub
    others = [PP.read_hub_settings(root, h) for h in PP.hub_card_names(root) if h != hub]
    card = mirror(seed_json("hub-card.json"), others)
    if others and isinstance(others[0].get("settings"), list) and others[0]["settings"]:
        card["settings"] = others[0]["settings"]   # 設定索引是佔位字，各中心須相同
    card.update({"acs": acs, "persona": slug, "user": user, "persona_dir": "personas/" + slug,
                 "seats": {"user": user, "discuss": slug, "develop": slug}, "route_keywords": list(keywords), "pinned": [title]})
    ent = PP.hub_entity_path(root, hub)
    has_card = PP.hub_card_path(root, hub) is not None
    step(legacy, has_card, lambda: PP.write_hub_settings(root, hub, card, path=legacy))

    def link():
        ent.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.symlink(os.path.relpath(legacy, ent.parent), ent)
        except OSError as e:   # Windows 無連結權限：讀取端會退回 config/hubs/{hub}.json
            created.remove(str(ent.relative_to(root)))
            skipped.append("%s（無法建連結：%s）" % (ent.relative_to(root), e.strerror))
    step(ent, ent.exists() or (has_card and not legacy.is_file()), link)

    # 5 主線設定
    (skipped if on_track(ot_path, ot, hub, title, goal, apply) else created).append("config/on-track.json#%s" % hub)

    # 6 卡檔
    cards = PP.hub_cards_path(root, hub)
    step(cards, cards.is_file(), lambda: hl.write_atomic(cards, cw.add_card(head, HOME_KEY, title, {"ACS": [acs]})))

    # 7 帳本（放後段：前面都成功才登記）
    register(root, hub, title, acs, takeover, keywords, ledger, entry, apply, created, skipped)

    # 8 初始指紋：只替本次新建的中心卡記，不替既有中心補登「已通知」
    if apply and not has_card:
        notices(root, hub, acs)
    # 9 專案掛載
    if proj is not None:
        name = str(proj / ".ai-core")
        if mounted:
            skipped.append(name)
        else:
            created.append(name)
            had = ignored(proj)
            if apply:
                try:
                    if mount(root, proj):
                        created.append(str(proj / ".gitignore"))
                    mounted = True
                except OSError as e:   # Windows 無連結權限等：中心已建好，只差掛載
                    created.remove(name)
                    if ignored(proj) and not had:   # mount 先寫忽略行才建連結：連結失敗也要如實回報這行
                        created.append(str(proj / ".gitignore"))
                    skipped.append("%s（無法掛載：%s）" % (name, e.strerror))
    PP.takeover_cache_clear()
    where = "在 %s " % proj if mounted else "在已有 .ai-core 的專案（沒有就重跑並加 --mount 專案目錄）"
    return {"hub": hub, "root": str(root), "acs": acs, "user": user, "apply": apply, "created": created, "skipped": skipped,
            "mounted": mounted,
            "next": (where + "開新視窗輸入 /session-hub-discuss %s；目標與主線寫在 config/on-track.json 的 %s 段" % (acs, hub)) if apply
            else "乾跑，未寫任何檔；確認後加 --apply"}


def notices(root, hub, acs):
    sl_path = sv.xpkg_path("self-management-contract", "scripts/scope_lint.py")
    if sl_path is None:   # core-foundation 未安裝：xpkg_path 已在 stderr 說明，中心本身仍可用
        return
    sys.path.insert(0, str(sl_path.parent))
    import scope_lint as sl
    src = "%s:000（hub_init 初始值）" % acs
    if sl.hub_plain_sha(sl.code_root()) is not None:
        sl.notice(root, sl.code_root(), hub, src)
    sl.se.append_setting_record(root, {"hub": hub, "kind": "notice", "source": src, "sha": sl.se.settings_fingerprint(root, hub)})


def main(argv=None):
    ap = argparse.ArgumentParser(description="一個指令建好一個中心；既有檔一律跳過")
    ap.add_argument("hub", nargs="?", default="main")
    ap.add_argument("--title")
    ap.add_argument("--user", help="使用者人格名；預設沿用既有，沒有則 me")
    ap.add_argument("--goal", default="", help="這個中心的目標一句話")
    ap.add_argument("--keyword", action="append", default=[], help="新卡歸到本中心的判準詞，可重複")
    ap.add_argument("--takeover", choices=hl.TAKEOVER, default="all")
    ap.add_argument("--mount", metavar="DIR", help="把使用者層 .ai-core 連結進這個專案，中心人格與提醒才會在該專案生效")
    ap.add_argument("--root")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    try:
        out = run(hl.root_of(a), a.hub, a.title, a.user, a.goal, a.keyword, a.takeover, a.apply, a.mount)
    except (hl.LedgerError, cw.CardsError, RuntimeError, OSError, hl.yaml.YAMLError) as e:
        print(json.dumps({"result": "拒絕", "error": str(e)}, ensure_ascii=False))
        return 2
    print(json.dumps(dict(out, result="ok"), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
