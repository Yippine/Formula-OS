#!/usr/bin/env python3
"""reflow.py — 模板家族共用的閱讀排版純函式（templates-contract）。

只換行、不改字：；。：！？斷行＋標題／清單項上下空行＋表格／程式碼原樣＋LinkLaw 行內路徑轉連結。
呼叫端（SharedLiftLaw：不 importlib 兄弟 skill，一律以 LocateStub 定位本檔）：
  - text-to-readable/scripts/text_to_readable.py（CLI 殼：檔案就地排版、草稿 ~/.ai-core/tmp/READABLE.md、--stdin 給 Cursor 擴充）
  - sessions-contract/scripts/scroll_model.py（卷軸每單位閱讀排版；scroll-template／hub-scroll-template `post: [readable]`）
相對路徑跨 repo 解析：KC ≻ hub-cards-{中心名}.yaml 的 repo 區塊（由上而下）≻ AI_CORE_REPOS_DIR 其餘 repo ≻ cwd。
"""
import os
import re
import sys
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()
# <<< PersonaPortsLoader

ENV = PP.secret_env_path(Path.home() / ".ai-core")



def env_dir(key: str) -> Path | None:
    if os.environ.get(key):
        return Path(os.environ[key])
    if ENV.is_file():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            if line.startswith(f"{key}="):
                return Path(line.split("=", 1)[1].strip().strip("'\""))
    return None


def card_repos(repos_dir: Path) -> list[Path]:
    """hub-cards 頂層 repo 鍵（順序＝優先序）→ repo 目錄；鍵帶後綴（如 MyRepo-Work）則逐段去尾比對。
    I19：每中心一份 hub-cards-{中心名}.yaml → 聚合讀（personal 先，其餘字母序）。"""
    files = PP.hub_cards_files(Path.home() / ".ai-core")
    text = "\n".join(f.read_text(encoding="utf-8") for f in files)
    out = []
    for m in re.finditer(r"^([A-Za-z][\w.-]*):\s*$", text, re.M):
        parts = m.group(1).split("-")
        while parts and not (repos_dir / "-".join(parts)).is_dir():
            parts.pop()
        if parts:
            out.append(repos_dir / "-".join(parts))
    return out


def search_bases(cwd_first: bool) -> list[Path]:
    """跨 repo 解析序：KC ≻ cards repos ≻ REPOS_DIR 其餘（字母序）≻ cwd；cwd_first → cwd 提前。去重以 resolve 為準。
    BasesCache（r24 token audit）：同一行程內 cwd／env 不變即重用，免每個未命中路徑重掃 REPOS_DIR（/mnt/c 上 stat 極慢）。"""
    key = (cwd_first, os.getcwd(), os.environ.get("AI_CORE_SSOT_DIR"), os.environ.get("AI_CORE_REPOS_DIR"),
           ENV.stat().st_mtime if ENV.is_file() else None)
    return list(_search_bases(*key))


@lru_cache(maxsize=8)
def _search_bases(cwd_first: bool, *_key) -> tuple[Path, ...]:
    kc, repos = env_dir("AI_CORE_SSOT_DIR"), env_dir("AI_CORE_REPOS_DIR")
    bases = [kc] if kc else []
    if repos and repos.is_dir():
        bases += card_repos(repos)
        bases += sorted(d for d in repos.iterdir() if d.is_dir() and (d / ".git").exists())
    bases = [Path.cwd()] + bases if cwd_first else bases + [Path.cwd()]
    seen, out = set(), []
    for b in bases:
        k = b.resolve()
        if k not in seen:
            seen.add(k)
            out.append(b)
    return tuple(out)


@lru_cache(maxsize=None)
def resolve_any(rel: str) -> Path | None:
    """LinkLaw 用：相對路徑（檔或目錄）依 search_bases（KC 優先）首中；絕對路徑存在即用。"""
    if rel.startswith(("/", "~")):
        p = Path(rel).expanduser()
        return p.resolve() if p.exists() else None
    head = rel.split("/", 1)[0]
    return next(((b / rel).resolve() for b in search_bases(False) if _may_have(b, head) and _may_have_deep(b, rel) and (b / rel).exists()), None)


