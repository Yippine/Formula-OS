"""n2p_table.py — md 管線表格切分（自 n2p_build.render_lines 抽出，SizeLaw）。
TableSplitLaw：連續 `|` 行中再遇分隔列（`|---|`）＝上一列是新表表頭 ⇒ 拆成兩張；空行在前段處理被吃掉時兩表不得併成一張。"""
import re

SEP = re.compile(r'[|:\-\s]+')


def md_tables(lines, i):
    """lines＝[(text, ln)]，自 i 起吃連續 `|` 行 → ([rows, …], 新 i)；rows＝[[cell, …], …]，分隔列不入 rows。"""
    tables, rows = [], []
    while i < len(lines) and lines[i][0].strip().startswith('|'):
        r = lines[i][0].strip()
        if SEP.fullmatch(r) and '-' in r:
            if len(rows) >= 2:
                tables.append(rows[:-1]); rows = rows[-1:]
        else:
            rows.append([c.strip() for c in r.strip('|').split('|')])
        i += 1
    tables.append(rows)
    return tables, i
