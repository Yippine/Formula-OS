#!/usr/bin/env python3
"""ni_assets.py — MdAssetCarryLaw（261020）：md 來源的附屬資源檔隨 md 一併歸檔。

md 來源（如 note-from-google-ai 產出）常把附圖／附件放在旁邊子目錄（`{stem}/`、`附件/`），
以相對連結引用。歸檔時只搬 md 會留下斷連結＋收件匣殘檔，故：
  資產 = md 內本機連結目標（![…](p)／[…](p)，非網址）∪ 同層同主幹目錄 `{stem}/` 全部檔案
  落點 = {C}/resources/{sub}/{stem}/（`{stem}/` 內保留相對子路徑；其餘取檔名）
  連結 = 改寫成「最終 references md → 落點」的相對路徑，角括號包住

Usage:
  ni_assets.py <src-md>                                   列資產（Gate 用；不寫檔），JSON 一行
  ni_assets.py <src-md> --final <ref-md> --res-dir <dir> [--mode mv|cp] [--apply]
      搬（mv 預設）資產到 res-dir，並改寫 <ref-md> 內連結；預設 dry-run
Exit: 0 ok／1 有斷連結或撞名／2 參數錯
"""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ni_dispatch import JUNK_FILES  # noqa: E402
from ni_locate import _is_archived  # noqa: E402

LINK_RE = re.compile(r'(!?\[[^\]\n]*\]\()(<[^>\n]+>|[^)\s]+)((?:\s+"[^"\n]*")?\))')
SKIP_RE = re.compile(r'^(?:[a-z][a-z0-9+.-]*:|#|//)', re.I)  # http:／mailto:／data:／錨點


def _target(tok):
    return tok[1:-1] if tok.startswith('<') and tok.endswith('>') else tok


def is_ssot(p):
    """261027 AssetSSOTLaw：已歸檔容器 resources/ 內的檔＝SSOT（如同一張命盤），原地引用、不搬不複製。"""
    return _is_archived(p, ('resources',))


def _local_links(text, base):
    for m in LINK_RE.finditer(text):
        tok = m.group(2)
        target = _target(tok)
        if not SKIP_RE.match(target):
            yield tok, target, os.path.normpath(os.path.join(base, target))


def collect(md):
    """-> list of {src(abs), rel(落點內相對路徑), tokens[原連結字串]}；missing[斷連結]。"""
    md = os.path.abspath(md)
    base, stem = os.path.dirname(md), os.path.splitext(os.path.basename(md))[0]
    text = open(md, encoding='utf-8').read()
    assets, missing = {}, []

    def add(path, rel, tok=None, ssot=False):
        a = assets.setdefault(path, {'src': path, 'rel': rel, 'tokens': [], 'ssot': ssot})
        if tok and tok not in a['tokens']:
            a['tokens'].append(tok)

    sib = os.path.join(base, stem)
    if os.path.isdir(sib):
        for dp, _, fns in os.walk(sib):
            for fn in fns:
                if fn not in JUNK_FILES:
                    p = os.path.join(dp, fn)
                    add(p, os.path.relpath(p, sib))
    for tok, t, p in _local_links(text, base):
        if not os.path.isfile(p):
            missing.append(t)
            continue
        if p.startswith(sib + os.sep):
            add(p, os.path.relpath(p, sib), tok)
        else:
            add(p, os.path.basename(p), tok, ssot=is_ssot(p))
    return list(assets.values()), missing


def _destination(item, res_dir):
    return os.path.abspath(item['src']) if item['ssot'] else os.path.join(res_dir, item['rel'])


def _transfers(items, res_dir):
    """寫入前的整批落點表：-> (要搬的 (src, dst), 落點→來源, 撞名落點)。"""
    transfers, destinations, clashes = [], {}, set()
    for i in items:
        if i['ssot']:
            continue
        src, dst = os.path.abspath(i['src']), _destination(i, res_dir)
        if destinations.setdefault(os.path.realpath(dst), src) != src or (src != dst and os.path.lexists(dst)):
            clashes.add(dst)
        if src != dst:
            transfers.append((src, dst))
    return transfers, destinations, clashes


