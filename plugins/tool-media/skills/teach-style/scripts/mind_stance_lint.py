#!/usr/bin/env python3
"""mind_stance_lint.py — MindStanceLaw＋PrivacySafetyLaw 講稿 lint（i156 B1／B2）。

SSOT＝teach-style/references/mind-stance.formula.md。個資類別與本人框架清單只放 creator-profile
（`privacy_never_mention`、`own_frameworks` yaml 區塊），本檔只放機制、不寫任何個資。

  python3 mind_stance_lint.py {script.md|製作目錄|vN} [...] [--channel mind-science] [--profile P] [--json]
檢查（frontmatter 之後逐行；script.md 的「／」換行記號先去掉）：
  STANCE_NEG    （心靈科學頻道／頻道不明）否定總結句：未經科學驗證、不是科學定律、傳統理論的語言、僅供參考、不準啦……＝FAIL
                詞表＝內建影片口吻詞＋fate-analysis bias-lexicon B12（KC 內有就併入，FOS 版缺檔只用內建）
  PRIVACY_{id}  creator-profile privacy_never_mention：kind=safety（住處地名、財物價格、購物明細…）＝FAIL；
                kind=never 講稿＝WARN（故事片劇情可虛構，確認沒說成本人真實經歷）、publish/＝FAIL；kind=allow 不查
  OWN_INSIGHT   own_frameworks 首次出現在台詞，前後 3 句內沒有「我的體悟／詮釋／對我有用」類句＝WARN
  NO_INVITE     台詞有「不能保證對你有用」類句，全片卻沒有「願意的話你也可以試」類邀請句＝WARN
有 FAIL → exit 1，末行 STANCE_FAIL n；否則 STANCE_OK（warn m）。
"""
import argparse, json, os, re, sys
from pathlib import Path

import yaml

# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


HERE = Path(__file__).resolve().parent
LEXICON = HERE.parents[1] / "fate-analysis/references/bias-lexicon.yaml"
_UL = os.environ.get("SESSION_VIEWS_AI_CORE") or os.environ.get("AI_CORE_USER_DIR")
PROFILE = _aic_cfg("creator-profile.md", _UL or None, user=True)
MIND = {"mind-science", ""}

STANCE_BAN = [
    r"不是科學驗證過", r"(沒有|未|沒)(經過?)?科學的?驗證", r"(不能|無法|不可能)被?科學(驗證|證明|證實)",
    r"不是科學的?定律", r"傳統理論的語言", r"只是傳統的?(說法|理論|信仰)", r"僅供(參考|娛樂)", r"不準啦", r"都不準",
    r"信不信由你", r"偽科學", r"not (been )?scientifically (proven|verified|validated|tested)",
    r"not an? scientifically (proven|verified|validated)", r"(isn'?t|is not|not) (backed|supported|proven) by science",
    r"pseudo-?science", r"for entertainment (purposes )?only", r"just (an? )?(old )?superstition", r"grain of salt",
]
INSIGHT = re.compile(
    r"我(自己)?的(體悟|詮釋|感想|看法|理解|體會|實證|心得)|我自己(的)?(體悟|悟出|整理|歸納|摸索)|對我(來說)?有用|"
    r"my own|my (insight|take|interpretation|understanding|experience)|in my experience|"
    r"I('ve| have)? (found|learned|come to)|worked for me", re.I)
INVITE = re.compile(r"只要你願意|你(應該)?也(能|可以|做得到)|我們都是人類|if you'?re willing|you can (do it )?too|so can you|we'?re all human", re.I)
NOT_SAY = re.compile(r"^-\s*(不講|不提|不說|禁)[：:]")          # 製作端「不講」清單本身不算洩漏
TITLE_REF = re.compile(r"請看〈|watch [\"“]", re.I)              # 下一步卡提片名不算首次出現
DISCLAIM = re.compile(r"不能保證|不保證|can'?t promise|no guarantee", re.I)
FIX = {
    "STANCE_NEG": "刪否定總結句；要交代限制就說「這套架構仍在發展中，僅供參考」",
    "OWN_INSIGHT": "首次提到本人框架時補一句「這是我自己的體悟／詮釋」，不要講得像定論",
    "NO_INVITE": "在「不能保證／對我有用」後接邀請句：願意的話，你也可以試試看",
}


