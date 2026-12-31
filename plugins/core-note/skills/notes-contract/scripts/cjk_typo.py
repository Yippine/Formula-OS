#!/usr/bin/env python3
"""CJKTypographyLaw（note-io-laws L7，260929）：中文排版正規化，零 LLM、決定性。
①中文語境半形標點 → 全形（, ; : ? ! ( )）②全形標點兩側不留空白 ③中文與半形英數之間補一個空白 ④中文語境關係符號 = ≈ ≠ ≤ ≥ 兩側一空白、算式內運算子不加（261004）。
保護區（原樣不動）：指令列 key=value／--flag=value（261009：--zone=us-central1-a 曾被加成「--zone = …」）、行首 md 語法標記＋其後語法空格（# 標題／- * + 列表／1. 編號／> 引用，260929）、網址、md 圖片前導 `![…](`（261015：「！[命盤]」致圖片失效）、md 連結目標 `](…)`、HTML 標籤、`--code` 時的反引號行內碼。
用法：python3 cjk_typo.py [--code] < in > out ｜ cjk_typo.py [--code] -i in -o out [--json]（原子寫入＋單一 JSON 結果行）｜ cjk_typo.py --selftest
程式內：from cjk_typo import typo；typo(s, protect_code=True)"""
import re
import sys

CJK = r'㐀-鿿豈-﫿'
FULL = '，。、；：？！（）「」『』《》〈〉…—“”‘’'
H2F = {',': '，', ';': '；', ':': '：', '?': '？', '!': '！'}
_PROTECT = r'^[ \t]*(?:(?:>[ \t]*)+(?:(?:#{1,6}|[-*+]|\d{1,3}[.)])[ \t]+)?|(?:#{1,6}|[-*+]|\d{1,3}[.)])[ \t]+)|!(?=\[[^\]\n]*\]\()|https?://[^\s)）\]」]+|\]\(<[^<>\n]*>\)|\]\([^)\s]*\)|<[^<>\n]{1,40}>|(?<![\w-])-{0,2}[A-Za-z_][\w.-]*[A-Za-z0-9_]=(?:"[^"\n]*"|\x27[^\x27\n]*\x27|[^\s|，。；）]+)'
_CTX = f'[{CJK}{re.escape(FULL)}]'


def _parens(s):
    def rep(m):
        a, inner, b = s[max(0, m.start() - 1):m.start()], m.group(1), s[m.end():m.end() + 1]
        if re.search(f'[{CJK}]', inner) or re.fullmatch(_CTX, a or 'x') or re.fullmatch(_CTX, b or 'x'):
            return f'（{inner}）'
        return m.group(0)
    return re.sub(r'\(([^()\n]{0,200})\)', rep, s)


def _punct(s):
    out = list(s)
    for i, c in enumerate(s):
        if c not in H2F:
            continue
        prev = next((x for x in reversed(s[:i]) if x != ' '), '')
        nxt = next((x for x in s[i + 1:] if x != ' '), '')
        if (c == ',' and re.match(r',\d{3}(?!\d)', s[i:]) and prev.isdigit()) or \
           (c == ':' and re.match(r':\d{2}(?!\d)', s[i:]) and prev.isdigit()):  # 1,000／10:30（260929：36,3 周 非千分位）
            continue
        if c == ',' and re.search(r'\[[\d,\s]*$', s[:i]) and re.match(r'[\d,\s]*\]', s[i + 1:]):  # 引用編號 [3, 4, 6]
            continue
        near = c in ',;' and s[i - 1:i].isdigit() and s[i + 1:i + 2].isdigit() and re.search(f'[{CJK}]', s[max(0, i - 6):i + 7])
        if near or re.fullmatch(_CTX, prev or 'x') or re.fullmatch(_CTX, nxt or 'x') or (c in '?!' and prev in '?!？！'):
            out[i] = H2F[c]
    return ''.join(out)


def _ellipsis(s):
    """260929：中文語境 `...`／`。。。` → 全形刪節號「……」（其前後空白由全形規則去除）。"""
    return re.sub(f'(?<=[{CJK}{re.escape(FULL)}])[ \\t]*(?:\\.{{3,}}|。{{3,}})|(?:\\.{{3,}}|。{{3,}})(?=[ \\t]*[{CJK}])', '……', s)


def _relation(s):
    """261004：中文語境的關係符號（= ≈ ≠ ≤ ≥）兩側各一空白；算式內 + - * / 不加（算式視為一個半形詞，如 (1/(1+4))*100%）。
    緊鄰全形標點／行首／已有空白者不動（「4X9」=36 照舊）；純英數行不套。"""
    if not re.search(f'[{CJK}]', s):
        return s
    return re.sub(f'(?<=[^\\s=<>!{re.escape(FULL)}])[=≈≠≤≥](?=[^\\s=>{re.escape(FULL)}])', lambda m: f' {m.group(0)} ', s)


def _plain(s):
    s = _relation(_punct(_parens(_ellipsis(s))))
    s = re.sub(f'(?<=\\S)[ \\t]+(?=[{re.escape(FULL)}])|(?<=[{re.escape(FULL)}])[ \\t]+(?=\\S)', '', s)
    s = re.sub(f'([{CJK}])([A-Za-z0-9])', r'\1 \2', s)
    s = re.sub(f'([A-Za-z0-9%])([{CJK}])', r'\1 \2', s)
    return s


