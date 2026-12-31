#!/usr/bin/env python3
"""motion_board_check — 動態圖解風 motion-board 機械閘（零 LLM）。

用法：motion_board_check.py {design/motion-board.md} [--json]
格式 SSOT＝references/motion-board.template.md；律＝SKILL.md R2–R7、references/motion-grammar.formula.md。
  B1 鏡頭首尾相接、0 起 dur 止、鏡長 3–15 s
  B2 全片視覺事件間隔 ≤ 4 s（4–6 WARN、> 6 FAIL）、首事件 ≤ 1 s（鏡頭起點自動算事件）
  B3 轉場語彙、連續率 ≥ 70%、cut ≤ max(3, ceil(n/10)) 且附 why、fade ≤ 1 且在最後 2 鏡
  B4 concept／hero 必填、concept ≤ 8 英文詞或 ≤ 16 中文字
  B5 運鏡語彙、單一運鏡 ≤ 50%、hold ≤ 20%
  B6 每段恰 1 WOW、WOW 前 0.5 s 無 beats、WOW 鏡末 0.8 s 無 beats
  B7 text_en ≤ 7 詞、text_zh ≤ 12 字、有中無英 FAIL
  B8 region 已定義、區域數 ≥ 段數、最後 3 鏡有 all；鏡的 region 不屬本段也不鄰接 → WARN
     OpeningMapLaw：World 每區 label 必填（地圖上看得到的區名）；第 1 鏡＝地圖定場鏡（region all、act 動詞 map、≤ 8 s），
     第 2 鏡＝進第 1 段的區域開講（in zoom-through／travel、cam dive／push）——開場疊稿紙、只寫 all 不算定場
  B9 number 格式「真值@口徑」
  B10 Figures 每張圖對到存在的鏡
  B11 每段有記憶錨且互不重複
  B12 每鏡 act＝「動詞：具體動態」，動詞在 ACTS 語彙內（概念要動起來演，不准只是運鏡到站看靜態圖）
  B13 ShowTheThingLaw：concept／act／text_en／text_zh 命中 ARTIFACTS 產物名詞（中英）的鏡，specimen 必填「來源：摘錄要點」
      （來源＝repo 相對路徑或「代表性虛構」）；轉換類（act 動詞 ∈ TRANSFORM 或文字含 →／變成／becomes）specimen 須寫 before → after 兩端實物；
      specimen 含疑似金鑰 → FAIL（SecretHygiene）
  B14 SoundLaw：frontmatter bgm 必填且不得 off／none；cam≠hold 的鏡、wow 鏡、有 number 的鏡 sfx 必填；sfx 詞在 SFX 語彙內；
      wow 鏡 sfx 含衝擊類（IMPACT）、number 鏡 sfx 含計數類（TICK）
  B2 例外（PaceLaw）：pace＝filler（旁白空話段、無新名詞）／breath（WOW 後或情緒留白）的鏡，空窗門檻放寬為 6 s WARN／8 s FAIL；
     beats 以 ~ 開頭＝低調事件（緩推、呼吸光、粒子、回顧前一錨），一樣算節拍；filler＋breath 鏡總長 ≤ 15% 片長
對談模式（frontmatter style: dialogue-explainer-style；沒寫＝上面原規則一字不變；律＝dialogue-explainer-style/SKILL.md）：
  Shots 多 scene（room＝客廳鏡，空白／board＝圖解鏡）、who、face、react 四欄；另需 ## Lines（# t0 t1 who use，配音實測時間）
  B4–B7、B9–B14 只查圖解鏡（B6、B11 免查只有全貌地圖或只有客廳的段）；B3 只算圖解→圖解，客廳進出與客廳內換鏡須 cut、不計入上限；
  B8 的地圖定場鏡＝第一個圖解鏡；B1 客廳鏡 1.5–15 s；B2 客廳鏡間隔 > 5 s WARN
  D1 客廳鏡 who／face／react 必填（both 兩人表情都要）、不得有畫面文字／數字／實物／WOW；frontmatter ambience 必填（預設 none；rain 等合成底噪不收，要用填實錄素材 id）
  D2 圖解連續 > 60 s 沒回客廳 WARN；客廳單次 > 35 s、或 > 25 s 超過一次 WARN
  D3 Lines 必填且時間合理；主持人連講 > 20 s WARN
  D4 大 UU 每句有 use（USES 語彙）、同一種連續 3 句 WARN
  D5 印客廳佔比（參考 25–35%，不是配額）；< 15% WARN（舊片 8–14% 的水準）
exit 0＝PASS（可含 WARN）、1＝FAIL、2＝檔案或格式錯。
"""
import argparse
import json
import math
import re
import sys

