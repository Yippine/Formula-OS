#!/usr/bin/env python3
"""
Build .claude/hooks/hook-index.json by parsing settings.json hooks.

This script implements the --init mode of hook-link:
- Extracts structural fields (id, event, matcher, script) from settings.json
- Merges with existing hook-index.json to preserve: eg, description, skill_links, obligations
- Does NOT infer skill_links / obligations (requires AI: use /hook-link --rebuild)

Usage:
  python build-index.py [--root /path/to/project] [--force]

Flags:
  --root PATH   Project root (default: 4 levels up from this script)
  --force       Overwrite eg/description/skill_links even if already set
"""

import json
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path


def tz_today() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).strftime('%Y-%m-%d')


def extract_script_name(command: str) -> str:
    """Extract bare filename from command string."""
    m = re.search(r'/([^/]+\.py)', command)
    return m.group(1) if m else command.strip()


def script_base_id(script: str) -> str:
    """
    Derive short numeric prefix from script filename stem.
    e.g. h1_verify_session_turn.py -> h1
         h2_audit_agent_status.py  -> h2
    """
    stem = script.replace('.py', '')
    m = re.match(r'^(h\d+)', stem)
    return m.group(1) if m else stem


def flatten_settings_hooks(settings: dict) -> list[dict]:
    """Flatten settings.json hooks into raw list (no id yet)."""
    raw = []
    for event, matchers in settings.get('hooks', {}).items():
        for matcher_block in matchers:
            matcher = matcher_block.get('matcher', '')
            for hook in matcher_block.get('hooks', []):
                command = hook.get('command', '')
                script = extract_script_name(command)
                raw.append({'event': event, 'matcher': matcher, 'script': script})
    return raw


def assign_new_ids(raw_entries: list[dict], taken_ids: set[str]) -> list[dict]:
    """
    Assign IDs to entries that don't yet have one.
    Rules:
    - Same script, one occurrence   → base_id (e.g. h1, h3, h4)
    - Same script, N>1 occurrences  → base_id + a/b/c (e.g. h2a, h2b)
    - Avoid conflicts with taken_ids (ids already used by existing entries)
    """
    script_count: dict[str, int] = {}
    for e in raw_entries:
        script_count[e['script']] = script_count.get(e['script'], 0) + 1

    script_index: dict[str, int] = {}
    result = []
    for e in raw_entries:
        script = e['script']
        base = script_base_id(script)
        idx = script_index.get(script, 0)
        script_index[script] = idx + 1

        if script_count[script] > 1:
            candidate = base + chr(ord('a') + idx)
        else:
            candidate = base

        # Avoid collision with taken ids
        suffix_idx = 2
        final_id = candidate
        while final_id in taken_ids:
            final_id = f'{candidate}-{suffix_idx}'  # 用 -2：直接接數字會讓 h2 變成 h20，像另一支 hook
            suffix_idx += 1
        taken_ids.add(final_id)

        result.append({**e, 'id': final_id})
    return result


