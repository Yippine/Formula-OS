#!/usr/bin/env python3
"""
Build .ai-core/notes/index.json by scanning all note frontmatters.
Notes are organized by domain: notes/{domain}/**/*.md and notes/archived/**/*.md
Also includes references/*.md files.
Usage: python build-index.py [--root /path/to/project]
"""
import json
import re
import sys
from pathlib import Path

SKIP_DIRS = {'archived', 'index.json'}
SKIP_FILES = {'index.json'}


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
    """261008：時區取 locale.json（notes-contract/scripts/note_now.py），不寫死 +08:00。"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'notes-contract' / 'scripts'))
    try:
        from note_now import now_iso
        return now_iso()
    except ImportError:
        from datetime import datetime
        print('WARN build-index: 找不到 notes-contract/scripts/note_now.py，改用系統本地時區', file=sys.stderr)
        return datetime.now().astimezone().isoformat(timespec='seconds')


def infer_domain(path: Path, notes_dir: Path) -> str:
    """Infer domain from relative path."""
    try:
        rel = path.relative_to(notes_dir)
        parts = rel.parts
        if parts[0] in SKIP_DIRS:
            return 'archived'
        return parts[0] if len(parts) > 1 else ''  # 根層檔沒有 domain 目錄
    except Exception:
        return ''


def main():
    root = Path(__file__).resolve().parents[4]
    if '--root' in sys.argv:
        idx = sys.argv.index('--root')
        root = Path(sys.argv[idx + 1]).resolve()

    notes_dir = root / '.ai-core' / 'notes'
    index_path = notes_dir / 'index.json'
    entries = []
    archived_count = 0

    # Active notes: notes/**/*.md (excluding archived/)
    for md_file in sorted(notes_dir.rglob('*.md')):
        if 'archived' in md_file.relative_to(notes_dir).parts:
            continue
        if any(p.startswith('_') for p in md_file.relative_to(notes_dir).parts[:-1]):
            continue  # SystemDirLaw（261026）：_inbox 等 `_` 前綴系統目錄不入 index
        if md_file.name in SKIP_FILES:
            continue
        try:
            text = md_file.read_text(encoding='utf-8')
            fm = parse_frontmatter(text)
            rel_path = str(md_file.relative_to(notes_dir)).replace('\\', '/')
            # Infer title from frontmatter or first heading
            title = fm.get('title') or ''
            if not title:
                heading_match = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
                title = heading_match.group(1).strip() if heading_match else md_file.stem
            entries.append({
                'path': rel_path,
                'title': title,
                'domain': fm.get('domain') or infer_domain(md_file, notes_dir),
                'note_type': fm.get('note_type') or '',
                'tags': fm.get('tags') or [],
                'created': fm.get('created') or '',
                'modified': fm.get('modified') or '',
                'archived': False,
            })
        except Exception as e:
            print(f'  WARN: {md_file}: {e}', file=sys.stderr)

    # Archived notes: notes/archived/**/*.md
    archived_path = notes_dir / 'archived'
    if archived_path.exists():
        for md_file in sorted(archived_path.rglob('*.md')):
            if md_file.name in SKIP_FILES:
                continue
            try:
                text = md_file.read_text(encoding='utf-8')
                fm = parse_frontmatter(text)
                rel_path = str(md_file.relative_to(notes_dir)).replace('\\', '/')
                title = fm.get('title') or ''
                if not title:
                    heading_match = re.search(r'^#\s+(.+)$', text, re.MULTILINE)
                    title = heading_match.group(1).strip() if heading_match else md_file.stem
                entries.append({
                    'path': rel_path,
                    'title': title,
                    'domain': fm.get('domain') or 'archived',
                    'note_type': fm.get('note_type') or '',
                    'tags': fm.get('tags') or [],
                    'created': fm.get('created') or '',
                    'modified': fm.get('modified') or '',
                    'archived': True,
                })
                archived_count += 1
            except Exception as e:
                print(f'  WARN: {md_file}: {e}', file=sys.stderr)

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