CAMS = {"push", "pull", "pan", "truck", "dive", "rise", "orbit", "follow", "hold"}
CONT = {"morph", "match", "travel", "zoom-through", "wipe-obj"}
TRANS = CONT | {"cut", "fade"}
CJK = re.compile(r"[㐀-鿿]")
NUMBER = re.compile(r"^[-+]?[\d.,]+\s*(×|x|%|倍)?\s*@\s*\S.*$")
GAP_WARN, GAP_FAIL, FIRST_EVENT = 4.0, 6.0, 1.0
PACE_WARN, PACE_FAIL, PACE_SHARE = 6.0, 8.0, 0.15
PACES = {"", "filler", "breath"}
ACTS = {"rise", "build", "grow", "stack", "fill", "pour", "flow", "compress", "expand", "split", "merge", "morph",
        "draw", "spread", "connect", "scan", "stamp", "flip", "peel", "spin", "orbit", "balance", "lock", "crack",
        "break", "ring", "pulse", "drive", "count", "sort", "swap", "fly", "drift", "breathe", "recap", "map"}
OPEN_MAX = 8.0          # OpeningMapLaw：地圖定場鏡上限秒數（開場前幾秒）
ENTER_IN = {"zoom-through", "travel"}
ENTER_CAM = {"dive", "push"}
# ShowTheThingLaw（B13）：旁白／畫面提到這些「產物」時，畫面必須秀出實物摘錄。品牌名先剝除（Formula OS ≠ 公式這個產物）
BRAND = re.compile(r"Formula\s*OS|公式作業系統|\bFOS\b", re.I)
ARTIFACTS_EN = re.compile(r"\b(transcripts?|meeting (?:notes|minutes)|minutes of|specs?|specifications?|formulas?|formulae|"
                          r"skill files?|SKILL\.md|source code|code|logs?|prompts?|descriptions?|manuals?|name ?tags?|"
                          r"config(?:uration)? files?|scripts?|commands?|api keys?|secrets?)\b", re.I)
ARTIFACTS_ZH = re.compile(r"逐字稿|會議紀錄|會議記錄|會議摘要|規格書|規範|公式|技能檔|程式碼|日誌|提示詞|名牌|說明書|說明文字|"
                          r"講稿|稿紙|設定檔|指令|金鑰|密碼")
TRANSFORM = {"compress", "pour", "morph", "swap", "flip"}
TRANSFORM_TXT = re.compile(r"→|->|變成|轉成|化成|becomes?|turns? into", re.I)
SPECIMEN = re.compile(r"^\s*(\S[^：:]*?)\s*[：:]\s*(\S.*)$")
SECRETISH = re.compile(r"\b(?:sk-[A-Za-z0-9]{12,}|gh[pousr]_[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{12,}|AIza[0-9A-Za-z_-]{20,}|xox[bp]-[\w-]{10,})|acme_key_\w+")
# SoundLaw（B14）：sfx 語彙＝video-soundtrack mix.py KIND_ALIAS 主鍵＋paper（翻紙、疊紙；庫內缺則 unmatched → 曲庫補或 sfx_synth）
SFX = {"whoosh", "swoosh", "swipe", "impact", "hit", "boom", "thud", "drop", "tick", "click", "type", "pop", "riser",
       "swell", "shutter", "chime", "bell", "gong", "switch", "powerup", "powerdown", "flicker", "paper"}
IMPACT = {"impact", "hit", "boom", "thud", "drop", "riser", "swell", "gong"}
TICK = {"tick", "click", "type"}

# 對談圖解風（dialogue-explainer-style）：客廳鏡與兩人對白
DIALOGUE = {"dialogue-explainer-style", "對談圖解風", "對談風", "教學動態風", "教學動態圖解風"}
ROOM_MIN, ROOM_GAP = 1.5, 5.0
BOARD_RUN, ROOM_RUN, ROOM_TURN, HOST_RUN = 60.0, 25.0, 35.0, 20.0
ROOM_REF, ROOM_LOW = (0.25, 0.35), 0.15
SPEAKERS = {"host", "uu"}
USES = {"提問", "追問", "誤解", "抓漏洞", "動手試", "換句話說", "補充", "吐槽"}
FACE = re.compile(r"(host|uu)\s*[:：=]\s*[^\s,，;；]")


class BoardError(Exception):
    pass


