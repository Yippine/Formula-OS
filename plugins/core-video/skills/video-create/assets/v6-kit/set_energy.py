#!/usr/bin/env python3
"""在 design/spec.py 每幕 dict 開頭插入／覆寫 'E'、'low'（能量包絡）。用法：set_energy.py <spec.py> s1=E3 s9=low ...（low＝E0＋low）"""
import re, sys
p = sys.argv[1]; s = open(p).read()
for kv in sys.argv[2:]:
    sid, e = kv.split('=')
    s = re.sub(r"(\{'id': '%s', )(?:'E': '[^']*', )?(?:'low': True, )?" % re.escape(sid), r"\1", s)
    ins = "'E': 'E0', 'low': True, " if e == 'low' else "'E': '%s', " % e
    s, n = re.subn(r"(\{'id': '%s', )" % re.escape(sid), r"\g<1>" + ins, s)
    if not n: sys.exit('no scene ' + sid)
open(p, 'w').write(s); print('ok')
