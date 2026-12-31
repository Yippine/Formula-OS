#!/usr/bin/env python3
"""
Build .ai-core/tasks/index.json by scanning all TASK.md frontmatters.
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


def load_fos_index(root: Path) -> dict:
    """TimeLaw（261105 i12）：期限由 Formula OS 日曆事件承載；event-sync 維護 fos_id → datetime 索引"""
    out = {}
    for base in (Path.home() / '.ai-core', root / '.ai-core'):
        try:
            out.update(json.loads((base / 'events' / '.sync' / 'fos-index.json').read_text(encoding='utf-8')))
        except (OSError, ValueError):
            pass
    return out


def due_of(fm: dict, fos: dict):
    """→ (due, source)：event 綁定的日曆事件時間優先；舊 deadline 欄（未遷移的 repo／非日期文字）退回"""
    ev = fm.get('event')
    if ev and (fos.get(ev) or {}).get('datetime'):
        return fos[ev]['datetime'], 'event'
    if fm.get('deadline'):
        return fm['deadline'], 'legacy'
    return None, None


def main():
    root = Path(__file__).resolve().parents[4]
    if '--root' in sys.argv:
        idx = sys.argv.index('--root')
        root = Path(sys.argv[idx + 1]).resolve()

    tasks_dir = root / '.ai-core' / 'tasks'
    index_path = tasks_dir / 'index.json'
    entries = []
    fos = load_fos_index(root)

    # Active tasks
    for task_md in sorted(tasks_dir.glob('*/TASK.md')):
        if 'archived' in task_md.relative_to(tasks_dir).parts:
            continue
        try:
            fm = parse_frontmatter(task_md.read_text(encoding='utf-8'))
            entries.append({
                'task_name': fm.get('task_name') or task_md.parent.name,
                'title': fm.get('title') or '',
                'status': fm.get('status') or '',
                'priority': fm.get('priority') or '',
                'parent': fm.get('parent'),
                'archived': False,
                'created': fm.get('created') or '',
                'tags': fm.get('tags') or [],
                'event': fm.get('event'),
                'due': due_of(fm, fos)[0],
            })
        except Exception as e:
            print(f'  WARN: {task_md}: {e}', file=sys.stderr)

    # Archived tasks
    archived_count = 0
    archived_dir = tasks_dir / 'archived'
    # task-archive 放 archived/{yyMMdd}/{name}/；較早的直接放 archived/{name}/
    for task_md in sorted([*archived_dir.glob('*/TASK.md'), *archived_dir.glob('*/*/TASK.md')]):
        try:
            fm = parse_frontmatter(task_md.read_text(encoding='utf-8'))
            entries.append({
                'task_name': fm.get('task_name') or task_md.parent.name,
                'title': fm.get('title') or '',
                'status': fm.get('status') or 'archived',
                'priority': fm.get('priority') or '',
                'parent': fm.get('parent'),
                'archived': True,
                'created': fm.get('created') or '',
                'tags': fm.get('tags') or [],
                'event': fm.get('event'),
                'due': due_of(fm, fos)[0],
            })
            archived_count += 1
        except Exception as e:
            print(f'  WARN: {task_md}: {e}', file=sys.stderr)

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