def parse(text):
    fm = {}
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end == -1:
            raise BoardError("frontmatter 未關閉")
        for ln in text[4:end].splitlines():
            m = re.match(r"^(\w+):\s*(.*?)\s*(#.*)?$", ln)
            if m:
                fm[m.group(1)] = m.group(2).strip().strip('"')
        text = text[end + 4:]
    secs, cur = {}, None
    for ln in text.splitlines():
        h = re.match(r"^##\s+(\w+)", ln)
        if h:
            cur = h.group(1).lower()
            secs[cur] = []
            continue
        if cur and ln.strip().startswith("|"):
            secs[cur].append([c.strip() for c in ln.strip().strip("|").split("|")])
    tables = {}
    for k, rows in secs.items():
        if len(rows) < 2:
            tables[k] = []
            continue
        head = rows[0]
        tables[k] = [dict(zip(head, r + [""] * (len(head) - len(r)))) for r in rows[2:]]
    for need in ("world", "anchors", "shots"):
        if need not in tables:
            raise BoardError(f"缺 ## {need.capitalize()} 區塊")
    if "dur" not in fm:
        raise BoardError("frontmatter 缺 dur")
    try:
        dur = float(fm["dur"])
        shots = []
        for r in tables["shots"]:
            s = dict(r)
            s["t0"], s["t1"] = float(r["t0"]), float(r["t1"])
            raw = [x for x in re.split(r"[,，\s]+", r.get("beats", "")) if x]
            s["beats"] = [float(x.lstrip("~")) for x in raw]
            s["ambient"] = [float(x.lstrip("~")) for x in raw if x.startswith("~")]
            s["pace"] = r.get("pace", "").strip()
            shots.append(s)
    except (KeyError, ValueError) as e:
        raise BoardError(f"Shots 數值欄解析失敗：{e}")
    if not shots:
        raise BoardError("Shots 無資料列")
    return fm, dur, tables, shots


def _res(fails, warns):
    return {"pass": not fails, "fail": fails, "warn": warns}


def b1(shots, dur):
    f = []
    if abs(shots[0]["t0"]) > 0.05:
        f.append(f"第 1 鏡不從 0 起（{shots[0]['t0']}）")
    for a, b in zip(shots, shots[1:]):
        if abs(b["t0"] - a["t1"]) > 0.05:
            f.append(f"鏡 {a['#']}→{b['#']} 不相接（{a['t1']}≠{b['t0']}）")
    if abs(shots[-1]["t1"] - dur) > 0.5:
        f.append(f"末鏡止於 {shots[-1]['t1']}≠dur {dur}")
    for s in shots:
        ln = s["t1"] - s["t0"]
        lo = ROOM_MIN if s.get("room") else 3
        if not lo <= ln <= 15:
            f.append(f"鏡 {s['#']} 長 {ln:.1f}s 不在 {lo}–15")
    return _res(f, [])


def b2(shots, dur):
    f, w = [], []
    ev = []
    for s in shots:
        ev.append(s["t0"])
        for t in s["beats"]:
            if not s["t0"] <= t <= s["t1"]:
                f.append(f"鏡 {s['#']} beat {t} 超出鏡頭範圍")
            ev.append(t)
    ev = sorted(set(ev))
    first = next((t for t in ev if t > 0.0), None)
    if not shots[0]["beats"] or min(shots[0]["beats"]) > FIRST_EVENT:
        f.append(f"首個視覺事件晚於 {FIRST_EVENT}s（{first}）")
    for s in shots:
        if s["pace"] not in PACES:
            f.append(f"鏡 {s['#']} pace「{s['pace']}」不在 filler／breath")
    slack = sum(s["t1"] - s["t0"] for s in shots if s["pace"])
    if slack > PACE_SHARE * dur:
        f.append(f"filler＋breath 鏡共 {slack:.1f}s > 片長 {PACE_SHARE:.0%}")

    def paced(t):
        return any(s["pace"] and s["t0"] <= t < s["t1"] for s in shots)

    def in_room(t):
        return any(s.get("room") and s["t0"] <= t < s["t1"] for s in shots)
    pts = ev + [dur]
    for a, b in zip(pts, pts[1:]):
        g = b - a
        gw, gf = (PACE_WARN, PACE_FAIL) if paced(a) else (ROOM_GAP if in_room(a) else GAP_WARN, GAP_FAIL)
        if g > gf:
            f.append(f"{a:.1f}–{b:.1f}s 空窗 {g:.1f}s")
        elif g > gw:
            w.append(f"{a:.1f}–{b:.1f}s 間隔 {g:.1f}s")
    return _res(f, w)


