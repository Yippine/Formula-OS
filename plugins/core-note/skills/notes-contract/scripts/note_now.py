#!/usr/bin/env python3
"""note_now.py（261008）：note frontmatter 時間戳（created／modified）唯一產生器——ISO 8601＋locale 時區偏移，禁寫死 +08:00。
時區＝.ai-core/config/locale.json default.timezone（查找序：$AI_CORE_LOCALE_JSON → 使用者人格帳本 personas/{使用者}/ledgers/locale.json）；
皆無 ⇒ 系統本地時區＋stderr WARN（不靜默假設任何地區）。
用法：note_now.py [--from <path>]（取檔案 mtime，對應 stat Modify）[--date]（只出 YYYY-MM-DD）[--json]（單一 JSON 結果行）| --selftest
模組：from note_now import now_iso, locale_tz"""
import datetime, json, os, sys



# >>> CfgRelocateStub v1（SSOT＝core-foundation hooks/persona_paths.config_path；ConfigRelocateLaw P4 261127）
def _aic_cfg(name, base=None, user=False):
    """config 檔讀寫口：新址 personas/{fos|使用者人格}/ledgers/{name}（*.local.json → personas/fos/secrets/）；
    TransitionReadLaw：舊址 config/{name} 仍在且新址未搬 → 舊址，其餘（含寫入）一律新址。"""
    import re as _re
    from pathlib import Path as _P
    b = _P(base).expanduser() if base else _P.home() / ".ai-core"
    who = "fos"
    if user:
        who = "ray"
        for p in sorted((b / "personas").glob("*/PERSONA.md")):
            try:
                if _re.search(r"^class:\s*user\b", p.read_text(encoding="utf-8")[:4000], _re.M):
                    who = p.parent.name
                    break
            except OSError:
                pass
    new = b / "personas" / who / ("secrets" if name.endswith(".local.json") else "ledgers") / name
    old = b / "config" / name
    return old if old.exists() and not new.exists() else new
# <<< CfgRelocateStub


def locale_tz():
    for p in (os.environ.get('AI_CORE_LOCALE_JSON', ''), str(_aic_cfg('locale.json', user=True))):
        if p and os.path.exists(p):
            name = json.load(open(p, encoding='utf-8')).get('default', {}).get('timezone')
            if name:
                from zoneinfo import ZoneInfo
                return ZoneInfo(name)
    print('WARN note_now: 找不到 locale.json timezone，改用系統本地時區', file=sys.stderr)
    return datetime.datetime.now().astimezone().tzinfo


def now_iso(ts=None, date_only=False):
    tz = locale_tz()
    d = datetime.datetime.fromtimestamp(ts, tz) if ts is not None else datetime.datetime.now(tz)
    return d.date().isoformat() if date_only else d.isoformat(timespec='seconds')


def _selftest():
    import tempfile
    ok = 0; cases = []
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
        json.dump({'default': {'timezone': 'Asia/Tokyo'}}, f)
    os.environ['AI_CORE_LOCALE_JSON'] = f.name
    cases.append(('Asia/Tokyo ⇒ +09:00', now_iso(0) == '1970-01-01T09:00:00+09:00'))
    json.dump({'default': {'timezone': 'Asia/Taipei'}}, open(f.name, 'w'))
    cases.append(('Asia/Taipei ⇒ +08:00', now_iso(0).endswith('+08:00')))
    cases.append(('--date', now_iso(0, True) == '1970-01-01'))
    os.unlink(f.name)
    for n, p in cases:
        ok += p; print(('✅ ' if p else '❌ ') + n)
    print(f'note_now selftest {ok}/{len(cases)}')
    return 0 if ok == len(cases) else 1


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(prog='note_now.py', description='note frontmatter 時間戳（ISO 8601＋locale 時區）')
    ap.add_argument('--from', dest='src', help='取此檔 mtime（對應 stat Modify）')
    ap.add_argument('--date', action='store_true', help='只出 YYYY-MM-DD')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--json', action='store_true', help='Law 22 P1：stdout 改為單一 JSON {ok,code,status,now}')
    a = ap.parse_args()
    if a.selftest:
        sys.exit(_selftest())
    if a.src and not os.path.exists(a.src):
        print(f'檔案不存在：{a.src}', file=sys.stderr)
        if a.json:
            print(json.dumps({'ok': False, 'code': 5, 'status': 'not_found', 'path': a.src}, ensure_ascii=False))
        sys.exit(5)
    v = now_iso(os.path.getmtime(a.src) if a.src else None, a.date)
    print(json.dumps({'ok': True, 'code': 0, 'status': 'ok', 'now': v}, ensure_ascii=False) if a.json else v)
