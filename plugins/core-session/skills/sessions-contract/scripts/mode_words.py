"""mode_words — 使用者話裡的「做法詞」（審核式／迭代式／觀察式…）唯一讀法（261222 model-routing-review D075.1 P3）。

別名正本＝ai-core-contract/scripts/work_mode.py `ALIASES`（本檔只載入，不另列；找不到包 → 只認英文三值）。
裁決解析（sv_relay.verdict_pairs、decision_ledger）與做法同步（item_sync）都經這裡：`D40.2 審核式`、`D40.2=先審` 只改做法、不是裁決。
  mode_of(v)      整句就是做法詞（可帶「改成…」「…謝謝」）→ iterate｜review｜observe；其餘 → None（「審核式不好」「可，先審」都不算）
  leading_mode(s) 字串開頭就是做法詞（verdict 行「D40.2 審核式（…）」）→ 同上｜None
"""
import re


def _aliases():
    base = {k: k for k in ("iterate", "review", "observe")}
    try:
        import importlib.util
        import sys
        from sv_config import xpkg_path   # XpkgLocateLaw
        wm = sys.modules.get("work_mode")
        if wm is None:
            p = xpkg_path("ai-core-contract", "scripts/work_mode.py")
            spec = importlib.util.spec_from_file_location("work_mode", str(p))
            wm = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(wm)
            sys.modules["work_mode"] = wm
        return {**base, **{k: v for k, v in wm.ALIASES.items() if k != "approve"}}   # 「approve」在回覆裡是同意，不是做法
    except Exception:  # noqa: BLE001 — 包未安裝：退回英文三值，不擋裁決解析
        return base


ALIASES = _aliases()
WORDS = "|".join(sorted(map(re.escape, ALIASES), key=len, reverse=True))
_FULL_RE = re.compile(r"^(?:請|麻煩|先)?(?:改成|改為|改用|改|標成|標為|標|設成|設為|用|走|是)?\s*[「『`]?(%s)[」』`]?\s*(?:吧|就好|即可|喔|哦|感謝|謝謝|謝)?$" % WORDS, re.I)
_LEAD_RE = re.compile(r"^\s*[「『`]?(%s)(?![\w])" % WORDS, re.I)
_TAIL_PUNCT_RE = re.compile(r"[\s。．！!～~、,，；;]+$")


def mode_of(v):
    m = _FULL_RE.match(re.sub(r"\s*[，,。]\s*(?=(?:感謝|謝謝)$)", "", _TAIL_PUNCT_RE.sub("", str(v or "").strip())))
    return ALIASES[m.group(1).lower()] if m else None


def leading_mode(s):
    m = _LEAD_RE.match(str(s or ""))
    return ALIASES[m.group(1).lower()] if m else None
