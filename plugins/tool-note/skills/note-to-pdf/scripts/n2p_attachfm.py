#!/usr/bin/env python3
"""n2p_attach 的 frontmatter／資產歸檔工具（261208 SizeGate 拆檔）：split_fm／fm_get／fm_set／merged_list／carry_asset。"""
import json, os, re, shutil, sys


def split_fm(raw):
    if raw and raw[0].strip() == '---':
        end = next((i for i in range(1, len(raw)) if raw[i].strip() == '---'), None)
        if end is not None:
            return raw[1:end], raw[end + 1:], end + 1
    return [], raw, 0


def fm_get(fm, key):
    for x in fm:
        m = re.match(rf'^{key}:\s*(.*)$', x)
        if m:
            v = m.group(1).strip()
            try:
                return json.loads(v)
            except ValueError:
                return v.strip('"\'')
    return None


def fm_set(fm, key, val):
    line = f'{key}: {json.dumps(val, ensure_ascii=False)}'
    for i, x in enumerate(fm):
        if re.match(rf'^{key}:', x):
            fm[i] = line; return
    fm.append(line)


def merged_list(fm):
    v = fm_get(fm, 'attach_merged')
    if v is None: return []
    if isinstance(v, list): return v
    return [{'round': None, 'note': str(v)}]  # 261015 舊格式：純字串說明


def carry_asset(md, f, dry):
    """MdAssetCarryLaw（261020）：已歸檔 md（…/references/…）併入圖檔 ⇒ 圖先進 resources/{sub}/{stem}/，連結指過去。"""
    md, f = os.path.abspath(md), os.path.abspath(f)
    parts = md.split(os.sep)
    if 'references' not in parts:
        return f
    i = len(parts) - 1 - parts[::-1].index('references')
    dst_dir = os.sep.join(parts[:i] + ['resources'] + parts[i + 1:-1] + [os.path.splitext(parts[-1])[0]])
    dst = os.path.join(dst_dir, os.path.basename(f))
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'note-import', 'scripts'))
    from ni_locate import inbox_root
    from ni_assets import is_ssot
    if is_ssot(f): return f  # 261027 AssetSSOTLaw：已歸檔 resources 內的檔＝SSOT，原地引用不複製（同一張命盤）
    if f == dst or dry: return dst
    os.makedirs(dst_dir, exist_ok=True)
    if os.path.exists(dst):
        print(f'✖ 落點已有同名檔：{dst}', file=sys.stderr); raise SystemExit(2)
    mv = os.path.realpath(f).startswith(str(inbox_root().resolve()) + os.sep)
    (shutil.move if mv else shutil.copy2)(f, dst)
    print(f'MdAssetCarry：{"mv" if mv else "cp"} {f} → {dst}')
    return dst