def b3(shots):
    f = []
    n = len(shots)
    rest = shots[1:]
    for s in shots:
        t = s.get("in", "")
        if s is shots[0]:
            if t not in ("open", ""):
                f.append(f"第 1 鏡 in 應為 open（{t}）")
            continue
        if t not in TRANS:
            f.append(f"鏡 {s['#']} 轉場 {t!r} 不在語彙")
    if rest:
        cont = sum(1 for s in rest if s.get("in") in CONT) / len(rest)
        if cont < 0.70:
            f.append(f"連續轉場率 {cont:.0%} < 70%")
    cuts = [s for s in rest if s.get("in") == "cut"]
    cap = max(3, math.ceil(n / 10))
    if len(cuts) > cap:
        f.append(f"cut {len(cuts)} > {cap}")
    f += [f"鏡 {s['#']} cut 缺 why" for s in cuts if not s.get("why")]
    fades = [s for s in rest if s.get("in") == "fade"]
    if len(fades) > 1:
        f.append(f"fade {len(fades)} > 1")
    f += [f"鏡 {s['#']} fade 不在最後 2 鏡" for s in fades if s not in shots[-2:]]
    return _res(f, [])


def b4(shots):
    f = []
    for s in shots:
        c, h = s.get("concept", ""), s.get("hero", "")
        if not c or not h:
            f.append(f"鏡 {s['#']} 缺 concept／hero")
            continue
        too = len(CJK.findall(c)) > 16 if CJK.search(c) else len(c.split()) > 8
        if too:
            f.append(f"鏡 {s['#']} concept 太長（一鏡一概念）")
    return _res(f, [])


def b5(shots):
    f = []
    cams = [s.get("cam", "") for s in shots]
    f += [f"鏡 {s['#']} 運鏡 {s.get('cam')!r} 不在語彙" for s in shots if s.get("cam") not in CAMS]
    n = len(cams)
    for c in set(cams):
        share = cams.count(c) / n
        if n >= 4 and share > 0.5:
            f.append(f"運鏡 {c} 佔 {share:.0%} > 50%")
    if cams.count("hold") / n > 0.2:
        f.append(f"hold 佔 {cams.count('hold') / n:.0%} > 20%")
    return _res(f, [])


def b6(shots, around=None):
    f = []
    segs = {}
    for s in shots:
        segs.setdefault(s.get("seg", ""), []).append(s)
    for seg, ss in segs.items():
        wows = [s for s in ss if s.get("wow", "").lower() in ("y", "yes", "✓")]
        if len(wows) != 1:
            f.append(f"段 {seg} WOW {len(wows)} 個（須恰 1）")
        for s in wows:
            prior = [t for x in around or shots for t in x["beats"] if s["t0"] - 0.5 <= t < s["t0"]]
            if prior:
                f.append(f"鏡 {s['#']} WOW 前 0.5s 不靜（{prior}）")
            tail = [t for t in s["beats"] if t > s["t1"] - 0.8]
            if tail:
                f.append(f"鏡 {s['#']} WOW 後停不足 0.8s（{tail}）")
    return _res(f, [])


def b7(shots):
    f = []
    for s in shots:
        en, zh = s.get("text_en", ""), s.get("text_zh", "")
        if zh and not en:
            f.append(f"鏡 {s['#']} 有中無英（英主中輔）")
        if en and len(en.split()) > 7:
            f.append(f"鏡 {s['#']} text_en {len(en.split())} 詞 > 7")
        if zh and len(re.sub(r"\s", "", zh)) > 12:
            f.append(f"鏡 {s['#']} text_zh > 12 字")
    return _res(f, [])


def _opening(world, shots):
    """OpeningMapLaw：World label 必填；第 1 鏡＝地圖定場（all＋map、≤ OPEN_MAX）；第 2 鏡穿進第 1 段區域。"""
    f = []
    nolabel = [k for k, v in world.items() if not v.get("label", "").strip()]
    if nolabel:
        f.append(f"World 區域缺 label（地圖上看得到的區名）：{','.join(nolabel)}")
    s1 = shots[0]
    v1 = _verb(s1)
    if s1.get("region") != "all" or v1 != "map":
        f.append(f"第 1 鏡不是地圖定場鏡（須 region all＋act「map：全貌地圖畫出、各區標名亮起」；現為 {s1.get('region')}／{v1 or '缺 act'}）")
    elif s1["t1"] - s1["t0"] > OPEN_MAX:
        f.append(f"地圖定場鏡 {s1['t1'] - s1['t0']:.1f}s > {OPEN_MAX:.0f}s（開場前幾秒就要切進第 1 區）")
    if len(shots) > 1:
        s2 = shots[1]
        first_regions = {k for k, v in world.items() if v.get("seg") == shots[0].get("seg")}
        if s2.get("region") not in first_regions or s2.get("in") not in ENTER_IN or s2.get("cam") not in ENTER_CAM:
            f.append("第 2 鏡須從全貌地圖進第 1 段的區域開講（region＝第 1 段區域、in zoom-through／travel、cam dive／push）")
    return f


