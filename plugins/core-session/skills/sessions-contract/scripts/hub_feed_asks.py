"""首頁與搜尋共用的提問。只解讀 diff 已認定的新行，原話另由送出流程逐字保存。"""
import re
import shlex
from difflib import SequenceMatcher
from pathlib import Path

import hub_feed_page as pg
import hub_feed_rules as ru
import hub_feed_src as src


def answer(item):
    a = item.get("answer")
    return a.strip() if isinstance(a, str) else ""


def question(line):
    return line.lstrip().startswith(("?", "？"))


def _normalized(line):
    # 保留位置，命中後取回底稿的原字與間距。
    start = re.match(r"^\s*(?:[-+*•]|\d+[.)、])?\s*", line).end()
    pos = [i for i, c in enumerate(line) if i >= start and not c.isspace() and c not in "`「」『』“”‘’\"'"]
    return "".join(line[i] for i in pos), pos


def _quote(body, phrase):
    needle = _normalized(phrase)[0]
    if len(needle) < 4:
        return
    for line in body:
        text, pos = _normalized(line)
        start = text.find(needle)
        if start >= 0:
            return line if text == needle else line[pos[start]:pos[start + len(needle) - 1] + 1]


def _paragraph(body, raw, mark_at):
    target = next((i for i in range(mark_at + 1, len(raw)) if raw[i].strip()), None)
    if target is None:
        return []
    # 先依前後文對齊，再取底稿原段。新增或刪除空行不會影響定位。
    base_at = [i for i, line in enumerate(body) if line.strip()]
    raw_at = [i for i in range(1, len(raw)) if raw[i].strip()]
    base = [body[i].rstrip() for i in base_at]
    cur = [raw[i].rstrip() for i in raw_at]
    at = raw_at.index(target)
    for a, b, size in SequenceMatcher(None, base, cur, autojunk=False).get_matching_blocks():
        if b <= at < b + size:
            start = base_at[a + at - b]
            break
    else:
        hits = [i for i in base_at if body[i].rstrip() == cur[at]]
        if len(hits) != 1:
            return []
        start = hits[0]
    end = start + 1
    while end < len(body) and body[end].strip() and not body[end].lstrip().startswith("- **"):
        end += 1
    return body[start:end]


def collect(b, raw, words, positions, item, now):
    body = b[2][2:]
    kept, questions, whole = [], [], False
    for i, word in zip(positions, words):
        if not question(word):
            continue
        phrase = word.strip()[1:].strip()
        if phrase:
            match = _quote(body, phrase)
            lines = [match] if match else []
        else:
            lines = _paragraph(body, raw, i) if any(x.strip() for x in raw[1:i]) else []
        if lines:
            kept.extend(lines)
            questions.append("上面這幾句看不懂。")
        else:
            whole = True
            questions.append(phrase or "這一塊看不懂，請補背景。")
    return dict(head=b[2][0], seg=b[1], kept=body if whole else kept, quotes=kept, questions=questions,
                plain_sig=ru.plain_sig(item), answer_sig=pg.digest(answer(item)), at=ru.iso(now))


def message(words, spec, rec):
    import sv_config
    script = sv_config.xpkg_path("task-update", "scripts/tasklist_io.py") or Path(__file__).resolve().parents[2] / "task-update/scripts/tasklist_io.py"
    cmd = shlex.join(["python3", str(Path(script).resolve()), str(Path(rec["file"]).resolve()), "set", str(rec["id"]), 'answer="…"'])
    quotes = ["看不懂的是：", *spec["quotes"]] if spec["quotes"] else []
    return ["（這一段是提問）", *words, *quotes,
            "請用看不到上下文也能懂的白話說明這是什麼、為什麼、要他決定什麼，不可用代號與術語。請執行 " + cmd]


def active(f, home):
    recs = {r["uid"]: r for r in f.data["recs"]}
    out = {}
    for u, spec in list(home.get("asks", {}).items()):
        if u not in recs:
            if u.split("#")[0] in f.data["cards"]:
                del home["asks"][u]
            continue
        item = recs[u]["item"]
        a = answer(item)
        if pg.digest(a) == spec["answer_sig"]:
            a = ""
        if not a and spec["plain_sig"] != ru.plain_sig(item):
            del home["asks"][u]
            continue
        out[u] = (spec, a)
    return out


def decorate(b, pair, item):
    spec, a = pair
    lines = [spec["head"], "", *spec["kept"]]
    lines.extend("- **您問**：" + q for q in spec["questions"])
    lines.extend(src.readable(["- **回答**：" + a]) if a else ["- **回答**：已轉給這張卡，還沒回。"])
    return [*b[:2], lines, b[3], [ru.plain_sig(item), pg.digest(answer(item))]]
