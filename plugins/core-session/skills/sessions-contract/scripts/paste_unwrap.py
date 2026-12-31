"""paste_unwrap：整段貼上的斜線指令拆外層標籤（送出回覆的各消費端共用）。"""
import re

PASTE_HEAD_RE = re.compile(r"\s*((?:<pasted_content\b[^>]*>\s*)+)(?=/(?:[\w-]+:)?session-)")


def unpaste(text):
    """整段貼上的指令：開頭的 <pasted_content …> 後面緊接 /session-… → 拆掉這幾層標籤，讓指令回到開頭；其他文字原樣。
    （外層標籤讓行首判斷全部落空，首頁改動沒送出也沒提示。
    hooks/aicore_paths.py 與 sessions-contract/scripts/paste_unwrap.py 各一份，test_reply_pasted 比對兩份相同。）"""
    text = text or ""
    head = PASTE_HEAD_RE.match(text)
    if not head:
        return text
    rest = text[head.end():]
    for attrs in re.findall(r"<pasted_content\b([^>]*)>", head[1]):
        rest = re.sub(r"\n?</pasted_content%s>" % re.escape(attrs), "", rest, count=1)
    return rest