def b8(tables, shots):
    f, w = [], []
    world = {r.get("region", ""): r for r in tables["world"] if r.get("region")}
    nseg = len({s.get("seg") for s in shots})
    if len(world) < nseg:
        f.append(f"區域 {len(world)} < 段數 {nseg}")
    for s in shots:
        r = s.get("region", "")
        if r != "all" and r not in world:
            f.append(f"鏡 {s['#']} region {r!r} 未定義")
        elif r != "all":
            own = world[r].get("seg", "")
            adj = {x.strip() for x in re.split(r"[,，]", world[r].get("adj", "")) if x.strip()}
            seg_regions = {k for k, v in world.items() if v.get("seg") == s.get("seg")}
            if own != s.get("seg") and not (adj & seg_regions):
                w.append(f"鏡 {s['#']} 在段 {s.get('seg')} 卻用區域 {r}（非本段、非鄰區）")
    f += _opening(world, shots)
    if not any(s.get("region") == "all" for s in shots[-3:]):
        f.append("最後 3 鏡無拉遠全圖（region all）")
    return _res(f, w)


def b9(shots):
    return _res([f"鏡 {s['#']} number {s['number']!r} 須為「真值@口徑」" for s in shots
                 if s.get("number") and not NUMBER.match(s["number"])], [])


def b10(tables, shots):
    ids = {s.get("#") for s in shots}
    return _res([f"圖 {r.get('fig')} 對到不存在的鏡 {r.get('shot')!r}" for r in tables.get("figures", [])
                 if r.get("shot") not in ids], [])


def b11(tables, shots):
    f = []
    anchors = {r.get("seg", ""): r.get("anchor", "") for r in tables["anchors"]}
    for seg in sorted({s.get("seg", "") for s in shots}):
        if not anchors.get(seg):
            f.append(f"段 {seg} 缺記憶錨")
    vals = [v for v in anchors.values() if v]
    if len(vals) != len(set(vals)):
        f.append("記憶錨重複")
    return _res(f, [])


def _verb(s):
    m = re.match(r"^([a-z-]+)\s*[：:]\s*\S", s.get("act", "").strip())
    return m.group(1) if m else ""


def b12(shots):
    f = []
    for s in shots:
        act = s.get("act", "").strip()
        m = re.match(r"^([a-z-]+)\s*[：:]\s*(\S.*)$", act)
        if not m:
            f.append(f"鏡 {s['#']} 缺 act（動詞：具體動態）")
        elif m.group(1) not in ACTS:
            f.append(f"鏡 {s['#']} act 動詞「{m.group(1)}」不在語彙內")
        elif s["pace"] == "" and m.group(1) in {"drift", "breathe"}:
            f.append(f"鏡 {s['#']} 非 filler／breath 鏡不能只用 {m.group(1)}（概念要動起來演）")
    return _res(f, [])


def _artifact_hits(s):
    txt = BRAND.sub(" ", " ".join(s.get(k, "") for k in ("concept", "act", "text_en", "text_zh")))
    return sorted({m.group(0).lower() for m in ARTIFACTS_EN.finditer(txt)} | set(ARTIFACTS_ZH.findall(txt)))


def b13(shots):
    f = []
    for s in shots:
        spec = s.get("specimen", "").strip()
        if spec and SECRETISH.search(spec):
            f.append(f"鏡 {s['#']} specimen 疑似含金鑰（SecretHygiene：改遮罩假值）")
        hits = _artifact_hits(s)
        if not hits:
            continue
        m = SPECIMEN.match(spec)
        if not m:
            f.append(f"鏡 {s['#']} 提到產物「{'、'.join(hits)}」卻無 specimen（「來源：摘錄要點」，畫面要秀出它實際長什麼樣）")
            continue
        src, body = m.group(1), m.group(2)
        if not ("/" in src or "." in src or "代表性" in src or src.lower().startswith("representative")):
            f.append(f"鏡 {s['#']} specimen 來源「{src}」須為 repo 相對路徑或「代表性虛構」")
        transform = _verb(s) in TRANSFORM or TRANSFORM_TXT.search(s.get("concept", "") + s.get("act", ""))
        if transform:
            parts = re.split(r"\s*(?:→|->)\s*", body, maxsplit=1)
            if len(parts) < 2 or not parts[0].strip() or not parts[1].strip():
                f.append(f"鏡 {s['#']} 轉換類鏡 specimen 須寫「before 實物 → after 實物」兩端")
    return _res(f, [])


