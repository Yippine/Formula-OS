#!/usr/bin/env python3
"""outro_sig.py — OutroSigLaw 機器化：片尾結尾語 SSOT＝creator-profile `channels.{ch}.tagline_lines`，講稿不再手抄。
  outro_sig.py inject <script.tts.md> --channel CH --lang zh|en   # 帶入／刷新 `# outro-sig:begin`…`# outro-sig:end` 區塊（無區塊則附在檔尾）
  outro_sig.py check  <script…> --channel CH                       # 稿內出現「他頻道」標語句（舊簽名）→ OUTRO_SIG_STALE，exit 1
tts_prep_v6.py `--outro-channel`、video-audit `outro_sig_gate.py` 皆呼叫本模組。profile 路徑：AI_CORE_USER_DIR／~/.ai-core `config/creator-profile.md`。
"""
import argparse, os, re, sys
from pathlib import Path

import yaml

BEGIN, END = "# outro-sig:begin", "# outro-sig:end"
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


_NORM = re.compile(r"[^0-9A-Za-z㐀-鿿豈-﫿]+")


def profile_path():
    ul = os.environ.get("SESSION_VIEWS_AI_CORE") or os.environ.get("AI_CORE_USER_DIR")
    return _aic_cfg("creator-profile.md", ul or None, user=True)


def load_channels(path=None):
    """creator-profile「## 片尾卡」yaml 區塊 → {頻道: {tagline_lines: [[style, text]…], …}}。"""
    t = Path(path or profile_path()).read_text(encoding="utf-8")
    m = re.search(r"^## 片尾卡.*?^```yaml\n(.*?)^```", t, re.S | re.M)
    if not m:
        raise ValueError("creator-profile 缺「## 片尾卡」yaml 區塊")
    d = yaml.safe_load(m.group(1)) or {}
    return (d.get("endcard", d).get("channels") or {})


def norm(s):
    return _NORM.sub("", str(s or "")).lower()


def resolve_lines(chcfg, slug=None):
    """依片 slug 解析結尾語：`tagline_versions: [{from_slug, tagline_lines}…]`，取 from_slug ≤ slug 中最大者；
    無 slug 或無命中＝舊 `tagline_lines`（已公開片 001／002 不變）。slug 以 YYMMDD 開頭，字串序＝時序。"""
    chcfg = chcfg or {}
    if slug:
        hit = [v for v in chcfg.get("tagline_versions") or [] if v.get("from_slug") and str(v["from_slug"]) <= str(slug)]
        if hit:
            return max(hit, key=lambda v: str(v["from_slug"])).get("tagline_lines") or []
    return chcfg.get("tagline_lines") or []


def all_lines(chcfg):
    """該頻道所有版本的結尾語（舊版＋各版本）。"""
    chcfg = chcfg or {}
    out = list(chcfg.get("tagline_lines") or [])
    for v in chcfg.get("tagline_versions") or []:
        out += v.get("tagline_lines") or []
    return out


def tagline(channels, ch, slug=None):
    lines = resolve_lines(channels.get(ch), slug)
    if not lines:
        raise ValueError(f"creator-profile channels.{ch}.tagline_lines 未設（結尾語 SSOT）")
    return [(s, t) for s, t in lines]


def outro_line(channels, ch, lang, slug=None):
    """→ 一行 TTS 稿：人聲語言在左、譯文在右（`左 ‖ 右`）。zh 行＝非 en 樣式，en 行＝en 樣式。"""
    ls = tagline(channels, ch, slug)
    zh = "".join(t for s, t in ls if s != "en")
    en = " ".join(t for s, t in ls if s == "en")
    if not en:
        return zh
    return f"{en} ‖ {zh}" if lang == "en" else f"{zh} ‖ {en}"


def block(channels, ch, lang, slug=None):
    return [f"{BEGIN} ch={ch} lang={lang}（由 creator-profile channels.{ch}.tagline_lines 自動帶入，勿手改）", outro_line(channels, ch, lang, slug), END]


def inject(text, channels, ch, lang, slug=None):
    new = block(channels, ch, lang, slug)
    lines = text.splitlines()
    try:
        i = next(k for k, l in enumerate(lines) if l.startswith(BEGIN))
        j = next(k for k in range(i, len(lines)) if lines[k].startswith(END))
        lines[i:j + 1] = new
    except StopIteration:
        lines += new
    return "\n".join(lines) + "\n"


def stale_hits(text, channels, ch, slug=None):
    """稿內含「他頻道」標語句（正規化後 ≥ 5 字、且不是本頻道標語的一部分）→ [(他頻道, 句)]。標記區塊內不重複計。"""
    mine = {norm(t) for _, t in resolve_lines(channels.get(ch), slug)}
    body = norm("\n".join(l for l in text.splitlines() if not l.startswith("#")))
    hits = []
    for other, cfg in channels.items():
        for _, t in (all_lines(cfg) if (other != ch or slug) else []):   # 本頻道：給 slug 時舊版句也算殘留
            n = norm(t)
            if len(n) >= 5 and n not in mine and n in body:
                hits.append((other, t))
    return hits


def block_drift(text, channels, ch, slug=None):
    """區塊內容與現行 tagline_lines 不一致（改頻道簽名後忘了重帶）→ 訊息 list。"""
    lines = text.splitlines()
    out = []
    for i, l in enumerate(lines):
        if l.startswith(BEGIN):
            m = re.search(r"lang=(\w+)", l)
            want = outro_line(channels, ch, m.group(1) if m else "zh", slug)
            if i + 1 >= len(lines) or lines[i + 1] != want:
                out.append(f"結尾語區塊與 channels.{ch}.tagline_lines 不一致（重跑 outro_sig.py inject）")
    return out


def check(text, channels, ch, slug=None):
    msgs = [f"OUTRO_SIG_STALE 稿內殘留「{o}」頻道標語「{t}」（現頻道 {ch}）" for o, t in stale_hits(text, channels, ch, slug)]
    return msgs + [f"OUTRO_SIG_STALE {m}" for m in block_drift(text, channels, ch, slug)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["inject", "check"]); ap.add_argument("files", nargs="+")
    ap.add_argument("--channel", required=True); ap.add_argument("--lang", choices=["zh", "en"], default="zh")
    ap.add_argument("--profile"); ap.add_argument("--slug", help="片 slug：依 tagline_versions.from_slug 選結尾語版本（003 起新句）")
    a = ap.parse_args(argv)
    chs = load_channels(a.profile)
    if a.cmd == "inject":
        p = Path(a.files[0]); p.write_text(inject(p.read_text(encoding="utf-8"), chs, a.channel, a.lang, a.slug), encoding="utf-8")
        print(f"outro-sig 已帶入 {p}（{a.channel}/{a.lang}）")
        return 0
    bad = [f"{f}: {m}" for f in a.files for m in check(Path(f).read_text(encoding="utf-8"), chs, a.channel, a.slug)]
    print("\n".join(bad) if bad else "OUTRO_SIG_OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
