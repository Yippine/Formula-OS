#!/usr/bin/env python3
"""
Build .ai-core/projects/index.json by scanning all PROJECT.md frontmatters.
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

    projects_dir = root / '.ai-core' / 'projects'
    index_path = projects_dir / 'index.json'
    entries = []

    for proj_md in sorted(projects_dir.glob('*/PROJECT.md')):
        if 'archived' in proj_md.relative_to(projects_dir).parts:
            continue
        try:
            fm = parse_frontmatter(proj_md.read_text(encoding='utf-8'))
            entries.append({
                'slug': fm.get('slug') or proj_md.parent.name,
                'name': fm.get('name') or '',
                'status': fm.get('status') or '',
                'archived': False,
                'created': fm.get('created') or '',
                'modified': fm.get('modified') or '',
                'tags': fm.get('tags') or [],
                'language': fm.get('language') or [],
                'url': fm.get('url') or '',
            })
        except Exception as e:
            print(f'  WARN: {proj_md}: {e}', file=sys.stderr)

    archived_count = 0
    archived_path = projects_dir / 'archived'
    if archived_path.exists():
        for proj_md in sorted(archived_path.glob('*/PROJECT.md')):
            try:
                fm = parse_frontmatter(proj_md.read_text(encoding='utf-8'))
                entries.append({
                    'slug': fm.get('slug') or proj_md.parent.name,
                    'name': fm.get('name') or '',
                    'status': fm.get('status') or 'archived',
                    'archived': True,
                    'created': fm.get('created') or '',
                    'modified': fm.get('modified') or '',
                    'tags': fm.get('tags') or [],
                    'language': fm.get('language') or [],
                    'url': fm.get('url') or '',
                })
                archived_count += 1
            except Exception as e:
                print(f'  WARN: {proj_md}: {e}', file=sys.stderr)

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