def b14(fm, shots):
    f = []
    bgm = fm.get("bgm", "").strip()
    if not bgm or bgm.lower() in ("off", "none", "no", "-", "無"):
        f.append("frontmatter bgm 缺或為 off（講解片必有背景音樂墊底，樣片也不免）")
    for s in shots:
        raw = s.get("sfx", "").strip()
        kinds = [x.split("@")[0].strip().lower() for x in re.split(r"[,，、\s]+", raw) if x.strip()]
        wow = s.get("wow", "").lower() in ("y", "yes", "✓")
        need = s.get("cam") != "hold" or wow or bool(s.get("number"))
        if need and not kinds:
            f.append(f"鏡 {s['#']} 缺 sfx（運鏡／轉場／演出要有對應音效）")
            continue
        bad = [k for k in kinds if k not in SFX]
        if bad:
            f.append(f"鏡 {s['#']} sfx「{'、'.join(bad)}」不在語彙內")
        if wow and kinds and not set(kinds) & IMPACT:
            f.append(f"鏡 {s['#']} WOW 鏡 sfx 須含衝擊類（{'/'.join(sorted(IMPACT))}）")
        if s.get("number") and kinds and not set(kinds) & TICK:
            f.append(f"鏡 {s['#']} 有數字的鏡 sfx 須含計數類（{'/'.join(sorted(TICK))}）")
    return _res(f, [])


def is_dialogue(fm):
    return re.split(r"[（(\s]", fm.get("style", ""))[0] in DIALOGUE


def _runs(shots):
    """相鄰同場景的鏡併成一次停留：[(是否客廳, [鏡…])…]。"""
    out = []
    for s in shots:
        if out and out[-1][0] == s["room"]:
            out[-1][1].append(s)
        else:
            out.append((s["room"], [s]))
    return out


def b3_dialogue(shots, board):
    """連續轉場只算圖解→圖解；牽涉客廳的切換一律直接切，不計入硬切上限。"""
    f, inner = [], []
    if shots[0].get("in", "") not in ("open", ""):
        f.append(f"第 1 鏡 in 應為 open（{shots[0].get('in')}）")
    for a, s in zip(shots, shots[1:]):
        t = s.get("in", "")
        if a["room"] or s["room"]:
            if t != "cut":
                f.append(f"鏡 {s['#']} 客廳進出／客廳內換鏡須直接切 cut（{t or '空白'}）")
        elif t not in TRANS:
            f.append(f"鏡 {s['#']} 轉場 {t!r} 不在語彙")
        else:
            inner.append(s)
    if inner:
        cont = sum(1 for s in inner if s["in"] in CONT) / len(inner)
        if cont < 0.70:
            f.append(f"圖解內部連續轉場率 {cont:.0%} < 70%")
    cuts = [s for s in inner if s["in"] == "cut"]
    cap = max(3, math.ceil(len(board) / 10))
    if len(cuts) > cap:
        f.append(f"圖解內部 cut {len(cuts)} > {cap}")
    f += [f"鏡 {s['#']} cut 缺 why" for s in cuts if not s.get("why")]
    fades = [s for s in inner if s["in"] == "fade"]
    if len(fades) > 1:
        f.append(f"fade {len(fades)} > 1")
    f += [f"鏡 {s['#']} fade 不在最後 2 鏡" for s in fades if s not in shots[-2:]]
    return _res(f, [])


