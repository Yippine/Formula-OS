#!/usr/bin/env python3
"""
Build .ai-core/events/index.json by aggregating 3 sources:
  Source 1: event files (.ai-core/events/{yyMMdd}/*.md)
  Source 2: task deadlines (.ai-core/tasks/**/TASK.md with deadline)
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


def gcal_calendar(text: str):
    m = re.search(r'(?m)^gcal:\n(?:[ \t]+.*\n)*?[ \t]+calendar:[ \t]*(\S+)', text)
    return m.group(1) if m else None


def tz_now() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).strftime('%Y-%m-%dT%H:%M:%S+08:00')


def main():
    root = Path(__file__).resolve().parents[4]
    if '--root' in sys.argv:
        idx = sys.argv.index('--root')
        root = Path(sys.argv[idx + 1]).resolve()

    events_dir = root / '.ai-core' / 'events'
    tasks_dir = root / '.ai-core' / 'tasks'
    index_path = events_dir / 'index.json'
    entries = []
    archived_count = 0

    # Source 1: Event files (active)
    for ev_file in sorted(events_dir.glob('*/*.md')):
        if 'archived' in ev_file.parts:
            continue
        if ev_file.name == 'README.md':
            continue
        try:
            text = ev_file.read_text(encoding='utf-8')
            fm = parse_frontmatter(text)
            parent_name = ev_file.parent.name
            try:
                date_str = f'20{parent_name[0:2]}-{parent_name[2:4]}-{parent_name[4:6]}'
            except Exception:
                date_str = fm.get('datetime') or fm.get('date') or ''
            entries.append({
                'datetime': fm.get('datetime') or date_str,
                'title': fm.get('title') or ev_file.stem,
                'type': 'event',
                'status': fm.get('status') or 'active',
                'file': str(ev_file.relative_to(events_dir)).replace('\\', '/'),
                'archived': False,
                'tags': fm.get('tags') or [],
                'calendar': gcal_calendar(text),   # RouteLaw R(q) 讀取範圍用
            })
        except Exception as e:
            print(f'  WARN: {ev_file}: {e}', file=sys.stderr)

    # Source 1: Event files (archived)
    archived_ev = events_dir / 'archived'
    if archived_ev.exists():
        for ev_file in sorted(archived_ev.glob('*/*.md')):
            try:
                fm = parse_frontmatter(ev_file.read_text(encoding='utf-8'))
                parent_name = ev_file.parent.name
                try:
                    date_str = f'20{parent_name[0:2]}-{parent_name[2:4]}-{parent_name[4:6]}'
                except Exception:
                    date_str = fm.get('datetime') or fm.get('date') or ''
                entries.append({
                    'datetime': fm.get('datetime') or date_str,
                    'title': fm.get('title') or ev_file.stem,
                    'type': 'event',
                    'status': 'archived',
                    'file': str(ev_file.relative_to(events_dir)).replace('\\', '/'),
                    'archived': True,
                    'tags': fm.get('tags') or [],
                })
                archived_count += 1
            except Exception as e:
                print(f'  WARN: {ev_file}: {e}', file=sys.stderr)

    # Source 2: Task deadlines
    if tasks_dir.exists():
        for task_md in sorted(tasks_dir.glob('*/TASK.md')):
            if 'archived' in task_md.parts:
                continue
            try:
                fm = parse_frontmatter(task_md.read_text(encoding='utf-8'))
                deadline = fm.get('deadline')
                if deadline and deadline not in ('null', '', None):
                    title = fm.get('title') or fm.get('task_name') or task_md.parent.name
                    entries.append({
                        'datetime': str(deadline),
                        'title': f'[deadline] {title}',
                        'type': 'task_deadline',
                        'status': fm.get('status') or 'active',
                        'file': str(task_md.relative_to(root / '.ai-core')).replace('\\', '/'),
                        'archived': False,
                        'tags': [],
                    })
            except Exception as e:
                print(f'  WARN: {task_md}: {e}', file=sys.stderr)

    # Sort by datetime descending
    entries.sort(key=lambda e: e.get('datetime') or '', reverse=True)

    total = len(entries)
    index = {
        'generated_at': tz_now(),
        'total': total,
        'total_archived': archived_count,
        'entries': entries,
    }

    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'✅ {index_path}')
    print(f'   {total - archived_count} active  {archived_count} archived  (2-source aggregation)')


if __name__ == '__main__':
    main()
