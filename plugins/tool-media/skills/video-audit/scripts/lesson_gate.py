#!/usr/bin/env python3
"""LessonGate — 跨片審片律（~/.ai-core/videos/review-lessons.yaml）中可機械化條目的稿面閘（LessonPromoteLaw 261128）。

使用者回饋。
帳本條目三種處置（review_lessons.py list 會標）：gate＝本檔或其他閘機械判；forbid／require＝review_pack_gate L4 抽查；其餘＝審片帳對照逐條對帳。
本檔只收「語型可判」的條目；帳本該條寫 `gate: Lesson:LGn`，對照表仍要列（判定照舊寫）。

讀審閱包 script.md 的 `## 講稿`（編號行）與 `## 畫面 UI 規格`（幕表；解析同 illustrate_gate.parse）。

碼（review_pack_gate check 預設 WARN、--require／submit FAIL；本檔 CLI 同規）：
  LG1 X07 N 招逐一點名：講稿說「三招／四種／五步／三個方法…」（3 ≤ N ≤ 7）→ 該行起 12 行內講稿出現第一…第 N（或 一：／One:／first／①…），
      或前後 12 行內用「、」／逗號列出 N 項；同行有百分比／每步＝機率連乘不算，或涵蓋這段的幕列寫逐一點名／編號／①②③；幕列寫 `免點名：理由` 豁免
  LG2 X13 故事片主角虛構：故事片（genre story 或 variant 含 story／fiction）講稿出現主持人名字（name_lexicon.host_names() ∪ 帳本該條 names 欄）→ 全稿須標「虛構」；creator-profile 禁提清單標 ban_in: [story-script] 的字一律報；清單讀不到也報
  LG3 X09 回扣開頭例子：講稿回扣（還記得／一開始那個／剛剛那句／回到開頭…）→ 涵蓋該行的幕列須寫重現／再跳出原例句；
      幕列寫 `免圖解：理由` 或 `免回扣：理由` 豁免

用法：lesson_gate.py check {review-* 目錄｜script.md｜製作目錄} [--require] [--genre lesson|story] [--json]   exit 0 PASS／3 WARN／1 FAIL
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import illustrate_gate as IG  # noqa: E402

ZH = {"三": 3, "四": 4, "五": 5, "六": 6, "七": 7}
ZH_ORD = ["一", "二", "三", "四", "五", "六", "七"]
EN_NUM = {"three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}
EN_ORD = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh"]
EN_CARD = ["one", "two", "three", "four", "five", "six", "seven"]
CIRCLED = "①②③④⑤⑥⑦"
WINDOW = 12   # 序數往後找 12 行；前後 12 行內用「、」／逗號列出 N 項也算點名（回扣句「不是五種東西」前文已列）
PROB_RE = re.compile(r"%|％|percent|機率|成功率|each step|every step|per step|每一?步|九成", re.I)   # 「每步九成、五步」＝連乘，不是列舉

# N 限 3–7：「十步」多是機率連乘（每步九成、十步）不是列舉；「幾種」不算
ENUM_TRIG = re.compile(r"(?<![第\d幾十])([三四五六七]|[3-7])\s*(?:個)?(個?步驟|個?方法|個?原因|個?重點|個?祕訣|個?秘訣|招|種|步|件事|大類|條路)")
ENUM_TRIG_EN = re.compile(r"\b(three|four|five|six|seven|[3-7])\s+(ways|steps|tricks|types|kinds|reasons|things|methods|tips|jobs)\b", re.I)
ENUM_UI = re.compile(r"逐一點名|逐項點名|編號|[①❶]|\b1[\.、]\s|numbered|條列|第一.{0,12}第二|\bstep\s*1\b|步驟\s*1", re.I)
ENUM_WAIVE = re.compile(r"免點名[：:]\s*\S")
LEAD = r"(?:^|[‖／/]\s*|【[^】]*】\s*)"

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "text-to-speech" / "scripts"))
import name_lexicon  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "teach-style" / "scripts"))
import mind_stance_lint as MS  # noqa: E402


def _name_re():
    """主持人名字取自使用者層詞表（不寫死本人名字，FOS ExitGate）；詞表空＝LG2 名字條件不觸發。"""
    names = list(name_lexicon.host_names())
    try:   # 帳本 X13 的 names 欄（使用者層資料）補中文名／別名
        import review_lessons as RL
        _, items = RL.load(RL.LESSONS)
        names += [n for x in items if x.get("gate") == "Lesson:LG2" for n in (x.get("names") or [])]
    except Exception:
        pass
    names = [re.escape(n) for n in dict.fromkeys(names) if str(n).strip()]
    return re.compile("|".join(names), re.I) if names else None


NAME_RE = _name_re()
FICTION_RE = re.compile(r"虛構|純屬|fiction", re.I)
STORY_VARIANT = re.compile(r"story|fiction", re.I)

CALLBACK_RE = re.compile(r"還記得|記得(我們|剛剛|開頭|一開始|前面)|(一開始|開頭|片頭|最前面)(那|的那|講的|說的|提到的)|剛剛那(個|句|則|張|段)|"
                         r"回到(開頭|一開始|剛剛|前面)|回頭看(那|開頭)|\bremember (the|that|when|our)\b|\bback to (the|that|our)\b", re.I)
CALLBACK_UI = re.compile(IG.RECUR_RE.pattern + r"|原例|原句|原本那|引用|callback", re.I)
CALLBACK_WAIVE = re.compile(r"免回扣[：:]\s*\S")


def _n_of(tok: str) -> int:
    t = tok.lower()
    return ZH.get(t) or EN_NUM.get(t) or int(t)


def _ordinal_miss(text: str, n: int) -> list:
    """1..n 中找不到序數（第一／一：／One:／first／①／首先、最後）的編號。"""
    miss = []
    for k in range(1, n + 1):
        z, e = ZH_ORD[k - 1], EN_CARD[k - 1]
        pats = [r"第\s*%s(?!次)" % z, r"其%s" % z, LEAD + r"%s\s*[：:，,、是]" % z, r"\b%s(ly)?\b" % EN_ORD[k - 1],
                LEAD + r"%s\s*[:,.]" % e, r"\b(step|number|no\.)\s*(%s|%d)\b" % (e, k), re.escape(CIRCLED[k - 1])]
        if k == 1:
            pats.append(r"首先")
        if k == n:
            pats.append(r"最後|\bfinally\b|\blast(ly)?\b")
        if not any(re.search(p, text, re.I | re.M) for p in pats):
            miss.append(k)
    return miss


def _listed(lines: list, n: int) -> bool:
    """同行或之後幾行，用「、」或英文逗號一口氣列出 ≥ n 項。"""
    for t in lines:
        for half in re.split(r"‖", t):
            zh = [x for x in re.split(r"[、]", half) if x.strip("／/ ")]
            en = [x for x in re.split(r",|\band\b|\bor\b", half) if x.strip(" ／/.?!")]
            if len(zh) >= n or (len(en) >= n and re.search(r"[A-Za-z]", half)):
                return True
    return False


def chk_enumerate(lines: dict, rows: list) -> list:
    out = []
    keys = sorted(lines)
    for i, n in enumerate(keys):
        t = lines[n]
        m = ENUM_TRIG.search(t) or ENUM_TRIG_EN.search(t)
        if not m or PROB_RE.search(t):
            continue
        cnt = _n_of(m.group(1))
        win = keys[i:i + WINDOW + 1]
        rs = IG.rows_of(n, rows)
        if any(ENUM_WAIVE.search(r["name"] + " " + r["text"]) for r in rs):
            continue
        if any(ENUM_UI.search(r["text"]) for r in rows if r["lines"] & set(win)):
            continue
        if _listed([lines[k] for k in keys[max(0, i - WINDOW):i + WINDOW + 1]], cnt):
            continue
        miss = _ordinal_miss("\n".join(lines[k] for k in win), cnt)
        if miss:
            out.append(("LG1", "X07 行 %d（%s）說了「%s」，之後講稿缺第 %s 的點名，畫面也沒逐一編號：講稿補「第一…第 %d」或幕列寫逐一點名／①②③"
                        % (n, IG._cut(t), m.group(0), "、".join(map(str, miss)), cnt)))
    return out


def chk_fiction(text: str, lines: dict, genre: str | None) -> list:
    story = (genre == "story") or bool(STORY_VARIANT.search(IG._variant(text)))
    if not story:
        return []
    out = []
    body = "\n".join(lines.values())
    hit = NAME_RE.search(body) if NAME_RE else None
    if hit and not FICTION_RE.search(text):
        out.append(("LG2", "X13 故事片講稿用了主角名「%s」但全稿沒標「虛構」：片頭／字卡／說明欄標虛構（虛構情節不寫成真事）" % hit.group(0)))
    try:
        ban = MS.never_re("story-script")
    except MS.ProfileError as e:
        return out + [("LG2", "X13 禁提字沒檢查成：%s" % e)]
    for n, t in sorted(lines.items()):
        if (m := ban.search(t)):
            out.append(("LG2", "X13 行 %d（%s）出現禁提字「%s」：故事片不碰，改寫" % (n, IG._cut(t), m.group(0))))
    return out


def chk_callback(lines: dict, rows: list) -> list:
    out = []
    for n, t in sorted(lines.items()):
        if not CALLBACK_RE.search(t):
            continue
        rs = [r for r in IG.rows_of(n, rows) if not r["exempt"]]
        if not rs or any(r["waived"] or CALLBACK_WAIVE.search(r["name"] + " " + r["text"]) or CALLBACK_UI.search(r["text"]) for r in rs):
            continue
        out.append(("LG3", "X09 行 %d（%s）回扣前面的例子，幕 %s 沒寫重現原例句：觀眾可能已忘，幕列補「再跳出開頭例句／重現」"
                    % (n, IG._cut(t), "、".join(r["name"] for r in rs))))
    return out


def check_text(text: str, require: bool = False, genre: str | None = None) -> list:
    lines, rows, _ = IG.parse(text)
    if not lines:
        return []
    lv = "FAIL" if require else "WARN"
    found = chk_enumerate(lines, rows) + chk_fiction(text, lines, genre) + chk_callback(lines, rows)
    return [(c, lv, m) for c, m in found]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lesson_gate.py", description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("check")
    c.add_argument("path")
    c.add_argument("--require", action="store_true")
    c.add_argument("--genre", choices=["lesson", "story"])
    c.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    f = IG._script_of(Path(a.path))
    if not f or not f.is_file():
        print("✖ 找不到審閱包 script.md：%s" % a.path, file=sys.stderr)
        return 2
    from review_pack_gate import strip_rev   # PendingMarkLaw：待審底色標記先剝
    iss = check_text(strip_rev(f.read_text(encoding="utf-8")), a.require, a.genre)
    v = "FAIL" if any(lv == "FAIL" for _, lv, _ in iss) else ("WARN" if iss else "PASS")
    if a.json:
        print(json.dumps({"script": str(f), "verdict": v, "issues": [{"code": c, "level": lv, "msg": m} for c, lv, m in iss]},
                         ensure_ascii=False, indent=1))
    else:
        print("LessonGate %s｜%s" % (v, f))
        for c, lv, m in iss:
            print("  %s %s：%s" % (lv, c, m))
    return {"PASS": 0, "WARN": 3, "FAIL": 1}[v]


if __name__ == "__main__":
    sys.exit(main())
