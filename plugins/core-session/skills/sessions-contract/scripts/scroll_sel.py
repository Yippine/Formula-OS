#!/usr/bin/env python3
"""scroll_sel.py — 選擇器寬鬆分隔（LooseSel）。
擁有者：卡 260101-demo-0e386e。

`{acs}/{turn}/{item}` 與卷軸指標 `{acs} | {turn} | {item}` 兩種分隔都收，分隔符兩旁有無空格皆可，可混用：
  a/414/Q1 ≡ a / 414 / Q1 ≡ a|414|Q1 ≡ a | 414|Q1 ≡ a / 414 | Q1 → a/414/Q1
只收「前一段以英數結尾、後一段以數字或 S／D／T／Q 編號開頭」的分隔，路徑（`/.ai-core/…`）與一般文字不受影響。
唯一掛點：scroll_model._sel_tokens（consume、hub --add／--drop、scroll unit 共用）。

SrcFromLabel：中心單位標頭／指標可帶來源標註「（來自 {子卡}）」——選擇器、指標解析一律先剝掉
（NFKC 後全形括號成半形，兩式都收）；FROM_RE／unfrom／from_of 是剝除與取回標註的唯一入口（標註產生見 scroll_src）。"""
import re

LOOSE_RE = re.compile(r"(?<=[0-9A-Za-z])[ \t]*\\?[|｜/][ \t]*(?=\d|[SDTQRNIW](?:\d|\b))")


FROM_RE = re.compile(r"[ \t]*[（(][ \t]*來自[^）)\]\n]*[）)]")


def unfrom(s):
    """剝掉來源標註「（來自 …）」（選擇器／指標比對前）。"""
    return FROM_RE.sub("", s or "")


def from_of(s):
    """取回字串中的來源標註（含括號、去前導空白）；沒有 → ""。"""
    m = FROM_RE.search(s or "")
    return m.group(0).strip() if m else ""


def loose(s):
    return LOOSE_RE.sub("/", unfrom(s))