def yaml_blocks(text):
    out = {}
    for blk in re.findall(r"```yaml\n(.*?)```", text, re.S):
        try:
            d = yaml.safe_load(blk)
        except yaml.YAMLError:
            continue
        if isinstance(d, dict):
            out.update(d)
    return out


class ProfileError(RuntimeError):
    """禁提清單讀不到：檢查沒做成，不可當成通過。"""


KINDS = {"never", "safety", "allow"}
SCENES = {"story-script"}                                    # ban_in 可用的場合
ITEM_KEYS = {"id", "kind", "label", "ban_in", "terms", "patterns", "rewrite", "note"}


def item_error(c):
    """一項禁提類別的格式錯誤（回原因，不含字詞內容）；寫錯鍵名或值會讓該類別無聲失效，所以一律擋。"""
    if not isinstance(c, dict):
        return "不是「鍵: 值」"
    bad = sorted(str(k) for k in set(c) - ITEM_KEYS)
    if bad:
        return f"不認得的欄位 {bad}"
    if c.get("kind", "never") not in KINDS:
        return f"kind 須為 {sorted(KINDS)}"
    if "ban_in" in c and not (isinstance(c["ban_in"], list) and all(isinstance(x, str) and x in SCENES for x in c["ban_in"])):
        return f"ban_in 須為清單，值限 {sorted(SCENES)}"
    for k in ("terms", "patterns"):
        if k in c and not (isinstance(c[k], list) and all(str(x if x is not None else "").strip() for x in c[k])):
            return f"{k} 須為清單，且不可有空白項"
    if c.get("kind", "never") != "allow" and not (c.get("terms") or c.get("patterns")):
        return "terms、patterns 至少要有一項"
    for x in c.get("patterns") or []:
        try:
            re.compile(str(x), re.I)
        except re.error:
            return "patterns 有寫壞的正規式"
    return None


def load_profile(path):
    p = Path(path)
    if not p.is_file():
        raise ProfileError(f"讀不到 creator-profile：{p}（禁提清單在這裡；沒有要禁的也要寫 privacy_never_mention: []）")
    d = yaml_blocks(p.read_text(encoding="utf-8"))
    if not isinstance(d.get("privacy_never_mention"), list):
        raise ProfileError(f"creator-profile 缺 privacy_never_mention 清單，或該 yaml 區塊寫壞：{p}")
    priv = d["privacy_never_mention"]
    for i, c in enumerate(priv):
        why = item_error(c)
        if why:
            raise ProfileError(f"creator-profile privacy_never_mention 第 {i + 1} 項寫壞（{why}）：{p}")
    return priv, [f for f in d.get("own_frameworks") or [] if isinstance(f, dict)]


def never_re(ban_in=None, path=None):
    """kind=never 的字詞合成一個 regex；ban_in 只取有標該場合的類別（例 story-script）。清單為空 → 不命中任何字。
    讀不到、寫壞、或有 never 類別卻沒有一項標到該場合（舊版設定檔還沒有 ban_in 欄）→ ProfileError；真的不想管該場合就每項明寫 ban_in: []。"""
    pats, never = [], [c for c in load_profile(path or PROFILE)[0] if c.get("kind", "never") == "never"]
    hit = [c for c in never if not ban_in or ban_in in (c.get("ban_in") or [])]
    if ban_in and not hit and any("ban_in" not in c for c in never):
        raise ProfileError(f"creator-profile privacy_never_mention 沒有任何類別標 ban_in: [{ban_in}]（多半是舊版設定檔，先同步使用者層）")
    for c in hit:
        pats += [(r"(?<![A-Za-z])" if str(t)[:1].isascii() else "") + re.escape(str(t)) for t in c.get("terms") or []]
        pats += [f"(?:{p})" for p in c.get("patterns") or []]
    return re.compile("|".join(pats) or r"(?!)", re.I)


def ban_patterns():
    pats = list(STANCE_BAN)
    if LEXICON.is_file():
        lex = yaml.safe_load(LEXICON.read_text(encoding="utf-8")) or {}
        pats += next((b.get("patterns", []) for b in lex.get("blacklist", []) if b.get("id") == "B12"), [])
    return re.compile("|".join(f"(?:{p})" for p in pats), re.I)


def parse(path):
    text = Path(path).read_text(encoding="utf-8")
    lines, start, chan = text.splitlines(), 0, ""
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
        m = re.search(r"^channel:\s*([\w-]+)", "\n".join(lines[:end]), re.M)
        chan, start = (m.group(1) if m else ""), end + 1
    rows = []
    for n in range(start, len(lines)):
        t = lines[n].replace("／", "").strip()
        if t and not t.startswith("#"):
            rows.append({"line": n + 1, "text": t, "spoken": "‖" in t or bool(re.match(r"^\d+\.\s", t))})
    return rows, chan


