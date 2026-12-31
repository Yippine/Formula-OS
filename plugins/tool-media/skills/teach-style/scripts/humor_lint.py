#!/usr/bin/env python3
"""humor_lint.py — HumorToneLaw講稿語氣 lint。

使用者回饋。SSOT＝teach-style/references/humor-tone.formula.md。

  python3 humor_lint.py design/script.tts.md [more.md ...] [--json]
檢查（逐行；行首【AI】＝大 UU，其餘＝主持人；「英文 ‖ 中文」兩側都查）：
  ROAST_UU    主持人緊接在 UU 之後的回話以打槍句開頭（Nice try／想得美／少來……），或主持人台詞貶低 UU（廢鐵、笨……）
  MOCK_OTHERS 任何角色嘲笑他人或群體（白痴、笨蛋、idiots、clueless people……）
  ROAST_QUOTA 主持人＋UU 的吐槽句（帶吐槽訊號）合計 > 2
  ENGAGE_GAP  （EngageLaw，只提醒、不影響 exit）有大 UU 的稿，主持人連講估計 > 40 秒沒有來回 → 考慮補一處吐槽或互動
有 FAIL → exit 1，stdout 末行 HUMOR_FAIL n；全過 HUMOR_OK。
"""
import argparse, json, re, sys
from pathlib import Path

_HEAD_MARK = re.compile(r"^(【[^】]*】)+")
# 主持人回 UU 的打槍開頭（嗆人的「否定對方」，不是否定命題本身）
DISMISS = re.compile(
    r"^\s*(nice try|yeah,? right|as if|dream on|in your dreams|you wish|not even close|wrong again|"
    r"nope,? (that'?s|you'?re) (wrong|dumb)|oh please|get real|"
    r"想得美|少來|才怪|你想太多|想太多了|做夢|別傻了|你懂什麼|你又來了|省省吧)", re.I)
# 對 UU 的貶低詞（主持人台詞內，搭配「你／you」才算）
BELITTLE = re.compile(r"(scrap metal|junk|tin can|stupid|dumb|idiot|useless|廢鐵|破銅爛鐵|笨|蠢|沒用|白痴|呆子|廢物)", re.I)
YOU = re.compile(r"\byou\b|你", re.I)
# 嘲笑他人或群體
MOCK = re.compile(
    r"\b(idiots?|morons?|losers?|clowns?|clueless (people|folks|users)|dumb (people|users)|stupid (people|users))\b|"
    r"(白痴|笨蛋|蠢貨|智障|低能|一群.{0,4}(笨|蠢)|那些人都(不懂|很笨|很蠢))", re.I)
# 吐槽訊號（用來數配額；寬鬆）
ROAST_SIGNAL = re.compile(r"(\?\s*you'?re|you always|again\?|你又|你每次|你在挖|挖地道|又三個坑|又.{0,3}坑|吐槽)", re.I)
ROAST_MAX = 2


def parse(path):
    rows = []
    for n, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ">", "|")) or re.fullmatch(r"【靜[^】]*】", line):
            continue
        heads = _HEAD_MARK.match(line)
        role = "ai" if heads and "【AI】" in heads.group(0) else "host"
        body = line[heads.end():].strip() if heads else line
        rows.append({"line": n, "role": role, "sides": [x.strip() for x in body.split("‖")], "raw": line})
    return rows


def lint(rows):
    out, roast = [], 0
    for i, r in enumerate(rows):
        prev_ai = i > 0 and rows[i - 1]["role"] == "ai"
        for side in r["sides"]:
            if r["role"] == "host" and prev_ai and DISMISS.search(side):
                out.append({"line": r["line"], "code": "ROAST_UU", "text": side,
                            "fix": "主持人回 UU 先接住再補正（Close! / 差一點）；否定命題，不否定 UU"})
            if r["role"] == "host" and BELITTLE.search(side) and YOU.search(side):
                out.append({"line": r["line"], "code": "ROAST_UU", "text": side,
                            "fix": "不貶低 UU；改自嘲或荒謬誇張（美式）"})
            if MOCK.search(side):
                out.append({"line": r["line"], "code": "MOCK_OTHERS", "text": side,
                            "fix": "不嘲笑他人或群體；對事不對人，或拿自己開刀"})
        if any(ROAST_SIGNAL.search(s) for s in r["sides"]):
            roast += 1
    if roast > ROAST_MAX:
        out.append({"line": 0, "code": "ROAST_QUOTA", "text": f"吐槽句 {roast} > {ROAST_MAX}", "fix": "刪到 ≤ 2"})
    return out


ENGAGE_MAX_S = 40          # 使用者嫌枯燥的〈子代理〉最長 45 秒；節奏好的教學片多在 29–39 秒
EMPTY_REPLY = re.compile(r"^\W*(ok(ay)?|i see|got it|right|yes|yeah|oh|hmm|嗯|喔|好|懂了|原來如此|對)\W*$", re.I)   # 光附和不算互動


def _secs(side):
    """念這一句約幾秒：英文 2.75 詞／秒、中文 4.5 字／秒。"""
    s = re.sub(r"【[^】]*】", "", side)
    return len(re.findall(r"[A-Za-z0-9']+", s)) / 2.75 + len(re.findall(r"[\u4e00-\u9fff]", s)) / 4.5


def engage(rows):
    """→ [{line, end, secs}]：主持人連講太久的段落。純旁白稿（沒有大 UU）不適用，回 []。"""
    if not any(r["role"] == "ai" for r in rows):
        return []
    out, run = [], []
    for r in rows + [{"role": "ai", "sides": ["end of script"], "line": 0}]:
        if r["role"] == "ai" and not EMPTY_REPLY.match(re.sub(r"【[^】]*】", "", r["sides"][0]).strip()):
            sec = sum(_secs(x["sides"][0]) for x in run)
            if sec > ENGAGE_MAX_S:
                out.append({"line": run[0]["line"], "end": run[-1]["line"], "secs": round(sec)})
            run = []
        else:
            run.append(r)
    return out


def resolve(f):
    """檔案照用；目錄（製作目錄或 vN/）→ design/script.tts.md，缺則 design/script.md。"""
    p = Path(f)
    if not p.is_dir():
        return f
    for rel in ("design/script.tts.md", "design/script.md"):
        if (p / rel).is_file():
            return str(p / rel)
    sys.exit(f"HUMOR_ERROR 製作目錄 {p} 下找不到 design/script.tts.md 或 design/script.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+"); ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    total = 0
    for f in map(resolve, a.files):
        rows = parse(f)
        res = lint(rows)
        for g in engage(rows):   # 只提醒：走 stderr，不進 fails、不改 exit
            print(f"提醒 {f}:{g['line']}–{g['end']} ENGAGE_GAP 主持人連講約 {g['secs']} 秒 → 必要時在概念講完處補一句吐槽或互動（humor-tone EngageLaw）；不能犧牲教學內容", file=sys.stderr)
        total += len(res)
        if a.json:
            print(json.dumps({"file": f, "fails": res}, ensure_ascii=False))
        else:
            for x in res:
                print(f"{f}:{x['line']} {x['code']} 「{x['text']}」→ {x['fix']}")
    print(f"HUMOR_FAIL {total}" if total else "HUMOR_OK")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