def main():
    root = Path(__file__).resolve().parents[4]
    force = '--force' in sys.argv
    if '--root' in sys.argv:
        idx = sys.argv.index('--root')
        root = Path(sys.argv[idx + 1]).resolve()

    settings_path = root / '.claude' / 'settings.json'
    index_path = root / '.claude' / 'hooks' / 'hook-index.json'

    if not settings_path.exists():
        print(f'ERROR: settings.json not found at {settings_path}', file=sys.stderr)
        sys.exit(1)

    settings = json.loads(settings_path.read_text(encoding='utf-8'))
    raw = flatten_settings_hooks(settings)

    # Load existing index: build lookup by (script, event, matcher) to preserve ids + enriched fields
    existing_by_key: dict[tuple, list[dict]] = {}
    existing_by_id: dict[str, dict] = {}
    if index_path.exists():
        try:
            old = json.loads(index_path.read_text(encoding='utf-8'))
            for e in old.get('hooks', []):
                e['matcher'] = e.get('matcher') or ''
                key = (e.get('script', ''), e.get('event', ''), e['matcher'])
                if e['id'] not in existing_by_id:  # 舊檔已共用同一 id 的重複筆 → 重新配號
                    existing_by_key.setdefault(key, []).append(e)
                existing_by_id[e['id']] = e
        except Exception as ex:
            print(f'WARN: could not parse existing hook-index.json: {ex}', file=sys.stderr)

    # Match raw entries to existing by (script, event, matcher)
    taken_ids: set[str] = set(existing_by_id.keys())
    needs_new_id: list[dict] = []
    matched: list[dict] = []

    for r in raw:
        key = (r['script'], r['event'], r['matcher'])
        same_key = existing_by_key.get(key)
        if same_key:  # 同鍵登記多次時逐筆對應，各自保留自己的 id
            matched.append({'_raw': r, '_old': same_key.pop(0)})
        else:
            needs_new_id.append(r)

    # 事件／matcher 改過的同一支 hook：先沿用舊筆的 id 與人工欄位，舊筆用完的新增登記只抄人工欄位
    leftover: dict[str, list[dict]] = {}
    donor: dict[str, dict] = {}
    for same_key in existing_by_key.values():
        for e in same_key:
            if not e.get('archived'):
                leftover.setdefault(e.get('script', ''), []).append(e)
    for e in existing_by_id.values():
        if not e.get('archived'):
            donor.setdefault(e.get('script', ''), {k: v for k, v in e.items() if k != 'id'})
    still_new = []
    for r in needs_new_id:
        if leftover.get(r['script']):
            matched.append({'_raw': r, '_old': leftover[r['script']].pop(0)})
        else:
            still_new.append(r)
    needs_new_id = still_new

    # Assign IDs for unmatched (new) entries
    new_with_ids = assign_new_ids(needs_new_id, taken_ids)

    # Build merged list: matched (preserve id + enriched) + new
    merged = []

    def build_entry(raw_entry: dict, old_entry: dict, new_id: str) -> dict:
        eid = old_entry.get('id', new_id) if old_entry else new_id
        me = {
            'id': eid,
            'event': raw_entry['event'],
            'matcher': raw_entry['matcher'],
            'script': raw_entry['script'],
            'eg': (old_entry.get('eg') if (not force and old_entry and old_entry.get('eg')) else ''),
            'description': (old_entry.get('description') if (not force and old_entry and old_entry.get('description')) else ''),
            'skill_links': (old_entry.get('skill_links') if (not force and old_entry and old_entry.get('skill_links')) else []),
            'obligations': (old_entry.get('obligations') if (not force and old_entry and old_entry.get('obligations')) else []),
            'archived': old_entry.get('archived', False) if old_entry else False,
        }
        if me['archived'] and old_entry:
            me['archived_reason'] = old_entry.get('archived_reason', '')
            me['archived_at'] = old_entry.get('archived_at', '')
        return me

    for m in matched:
        merged.append(build_entry(m['_raw'], m['_old'], ''))

    for n in new_with_ids:
        merged.append(build_entry(n, donor.get(n['script'], {}), n['id']))

    # Retain archived-only entries from existing index not in settings.json
    live_keys = {(e['script'], e['event'], e['matcher']) for e in merged}
    for old_entry in existing_by_id.values():
        key = (old_entry.get('script', ''), old_entry.get('event', ''), old_entry.get('matcher', ''))
        if key not in live_keys and old_entry.get('archived'):
            merged.append(old_entry)

    active_count = sum(1 for e in merged if not e.get('archived'))
    archived_count = len(merged) - active_count
    enriched_count = sum(1 for e in merged if e.get('skill_links') or e.get('eg'))

    index = {
        'version': '1.0',
        'generated': tz_today(),
        'note': 'Structural fields auto-generated from settings.json. Run /hook-link --rebuild to enrich skill_links/obligations/eg.',
        'hooks': merged,
    }

    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding='utf-8')

    print(f'✅ {index_path}')
    print(f'   {active_count} active  {archived_count} archived  {enriched_count} enriched (skill_links/eg set)')
    if enriched_count < active_count:
        print(f'   ⚠️  {active_count - enriched_count} hooks missing enrichment → run /hook-link --rebuild')


if __name__ == '__main__':
    main()