def typo(s, protect_code=True):
    pat = _PROTECT + (r'|`[^`\n]*`' if protect_code else '')
    out, pos = [], 0
    for m in re.finditer(pat, s, re.M):
        out.append(_plain(s[pos:m.start()])); out.append(m.group(0)); pos = m.end()
    out.append(_plain(s[pos:]))
    return ''.join(out)


def _selftest():
    cases = [
        ('=18,為1周8次;30多歲「2X9」', '=18，為 1 周 8 次；30 多歲「2X9」'),
        ('閱讀能力(理解能力): 取決於練習時間。', '閱讀能力（理解能力）：取決於練習時間。'),
        ('約 1,000 人，10:30 開始', '約 1,000 人，10:30 開始'),
        ('這是一個數字（4 天）', '這是一個數字（4 天）'),
        ('14天後 90%的人', '14 天後 90% 的人'),
        ('查看日誌 | gcloud ssh vm --zone=us-central1-a --command="<指令>" |', '查看日誌 | gcloud ssh vm --zone=us-central1-a --command="<指令>" |'),
        ('指數=100%', '指數 = 100%'),
        ('稱為「快速記憶」(Quick recall),這意味', '稱為「快速記憶」（Quick recall），這意味'),
        ('嗎!?因為', '嗎！？因為'),
        ('見 [官網](https://a.b/c?d=1,2) 說明', '見 [官網](https://a.b/c?d=1,2) 說明'),
        ('f(x) = y, z', 'f(x) = y, z'),
        ('能力。 [3, 4, 6]', '能力。[3, 4, 6]'),
        ('裂傷。<br>2. 注意', '裂傷。<br>2. 注意'),
        ('「4X9」=36,3周6次;以此', '「4X9」=36，3 周 6 次；以此'),
        ('好神奇... 正常人', '好神奇……正常人'),
        ('等等…… 然後', '等等……然後'),
        ('wait... ok', 'wait... ok'),
        ('##### 「九九乘法表」是', '##### 「九九乘法表」是'),
        ('甲指數=100%\t乙指數=(1/(1+4))*100%=20%', '甲指數 = 100%\t乙指數 = (1/(1+4))*100% = 20%'),
        ('x=1, y==2', 'x=1, y==2'),
        ('照片 [01 - 封面](<../r/示範相簿/01 - 封面.jpeg>) 顯示', '照片 [01 - 封面](<../r/示範相簿/01 - 封面.jpeg>) 顯示'),
        ('前文。![我的圖表](<a/我的圖表.jpeg>)', '前文。![我的圖表](<a/我的圖表.jpeg>)'),
        ('太好了![1]', '太好了！[1]'),
        ('前文\n- 「A」項\n> 「引」言\n1. 「甲」', '前文\n- 「A」項\n> 「引」言\n1. 「甲」'),
    ]
    bad = [(a, typo(a), b) for a, b in cases if typo(a) != b]
    for a, got, b in bad:
        print(f'❌ {a!r} → {got!r}（預期 {b!r}）')
    print(f'cjk_typo selftest {len(cases) - len(bad)}/{len(cases)} OK')
    return not bad


def _atomic_write(path: str, text: str) -> None:
    """AtomicWriteLaw（同 note_inbox.atomic_write；本檔免依賴兄弟模組）：同目錄暫存檔 → os.replace。"""
    import os
    import tempfile
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix='.' + os.path.basename(path)[:40] + '.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


INTERNAL = 1   # FetchExitLaw 碼表（SSOT＝fetch_common.py）


def _cli(argv) -> int:
    import argparse
    import json
    ap = argparse.ArgumentParser(prog='cjk_typo.py', description='L7 CJKTypographyLaw 顯示層排版（預設 stdin → stdout）')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--code', action='store_true', help='保護 code span／區塊')
    ap.add_argument('-i', '--input', help='讀此檔（預設 stdin）')
    ap.add_argument('-o', '--out', help='原子寫入此檔（預設 stdout）')
    ap.add_argument('--json', action='store_true', help='Law 22 P1：stdout 只印單一 JSON 結果行（需 --out）')
    a = ap.parse_args(argv)
    if a.selftest:
        return 0 if _selftest() else INTERNAL   # 自測失敗＝內部錯
    def emit(code, **kw):
        if a.json:
            st = {0: 'ok', 2: 'usage_error', 5: 'not_found'}.get(code, 'internal_error')
            print(json.dumps({'ok': code == 0, 'code': code, 'status': st, **kw}, ensure_ascii=False))
        return code
    if a.json and not a.out:
        print('--json 需搭配 --out', file=sys.stderr)
        return emit(2, reason='--json 需搭配 --out')
    if a.input:
        try:
            with open(a.input, encoding='utf-8') as fh:
                src = fh.read()
        except FileNotFoundError:
            print(f'檔案不存在：{a.input}', file=sys.stderr)
            return emit(5, path=a.input)
    else:
        src = sys.stdin.read()
    out = typo(src, protect_code=a.code)
    if a.out:
        _atomic_write(a.out, out)
        return emit(0, path=a.out, changed=out != src)
    sys.stdout.write(out)
    return 0


if __name__ == '__main__':
    sys.exit(_cli(sys.argv[1:]))
