"""FictionChatLaw lint (i152 R2): design/fiction-chat.yaml must open with a fiction statement, never mention
anything on the creator-profile privacy_never_mention list (unreadable list = violation), only claim real experience listed in real_bits, and match endcard channel.
usage: fiction_chat_lint.py <video_dir | fiction-chat.yaml>   exit 0 pass / 1 violations / 2 missing file"""
import pathlib, re, sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "teach-style/scripts"))
import mind_stance_lint as MS  # noqa: E402

FICTION = re.compile(r"虛構|(?i:fiction|made[ -]up)")
REAL_CLAIM = re.compile(r"真實經歷|是真的|真人真事|(?i:true story|really happened)")
CHANNELS = {"ai-brain", "mind-science"}
MAX_LINES = 6
MAX_CHARS, MAX_WORDS = 150, 40  # ≈ 15 s at story pace：zh 10 字/s（按字）；en ≈ 2.7 詞/s（按詞）
CJK = re.compile(r"[㐀-鿿豈-﫿぀-ヿ가-힯]")
WORD = re.compile(r"[A-Za-z0-9]+(?:['’\-][A-Za-z0-9]+)*")


def pick_lang(spec: dict, texts: list[str]) -> str:
    """lang 欄（zh*／ja／ko／en*）優先；缺或無法辨識時依內容：CJK 字多於英文詞→zh，否則 en。"""
    lg = str(spec.get("lang") or "").lower()
    if lg.startswith("zh") or lg in ("ja", "ko"):
        return "zh"
    if lg.startswith("en"):
        return "en"
    body = " ".join(texts)
    return "zh" if len(CJK.findall(body)) > len(WORD.findall(body)) else "en"


def measure(texts: list[str], lang: str) -> tuple[int, int, str]:
    """→（用量, 上限, 單位）：zh 按字元數、en 按詞數。"""
    if lang == "zh":
        return sum(len(t) for t in texts), MAX_CHARS, "字"
    return sum(len(WORD.findall(t)) for t in texts), MAX_WORDS, "詞"


def lint(spec: dict, endcard_channel: str | None = None) -> list[str]:
    errs = []
    ch = spec.get("channel")
    if ch not in CHANNELS:
        errs.append(f"channel 必為 {sorted(CHANNELS)}，現為 {ch!r}")
    pa = spec.get("plot_ai")
    if not isinstance(pa, bool):
        errs.append("plot_ai 必填 true／false（劇情是否與 AI／機器人有關，PlotChannelLaw）")
    elif ch in CHANNELS and ch != ("ai-brain" if pa else "mind-science"):
        errs.append(f"plot_ai={pa} → channel 應為 {'ai-brain' if pa else 'mind-science'}，現為 {ch!r}")
    if endcard_channel and ch != endcard_channel:
        errs.append(f"channel {ch!r} ≠ endcard.yaml {endcard_channel!r}")
    lines = spec.get("lines") or []
    if not 2 <= len(lines) <= MAX_LINES:
        errs.append(f"lines 須 2–{MAX_LINES} 句，現 {len(lines)}")
    for i, ln in enumerate(lines):
        if not (isinstance(ln, (list, tuple)) and len(ln) == 2 and ln[0] in ("host", "pet")):
            errs.append(f"lines[{i}] 須為 [host|pet, 文字]")
    texts = [str(ln[1]) for ln in lines if isinstance(ln, (list, tuple)) and len(ln) == 2]
    if texts and not FICTION.search(texts[0]):
        errs.append("第一句必先聲明虛構（含「虛構」或 fiction）")
    used, cap, unit = measure(texts, pick_lang(spec, texts))
    if used > cap:
        errs.append(f"總長 {used}{unit} > {cap}{unit}（≈15 s 上限；zh 按字、en 按詞）")
    real = [str(x) for x in (spec.get("real_bits") or [])]
    try:
        forbid = MS.never_re()
    except MS.ProfileError as e:
        errs.append(f"禁區字沒檢查成：{e}")
    else:
        errs += [f"禁區字「{m.group(0)}」：{t}" for t in texts + real if (m := forbid.search(t))]
    if not real:
        for t in texts:
            if m := REAL_CLAIM.search(t):
                errs.append(f"real_bits 空卻宣稱真實（「{m.group(0)}」）：{t}")
    return errs


def check_text(text: str) -> list[str]:
    """template.yaml rules.script 入口（h23 寫檔當下檢查；不比對 endcard）。"""
    return lint(yaml.safe_load(text) or {})


def main(argv: list[str]) -> int:
    p = pathlib.Path(argv[1])
    f = p / "design/fiction-chat.yaml" if p.is_dir() else p
    if not f.exists():
        print(f"missing: {f}（故事片必備虛構聲明聊天卡）")
        return 2
    spec = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    ec = f.parent / "endcard.yaml"
    ech = (yaml.safe_load(ec.read_text(encoding="utf-8")) or {}).get("channel") if ec.exists() else None
    errs = lint(spec, ech)
    for e in errs:
        print("FAIL", e)
    print("PASS" if not errs else f"{len(errs)} 項違規")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