def _hit(cat, text):
    terms = [str(x) for x in cat.get("terms") or []]
    if any(t.lower() in text.lower() for t in terms):
        return True
    return any(re.search(p, text, re.I) for p in cat.get("patterns") or [])


def lint_privacy(rows, privacy, publish):
    out = []
    for r in (x for x in rows if not NOT_SAY.match(x["text"])):
        for c in privacy:
            kind = c.get("kind", "never")
            if kind == "allow" or not _hit(c, r["text"]):
                continue
            lvl = "FAIL" if kind == "safety" or publish else "WARN"
            out.append({"line": r["line"], "level": lvl, "code": f"PRIVACY_{c.get('id', '?')}", "text": r["text"][:120],
                        "fix": c.get("rewrite") or "改寫成不可辨識的說法（見 creator-profile privacy_never_mention）"})
    return out


def lint_own(spoken, own):
    out = []
    for f in own:
        names = [str(x) for x in f.get("terms") or []]
        i = next((k for k, r in enumerate(spoken) if not TITLE_REF.search(r["text"]) and any(nm.lower() in r["text"].lower() for nm in names)), None)
        if i is not None and not any(INSIGHT.search(r["text"]) for r in spoken[max(0, i - 3):i + 4]):
            out.append({"line": spoken[i]["line"], "level": "WARN", "code": "OWN_INSIGHT",
                        "text": f"{f.get('name', names[0])}：{spoken[i]['text'][:80]}", "fix": FIX["OWN_INSIGHT"]})
    return out


def lint(rows, chan, privacy, own, publish=False):
    ban, out = ban_patterns(), []
    if chan in MIND:
        out += [{"line": r["line"], "level": "FAIL", "code": "STANCE_NEG", "text": r["text"][:120], "fix": FIX["STANCE_NEG"]}
                for r in rows if ban.search(r["text"])]
    out += lint_privacy(rows, privacy, publish)
    if publish:
        return out
    spoken = [r for r in rows if r["spoken"]]
    out += lint_own(spoken, own)
    d = next((r for r in spoken if DISCLAIM.search(r["text"])), None)
    if d and not any(INVITE.search(r["text"]) for r in spoken):
        out.append({"line": d["line"], "level": "WARN", "code": "NO_INVITE", "text": d["text"][:120], "fix": FIX["NO_INVITE"]})
    return out


def resolve(f):
    """檔案照用；目錄 → 最新 vN（若有）→ design/script.md（缺則 script.tts.md）＋ publish/*.md。回 [(path, publish)]。"""
    p = Path(f)
    if not p.is_dir():
        return [(p, False)]
    vs = sorted((x for x in p.glob("v*") if x.is_dir() and re.fullmatch(r"v\d+", x.name)), key=lambda x: int(x.name[1:]))
    if vs and not any((p / "design" / n).is_file() for n in ("script.md", "script.tts.md")):
        p = vs[-1]
    scr = next((p / r for r in ("design/script.md", "design/script.tts.md") if (p / r).is_file()), None)
    if scr is None:
        sys.exit(f"STANCE_ERROR {p} 下找不到 design/script.md 或 design/script.tts.md")
    return [(scr, False)] + [(x, True) for x in sorted((p / "publish").glob("*.md"))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+"); ap.add_argument("--channel"); ap.add_argument("--profile", default=str(PROFILE))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        privacy, own = load_profile(a.profile)
    except ProfileError as e:
        sys.exit(f"STANCE_ERROR {e}")
    fails = warns = 0
    for f, pub in (x for y in a.files for x in resolve(y)):
        rows, chan = parse(f)
        res = lint(rows, a.channel if a.channel is not None else chan, privacy, own, pub)
        fails += sum(x["level"] == "FAIL" for x in res); warns += sum(x["level"] == "WARN" for x in res)
        for x in res:
            print(json.dumps({"file": str(f), **x}, ensure_ascii=False) if a.json else
                  f"{f}:{x['line']} {x['level']} {x['code']} 「{x['text']}」→ {x['fix']}")
    print(f"STANCE_FAIL {fails}" if fails else f"STANCE_OK（warn {warns}）")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
