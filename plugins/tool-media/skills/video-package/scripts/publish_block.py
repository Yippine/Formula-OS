#!/usr/bin/env python3
"""publish_block.py — 由 publish/metadata.md（video-script-template ⑥）＋out/credits.txt 組平台說明欄（製作聖經 v5 §十）。

用法：
  publish_block.py <video_dir> [--out publish/youtube-description.txt] [--json]

輸出：說明欄純文字＝說明欄段（承諾＋章節＋簽名）＋配樂署名（credits.txt 整段優先，否則 metadata.md 段）＋AI 標示一行。
退出碼：0 成功｜2 缺 publish/metadata.md｜3 缺必要段（說明欄／AI 標示）或配樂署名為空（有配樂時）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

NEED = ("說明欄", "AI 標示")


def sections(md: str) -> dict:
    """`## 標題` 切段；略過 frontmatter 與 ``` 圍欄行本身（骨架範本外層）。"""
    md = re.sub(r"\A---\n.*?\n---\n", "", md, flags=re.S)
    out, cur = {}, None
    for line in md.splitlines():
        if line.strip().startswith("```"):
            continue
        m = re.match(r"^##\s+(.+?)\s*(（.*）)?\s*$", line)
        if m:
            cur = m.group(1).strip()
            out[cur] = []
            continue
        if cur is not None:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def ai_line(text: str) -> str:
    """AI 標示段：取說明欄要放的那一行（含「生成」字樣者），否則整段。"""
    for line in text.splitlines():
        line = line.strip("-• ").strip()
        if "說明欄一行" in line and "：" in line:
            return line.split("：", 1)[1].strip()
    return text.strip()


def credited(desc: str, music: str) -> bool:
    """說明欄是否已含全部署名：逐一比對來源網址（不看授權頁網址；沒有來源網址＝無法判定，照貼）。"""
    urls = [u.rstrip(".,;)）") for u in re.findall(r"https?://([^\s）)]+)", music)]
    urls = [u for u in urls if not u.startswith("creativecommons.org/")]
    return bool(urls) and all(re.search(re.escape(u) + r"(?![\w/-])", desc) for u in urls)


def build(vd: Path) -> tuple[int, dict]:
    pub = vd / "publish" / "metadata.md"
    if not pub.is_file():
        return 2, {"error": "缺 %s（/text-to-template video-script --variant publish）" % pub}
    sec = sections(pub.read_text(encoding="utf-8"))
    missing = [k for k in NEED if not sec.get(k)]
    credits = vd / "out" / "credits.txt"
    music = credits.read_text(encoding="utf-8").strip() if credits.is_file() else sec.get("配樂署名", "").strip()
    if missing:
        return 3, {"error": "metadata.md 缺段：%s" % "、".join(missing)}
    parts = [sec["說明欄"]]
    if music and not credited(sec["說明欄"], music):   # 舊片說明欄已自帶署名／AI 標示 → 不重複貼
        parts.append("Music / 配樂：\n" + music)
    ai = ai_line(sec["AI 標示"])
    if ai not in sec["說明欄"]:
        parts.append(ai)
    return 0, {"text": "\n\n".join(p for p in parts if p).strip() + "\n", "title": sec.get("標題", ""),
               "music_from": "credits.txt" if credits.is_file() else "metadata.md"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video_dir")
    ap.add_argument("--out", default="publish/youtube-description.txt")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    vd = Path(a.video_dir)
    rc, res = build(vd)
    if rc == 0:
        dst = vd / a.out if not Path(a.out).is_absolute() else Path(a.out)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(dst.suffix + ".tmp")
        tmp.write_text(res["text"], encoding="utf-8")
        tmp.replace(dst)
        res["out"] = str(dst)
    print(json.dumps({k: v for k, v in res.items() if k != "text"} | {"rc": rc}, ensure_ascii=False) if a.json
          else (res.get("out") or res.get("error")))
    return rc


if __name__ == "__main__":
    sys.exit(main())
