#!/usr/bin/env python3
"""
Build .ai-core/repos/index.json by scanning all REPO.md frontmatters.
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

    repos_dir = root / '.ai-core' / 'repos'
    index_path = repos_dir / 'index.json'
    entries = []

    for repo_md in sorted(repos_dir.glob('*/REPO.md')):
        if 'archived' in repo_md.relative_to(repos_dir).parts:
            continue
        try:
            fm = parse_frontmatter(repo_md.read_text(encoding='utf-8'))
            stars_raw = fm.get('stars') or 0
            entries.append({
                'slug': fm.get('slug') or repo_md.parent.name,
                'name': fm.get('name') or '',
                'status': fm.get('status') or '',
                'archived': False,
                'stars': int(stars_raw) if str(stars_raw).isdigit() else 0,
                'tags': fm.get('tags') or [],
                'checked_at': fm.get('checked_at') or '',
                'latest_version': fm.get('latest_version') or '',
                'url': fm.get('url') or '',
            })
        except Exception as e:
            print(f'  WARN: {repo_md}: {e}', file=sys.stderr)

    archived_count = 0
    archived_path = repos_dir / 'archived'
    if archived_path.exists():
        for repo_md in sorted(archived_path.glob('*/REPO.md')):
            try:
                fm = parse_frontmatter(repo_md.read_text(encoding='utf-8'))
                stars_raw = fm.get('stars') or 0
                entries.append({
                    'slug': fm.get('slug') or repo_md.parent.name,
                    'name': fm.get('name') or '',
                    'status': fm.get('status') or 'archived',
                    'archived': True,
                    'stars': int(stars_raw) if str(stars_raw).isdigit() else 0,
                    'tags': fm.get('tags') or [],
                    'checked_at': fm.get('checked_at') or '',
                    'latest_version': fm.get('latest_version') or '',
                    'url': fm.get('url') or '',
                })
                archived_count += 1
            except Exception as e:
                print(f'  WARN: {repo_md}: {e}', file=sys.stderr)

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
