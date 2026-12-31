#!/usr/bin/env python3
"""card_rank 的純文字／精力解析層（I45 SizeLaw 由 card_rank.py 拆出）：
精力字串解析、yaml 行級重排／標記寫入、預算報表。card_rank.py 以 from-import 重新匯出，舊名不變。"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import session_views as sv  # noqa: E402

# ---------------------------------------------------------------- 精力預算（EnergyBudget）

ENERGY_KINDS = ("深", "淺")
ENERGY_RE = re.compile(r"^\s*(深|淺)\s*(\d+(?:\.\d+)?)\s*h?\s*(?:(?:→|->)\s*(\d+(?:\.\d+)?)\s*h?)?\s*$")
CAP_KEY = "_energy"


def parse_energy(v):
    """'深 6h' ｜ '深 6h → 8h'（→ 後＝做完回填的實際耗時）→ (類型, 估時, 實際|None)；格式不符 → None"""
    m = ENERGY_RE.match(str(v or ""))
    return (m.group(1), float(m.group(2)), float(m.group(3)) if m.group(3) else None) if m else None


def parse_capacity(v):
    """_energy 映射 {深: 10h, 淺: 6h} 或 CLI '深=10,淺=6' → {類型: 時數}；缺／不符 → {}"""
    items = v.items() if isinstance(v, dict) else (x.split("=", 1) for x in str(v or "").split(",") if "=" in x)
    out = {}
    for k, x in items:
        m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*h?\s*$", str(x))
        if str(k).strip() in ENERGY_KINDS and m:
            out[str(k).strip()] = float(m.group(1))
    return out


def _h(x):
    return ("%g" % x) + "h"


def capacity_text(text, cap):
    """檔頂 _energy 區塊（行級）：既有 → 換掉；無 → 插在第一個正式 repo 鍵之前"""
    lines = text.split("\n")
    new = ["%s:" % CAP_KEY] + ["    %s: %s" % (k, _h(cap[k])) for k in ENERGY_KINDS if k in cap]
    top = [i for i, l in enumerate(lines) if l and not l.startswith((" ", "#"))]
    cur = next((i for i in top if lines[i].split(":")[0].strip() == CAP_KEY), None)
    if cur is not None:
        end = next((i for i in top if i > cur), len(lines))
        while end > cur + 1 and (not lines[end - 1].strip() or lines[end - 1].startswith("#")):
            end -= 1
        lines[cur:end] = new
    else:
        pos = next((i for i in top if not lines[i].startswith("_")), len(lines))
        while pos > 0 and lines[pos - 1].startswith("#"):  # 區段註解（# Personal Cards）跟著 repo 走
            pos -= 1
        lines[pos:pos] = new + [""]
    out = "\n".join(lines)
    a, b = sv.yaml.safe_load(text) or {}, sv.yaml.safe_load(out) or {}
    a.pop(CAP_KEY, None), b.pop(CAP_KEY, None)
    if a != b:
        raise sv.CardsError("精力容量寫入驗證失敗")
    return out


# ---------------------------------------------------------------- yaml 重排（行級，保留註解／縮排／卡間空行）

def reorder_text(text, repo, new_order):
    lines = text.split("\n")
    loc = sv.find_repo(lines, repo)
    if loc is None:
        raise sv.CardsError("查無 repo：%s" % repo)
    blocks = sv.card_blocks(lines, *loc)
    heads = sorted(blocks, key=lambda c: blocks[c][0])
    if sorted(heads) != sorted(new_order):
        raise sv.CardsError("%s 卡集合不一致" % repo)
    out = lines[:blocks[heads[0]][0]]
    prev_end = None
    for slot, old in enumerate(heads):
        s, e = blocks[old]
        if prev_end is not None:
            out += lines[prev_end:s]  # 卡間空行／註解留在原槽位
        ns, ne = blocks[new_order[slot]]
        out += lines[ns:ne]
        prev_end = e
    out += lines[prev_end:]
    new = "\n".join(out)
    a, b = sv.yaml.safe_load(text) or {}, sv.yaml.safe_load(new) or {}
    if a != b or [str(c) for c in (b.get(repo) or {})] != new_order:
        raise sv.CardsError("重排驗證失敗：%s 內容或順序不符" % repo)
    return new


def tag_text(text, repo, card, edits):
    """StatusTag 寫入（行級，保留註解／縮排）：卡內 field 區塊中值＝原字的行 → 換成建議字；驗證只改了尾綴"""
    lines = text.split("\n")
    loc = sv.find_repo(lines, repo)
    blocks = sv.card_blocks(lines, *loc) if loc else {}
    if card not in blocks:
        raise sv.CardsError("查無卡：%s/%s" % (repo, card))
    want = {(f, old): new for f, old, new in edits}
    for field, fs, fe in sv.field_blocks(lines, *blocks[card]):
        for i in range(fs, fe):
            m = re.match(r"^(\s*(?:-\s+|[^\s#\-][^:]*:\s+))([^#'\"]*?)(\s+#.*)?$", lines[i])
            if m and (field, m.group(2).strip()) in want:
                lines[i] = m.group(1) + want[(field, m.group(2).strip())] + (m.group(3) or "")
    new = "\n".join(lines)
    a, b = sv.yaml.safe_load(text) or {}, sv.yaml.safe_load(new) or {}
    ca, cb = a[repo].pop(card), b[repo].pop(card)
    same = all(sv.card_field_values(ca, f) == sv.card_field_values(cb, f) for f in set(ca) | set(cb))
    if a != b or not same or set(ca) != set(cb):
        raise sv.CardsError("標記驗證失敗：%s/%s 內容不符" % (repo, card))
    return new


def report_budget(bd, energy_set=None):
    print("\n## 精力預算（本週）")
    if bd["cap"]:
        print("容量（%s）：" % bd.get("src", "使用者設定") + "、".join("%s %s／已排 %s" % (k, _h(bd["cap"][k]), _h(bd["used"].get(k, 0))) for k in ENERGY_KINDS if k in bd["cap"]))
    else:
        print("⟪精力容量未設⟫ 待精力帳本實測（260101-demo-bbd77d 回填中心槽 measured-capacity.json）；不向使用者要時數，暫不切「本週不排」")
    if bd["rows"]:
        print("| repo | 卡 | 類型 | 估時 | 判定 |\n|---|---|---|---|---|")
        for repo, c, kind, est, v in bd["rows"]:
            print("| %s | %s | %s | %s | %s |" % (repo, c, kind, _h(est), v))
    for repo, c, raw in bd["bad"]:
        print("- 格式不符（應為「深 6h」）：%s/%s → %s" % (repo, c, raw))
    if bd["todo"]:
        print("待估精力 %d 張（進行中卡缺 Energy）：AI 依 task 內容估類型＋時數，逕以 --energy \"repo/卡=深 6h\" 隨 --apply 寫入（不列給使用者確認；帳本實測後校正）" % len(bd["todo"]))
        print("- " + "、".join("%s/%s" % rc for rc in bd["todo"]))
    for repo, c, val in energy_set or ():
        print("- 將寫入 Energy：%s/%s → %s" % (repo, c, val))


def revert_order_text(cur, snap_text):
    """OrderOnlyRevert（261028 使用者：撤銷不得連帶回退排序後的卡片／欄位異動）：
    各 repo 卡序還原成快照序；快照後新增的卡跟在它目前的前一張之後（無前一張 → 排最前）；快照有、現已刪的卡略過。
    欄位、補標、Energy、_energy、註解一律取現檔。"""
    old, now = sv.yaml.safe_load(snap_text) or {}, sv.yaml.safe_load(cur) or {}
    if not isinstance(old, dict) or not isinstance(now, dict):
        raise sv.CardsError("快照或現檔不是卡片 yaml")
    text = cur
    for repo, cards in now.items():
        if str(repo).startswith("_") or not isinstance(cards, dict) or not isinstance(old.get(repo), dict):
            continue
        names = [str(c) for c in cards]
        want = [c for c in (str(x) for x in old[repo]) if c in names]
        for i, c in enumerate(names):
            if c in want:
                continue
            prev = next((x for x in reversed(names[:i]) if x in want), None)
            want.insert(want.index(prev) + 1 if prev else 0, c)
        if want != names:
            text = reorder_text(text, repo, want)
    return text
