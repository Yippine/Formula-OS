#!/usr/bin/env python3
"""
Build .ai-core/memory/index.json by scanning all memory/*.md frontmatters.
Memory files are organized as: memory/{yyMMdd}/{hhmmss-topic}.md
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


def entry_date(dir_name: str, fm: dict) -> str:
    """目錄名是 yyMMdd → YYYY-MM-DD；其他目錄名退回 frontmatter 的 created。"""
    if re.fullmatch(r'\d{6}', dir_name):
        return f'20{dir_name[0:2]}-{dir_name[2:4]}-{dir_name[4:6]}'
    return fm.get('created') or ''


def main():
    root = Path(__file__).resolve().parents[4]
    if '--root' in sys.argv:
        idx = sys.argv.index('--root')
        root = Path(sys.argv[idx + 1]).resolve()

    memory_dir = root / '.ai-core' / 'memory'
    index_path = memory_dir / 'index.json'
    entries = []
    archived_count = 0

    # Active memories: memory/{yyMMdd}/*.md
    for md_file in sorted(memory_dir.glob('*/*.md'), reverse=True):
        if 'archived' in md_file.relative_to(memory_dir).parts:
            continue
        if md_file.name == 'index.json':
            continue
        try:
            fm = parse_frontmatter(md_file.read_text(encoding='utf-8'))
            # Build relative path: yyMMdd/filename.md
            rel = str(md_file.relative_to(memory_dir))
            # Extract date from parent directory name (format: yyMMdd → YYYY-MM-DD)
            date_str = entry_date(md_file.parent.name, fm)
            entries.append({
                'file': rel.replace('\\', '/'),
                'date': date_str,
                'tags': fm.get('tags') or [],
                'importance': int(fm.get('importance') or 0),
                'description': fm.get('description') or '',
                'persona': fm.get('persona') or 'fos',
                'archived': False,
            })
        except Exception as e:
            print(f'  WARN: {md_file}: {e}', file=sys.stderr)

    # Archived memories: memory/archived/{yyMMdd}/*.md
    archived_path = memory_dir / 'archived'
    if archived_path.exists():
        for md_file in sorted(archived_path.glob('*/*.md'), reverse=True):
            try:
                fm = parse_frontmatter(md_file.read_text(encoding='utf-8'))
                rel = str(md_file.relative_to(memory_dir))
                date_str = entry_date(md_file.parent.name, fm)
                entries.append({
                    'file': rel.replace('\\', '/'),
                    'date': date_str,
                    'tags': fm.get('tags') or [],
                    'importance': int(fm.get('importance') or 0),
                    'description': fm.get('description') or '',
                    'persona': fm.get('persona') or 'fos',
                    'archived': True,
                })
                archived_count += 1
            except Exception as e:
                print(f'  WARN: {md_file}: {e}', file=sys.stderr)

    active_count = len(entries) - archived_count
    index = {
        'generated_at': tz_now(),
        'total': len(entries),
        'total_archived': archived_count,
        'entries': entries,
    }

    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'✅ {index_path}')
    print(f'   {active_count} active  {archived_count} archived')


if __name__ == '__main__':
    main()