def _dangling(text, fin_dir, transfers, destinations, mode):
    """改寫後的正文裡，搬完會指不到檔的本機連結。"""
    moved = {os.path.realpath(src) for src, _ in transfers if not os.path.islink(src)} if mode == 'mv' else set()
    links = ((target, path, os.path.realpath(path)) for _, target, path in _local_links(text, fin_dir))
    return [target for target, path, real in links
            if real not in destinations and (real in moved or not os.path.isfile(path))]


def carry(src_md, final_md, res_dir, mode='mv', apply=False):
    items, missing = collect(src_md)
    res_dir = os.path.abspath(res_dir)
    fin_dir = os.path.dirname(os.path.abspath(final_md))
    text = open(final_md, encoding='utf-8').read() if os.path.exists(final_md) else ''
    plan = []
    transfers, destinations, clashes = _transfers(items, res_dir)
    for i in items:
        dst = _destination(i, res_dir)
        plan.append(f"  ref  {i['src']}（SSOT 原地引用）" if i['ssot'] else f"  {mode}  {i['src']} → {dst}")
        new_tok = '<' + (os.path.relpath(os.path.realpath(dst), os.path.realpath(fin_dir)) if i['ssot']
                         else os.path.relpath(dst, fin_dir)) + '>'
        for tok in i['tokens']:
            text = re.sub(r'(!?\[[^\]\n]*\]\()' + re.escape(tok) + r'((?:\s+"[^"\n]*")?\))',
                          lambda m: m.group(1) + new_tok + m.group(2), text)
    print(f'MdAssetCarry：{len(items)} 檔 → {res_dir}' + ('' if apply else '（dry-run）'))
    print('\n'.join(plan) if plan else '  （無附屬資源）')
    for t in missing:
        print(f'⚠ 斷連結（來源已不存在）：{t}')
    for dst in sorted(clashes):
        print(f'✖ 落點撞名：{dst}，請 --rename 或先移除')
    if clashes or missing:
        return 1
    bad = _dangling(text, fin_dir, transfers, destinations, mode)
    if bad:
        print(f'✖ 改寫後仍有斷連結：{bad}')
        return 1
    if apply and items:
        for src, dst in transfers:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            (shutil.move if mode == 'mv' else shutil.copy2)(src, dst)
        open(final_md, 'w', encoding='utf-8').write(text)
        sib = os.path.join(os.path.dirname(os.path.abspath(src_md)), os.path.splitext(os.path.basename(src_md))[0])
        if mode == 'mv' and os.path.isdir(sib):
            for dp, _, _ in sorted(os.walk(sib), key=lambda w: -len(w[0])):
                for j in JUNK_FILES & set(os.listdir(dp)):
                    os.remove(os.path.join(dp, j))
                if not os.listdir(dp):
                    os.rmdir(dp)
        bad = [t for t in collect(final_md)[1]]
        if bad:
            print(f'✖ 改寫後仍有斷連結：{bad}')
            return 1
        print('✅ 連結全數可解析')
    return 0


def main(argv):
    if not argv or argv[0].startswith('-'):
        print(__doc__, file=sys.stderr)
        return 2
    src = argv[0]
    opt = {k: argv[i + 1] for i, k in enumerate(argv) if k in ('--final', '--res-dir', '--mode') and i + 1 < len(argv)}
    if '--final' not in opt:
        items, missing = collect(src)
        print(json.dumps({'md': os.path.abspath(src), 'assets': [{'src': i['src'], 'rel': i['rel']} for i in items],
                          'missing': missing}, ensure_ascii=False))
        return 1 if missing else 0
    if '--res-dir' not in opt or opt.get('--mode', 'mv') not in ('mv', 'cp'):
        print(__doc__, file=sys.stderr)
        return 2
    return carry(src, opt['--final'], opt['--res-dir'], opt.get('--mode', 'mv'), '--apply' in argv)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
