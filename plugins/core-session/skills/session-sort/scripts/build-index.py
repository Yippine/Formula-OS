#!/usr/bin/env python3
"""
Build .ai-core/sessions/index.json by scanning all SESSION.md frontmatters.
Usage: python build-index.py [--root /path/to/project]
"""
import json
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path


def parse_frontmatter(text: str) -> dict:
    match = re.match(r'^---\n(.*?)\n---', text, re.DOTALL)
    if not match:
        return {}
    fm: dict = {}
    for line in match.group(1).split('\n'):
        m = re.match(r'^([\w][\w_-]*):\s*(.*)', line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if val.startswith('[') and val.endswith(']'):
            inner = val[1:-1]
            fm[key] = [x.strip().strip('"\'') for x in inner.split(',') if x.strip()]
        elif val.lower() == 'true':
            fm[key] = True
        elif val.lower() == 'false':
            fm[key] = False
        elif val.lower() in ('null', '~', ''):
            fm[key] = None
        else:
            fm[key] = val.strip('"\'')
    return fm


def tz_now() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).strftime('%Y-%m-%dT%H:%M:%S+08:00')


def main():
    root = Path(__file__).resolve().parents[4]
    if '--root' in sys.argv:
        idx = sys.argv.index('--root')
        root = Path(sys.argv[idx + 1]).resolve()

    sessions_dir = root / '.ai-core' / 'sessions'
    index_path = sessions_dir / 'index.json'
    entries = []

    # Active sessions
    for session_md in sorted(sessions_dir.glob('*/SESSION.md')):
        if 'archived' in session_md.parts:
            continue
        try:
            fm = parse_frontmatter(session_md.read_text(encoding='utf-8'))
            entries.append({
                'session_id': fm.get('session_id') or session_md.parent.name,
                'title': fm.get('title') or '',
                'status': 'active',
                'concluded': fm.get('concluded') or False,
                'created': fm.get('created') or '',
                'modified': fm.get('modified') or '',
                'turn_count': int(fm.get('turn_count') or 0),
                'parent': fm.get('parent'),
                'children': fm.get('children') or [],
                'related': fm.get('related') or [],
                'tags': fm.get('tags') or [],
            })
        except Exception as e:
            print(f'  WARN: {session_md}: {e}', file=sys.stderr)

    # Archived sessions
    archived_count = 0
    archived_path = sessions_dir / 'archived'
    if archived_path.exists():
        for session_md in sorted(archived_path.glob('*/SESSION.md')):
            try:
                fm = parse_frontmatter(session_md.read_text(encoding='utf-8'))
                entries.append({
                    'session_id': fm.get('session_id') or session_md.parent.name,
                    'title': fm.get('title') or '',
                    'status': 'archived',
                    'concluded': fm.get('concluded') or True,
                    'created': fm.get('created') or '',
                    'modified': fm.get('modified') or '',
                    'turn_count': int(fm.get('turn_count') or 0),
                    'parent': fm.get('parent'),
                    'children': fm.get('children') or [],
                    'related': fm.get('related') or [],
                    'tags': fm.get('tags') or [],
                })
                archived_count += 1
            except Exception as e:
                print(f'  WARN: {session_md}: {e}', file=sys.stderr)

    active_count = len(entries) - archived_count
    index = {
        'generated_at': tz_now(),
        'total_active': active_count,
        'total_archived': archived_count,
        'entries': entries,
    }

    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'✅ {index_path}')
    print(f'   {active_count} active  {archived_count} archived')


if __name__ == '__main__':
    main()