def b8_dialogue(tables, shots, board, core):
    """區域規則照 b8；地圖定場鏡＝第一個圖解鏡，下一個圖解鏡進它自己那段的區域（中間隔著客廳時 in 為 cut）。"""
    f, w = [], []
    world = {r.get("region", ""): r for r in tables["world"] if r.get("region")}
    nolabel = [k for k, v in world.items() if not v.get("label", "").strip()]
    if nolabel:
        f.append(f"World 區域缺 label（地圖上看得到的區名）：{','.join(nolabel)}")
    nseg = len({s.get("seg") for s in core})
    if len(world) < nseg:
        f.append(f"區域 {len(world)} < 圖解段數 {nseg}")

    def regions(seg):
        return {k for k, v in world.items() if v.get("seg") == seg}
    for s in board:
        r = s.get("region", "")
        if r == "all":
            continue
        if r not in world:
            f.append(f"鏡 {s['#']} region {r!r} 未定義")
            continue
        adj = {x.strip() for x in re.split(r"[,，]", world[r].get("adj", "")) if x.strip()}
        if world[r].get("seg", "") != s.get("seg") and not (adj & regions(s.get("seg"))):
            w.append(f"鏡 {s['#']} 在段 {s.get('seg')} 卻用區域 {r}（非本段、非鄰區）")
    s1 = board[0]
    if s1.get("region") != "all" or _verb(s1) != "map":
        f.append(f"第一個圖解鏡 {s1['#']} 不是地圖定場鏡（須 region all＋act「map：全貌地圖畫出、各區標名亮起」）")
    elif s1["t1"] - s1["t0"] > OPEN_MAX:
        f.append(f"地圖定場鏡 {s1['t1'] - s1['t0']:.1f}s > {OPEN_MAX:.0f}s")
    if len(board) > 1:
        s2 = board[1]
        direct = shots.index(s2) == shots.index(s1) + 1
        if (s2.get("region") not in regions(s2.get("seg")) or s2.get("cam") not in ENTER_CAM
                or (direct and s2.get("in") not in ENTER_IN)):
            f.append(f"地圖後的圖解鏡 {s2['#']} 須進該段自己的區域（cam dive／push；緊接地圖時 in zoom-through／travel）")
    if not any(s.get("region") == "all" for s in board[-3:]):
        f.append("最後 3 個圖解鏡無拉遠全圖（region all）")
    return _res(f, w)


def d1(fm, rooms):
    f = []
    if rooms and fm.get("ambience", "").lower() in ("", "-", "rain", "noise"):
        f.append("frontmatter ambience 缺或為合成底噪（預設 none；要環境音填實錄素材 id）")
    for s in rooms:
        who = s.get("who", "").strip().lower()
        if who not in SPEAKERS | {"both"}:
            f.append(f"鏡 {s['#']} 客廳鏡 who「{who}」須為 host／uu／both（誰的鏡頭）")
            continue
        need = SPEAKERS if who == "both" else {who}
        lack = need - set(FACE.findall(s.get("face", "").lower()))
        if lack:
            f.append(f"鏡 {s['#']} 客廳鏡 face 缺 {'、'.join(sorted(lack))} 的表情（寫 host:苦笑,uu:發問臉；聽的人也要有反應）")
        if not s.get("react", "").strip():
            f.append(f"鏡 {s['#']} 客廳鏡缺 react（對什麼反應）")
        extra = [k for k in ("text_en", "text_zh", "number", "specimen", "wow") if s.get(k, "").strip()]
        if extra:
            f.append(f"鏡 {s['#']} 客廳不放圖或字卡（{'、'.join(extra)} 移到圖解鏡）")
    return _res(f, [])


def d2(shots):
    w, longs = [], []
    for room, ss in _runs(shots):
        a, b = ss[0]["t0"], ss[-1]["t1"]
        n = b - a
        if not room and n > BOARD_RUN:
            w.append(f"{a:.1f}–{b:.1f}s 圖解連續 {n:.1f}s > {BOARD_RUN:.0f}s 沒回客廳")
        elif room and n > ROOM_TURN:
            w.append(f"{a:.1f}–{b:.1f}s 客廳單次 {n:.1f}s > {ROOM_TURN:.0f}s")
        elif room and n > ROOM_RUN:
            longs.append(f"{a:.1f}–{b:.1f}s")
    if len(longs) > 1:
        w.append(f"客廳單次 > {ROOM_RUN:.0f}s 有 {len(longs)} 次（只留給全片轉折）：{'、'.join(longs)}")
    return _res([], w)


def _lines(tables):
    out = []
    for r in tables.get("lines", []):
        try:
            out.append(dict(r, t0=float(r["t0"]), t1=float(r["t1"]), who=r.get("who", "").strip().lower()))
        except (KeyError, ValueError) as e:
            raise BoardError(f"Lines 數值欄解析失敗：{e}")
    return out


