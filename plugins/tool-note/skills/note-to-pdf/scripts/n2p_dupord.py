#!/usr/bin/env python3
"""DupOrdinalLaw（請一律修正）：
有序清單行首重複同號「N. N. 」⇒ 收成「N. 」（aimode_turns.js 261027 NestedOlLaw 對 OL 直屬 LI 重複加號之殘留；
擷取器已於 261102 修正，本腳本修既有 md）。只動行首同號重複，圍欄（```）內不動；字不增刪以外的內容一律不改。
用法：n2p_dupord.py <md> [--dry-run]；stdout＝一個 JSON；exit 0（有修／無修皆 0），2＝用法錯誤。
"""
import argparse, json, os, re, sys, tempfile

DUP = re.compile(r'^(\s*)(\d+)\. \2\. ')


def fix(text):
    out, fence, n = [], False, 0
    for line in text.split('\n'):
        if line.lstrip().startswith('```'):
            fence = not fence
        elif not fence:
            new = DUP.sub(r'\1\2. ', line)
            n += new != line
            line = new
        out.append(line)
    return '\n'.join(out), n


def main(argv):
    ap = argparse.ArgumentParser(description='DupOrdinalLaw：行首「N. N. 」收成「N. 」')
    ap.add_argument('md'); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    text = open(a.md, encoding='utf-8').read()
    new, n = fix(text)
    if n and not a.dry_run:   # AtomicWriteLaw：先寫暫存檔再 os.replace
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(a.md)), suffix='.tmp')
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(new)
        os.replace(tmp, a.md)
    print(f'DupOrdinal：{n} 行' + ('（dry-run，未寫入）' if n and a.dry_run else ''), file=sys.stderr)
    print(json.dumps({'ok': True, 'code': 0, 'md': a.md, 'fixed': n, 'dry_run': a.dry_run}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