@lru_cache(maxsize=256)
def _names(base: Path, _tick: int = 0) -> frozenset | None:
    """BaseNamesMemo：基底目錄第一層名稱（含小寫，容 /mnt/c 不分大小寫）；_tick＝5 秒一格，長駐行程不會用到舊清單；讀不到 → None（照舊逐一 exists）。"""
    try:
        ns = os.listdir(base)
    except OSError:
        return None
    return frozenset(ns) | frozenset(n.lower() for n in ns)


def _may_have(base: Path, head: str) -> bool:
    """未命中快篩：相對路徑第一段不在基底第一層 → 必不存在，免逐基底 stat（卷軸整卷重排 1 千多個未命中×十多個基底 ≈ 9 秒）。
    `.`／`..`／空段照舊 exists。"""
    if head in ("", ".", ".."):
        return True
    ns = _names(base, int(time.monotonic() // 5))
    return ns is None or head in ns or head.lower() in ns


@lru_cache(maxsize=4096)
def _dir_names(d: str, _mtime: int) -> frozenset | None:
    try:
        ns = os.listdir(d)
    except OSError:
        return None
    return frozenset(ns) | frozenset(n.lower() for n in ns)


def _may_have_deep(base: Path, rel: str) -> bool:
    """第二、三段也快篩（261223 i61）：`.ai-core/sessions/{acs}/…` 每個 repo 都有前兩段，只篩第一段等於沒篩，未命中一次要 stat 十多個 repo。
    以上層目錄 mtime 為鍵 → 新增的項目立刻看得到；第四段起不篩，讀不到目錄就照舊 exists。"""
    parts = rel.split("/")
    if any(x in ("", ".", "..") for x in parts[:-1]):
        return True
    d = str(base)
    for i in range(1, min(len(parts), 3)):
        d = os.path.join(d, parts[i - 1])
        try:
            mt = os.stat(d).st_mtime_ns
        except OSError:
            return True
        ns = _dir_names(d, mt)
        if ns is not None and parts[i] and parts[i] not in ns and parts[i].lower() not in ns:
            return False
    return True


def resolve_rel(rel: str, cwd_first: bool) -> tuple[Path | None, list[Path]]:
    """相對路徑依 search_bases 逐一試；回傳（首中者, 其餘同名命中）。"""
    rel = rel.replace("\\", "/")
    hits = [(b / rel).resolve() for b in search_bases(cwd_first) if (b / rel).is_file()]
    hits = list(dict.fromkeys(hits))
    return (hits[0], hits[1:]) if hits else (None, [])



BREAK = set("；。：！？‼⁉⁈⁇")  # 261108：！？比照句號斷行；‼⁉ 等合字同義
HALF_BREAK = set("?!;:")  # 261108 PunctAuditLaw：半形 ?!;: 僅緊接 CJK 字後才當全形用（嗎?、了!）；英文句、路徑、!=、![ 不受影響
END_RUN = set("！？…⋯‼⁉⁈⁇?!")  # 斷點後緊接的連續句末符（？！、！！、？……、？⋯⋯）併入同一句，不拆成孤兒
OPEN = {"（": "）", "(": ")", "「": "」", "『": "』", "【": "】", "《": "》", "〈": "〉", "〔": "〕", "［": "］", "｛": "｝",
        "〖": "〗", "〘": "〙", "｢": "｣", "“": "”", "‘": "’", "[": "]"}
CLOSE = set(OPEN.values())
MIN_TAIL = 8  # 斷點後剩餘字數 ≤ 此值不斷（避免「項目執行：⏎4/8」這類孤兒）
# ColonLaw（261113 readable-colon-break，推翻 261105 LabelLaw 與「冒號後接數字不斷」）：「：」一律換行，
# 含段首短標籤（現況：…）與冒號後接數字（紀錄：1144 …）；例外只留時間／比例（數字：數字）、URL、行內 code、機械進度行
PROGRESS = re.compile(r"^\**進度[：:]")

FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^#{1,6}\s")
LIST = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+")
QUOTE = re.compile(r"^(\s*>+)\s?")
# InlineTagLaw（261228，note-revise 底色／刪除線換行後保留）：行內 HTML 標籤不是區塊；斷行落在成對標籤中間 → 該行閉合、下一行重開
_INLINE = r"(?:span|del|ins|mark|u|s|em|strong|b|i|font|sup|sub|kbd|small|a)(?![\w-])"
INLINE_START = re.compile(r"</?" + _INLINE)
_ATTRS = r"""(?:[^<>"'\n]|"[^"\n]*"|'[^'\n]*')*"""   # 屬性值裡可以有 >
TAG_ANY = re.compile(r"</[A-Za-z][\w.:-]*\s*>|<[A-Za-z][\w.+-]*(?=[\s/>:@])" + _ATTRS + ">")   # 標籤名後須接空白／>／:（autolink），a<b……c>d 不算
CLOSE_TAG = re.compile(r"</" + _INLINE + r"\s*>")
TOKEN = re.compile(r"(?P<code>`[^`]*`|\]\([^)\n]*\)|https?://[^\s<*]+)|(?P<close></(?P<cn>" + _INLINE + r")\s*>)|(?P<open><(?P<on>" + _INLINE + r")" + _ATTRS + r"(?<!/)>)|(?P<bold>\*\*)")
# 受保護片段：inline code、md 連結／圖片、HTML 標籤、裸 URL —— 內部不斷行
PROTECT = re.compile(r"`[^`]*`|!?\[[^\]]*\]\([^)]*\)|" + TAG_ANY.pattern + r"|https?://\S+?(?=[.,;:!?\"'\u201d\u2019)\]]*(?:\s|<|$))")  # 裸 URL 不含句末標點（261208：URL 後句號照常斷）
# LinkLaw：行內 code 形似路徑（含 / 、無空白）且解析得到 → 包成相對連結（未包過者；可帶 :行號）
CODE_PATH = re.compile(r"(?<!\[)`((?:~|\.{0,2}/|[\w.-]+/)[^`\s]*?)(?::(\d+)(?:-(\d+))?(?:,[\d,-]+)?)?`(?!\])")


def normalize_path(raw: str) -> Path:
    s = raw.strip().strip("'\"`")
    if s.lower().startswith("file:"):   # file:///home/…、file:///C:/…、file://wsl.localhost/Ubuntu/…
        s = unquote(s[5:])
        s = re.sub(r"^/{3}(?=[A-Za-z]:)", "", s)
        s = re.sub(r"^//(?=/)", "", s)
    unc = re.match(r"(?i)^[\\/]{2}wsl(?:\.localhost|\$)[\\/][^\\/]+([\\/].*)$", s)   # \\wsl.localhost\Ubuntu\home\…
    if unc:
        s = unc.group(1).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", s)
    if m and os.name != "nt":  # Windows 路徑 → WSL
        s = f"/mnt/{m.group(1).lower()}/" + m.group(2).replace("\\", "/")
    return Path(os.path.expanduser(s)).resolve()   # ~查無此人 → 原樣，不拋錯


CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff」』）]")


CIRCLED = re.compile(r"[\u2460-\u2473\u3251-\u325f\u32b1-\u32bf]")   # ①–⑳、㉑–㊿


def is_break(text: str, i: int) -> bool:
    c = text[i]
    return c in BREAK or (c in HALF_BREAK and i > 0 and bool(CJK.match(text[i - 1])))


PATHLIKE = re.compile(r"^['\"`]?[^。；：，]*[\\/][^。；：，]*\.(md|markdown|txt)['\"`]?$", re.I)



def is_abs(raw: str) -> bool:
    return raw.strip("'\"`")[:1] in ("/", "~", "\\") or bool(re.match(r"(?i)^['\"`]?(?:[A-Za-z]:|file:)", raw))


def path_pointer(f: Path) -> Path | str | None:
    return pointer_from_text(f.read_text(encoding="utf-8")) if f.is_file() else None


def pointer_from_text(text: str) -> Path | str | None:
    """任意單行文字當路徑查檔；系統拋錯（檔名過長、~查無此人…）→ 不是路徑，照一般文字。"""
    try:
        hit = _pointer(text)
        if isinstance(hit, Path):
            hit.is_file()
        return hit
    except (OSError, RuntimeError, ValueError):
        return None


def _pointer(text: str) -> Path | str | None:
    """整份只有一行且形似檔案路徑 → 指標檔。
    絕對路徑照用；相對路徑走跨 repo 解析（KC 優先）；皆不存在 → 回傳原字串（交由呼叫端報錯）。"""
    lines = [l for l in text.splitlines() if l.strip()]
    if len(lines) != 1:
        return None
    if not PATHLIKE.match(lines[0].strip()):   # 檔名含，。：的絕對路徑：檔案真的存在才認
        s = lines[0].strip()
        if is_abs(s) and re.search(r"(?i)\.(md|markdown|txt)['\"`]?$", s) and len(s) < 1000:
            f = normalize_path(s)
            return f if f.is_file() else None
        return None
    raw = lines[0].strip()
    if is_abs(raw):
        return normalize_path(raw)
    hit, others = resolve_rel(raw.strip("'\"`"), cwd_first=False)
    for o in others:
        print(f"ℹ 同名另見：{o}（採優先序首中者）", file=sys.stderr)
    return hit or raw



# EnglishBreakLaw（來源：Google Help「Tips for video descriptions」＝行動版開頭短而重點、純文字；
# sembr.org Semantic Line Breaks＝只換行不改輸出、句末 .?! 後必斷、分句 ;: 可斷；Unicode UAX #29 句界＝句號後接小寫不斷、縮寫不斷）：
# en=True 時英文 .?!;: 後接空白即換行（比照中文 。！？；：），例外＝縮寫／首字母／小數／URL／code／引號與括號內／句號後接小寫／尾端過短
EN_ABBR = frozenset("mr mrs ms dr prof sr jr st mt vs fig figs eq inc ltd co corp approx cf al vol pp ed eds est dept gen gov sen rep col lt capt sgt "
                    "jan feb mar apr jun jul aug sep sept oct nov dec ca resp".split())
EN_CLOSERS = "\"'\u201d\u2019)]"
EN_ABBR_NUM = frozenset("no nos sec secs ch chap art p para pt ex ref refs op nr".split())   # 只在後接數字時當縮寫（Sec. 2／Ch. 3／p. 12）


def is_label(before: str, cjk_next: bool) -> bool:
    """句點前這一句是編號／標籤而非句子（看結構、不列舉長相）→ True 不斷行。
    結尾詞含數字／單一字母／羅馬數字且（句子不到三個詞或後接中文）；後接中文時，句尾須是兩個英文詞且末詞小寫。"""
    sent = re.split(r"[。！？；：\uf8d0-\uf8da]|[.?!;:](?=\s)", TAG_ANY.sub("", before))[-1]
    sent = re.sub(r"\[[ xX]?\]|「[^」]{0,4}」", " ", sent)
    words = [w for w in (re.sub(r"[*_~`\"'()\[\]（）【】「」]", "", t) for t in sent.split()) if re.search(r"\w|[\u2460-\u2473]", w)]
    if not words:
        return True
    if re.search(r"\d|[\u2460-\u2473]", words[-1]) or len(words[-1]) == 1 or re.fullmatch(r"[IVXivx]{1,5}", words[-1]):
        return len(words) < 3 or cjk_next
    return cjk_next and not (len(words) > 1 and re.search(r"[A-Za-z]{2}", words[-2]) and re.search(r"[a-z]{2}$", words[-1]))


def en_break_end(text: str, i: int, protected: list[bool]) -> int | None:
    """text[i] 是否為英文句界／分句界；是 → 回傳斷點之後的索引（已吸收收尾引號括號與連續 ?!.…），否 → None。"""
    c, n = text[i], len(text)
    if c not in ".?!;:":
        return None
    if i > 0 and CJK.match(text[i - 1]):
        return None   # CJK 後的半形標點走原 HALF_BREAK 規則
    j = i + 1
    while j < n:
        m = CLOSE_TAG.match(text, j)
        if m:
            j = m.end()
        elif not protected[j] and (text[j] in EN_CLOSERS or (c in ".?!" and text[j] in ".?!\u2026")):
            j += 1
        else:
            break
    if j >= n or text[j] not in " \t" or j + 1 >= n:
        return None
    k = j
    while k < n and text[k] in " \t":
        k += 1
    head = TAG_ANY.sub("", text[k:]).lstrip()[:1]   # 下一句的第一個字（略過開標籤）
    if not head:
        return None
    qs = sum(1 for x in range(i) if text[x] == '"' and not protected[x]) + sum(1 for x in range(i, j) if text[x] == '"' and not protected[x])
    if qs % 2:
        return None   # 在雙引號內（開引號未閉）不斷
    if any(x in "\"'\u201d\u2019" for x in text[i + 1:j]) and head.islower():
        return None   # "Really?" she asked＝引語收尾後接小寫，句子未完（UAX #29）
    if c == ".":
        m = re.search(r"([A-Za-z][A-Za-z.]*)$", text[:i])
        if m:
            tok = m.group(1)
            if "." in tok or tok.lower() in EN_ABBR or (len(tok) == 1 and tok.isupper()):
                return None   # e.g. / U.S. / Dr. / 首字母 J.
            if tok.lower() in EN_ABBR_NUM and (head.isdigit() or CJK.match(head)):
                return None   # No. 5／Sec. 2／p. 12
        if is_label(text[:i], bool(CJK.match(head))):
            return None   # 「1.」「步驟 1.」「策略1.」是編號不是句界
        if not (head.isupper() or head.isdigit() or head in "\"'\u201c\u2018([" or CJK.match(head)):
            return None   # 句號後接小寫＝非句界
    return j


def closes_quote(text: str, j: int, protected: list[bool]) -> bool:
    """直引號是收尾才併入上一行；開引號留給下一句，否則排第二次時引號配對會變。"""
    if text[j] == '"':
        return sum(1 for x in range(j) if text[x] == '"' and not protected[x]) % 2 == 1
    return not text[j + 1:j + 2].isascii() or not text[j + 1:j + 2].isalnum()


def split_sentences(text: str, en: bool = False) -> list[str]:
    """於 ；。：！？（及緊接 CJK 之半形 ?!;:）後斷開（連續 ？！ 視為一個斷點）；括號／引號內、受保護片段內、尾端過短、數字：數字（時間／比例）皆不斷；斷點後吸收緊接的閉合符與 **。"""
    if PROGRESS.match(text.strip()):   # 機械進度行（進度：90% ▓… 項目執行：9/10）整行保留
        return [text.strip()]
    protected = [False] * len(text)
    for m in PROTECT.finditer(text):
        for i in range(m.start(), m.end()):
            protected[i] = True
    pieces, start, depth, bold, i, n = [], 0, 0, False, 0, len(text)
    enum = len(CIRCLED.findall(PROTECT.sub("", text))) >= 2
    while i < n:
        c = text[i]
        if protected[i]:
            i += 1
            continue
        if text.startswith("**", i):
            bold = not bold
            i += 2
            continue
        if depth == 0 and enum and CIRCLED.match(c) and text[start:i].replace("*", "").strip():   # EnumBreak（交辦 365 Q2「①②③ 以後遇到這個請換行」）：圈號列舉每項起新行
            pieces.append(text[start:i].strip())
            start = i
        if c in OPEN:
            depth += 1
        elif c in CLOSE:
            depth = max(0, depth - 1)
        elif depth == 0 and (is_break(text, i) or (en and en_break_end(text, i, protected))):
            j = i + 1
            while j < n:  # 吸收閉合符、行內閉標籤與連續句末符；** 僅在粗體開啟中才視為收尾
                m = CLOSE_TAG.match(text, j)
                if m:
                    j = m.end()
                elif text[j] in CLOSE or (c not in "；：;:" and text[j] in END_RUN and not protected[j]) or (en and text[j] in "\"'" and not protected[j] and closes_quote(text, j, protected)) or (en and c in ".?!" and text[j] == "." and not protected[j]):
                    j += 1
                elif bold and text.startswith("**", j):
                    bold = False
                    j += 2
                else:
                    break
            tail = TAG_ANY.sub("", text[j:]).replace("*", "").strip()
            clock = c in "：:" and i > 0 and text[i - 1].isdigit() and text[j:j + 1].isdigit()  # ColonLaw 例外：時間 12：30、比例 3：1（半形 12:30／URL／code 本就不斷）
            lead = not TAG_ANY.sub("", text[start:i]).replace("*", "").strip()  # 行首「？」＝卷軸提問標記（AskMark），句首符號不斷
            if len(tail) > MIN_TAIL and not clock and not lead:
                pieces.append(text[start:j].strip())
                start = j
            i = j
            continue
        i += 1
    pieces.append(text[start:].strip())
    return balance_marks([p for p in pieces if p])


def balance_marks(pieces: list[str]) -> list[str]:
    """跨片段的 **粗體** 與行內標籤（span／del／mark…）逐片閉合再重開，避免斷行後粗體、底色、刪除線失效。
    同一個堆疊處理 → 巢狀順序不交錯；沒有成對的標籤（原文就跨行）不動。行內 code 內的標記不算。"""
    whole = [m for p in pieces for m in TOKEN.finditer(p) if not m["code"]]
    opened, paired = {}, set()
    for m in whole:   # 整行內找得到收尾的開標籤
        if m["open"]:
            opened.setdefault(m["on"], []).append(m[0])
        elif m["close"] and opened.get(m["cn"]):
            paired.add(opened[m["cn"]].pop())
    out, stack = [], []   # stack＝[(名稱, 開頭字串)]
    for p in pieces:
        prefix, carried = "".join(o for _, o in stack), bool(stack)
        for m in TOKEN.finditer(p):
            if m["bold"]:
                k = next((k for k in range(len(stack) - 1, -1, -1) if stack[k][0] == "**"), None)
                if k is None:
                    stack.append(("**", "**"))
                else:
                    del stack[k]
            elif m["open"] and m[0] in paired:
                stack.append((m["on"], m[0]))
            elif m["close"]:
                k = next((k for k in range(len(stack) - 1, -1, -1) if stack[k][0] == m["cn"]), None)
                if k is not None:
                    del stack[k]
        q = prefix + p + "".join("**" if n == "**" else f"</{n}>" for n, _ in reversed(stack))
        if carried or stack:   # 補出來的空殼（標籤裡沒有字）拿掉
            q = re.sub(r"(`[^`]*`)|<(" + _INLINE + r")(?![^<>]*\b(?:id|name)=)" + _ATTRS + r"></\2>", lambda m: m[1] or "", q).strip()
        if q:
            out.append(q)
    return out


def linkify(line: str, base: Path) -> str:
    """LinkLaw（261024 C2）：plain 內 `.ai-core/...` 等行內 code 路徑 → [`路徑`](相對 base 的連結)，排版結果與預覽皆可點；
    行號 :N → #LN、範圍 :N-M[,K] → #LN-LM（取第一段）；解析不到者原樣。相對連結依輸出檔所在目錄計算（經 symlink 亦以實體路徑為準）。
    單段目錄（`scripts/`）不連：跨 repo 解析會命中無關 repo 的同名目錄（261105 strategy-tree 卷軸回饋）。"""
    def sub(m):
        raw = m.group(1).rstrip("/")
        if raw[:1] not in "~/." and "/" not in raw:
            return m.group(0)
        hit = resolve_any(raw)
        if not hit:
            return m.group(0)
        rel = os.path.relpath(hit, base.resolve()).replace(" ", "%20")
        anchor = ("#L%s" % m.group(2) + ("-L%s" % m.group(3) if m.group(3) else "")) if m.group(2) else ""
        return "[%s](%s%s)" % (m.group(0), rel, anchor)
    return CODE_PATH.sub(sub, line)


def fm_title(lines: list[str], end: int) -> str | None:
    for l in lines[1:end]:
        m = re.match(r"^title:\s*(.+?)\s*$", l)
        if m:
            return m.group(1).strip("'\"") or None
    return None


def reflow(src: str, keep_frontmatter: bool = False, link_base: Path | None = None, en: bool = False) -> str:
    """en=True：另套 EnglishBreakLaw（英文 .?!;: 斷行）；預設 False＝行為不變。"""
    lines = src.splitlines()
    out: list[str] = []

    def blank():
        if out and out[-1] != "":
            out.append("")

    i = 0
    if lines and lines[0].strip() == "---":
        end = next((k for k in range(1, len(lines)) if lines[k].strip() == "---"), None)
        if end is not None:
            if keep_frontmatter:
                out.extend(lines[: end + 1])
                out.append("")
            else:   # 剝 frontmatter 時保留檔頭標題（261024 C2）；本文已以 # 標題開頭則不重複
                t = fm_title(lines, end)
                k = next((k for k in range(end + 1, len(lines)) if lines[k].strip()), None)
                first = lines[k] if k is not None else ""
                if first.startswith("進度："):   # 進度行置於大標之前
                    out.extend([first.strip(), ""])
                    end, first = k, next((l for l in lines[k + 1:] if l.strip()), "")
                if t and not first.startswith("# "):
                    out.extend(["# " + t, ""])
            i = end + 1

    in_fence, fence_mark, prev_kind = False, "", None
    for line in lines[i:]:
        if in_fence:
            out.append(line)
            if line.strip().startswith(fence_mark):
                in_fence = False
                out.append("")
            continue
        m = FENCE.match(line)
        if m:
            blank()
            in_fence, fence_mark = True, m.group(1)
            out.append(line)
            continue
        s = line.strip()
        if not s:
            blank()
            prev_kind = None
            continue
        if s.startswith("|"):  # 表格整列原樣保留
            if prev_kind != "table":
                blank()
            out.append(line)
            prev_kind = "table"
            continue
        if prev_kind == "table":
            blank()
        if HEADING.match(s) or re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", s) or (s.startswith("<") and not INLINE_START.match(s)):
            blank()
            out.append(s)
            out.append("")
            prev_kind = None
            continue
        lm = LIST.match(line)
        if lm:
            marker = line[: lm.end()]
            pad = " " * len(marker)
            blank()
            for k, p in enumerate(split_sentences(line[lm.end():], en)):
                if k:
                    out.append("")
                out.append((marker if k == 0 else pad) + p)
            out.append("")
            prev_kind = None
            continue
        qm = QUOTE.match(line)
        if qm:
            prefix = qm.group(1)
            blank()
            for k, p in enumerate(split_sentences(line[qm.end():], en)):
                if k:
                    out.append(prefix)
                out.append(f"{prefix} {p}")
            out.append("")
            prev_kind = None
            continue
        indent = line[: len(line) - len(line.lstrip())]
        blank()
        for p in split_sentences(s, en):
            out.append(indent + p)
            out.append("")
        prev_kind = None

    if link_base:
        fence = False
        for k, l in enumerate(out):
            if FENCE.match(l):
                fence = not fence
            elif not fence and "`" in l and not l.lstrip().startswith("|"):   # 表格儲存格不連結化：原文 code span 保留（261105 strategy-tree 卷軸回饋）
                out[k] = linkify(l, link_base)
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text).strip("\n")
    return text + "\n"
