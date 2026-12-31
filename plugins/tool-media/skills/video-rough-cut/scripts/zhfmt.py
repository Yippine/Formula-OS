#!/usr/bin/env python3
"""中文逐字稿排版律（SpacingLaw）：CJK ⟷ 半形英數之間補一空格；全形標點恆不空。

Usage: import zhfmt; zhfmt.spacing(text)   |   zhfmt.py "文字"
規則（確定性，管線自動套用；大小寫屬編輯判斷不在此律）：
 1. CJK 與 [A-Za-z0-9] 相鄰 → 補空格（雙向）
 2. CJK 後接 .claude / #tag / @user / ~/path 這類符號起頭的 latin token → 補空格
 3. 兩側皆 CJK 的半形 ,?!;: → 轉全形（句點因 URL/小數點歧義不轉）
"""
import re
import sys

CJK = r"一-鿿㐀-䶿"
_HALF2FULL = {",": "，", "?": "？", "!": "！", ";": "；", ":": "："}


def spacing(s):
    s = re.sub(rf"(?<=[{CJK}]),(?=[{CJK}])", "，", s)
    s = re.sub(rf"(?<=[{CJK}])\?(?=[{CJK}])", "？", s)
    s = re.sub(rf"(?<=[{CJK}])!(?=[{CJK}])", "！", s)
    s = re.sub(rf"(?<=[{CJK}]);(?=[{CJK}])", "；", s)
    s = re.sub(rf"(?<=[{CJK}]):(?=[{CJK}])", "：", s)
    s = re.sub(rf"([{CJK}])([A-Za-z0-9])", r"\1 \2", s)
    s = re.sub(rf"([A-Za-z0-9])([{CJK}])", r"\1 \2", s)
    s = re.sub(rf"([{CJK}])([.#@~/][A-Za-z0-9]|~/)", r"\1 \2", s)
    return s


if __name__ == "__main__":
    print(spacing(sys.argv[1]))
