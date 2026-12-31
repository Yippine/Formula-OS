#!/usr/bin/env python3
"""把一部零素材程式片的片尾片名改成雙語（英文在上、中文在下）。
用法：bilingual_title.py <片目錄> "<English Title>"
做法：在頁面最前面插一小段程式，攔截畫中文字的那一步——中文縮到八成並往下移，上方補一行英文。
舊頁面另存 comp/index.zh-title.html（不刪）；已改過的片會略過。改完要重跑 meta.py 與 render.py full。"""
import json
import pathlib
import sys

MARK = "/* fos:bilingual-title */"
SHIM = MARK + """ (() => {
  const P = CanvasRenderingContext2D.prototype, ft = P.fillText, EN = __EN__, seen = new WeakSet();
  P.fillText = function (s, x, y, ...r) {
    if (!/[\\u3400-\\u9fff]/.test(String(s))) return ft.call(this, s, x, y, ...r);
    const c = this.canvas, W = c.width, m = /([\\d.]+)px/.exec(this.font), px = m ? parseFloat(m[1]) : c.height * 0.45;
    if (!seen.has(c)) {
      seen.add(c); this.save();
      let ep = px * 0.36; const fam = '"Cormorant Garamond","EB Garamond","Noto Serif","DejaVu Serif",Georgia,serif';
      const ch = [...EN]; let tot = 0;
      for (let k = 0; k < 2; k++) {
        this.font = '500 ' + ep + 'px ' + fam;
        tot = ch.reduce((a, q) => a + this.measureText(q).width, 0) + ep * 0.22 * (ch.length - 1);
        if (tot > W * 0.9) ep *= W * 0.9 / tot; else break;
      }
      this.textAlign = 'left'; this.textBaseline = 'middle';
      let cx = W / 2 - tot / 2;
      for (const q of ch) { ft.call(this, q, cx, y - px * 0.62); cx += this.measureText(q).width + ep * 0.22; }
      this.restore();
    }
    this.save(); this.translate(W / 2, y + px * 0.2); this.scale(0.8, 0.8); this.translate(-W / 2, -y);
    ft.call(this, s, x, y, ...r); this.restore();
  };
})();
"""


def main():
    vd, en = pathlib.Path(sys.argv[1]), sys.argv[2]
    p = vd / "comp/index.html"
    s = p.read_text(encoding="utf-8")
    if MARK in s:
        print("已是雙語，略過：", vd.name); return 0
    key = "'use strict';"
    if s.count(key) < 1:
        print("找不到插入點（'use strict';）：", vd.name); return 2
    bak = vd / "comp/index.zh-title.html"
    if not bak.exists():
        bak.write_text(s, encoding="utf-8")
    i = s.index(key) + len(key)
    p.write_text(s[:i] + "\n" + SHIM.replace("__EN__", json.dumps(en)) + s[i:], encoding="utf-8")
    print("已改雙語：", vd.name, "｜", en); return 0


if __name__ == "__main__":
    sys.exit(main())
