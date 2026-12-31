#!/usr/bin/env python3
"""drive_gate.py — FinishedGate（261122）：影片上傳前的「成品、有標題、有分類」三道閘（純判定，無 Drive IO）。

使用者回饋
閘（影片副檔名且位於 videos/*/resources/{slug}/ 下才適用；非影片檔、其他位置不受影響）：
  formal   ：vN/out 通過 vout_version（排除 body／base／preview／.raw／.post 等引擎中間檔），或頂層 out/ 且主幹＝片 slug／TitleName；work/ 等一律否
  title    ：layout.namer 須回得出 TitleName（取消「缺標題退本機名」）→ 列 TitleGate 債
  classify ：classifier／overrides 須有結果（取消 fallback 到「0 - 實驗測試」）；PrepublishLaw「已完成但無序號」路由不受影響
  audit    ：AuditGate（007 審核 6 項未過卻被 h29 自動上傳）——製作中的片（vN/ 下有 design/）須有
             vN/work/audit-stamp.json（video-audit audit_all 完整審核寫入）且 pass=true、at_epoch ≥ mp4 修改時間；
             缺戳 no-audit｜未過 audit-fail｜戳記早於成品 audit-stale｜戳記讀不懂 audit-error，一律不傳（出錯＝失敗）
  cover    ：CoverSubmitGate——長片封面三語齊、各過規格閘、目視清單逐條有結果，否則 cover-fail（原因跑 `thumb.py submit SLUG` 看）
主檔 status 不可靠（實測已發片者多標 script），故不以 status 判成品。
"""
import re
from pathlib import Path

import drive_layout as DL
from drive_topic import TITLE_RE, TOPIC_VER_RE, VDIR_RE, _is_slug_stem, vout_version

VIDEO_EXT = DL.VIDEO_EXT


def resource_slug(path):
    """.ai-core/videos/{channel}/resources/{slug}/… → slug；否則 None。"""
    parts = Path(path).parts
    for i in range(len(parts) - 1, 2, -1):
        if parts[i - 1] == "resources" and parts[i - 3] == "videos":
            return parts[i]
    return None


def is_formal(path, slug):
    """正式成品：vN/out 過 vout_version；頂層 out/ 且（TitleName 或主幹＝片 slug、無變體標籤）。"""
    p = Path(path)
    if p.parent.name != "out":
        return False
    if VDIR_RE.match(p.parent.parent.name):
        return vout_version(p) is not None
    if p.parent.parent.name != slug or "." in p.stem:
        return False
    t = TOPIC_VER_RE.match(p.stem)
    return bool(TITLE_RE.match(p.stem)) or _is_slug_stem(t.group("base") if t else p.stem, slug)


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

def _audit_all():
    """video-audit/audit_all（屬 tool-media 包；XpkgLocateLaw 定位）；找不到 → None（呼叫端寧擋勿放）。"""
    import sys
    d = next((x / "scripts" for x in _xpkg_dirs("video-audit", Path(__file__).resolve().parents[3])
              if (x / "scripts" / "audit_all.py").is_file()), None)
    if d is None:
        return None
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    try:
        import audit_all
        return audit_all
    except Exception:  # noqa: BLE001
        return None


def _current_gateset():
    """現行閘集指紋（測試造有效戳記用）；找不到 audit_all → None。"""
    a = _audit_all()
    return a.gateset_hash() if a else None


def _stamp_current(stamp):
    """GatesetLaw：audit_all.stamp_current 包裝；找不到 audit_all → False（寧擋勿放）。"""
    a = _audit_all()
    return bool(a.stamp_current(stamp)) if a else False


def audit_state(path):
    """AuditGate：→ None（放行或不適用）｜no-audit｜audit-fail｜audit-stale｜audit-error。
    適用＝vN/out 下的成品且 vN/design/ 存在（v6 製作片）；其餘（本人素材、舊頂層 out）不適用。"""
    import json
    p = Path(path)
    vdir = p.parent.parent
    if p.parent.name != "out" or not VDIR_RE.match(vdir.name) or not (vdir / "design").is_dir():
        return None
    st = vdir / "work" / "audit-stamp.json"
    if not st.is_file():
        return "no-audit"
    try:
        d = json.loads(st.read_text(encoding="utf-8"))
        ok, at = d["pass"], float(d["at_epoch"])
    except Exception:
        return "audit-error"
    if ok is not True:
        return "audit-fail"
    if not _stamp_current(d):   # GatesetLaw（261123）：戳記 gateset 與現行閘集不符＝視同未稽核
        return "audit-stale"
    try:
        if at < p.stat().st_mtime:
            return "audit-stale"
    except OSError:
        return "audit-error"
    return None


def _contract(mod):
    """videos-contract 模組（core-video 包；XpkgLocateLaw 定位）；找不到 → None（無發片帳＝不適用）。"""
    import importlib
    import sys
    d = next((x / "scripts" for x in _xpkg_dirs("videos-contract", Path(__file__).resolve().parents[3])
              if (x / "scripts" / (mod + ".py")).is_file()), None)
    if d is None:
        return None
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    try:
        return importlib.import_module(mod)
    except Exception:  # noqa: BLE001
        return None


def cover_state(path):
    """CoverSubmitGate：正式成品進「待審核」前封面要過 → None｜cover-fail。
    {slug}/vN/out 與 {slug}/out 都判（後者才是平常上傳的位置）；適用與否只由 cover_submit／thumb.py 決定，與帳本寫入端同一把尺；半成品（--wip）不判。"""
    import os
    slug = resource_slug(path)
    vd = next((p for p in Path(path).parents if p.name == slug and p.parent.name == "resources"), None) if slug else None
    if os.environ.get("DRIVE_UPLOAD_STATUS") == "in_progress" or vd is None:
        return None
    cs = _contract("cover_submit")
    return "cover-fail" if cs is not None and cs.block(vd) else None


def frozen(slug):
    """PublishedFreezeLaw：已在 YouTube 公開的片 → 理由字串（不上傳新版、不進狀態目錄）；否則 None。"""
    pf = _contract("publish_freeze")
    if pf is None:
        return None
    r = pf.check(slug)
    return r["why"] if r["frozen"] else None


def check(path, layout=None, runner=None):
    """→ None（放行）或原因碼：published-frozen｜not-formal｜no-audit｜audit-fail｜audit-stale｜audit-error｜cover-fail｜no-title｜no-class。
    layout 缺 → 只判 frozen＋formal＋audit。"""
    p = Path(path)
    slug = resource_slug(p)
    if p.suffix.lower() not in VIDEO_EXT or slug is None:
        return None
    if frozen(slug):   # PublishedFreezeLaw：已公開片的新成片一律不上傳（Drive 版本／位置凍結）
        return "published-frozen"
    if not is_formal(p, slug):
        return "not-formal"
    why = audit_state(p) or cover_state(p)
    if why:
        return why
    if not layout:
        return None
    lay = dict(layout)
    if p.suffix.lower() == ".mp4" and not DL.title_name(lay, p, runner):
        return "no-title"
    if DL._raw_route(lay, DL.base_slug(p), runner)["source"] == "fallback":
        return "no-class"
    return None


def gate_items(items, fs, cwd, runner=None):
    """候選清單 → (放行, [(item, 原因碼)])；多目的地須每個 layout 皆過。"""
    ok, held = [], []
    for it in items:
        why = None
        lays = [fs[k].get("layout") for k in it["folders"]] or [None]
        for lay in lays:
            why = why or check(it["path"], dict(lay, cwd=cwd) if lay else None, runner)
        (held.append((it, why)) if why else ok.append(it))
    return ok, held
