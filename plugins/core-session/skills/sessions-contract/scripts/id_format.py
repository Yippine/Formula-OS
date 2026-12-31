#!/usr/bin/env python3
"""id_format.py — IdFormatLaw 機械實作（261115 hub-system-unify W1；規則 SSOT＝sessions-contract/references/id-format-law.formula.md）

task 目錄名與 ACS id 一律 `{yyMMdd}-{slug}`：
  - yyMMdd＝建立當下本機日期（Asia/Taipei）；ACS 不再含 hhmmss（時間一律讀 SESSION.md `created`）。
  - slug＝英文小寫 kebab-case [a-z0-9-]，≤ 40 字元，不得以 6 位數字＋連字號開頭（會被誤認日期）。
  - 同日同 slug 撞名 → 依序加 `-2`、`-3`……（active 與 archived 都算佔用）。
  - 同卡 task 與 ACS 用同一 slug（slug_of 由一方取得另一方的 slug）。
解析端新舊雙認：舊 `{yyMMdd}-{hhmmss}-{slug}` 仍可讀（PREFIX_RE），回溯改名（W4）前後都能運作。
"""
import datetime as dt
import re

SLUG_MAX = 40
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PREFIX = r"\d{6}-(?:\d{6}-)?"                    # 解析用：新舊雙認的日期（＋可選時間）前綴
PREFIX_RE = re.compile(r"^" + PREFIX)
NEW_ID_RE = re.compile(r"^\d{6}-(?!\d{6}-)[a-z0-9]+(?:-[a-z0-9]+)*$")   # 新建用：只准新格式
OLD_ID_RE = re.compile(r"^\d{6}-\d{6}-[a-z0-9]+(?:-[a-z0-9]+)*$")


def slug_of(name):
    """id／task 名 → slug（去日期與可選時間前綴；無前綴的舊 task 名原樣回傳）。"""
    return PREFIX_RE.sub("", name or "")


def slug_problem(slug):
    """slug 不合 IdFormatLaw 的原因；合法 → None。"""
    if not SLUG_RE.match(slug or ""):
        return "slug 須英文小寫 kebab-case [a-z0-9-]"
    if len(slug) > SLUG_MAX:
        return "slug 須 ≤ %d 字元（實際 %d）" % (SLUG_MAX, len(slug))
    if re.match(r"^\d{6}-", slug):
        return "slug 不得以 6 位數字＋連字號開頭（會被誤認日期前綴）"
    return None


def id_problem(name):
    """新建名稱（task 目錄名／ACS id）不合 IdFormatLaw 的原因；合法 → None。"""
    if OLD_ID_RE.match(name or ""):
        return "舊格式含 hhmmss，新建一律 {yyMMdd}-{slug}"
    if not NEW_ID_RE.match(name or ""):
        return "須為 {yyMMdd}-{slug}（slug＝英文小寫 kebab-case）"
    base = re.sub(r"-\d{1,3}$", "", name[7:])   # 撞名序號 -2、-3 不計入 slug 長度
    return "slug 須 ≤ %d 字元（實際 %d）" % (SLUG_MAX, len(base)) if len(base) > SLUG_MAX else None


def date_of(now=None):
    """now（ISO 字串／datetime／None＝本機當下）→ yyMMdd。"""
    if now is None:
        t = dt.datetime.now()
    elif isinstance(now, str):
        t = dt.datetime.fromisoformat(now)
    else:
        t = now
    return t.strftime("%y%m%d")


def candidates(slug, now=None):
    """依序產生 {yyMMdd}-{slug}、-2、-3……"""
    base = "%s-%s" % (date_of(now), slug)
    yield base
    k = 2
    while True:
        yield "%s-%d" % (base, k)
        k += 1


def free_id(slug, taken, now=None, limit=999):
    """taken(id)→bool 判斷是否已佔用；回第一個空號。"""
    p = slug_problem(slug)
    if p:
        raise ValueError(p + "：%s" % slug)
    for i, cand in enumerate(candidates(slug, now)):
        if i >= limit:
            break
        if not taken(cand):
            return cand
    raise ValueError("同日同 slug 撞名超過 %d 個：%s" % (limit, slug))
