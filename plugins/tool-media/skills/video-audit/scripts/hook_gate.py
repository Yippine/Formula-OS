#!/usr/bin/env python3
"""HookGate — 開頭鉤子閘（audit_all 內；261126 開頭鉤子調研落地）。

強證據規則（FAIL 擋）：
  H1 前 HOOK_INTRO_S（5）秒旁白／字幕出現自介、問候、頻道詞（大家好／我是／welcome…）＝品牌先於內容（調研 A2，官方 Creator Playbook 建議延後品牌）
  H2 前 HOOK_INTRO_S 秒內沒有任何旁白／字幕起始＝疑為純標題／logo 卡佔開頭（調研 A2）
  H3 標題關鍵詞完全沒出現在前 HOOK_PROMISE_S（30）秒字幕＝開頭不符標題期待（調研 A7／B5，官方 Intro 值解讀）；故事片不判（「不說破」律：鉤子只給衝突）
弱證據規則（只警告不擋；碼列入 audit_all WARN_CODES["Hook"]；數字皆為「起始值，待自家 A/B 校準」）：
  H4 前 HOOK_CHANGE_WINDOW_S（30）秒畫面變化次數（scene 起點＋字卡 el 出現）< HOOK_MIN_CHANGES（5）（調研 A5，pattern interrupt 文獻互相矛盾）
  H5 前 HOOK_SUBSCRIBE_S（30）秒出現訂閱／按讚請求（調研 A8）
  H0 缺字幕或缺標題而無法判定（可見警告，不靜默 SKIP）
PublishedFreezeLaw：有公開證據（confirmed_public）的片直接過，其餘照判。
用法：hook_gate.py VDIR   exit 0 過｜1 不過（輸出一行 `HookGate 不過 FAIL H1、H4：…`，audit_all 依碼判擋或降警告）
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from xpkg_scripts import use_scripts  # noqa: E402

use_scripts("videos-contract", "publish_freeze.py")

# ---- 可調設定（起始值，待自家 A/B 校準；強證據規則只有秒窗，弱證據才有次數門檻）----
HOOK_INTRO_S = 5.0          # H1／H2 窗
HOOK_PROMISE_S = 30.0       # H3／H5 窗（官方 Intro 值＝前 30 秒留存）
HOOK_CHANGE_WINDOW_S = 30.0  # H4 窗
HOOK_MIN_CHANGES = 5        # H4 起始值，待自家 A/B 校準（調研 A5 N=5）
WARN_ONLY = ("H0", "H4", "H5")   # 與 audit_all.WARN_CODES["Hook"] 同步（測試鎖住）

def _host_alt() -> str:
    """自我介紹句型的名字：ray ＋ 使用者層讀音詞表內的名字（讀不到＝只剩 ray）。"""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "text-to-speech" / "scripts"))
        import name_lexicon
        names = name_lexicon.host_names()
    except Exception:
        names = []
    return "|".join([re.escape(n.lower()) for n in names] + ["ray"])


INTRO_RE = re.compile(
    r"大家好|各位好|哈囉|嗨[，,！ ]|我是(?![誰谁不否什])|我叫|歡迎(?:收看|來到|回到|訂閱)|各位觀眾|本頻道|這個頻道"
    r"|\bhello\b|\bhi,? (?:everyone|guys|all)\b|\bhey,? (?:everyone|guys)\b|\bwelcome (?:to|back)\b"
    r"|\bmy name is\b|\bi'?m (?:" + _host_alt() + r")\b|\bthis channel\b", re.I)
SUBSCRIBE_RE = re.compile(r"訂閱|按讚|小鈴鐺|點讚|\bsubscribe\b|\blike (?:and|this)\b|\bhit the bell\b|\bnotification\b", re.I)
EN_STOP = set("the a an of to and or in on for with is are was be this that it your you my how why what when do does did can will not no vs about from by as at".split())


def _norm(s) -> str:
    return re.sub(r"[^\w一-鿿]", "", str(s or "")).lower()


def keywords(zh, en) -> tuple[set[str], set[str]]:
    """標題關鍵詞：中文取連續兩字片段（去標點），英文取長度 >= 3 的非停用詞。"""
    z = _norm(zh)
    zset = {z[i:i + 2] for i in range(len(z) - 1)} if z else set()
    eset = {w for w in re.findall(r"[a-z][a-z'-]{2,}", str(en or "").lower()) if w not in EN_STOP}
    return zset, eset


def title_overlap(zh, en, cues: list, window: float) -> bool:
    zk, ek = keywords(zh, en)
    zt = _norm(" ".join(c.get("zh") or "" for c in cues if float(c["start"]) < window))
    et = " ".join(str(c.get("en") or "") for c in cues if float(c["start"]) < window).lower()
    return any(k in zt for k in zk) or any(re.search(r"\b%s" % re.escape(k), et) for k in ek)


def load_cues(vd: Path) -> list:
    """字幕 cue（start／end／zh／en）：subs/*.clauses.json ≻ comp/data/timeline.js 的 subs（t0／t1）。"""
    subs = sorted((vd / "subs").glob("*.clauses.json")) if (vd / "subs").is_dir() else []
    if subs:
        try:
            d = json.loads(subs[0].read_text(encoding="utf-8"))
            cues = d.get("cues", []) if isinstance(d, dict) else d
            return [c for c in cues if "start" in c]
        except (OSError, ValueError):
            return []
    for p in sorted(vd.glob("comp/data/timeline.js")):
        try:
            tl = json.loads(re.sub(r"^[^=]*=\s*|;\s*$", "", p.read_text(encoding="utf-8").strip()))
            return [{"start": s["t0"], "end": s["t1"], "zh": s.get("zh"), "en": s.get("en")} for s in tl.get("subs", []) if "t0" in s]
        except (OSError, ValueError, KeyError):
            return []
    return []


def visual_changes(vd: Path, window: float) -> int | None:
    """前 window 秒畫面變化次數＝scene 起點（t0>0）＋字卡 el 出現；無 spec.js 回 None。"""
    p = sorted(vd.glob("comp/data/spec.js"))
    if not p:
        return None
    try:
        sp = json.loads(re.sub(r"^[^=]*=\s*|;\s*$", "", p[0].read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        return None
    n = 0
    for s in sp.get("scenes") or []:
        if 0 < float(s.get("t0", 0)) < window:
            n += 1
        n += sum(1 for e in s.get("el") or [] if isinstance(e, dict) and float(e.get("t0", s.get("t0", 0))) < window)
    return n


def judge(cues: list, zh, en, genre: str = "", changes: int | None = None) -> dict:
    """純函式 → {block: {碼: 說明}, warn: {碼: 說明}}。"""
    block, warn = {}, {}
    early = [c for c in cues if float(c["start"]) < HOOK_INTRO_S]
    if not cues:
        warn["H0"] = "無字幕 cue（subs/*.clauses.json 或 comp/data/timeline.js），無法判開頭鉤子"
    else:
        bad = [c for c in early if INTRO_RE.search("%s %s" % (c.get("zh") or "", c.get("en") or ""))]
        if bad:
            block["H1"] = "前 %g 秒出現自介／問候／頻道詞：%s" % (HOOK_INTRO_S, (bad[0].get("zh") or bad[0].get("en") or "")[:30])
        if not early:
            block["H2"] = "前 %g 秒無任何旁白／字幕（疑純標題／logo 卡佔開頭；第一句 %.1f s 才開始）" % (HOOK_INTRO_S, min(float(c["start"]) for c in cues))
        if genre != "story":
            if not (zh or en):
                warn["H0"] = "查無標題（title_zh／title_en），無法比對關鍵詞"
            elif not title_overlap(zh, en, cues, HOOK_PROMISE_S):
                block["H3"] = "標題關鍵詞完全沒出現在前 %g 秒字幕（開頭不符標題承諾）" % HOOK_PROMISE_S
        late = [c for c in cues if float(c["start"]) < HOOK_PROMISE_S and SUBSCRIBE_RE.search("%s %s" % (c.get("zh") or "", c.get("en") or ""))]
        if late:
            warn["H5"] = "前 %g 秒出現訂閱／按讚請求（%.1f s）" % (HOOK_PROMISE_S, float(late[0]["start"]))
    if changes is not None and changes < HOOK_MIN_CHANGES:
        warn["H4"] = "前 %g 秒畫面變化 %d 次 < %d（起始值，待自家 A/B 校準）" % (HOOK_CHANGE_WINDOW_S, changes, HOOK_MIN_CHANGES)
    return {"block": block, "warn": warn}


def _frozen(vd: Path) -> bool:
    try:
        import publish_freeze as PF
        return bool(PF.check(str(vd))["confirmed_public"])
    except Exception:  # noqa: BLE001 — 判不出凍結＝照判（閘不因此放行）
        return False


def _ctx(vd: Path):
    """→ (zh, en, genre)；查無回空字串。"""
    try:
        import publish_freeze as PF
        import video_title as VT
        slug = PF.slug_of(str(vd))
        zh, en = VT.titles_of(slug)
        return zh, en, str(VT.ledger_entry(slug).get("genre") or ("story" if "story" in slug else ""))
    except Exception:  # noqa: BLE001
        return None, None, ""


def run(vd, zh=None, en=None, genre=None) -> dict:
    vd = Path(vd)
    if zh is None and en is None and genre is None:
        zh, en, genre = _ctx(vd)
    r = judge(load_cues(vd), zh, en, genre or "", visual_changes(vd, HOOK_CHANGE_WINDOW_S))
    r["ok"] = not r["block"] and not r["warn"]
    return r


def main(argv=None) -> int:
    a = list(argv if argv is not None else sys.argv[1:])
    if not a:
        print(__doc__)
        return 2
    try:
        if _frozen(Path(a[0])):
            print("✔ HookGate：已公開片凍結，不適用")
            return 0
        r = run(a[0])
    except Exception as e:  # noqa: BLE001 — 閘出錯＝不過
        print("HookGate 不過：閘出錯 %s: %s" % (type(e).__name__, e))
        return 1
    if r["ok"]:
        print("✔ HookGate：開頭鉤子通過")
        return 0
    allc = {**r["block"], **r["warn"]}
    print("HookGate 不過 FAIL %s：%s" % ("、".join(sorted(allc)), "；".join("%s %s" % (k, v) for k, v in sorted(allc.items()))))
    return 1


if __name__ == "__main__":
    sys.exit(main())