def d3(lines, dur):
    f, w = [], []
    if not lines:
        return _res(["缺 ## Lines（# t0 t1 who use；配音實測時間軸）"], [])
    for a, b in zip(lines, lines[1:]):
        if b["t0"] < a["t0"]:
            f.append(f"句 {b.get('#')} 時間倒退")
    for x in lines:
        if x["who"] not in SPEAKERS:
            f.append(f"句 {x.get('#')} who「{x['who']}」須為 host／uu")
        if not 0 <= x["t0"] < x["t1"] <= dur + 0.05:
            f.append(f"句 {x.get('#')} 時間 {x['t0']}–{x['t1']} 不合理")
    start = end = None
    for x in lines + [{"who": "", "t0": dur, "t1": dur}]:
        if x["who"] == "host":
            start, end = (x["t0"] if start is None else start), x["t1"]
        elif start is not None:
            if end - start > HOST_RUN:
                w.append(f"{start:.1f}–{end:.1f}s 主持人連講 {end - start:.1f}s > {HOST_RUN:.0f}s")
            start = None
    return _res(f, w)


def d4(lines):
    w, last, n = [], "", 0
    for x in (x for x in lines if x["who"] == "uu"):
        use = x.get("use", "").strip()
        if use not in USES:
            w.append(f"句 {x.get('#')} 大 UU 作用「{use}」不在 {'/'.join(sorted(USES))}")
        n = n + 1 if use and use == last else 1
        last = use
        if n == 3:
            w.append(f"句 {x.get('#')} 大 UU 連續 3 句都是「{use}」")
    return _res([], w)


def d5(shots, lines):
    """佔比只算有對白的範圍：最後一句之後才開始的鏡（片尾、附錄卡）不進分母。"""
    end = max((x["t1"] for x in lines), default=shots[-1]["t1"])
    ss = [s for s in shots if s["t0"] < end]
    total = sum(s["t1"] - s["t0"] for s in ss)
    share = sum(s["t1"] - s["t0"] for s in ss if s["room"]) / total if total else 0.0
    res = _res([], [f"客廳 {share:.0%} < {ROOM_LOW:.0%}：已是舊片 8–14% 的水準，對談感靠不住；加短互動，不刪圖解"]
               if share < ROOM_LOW else [])
    res["note"] = f"客廳佔比 {share:.0%}（參考 {ROOM_REF[0]:.0%}–{ROOM_REF[1]:.0%}，由內容決定）"
    return res


def check_dialogue(fm, dur, tables, shots):
    for s in shots:
        scene = s.get("scene", "").strip().lower()
        if scene not in ("", "board", "room"):
            raise BoardError(f"鏡 {s.get('#')} scene「{scene}」須為 room／board")
        s["room"] = scene == "room"
    rooms, board = [s for s in shots if s["room"]], [s for s in shots if not s["room"]]
    if not board:
        raise BoardError("沒有圖解鏡")
    mapped = {s.get("seg") for s in board if s.get("region") != "all"}   # 只有全貌地圖或只有客廳的段：免 WOW、記憶錨
    core = [s for s in board if s.get("seg") in mapped]
    lines = _lines(tables)
    return {"B1": b1(shots, dur), "B2": b2(shots, dur), "B3": b3_dialogue(shots, board), "B4": b4(board), "B5": b5(board),
            "B6": b6(core, shots), "B7": b7(board), "B8": b8_dialogue(tables, shots, board, core), "B9": b9(board),
            "B10": b10(tables, board), "B11": b11(tables, core), "B12": b12(board), "B13": b13(board), "B14": b14(fm, board),
            "D1": d1(fm, rooms), "D2": d2(shots), "D3": d3(lines, dur), "D4": d4(lines), "D5": d5(shots, lines)}


def check(text):
    fm, dur, tables, shots = parse(text)
    if is_dialogue(fm):
        return check_dialogue(fm, dur, tables, shots)
    return {"B1": b1(shots, dur), "B2": b2(shots, dur), "B3": b3(shots), "B4": b4(shots), "B5": b5(shots),
            "B6": b6(shots), "B7": b7(shots), "B8": b8(tables, shots), "B9": b9(shots),
            "B10": b10(tables, shots), "B11": b11(tables, shots), "B12": b12(shots), "B13": b13(shots),
            "B14": b14(fm, shots)}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="motion_board_check.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        with open(a.board, encoding="utf-8") as fh:
            res = check(fh.read())
    except (OSError, BoardError) as e:
        print(f"ERROR {e}")
        return 2
    ok = all(v["pass"] for v in res.values())
    if a.json:
        print(json.dumps({"pass": ok, "checks": res}, ensure_ascii=False))
    else:
        for k in sorted(res, key=lambda x: (x[0], int(x[1:]))):
            v = res[k]
            print(f"{k} {'PASS' if v['pass'] else 'FAIL'} {'；'.join(v['fail']) or v.get('note', 'ok')}"
                  + (f"（WARN：{'；'.join(v['warn'])}）" if v["warn"] else ""))
        print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
