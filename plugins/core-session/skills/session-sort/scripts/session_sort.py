#!/usr/bin/env python3
"""session-sort: ACS ⋈ CCS join view.

Scans ~/.claude/projects/{key}/*.jsonl (CCS), ~/.claude/sessions/{pid}.json (live registry),
.ai-core/sessions/*/SESSION.md (ACS) and joins them.

Usage: session_sort.py [-a|--all] [--filter KW] [--acs ID,ID] [--stale Nd] [--dup] [--crash] [--orphan]
                       [--by created|updated|name|turn|ram] [--resume] [--json] [--all-projects]
                       [--quadrant [active|ongoing|archived|all]] [--root DIR]

NOT a bare CLI for natural language: this script is the mechanical half of the `session-sort` skill.
Bare (non-flag) words are NOT an error and NOT silently treated as --filter — they trigger
ArgTranslate: the script prints a `⟪ARG-TRANSLATE⟫` hint block (exit 0, no scan) and the AI executing the
skill must judge intent (keyword search → --filter "kw" / flag semantics → flag / unclear → ask the
user) and re-run with flags. See SKILL.md "Step 0: ArgTranslate".
--filter matches CCS first-prompt name / ccs_id, plus ACS three-tier literal: T1 id/title/tags → T2 SESSION.md body →
T3 turns/**/*.md full-text (flat + develop/discuss subdirs) (hit count). Includes archived. ~30ms over 13MB; no embedding by design (260916 verdict).
"""
import argparse, glob, json, os, re, subprocess, sys, time
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=8))
HOME = os.path.expanduser('~')
CACHE = os.path.join(HOME, '.claude', 'state', 'session-sort-cache.json')
IDLE_MIN = 15  # 閒置 ≥15 分鐘才標「空閒」；<15 分鐘且非 busy = 待命
FAM = (('fable', 'fable'), ('opus', 'opus'), ('sonnet', 'sonnet'), ('haiku', 'haiku'))


def family(model):
    m = (model or '').lower()
    for k, v in FAM:
        if k in m:
            return v
    return model or '?'


def proj_key(path):
    return path.replace('/', '-')


# ---------- CCS ----------
RE_TS = re.compile(r'"timestamp":"([^"]+)"')
RE_MODEL = re.compile(r'"model":"([^"]+)"')
RE_ACS = re.compile(r'\b(2\d{5}-[a-z0-9][a-z0-9-]+)')  # ACS id：yyMMdd-slug 或 yyMMdd-hhmmss-slug
RE_WRITE = re.compile(r'sessions/(2\d{5}-[a-z0-9][a-z0-9-]+)/turns/')  # 寫入目標 = 作者關係 → 隱式綁定
RE_TAG = re.compile(r'<command-(name|args)>([^<]*)</command-\1>')
# 260909 使用者裁決：首句若是 /session-read|/session-mode on|/session-check {acs-id}，該 id 是「中心 ACS 讀取/掛載對象」
# 屬 explicit-equivalent 歸屬（非普通提及），優先序最高，須排在 hints 最前才能贏過本文提及的其他 ACS id
RE_CENTER = re.compile(r'^/session-(?:read|check|mode\s+on)\s+(2\d{5}-[a-z0-9][a-z0-9-]+)')


def clean_prompt(c):
    c = str(c)
    tags = RE_TAG.findall(c)
    if tags:
        d = {k: v for k, v in tags}
        c = (d.get('name', '') + ' ' + d.get('args', '')).strip()
    return ' '.join(c.split())


def scan_jsonl(path):
    name, created, turns, model, hints = None, None, 0, None, []
    with open(path, 'rb') as fh:
        for raw in fh:
            if created is None and b'"timestamp":"' in raw:
                m = RE_TS.search(raw.decode('utf-8', 'ignore'))
                if m:
                    created = m.group(1)
            if b'"type":"user"' in raw and b'"origin":{"kind":"human"}' in raw:
                turns += 1
                if name is None:
                    try:
                        c = json.loads(raw)['message']['content']
                        if isinstance(c, list):
                            c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict))
                        full = clean_prompt(c)
                        name = full[:60]
                        # 首句若是 session-sort/session-find 查詢，其中的 ACS id 是查詢對象不是歸屬 → 不作隱式綁定
                        center = RE_CENTER.match(full)
                        if re.match(r'/session-(sort|find)\b', full):
                            hints = []
                        else:
                            hints = sorted(set(RE_ACS.findall(full)))
                            if center:  # 中心 ACS 規則：置頂最高優先，覆蓋一般隱式提及排序
                                cid = center.group(1)
                                hints = [cid] + [h for h in hints if h != cid]
                    except Exception:
                        pass
            elif b'"type":"assistant"' in raw and b'"isSidechain":false' in raw:
                m = RE_MODEL.search(raw.decode('utf-8', 'ignore'))
                if m:
                    model = m.group(1)
                if b'/turns/' in raw:  # 只認 assistant 正文（非 tool_use/tool_result）的寫入宣告，避免工具輸出中的路徑亂綁
                    try:
                        blocks = json.loads(raw)['message']['content']
                        txt = ' '.join(b.get('text', '') for b in blocks if isinstance(b, dict) and b.get('type') == 'text') if isinstance(blocks, list) else str(blocks)
                    except Exception:
                        txt = ''
                    for h in RE_WRITE.findall(txt):
                        if h not in hints:
                            hints.append(h)
    return {'name': name or '(no prompt)', 'created': created, 'ccs_turn': turns, 'model': model, 'hints': hints}


def load_cache():
    try:
        return json.load(open(CACHE))
    except Exception:
        return {}


def save_cache(c):
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        json.dump(c, open(CACHE, 'w'))
    except Exception:
        pass


def collect_ccs(project_paths):
    cache, out = load_cache(), []
    for pp in project_paths:
        d = os.path.join(HOME, '.claude', 'projects', proj_key(pp))
        for f in glob.glob(os.path.join(d, '*.jsonl')):
            st = os.stat(f)
            sid = os.path.basename(f)[:-6]
            key = f'v6:{st.st_size}:{int(st.st_mtime)}'
            ent = cache.get(f)
            if not ent or ent.get('key') != key:
                try:
                    ent = scan_jsonl(f)
                except (PermissionError, OSError):
                    continue  # 他人/root 擁有的 jsonl（--all-projects 會碰到）→ 略過
                ent['key'] = key
                cache[f] = ent
            out.append({'empty': ent['ccs_turn'] == 0 and ent['name'] == '(no prompt)','ccs_id': sid, 'project': pp, 'updated': st.st_mtime,
                        'created': ent['created'], 'name': ent['name'],
                        'ccs_turn': ent['ccs_turn'], 'model': family(ent['model']),
                        'model_raw': ent['model'], 'hints': ent.get('hints', [])})
    save_cache(cache)
    return out


# ---------- live registry ----------
def rss_mb(pid):
    try:
        for l in open(f'/proc/{pid}/status'):
            if l.startswith('VmRSS:'):
                return int(l.split()[1]) // 1024
    except Exception:
        return None


def _ppid_args(pid):
    try:
        st = open(f'/proc/{pid}/stat').read()
        ppid = int(st.rsplit(')', 1)[1].split()[1])
        args = open(f'/proc/{pid}/cmdline', 'rb').read().replace(b'\0', b' ').decode('utf-8', 'ignore')
        return ppid, args
    except Exception:
        return 0, ''


RE_HOST = re.compile(r'(?:cursor|vscode)-server/bin/([0-9a-f]{8})')


def host_of(pid):
    """Walk ancestors; return IDE-server build hash hosting this terminal (or '')."""
    for _ in range(8):
        ppid, args = _ppid_args(pid)
        m = RE_HOST.search(args)
        if m:
            return m.group(1)
        if ppid <= 1:
            break
        pid = ppid
    return ''


def self_pid(registry_pids):
    pid = os.getppid()
    for _ in range(12):
        if pid in registry_pids:
            return pid
        ppid, _a = _ppid_args(pid)
        if ppid <= 1:
            return None
        pid = ppid
    return None


def live_hosts():
    hs = set()
    for d in ('.cursor-server', '.vscode-server'):
        for b in glob.glob(os.path.join(HOME, d, 'bin', '*')):
            hs.add(os.path.basename(b)[:8])
    return hs


HOSTS = set()
ORPHANS = []


def collect_registry(project_paths):
    global HOSTS
    HOSTS = live_hosts()
    live, crash = {}, {}
    for f in glob.glob(os.path.join(HOME, '.claude', 'sessions', '*.json')):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if project_paths and d.get('cwd') not in project_paths:
            continue
        pid, sid = d.get('pid'), d.get('sessionId')
        if not sid:
            continue
        rec = {'pid': pid, 'status': d.get('status'), 'started': d.get('startedAt', 0) / 1000,
               'last_active': d.get('statusUpdatedAt', d.get('updatedAt', 0)) / 1000}
        if pid and os.path.exists(f'/proc/{pid}'):
            rec['ram_mb'] = rss_mb(pid)
            h = host_of(pid)
            rec['orphan'] = bool(h) and h not in HOSTS
            _pp, argv = _ppid_args(pid)
            m = re.search(r'--model\s+(\S+)', argv)
            rec['model_arg'] = m.group(1) if m else None
            live.setdefault(sid, []).append(rec)
        else:
            if sid not in crash or rec['started'] > crash[sid]['started']:
                crash[sid] = rec
    return live, crash


# ---------- ACS ----------
def fm(text):
    m = re.match(r'^---\n(.*?)\n---', text, re.S)
    out = {}
    if not m:
        return out
    for line in m.group(1).split('\n'):
        mm = re.match(r'^([\w-]+):\s*(.*)', line)
        if mm:
            k, v = mm.group(1), mm.group(2).strip()
            if v.startswith('['):
                v = [x.strip().strip('"\'') for x in v.strip('[]').split(',') if x.strip()]
            else:
                v = v.strip('"\'')
            out[k] = v
    return out


def collect_acs(root):
    acs = {}
    for f in glob.glob(os.path.join(root, '.ai-core/sessions/*/SESSION.md')) + \
            glob.glob(os.path.join(root, '.ai-core/sessions/archived/*/SESSION.md')):
        raw = open(f, encoding='utf-8', errors='ignore').read()
        d = fm(raw)
        ids = d.get('claude_session_ids') or []
        if isinstance(ids, str):
            ids = [ids]
        old = d.get('claude_session_id')
        if old and old not in ('null', '~') and old not in ids:
            ids.append(old)
        acs[(d.get('session_id') or '').strip('"\'') or os.path.basename(os.path.dirname(f))] = {
            'title': d.get('title', '').strip('"'), 'status': d.get('status', 'active'),
            'concluded': str(d.get('concluded', 'false')).lower() == 'true',
            'turn_count': int(str(d.get('turn_count') or 0).strip('"') or 0), 'modified': d.get('modified', ''),
            'created': d.get('created', ''), 'ccs': ids, 'archived': '/archived/' in f,
            'tags': str(d.get('tags', '') or ''), 'dir': os.path.dirname(f),
            'body': raw.split('\n---', 2)[-1] if raw.startswith('---') else raw}  # SESSION.md 正文（對話核心摘要）
    return acs


def _ns(x):
    return (x or '').replace(' ', '').lower()


def acs_match(acs, kw):
    """三層字面匹配（260916 裁決：不做 embedding）：T1 id/title/tags → T2 SESSION.md 正文 → T3 turns/*.md 全文命中次數。
    含 archived；跳過 *.plain.md（低模型解說副本，會重複計數）。全域 13MB／2k turn 檔實測 ~30ms。
    回傳 {acs_id: (t1, t2, t3)}，只含至少一層命中者。"""
    k = _ns(kw)
    out = {}
    if not k:
        return out
    for i, m in acs.items():
        t1 = k in i.lower() or k in _ns(m['title']) or k in _ns(m['tags'])
        t2 = k in _ns(m.get('body', ''))
        t3 = 0
        for f in glob.glob(os.path.join(m.get('dir', ''), 'turns', '**', '*.md'), recursive=True):
            if f.endswith('.plain.md'):
                continue
            try:
                t3 += _ns(open(f, encoding='utf-8', errors='ignore').read()).count(k)
            except OSError:
                pass
        if t1 or t2 or t3:
            out[i] = (t1, t2, t3)
    return out


def match_rank(hits):
    """排序：T1 > T2 > T3 次數（title 命中最強，其次摘要，再全文密度）。"""
    return sorted(hits.items(), key=lambda x: (-int(x[1][0]), -int(x[1][1]), -x[1][2]))


def match_tag(h):
    t1, t2, t3 = h
    return '·'.join(x for x in (('T1' if t1 else ''), ('T2' if t2 else ''), (f'T3×{t3}' if t3 else '')) if x)


# ---------- join ----------
def fmt_ts(ts):
    if ts is None:
        return '—'
    if isinstance(ts, str):
        try:
            ts = datetime.fromisoformat(ts.replace('Z', '+00:00')).timestamp()
        except Exception:
            return ts[:16]
    return datetime.fromtimestamp(ts, TZ).strftime('%m-%d %H:%M')


def ago(ts):
    s = int(time.time() - ts)
    return f'{s//86400}d' if s >= 86400 else f'{s//3600}h' if s >= 3600 else f'{s//60}m'


def ts_of(iso):
    try:
        return datetime.fromisoformat(iso.replace('Z', '+00:00')).timestamp()
    except Exception:
        return 0


def build(args):
    root = os.path.abspath(args.root)
    cands = {root, os.path.realpath(root), os.environ.get('CLAUDE_PROJECT_DIR') or '', os.environ.get('PWD') or ''}
    projects = [p for p in cands if p and os.path.isdir(os.path.join(HOME, '.claude', 'projects', proj_key(p)))] or [root]
    if args.all_projects:
        projects = None
    pp = projects or []
    if args.all_projects:
        keys = [os.path.basename(p) for p in glob.glob(os.path.join(HOME, '.claude', 'projects', '*'))]
        # we cannot invert key→path safely; use registry cwd + root
        pp = sorted({root} | {json.load(open(f)).get('cwd') for f in glob.glob(os.path.join(HOME, '.claude/sessions/*.json')) if os.path.getsize(f)})
        pp = [p for p in pp if p]
    ccs = collect_ccs(pp)
    live, crash = collect_registry(None if args.all_projects else pp)
    acs = collect_acs(os.path.realpath(root))
    rev = {}
    for aid, a in acs.items():
        for c in a['ccs']:
            rev.setdefault(c, []).append(aid)
    now = time.time()
    global ORPHANS
    ORPHANS = [l for ls in live.values() for l in ls if l.get('orphan')]
    have = {c['ccs_id'] for c in ccs}
    for sid, ls in live.items():
        if sid not in have and not args.all_projects:
            ccs.append({'empty': True, 'ccs_id': sid, 'project': pp[0] if pp else root, 'updated': max(l['started'] for l in ls),
                        'created': None, 'name': '(no prompt)', 'ccs_turn': 0, 'model': '?', 'model_raw': None, 'hints': []})
    me = self_pid({l['pid'] for ls in live.values() for l in ls})
    env_sid = os.environ.get('CLAUDE_CODE_SESSION_ID') if me is None else None  # 父進程鏈找不到時退而用 env（skill 預載路徑可能斷鏈）
    for c in ccs:
        c['self'] = any(l['pid'] == me for l in live.get(c['ccs_id'], [])) or (env_sid is not None and c['ccs_id'] == env_sid)
        if c['model'] in ('?', None):
            ma = next((l['model_arg'] for l in live.get(c['ccs_id'], []) if l.get('model_arg')), None)
            c['model'] = family(ma) if ma else '?'
    ccs = [c for c in ccs if not c['empty'] or c['ccs_id'] in live]  # 空殼只在有活進程時列（剛開的視窗）
    for c in ccs:
        if c['empty']:
            c['name'] = '（尚無對話）'
    for c in ccs:
        c['acs'] = list(rev.get(c['ccs_id'], []))
        c['acs_implicit'] = [h for h in c['hints'] if h in acs and h not in c['acs']]
        c['acs'] += c['acs_implicit']
        c['live'] = live.get(c['ccs_id'], [])
        c['dup'] = len(c['live']) > 1
        c['crash'] = (c['ccs_id'] in crash) and not c['live']
        c['created_ts'] = ts_of(c['created']) if c['created'] else c['updated']
        c['recent'] = (now - c['created_ts']) <= 7 * 86400
        c['ram_mb'] = sum((l.get('ram_mb') or 0) for l in c['live'])
        c['star'] = None
    # ★ per ACS per model family: latest updated
    for aid, a in acs.items():
        best = {}
        for c in ccs:
            if aid in c['acs']:
                fam_ = c['model']
                if fam_ not in best or c['updated'] > best[fam_]['updated']:
                    best[fam_] = c
        for fam_, c in best.items():
            c.setdefault('star_for', []).append(aid)
            c['star'] = fam_
    return ccs, acs, crash


def apply_filters(ccs, args):
    if args.filter:
        kw = args.filter.lower()
        hits = getattr(args, '_filter_hits', None)
        if hits is None:  # 三層字面匹配（id/title/tags → SESSION.md 正文 → turns 全文），算一次共用
            hits = args._filter_hits = acs_match(getattr(args, '_acs_meta', {}) or {}, args.filter)
        ccs = [c for c in ccs if kw in c['name'].lower() or kw in c['ccs_id'] or any(a in hits for a in c['acs'])]
    if args.acs:
        want = [x.strip() for x in args.acs.split(',')]
        ccs = [c for c in ccs if any(any(w in a for w in want) for a in c['acs'])]
    diag = args.crash or args.stale or args.dup or args.orphan
    if not (args.all or diag):  # 集合：預設只列存活視窗（docker ps 慣例）；--all 含已關（docker ps -a）；--filter/--acs 只縮範圍不放寬集合；診斷旗標自定集合
        ccs = [c for c in ccs if any(not l.get('orphan') for l in c['live'])]  # 真正看得到的視窗
    if args.dup:
        ccs = [c for c in ccs if c['dup']]
    if args.orphan:
        ccs = [c for c in ccs if any(l.get('orphan') for l in c['live'])]
    if args.crash:
        ccs = [c for c in ccs if c['crash']]
    if args.stale:
        days = float(args.stale.rstrip('d'))
        cutoff = time.time() - days * 86400
        ccs = [c for c in ccs if c['live'] and c['updated'] < cutoff]
    keyf = {'created': lambda c: c['created_ts'], 'updated': lambda c: c['updated'],
            'name': lambda c: c['name'].lower(), 'turn': lambda c: c['ccs_turn'],
            'ram': lambda c: c['ram_mb']}[args.by]
    return sorted(ccs, key=keyf, reverse=(args.by != 'name'))


def cut(t, n):
    t = t or ''
    w = 0; out = ''
    for ch in t:
        cw = 2 if ord(ch) > 0x2E7F else 1
        if w + cw > n - 1:
            return out + '…'
        out += ch; w += cw
    return out


def vw(t):
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in t)


def pad(t, n, right=False):
    t = str(t); gap = max(0, n - vw(t))
    return ' ' * gap + t if right else t + ' ' * gap


def state_of(live, now):
    if not live:
        return '已關'
    if any(l['status'] == 'busy' for l in live):
        return '活躍'
    idle = min(now - l['last_active'] for l in live)
    return '待命' if idle < IDLE_MIN * 60 else '空閒'


def resume_acs(ccs, pool, acs, args, now, fallback):  # fallback＝零存活 → 近一天有動靜的 ACS
    acs_set = {a for c in pool for a in c['acs'] if now - c['updated'] <= 86400} if fallback else {c['acs'][0] if c['acs'] else '' for c in ccs}
    if args.acs and not ccs:  # --acs X 但 X 無存活視窗：表空，但 Resume 仍給 X 的最新 Fable/Sonnet（這正是查 X 的目的）
        acs_set = {a for a in acs if any(w.strip() in a for w in args.acs.split(',') if w.strip())}
    if args.filter:  # --filter kw：Resume = 表中 ACS ∪ 全部命中 ACS（含已封存／無存活視窗者——關鍵字搜尋的目的就是找到並 resume）
        acs_set = (acs_set if ccs else set()) | set(getattr(args, '_filter_hits', {}) or {})
    return acs_set

def render(ccs, acs, args, all_ccs=None, show_resume=True, only_resume=False, crashed=False):
    groups, order = {}, []
    for c in ccs:
        k = c['acs'][0] if c['acs'] else ''
        if k not in groups:
            groups[k] = []; order.append(k)
        groups[k].append(c)
    order.sort(key=lambda k: (k == '', -max(x['updated'] for x in groups[k])))
    live_n = sum(1 for c in ccs if c['live']); ram = sum(c['ram_mb'] for c in ccs)
    acs_n = sum(1 for k in order if k); now = time.time()
    orphans = ORPHANS
    oram = sum((l.get('ram_mb') or 0) for l in orphans)
    orph = f" · 失聯 {len(orphans)} 個 · {oram/1024:.1f} GB" if orphans else ''
    order_s = 'name 順序' if args.by == 'name' else f'{args.by} 倒序'
    ram = sum((l.get('ram_mb') or 0) for c in ccs for l in c['live'] if not l.get('orphan')) if not args.orphan else ram
    out = [f"**SESSIONS** {len(ccs)} 個 · {ram/1024:.1f} GB{orph} · ACS {acs_n} 個 · {order_s}", '']
    i = 0
    for k in order:
        meta = acs.get(k, {})
        for c in groups[k]:
            i += 1
            st = state_of(c['live'], now)
            star = '★ ' if c['star'] else ''
            me = ' ← 本視窗' if c.get('self') else ''
            out.append(f"{i}. {st} · **{star}{c['model'].capitalize()}** — {cut(c['name'], 48)}{me}")
            out.append(f"   - CCS `{c['ccs_id']}` · {c['ccs_turn']} 輪 · 建立 {fmt_ts(c['created_ts'])} · 更新 {fmt_ts(c['updated'])}")
            if k:
                out.append(f"   - ACS `{k}` · {meta.get('turn_count', 0)} 輪 · 建立 {fmt_ts(ts_of(meta.get('created','')) or None)} · 更新 {fmt_ts(ts_of(meta.get('modified','')) or None)}")
            for n, l in enumerate(sorted(c['live'], key=lambda l: -l['last_active'])):
                pstar = '★ ' if (n == 0 and len(c['live']) > 1) else ''
                o = ' · 失聯' if l.get('orphan') else ''
                out.append(f"   - {pstar}進程 {l['pid']} · {l.get('ram_mb') or 0} MB · 運行 {ago(l['started'])} · 閒置 {ago(l['last_active'])}{o}")
    if not ccs:
        out.append('（無符合項）' if (args.all or args.crash or args.orphan or args.dup or args.stale) else '（無存活視窗；加 `--all` 含已關閉）')
        if not (args.acs or args.filter or only_resume):
            return '\n'.join(out)
    else:
        out += ['', '**符號說明** ★ 最新（模型 Session／運行進程） · 運行 = 現在−啟動 · 閒置 = 現在−最後活動',
                f'狀態：活躍 = 生成中 · 待命 = 等輸入且閒置 <{IDLE_MIN}m · 空閒 = 閒置 ≥{IDLE_MIN}m · 已關 = 無進程' + (' · 失聯 = 進程在但終端已關' if orphans else '')]
        if orphans:
            out.append(f"一鍵清理失聯：`kill {' '.join(str(l['pid']) for l in orphans)}`")
    pool = all_ccs if all_ccs is not None else ccs  # Resume 恆由全集計算（不受 Display 過濾影響）
    # Resume 對齊第一張表：ACS 集合 = 第一張表出現的 ACS（零存活 fallback 時 = 近一天有動靜的 ACS）；
    # 每 ACS×模型族：有存活視窗 → 全列；無存活 → 列最新一個已關（標關閉多久）；未綁 ACS 的存活視窗歸「（未綁定 ACS）」
    acs_set = resume_acs(ccs, pool, acs, args, now, crashed or (only_resume and not ccs))
    rows = {}
    for a in sorted(acs_set):
        if a == '':
            rows[''] = [(c, True) for c in ccs if not c['acs'] and c['live']]
            continue
        fams = {}
        for c in pool:
            if a in c['acs']:
                fams.setdefault(c['model'], []).append(c)
        for fam_, cs in fams.items():
            lives = [c for c in cs if c['live']]
            pick = lives if lives else [max(cs, key=lambda c: c['updated'])]
            for c in pick:
                rows.setdefault(a, []).append((c, c['acs'][0] == a))
    rows = {k: v for k, v in rows.items() if v}
    if only_resume and rows:
        out = []
    if rows and show_resume:
        fh = getattr(args, '_filter_hits', {}) or {}
        if args.filter and fh:  # 搜尋模式：依命中強度排（T1 > T2 > T3 次數），再 updated
            rank = {k: n for n, (k, _t) in enumerate(match_rank(fh))}
            rorder = sorted(rows, key=lambda k: (k == '', rank.get(k, 10**6), -max(c['updated'] for c, _p in rows[k])))
        else:
            rorder = sorted(rows, key=lambda k: (k == '', -max(c['updated'] for c, _p in rows[k])))
        out += ['', '**Resume**（對齊上表 ACS · 存活視窗全列 · 無存活視窗列最新）']
        for k in rorder:
            meta = acs.get(k, {})
            fh = (getattr(args, '_filter_hits', {}) or {}).get(k)
            out.append(f"- {cut(meta.get('title') or k, 36)} — `{k}`" + (f' · 命中 {match_tag(fh)}' if fh else '') if k else '- （未綁定 ACS）')
            for c, primary in sorted(rows[k], key=lambda cp: (cp[0]['model'], -cp[0]['updated'])):
                tag = '' if c['live'] else f" · 已關 {ago(c['updated'])}"
                nm = '' if k else f" — {cut(c['name'], 30)}"
                also = '' if primary else f" · 主屬 `{c['acs'][0]}`"
                me = ' ← 本視窗' if c.get('self') else ''
                out.append(f"  - {c['model'].capitalize()}{nm} — `cc --resume {c['ccs_id']}`{tag}{also}{me}")
    return '\n'.join(out)


def quadrant(acs, args):
    now = time.time()
    rows = []
    for aid, a in acs.items():
        if a['archived'] and not args.archived:
            continue
        if args.ongoing and a['concluded']:
            continue
        recent = now - ts_of(a['modified'] or a['created']) <= 7 * 86400
        rows.append((aid, a, recent))
    if args.ongoing:
        q = {1: [], 2: [], 3: [], 4: []}
        for aid, a, recent in rows:
            pend = pending(aid, args.root)
            k = 1 if pend and recent else 2 if recent else 3 if pend else 4
            q[k].append((aid, a, pend))
        names = {1: '待執行提示詞（has_pending, recent）', 2: '進行中，等待追問（no_pending, recent）',
                 3: '擱置待執行（has_pending, old）', 4: '長期未結束（no_pending, old）'}
    else:
        q = {1: [], 2: [], 3: [], 4: []}
        for aid, a, recent in rows:
            k = (1 if recent else 2) if not a['archived'] else (3 if recent else 4)
            q[k].append((aid, a, 0))
        names = {1: '進行中（active, recent）', 2: '長期活躍（active, old）', 3: '剛完成（archived, recent）', 4: '歷史存檔（archived, old）'}
    out = ['📂 Sessions (ACS quadrant)']
    for k in (1, 2, 3, 4):
        out.append(f"\nQ{k} {names[k]}  {len(q[k])} 個")
        for aid, a, pend in sorted(q[k], key=lambda r: r[1]['modified'], reverse=True):
            extra = f", {pend} pending" if pend else ''
            out.append(f"  {aid}  [{a['turn_count']} turns{extra}] [concluded: {a['concluded']}]\n    → {a['title']}")
    return '\n'.join(out)


def pending(aid, root):
    try:
        sl = json.load(open(os.path.join(root, '.ai-core/sessions', aid, 'SESSIONLIST.json')))
        return sum(1 for t in sl.get('turns', []) if t.get('user') and not t.get('ai'))
    except Exception:
        return 0


def find_root():
    env = os.environ.get('CLAUDE_PROJECT_DIR')
    if env and os.path.isdir(os.path.join(env, '.ai-core')):
        return env
    d = os.getcwd()
    while d != '/':
        if os.path.isdir(os.path.join(d, '.ai-core')):
            return d
        d = os.path.dirname(d)
    return os.getcwd()


def arg_translate_hint(args):
    """裸字串輸入 → 不掃描、不硬塞 --filter；印判讀提示塊給執行 skill 的 AI（SKILL.md Step 0 ArgTranslate）。"""
    import difflib
    text = ' '.join(args.nl).strip()
    acs = collect_acs(os.path.abspath(args.root))
    flags = [a for a in sys.argv[1:] if a not in args.nl]
    ns = _ns  # 中文輸入常夾空格（「AI 生態系」vs title「AI生態系」）→ 去空格再比
    def show(kw):
        h = match_rank(acs_match(acs, kw))
        return f'{len(h)} 筆' + ''.join(f'\n    - `{i}` {acs[i]["title"]} 〔{match_tag(t)}〕' for i, t in h[:5])
    out = [f'⟪ARG-TRANSLATE⟫ 裸字串輸入（非旗標）：「{text}」',
           f'保留旗標：{" ".join(flags) if flags else "（無）"}',
           'ACS 命中提示（三層字面：T1 id/title/tags · T2 SESSION.md 正文 · T3 turns 全文次數；含 archived）：']
    out.append(f'  整句 → ' + show(text))
    for tok in dict.fromkeys(t for t in text.split() if len(t) >= 2 and t != text):
        out.append(f'  片段「{tok}」→ ' + show(tok))
    # 最長共同子串：中文整句無空格時，找每個 ACS title 與輸入的最長重疊片段（≥2 字）
    lcs, tx = [], ns(text)
    for i, m in acs.items():
        t = ns(m['title'])
        if not t:
            continue
        mt = difflib.SequenceMatcher(None, tx, t).find_longest_match(0, len(tx), 0, len(t))
        if mt.size >= 3:  # 2 字重疊（如「ai」）幾乎全是泛詞噪音，門檻 3
            lcs.append((mt.size, tx[mt.a:mt.a + mt.size], i, m['title']))
    lcs.sort(reverse=True)
    if lcs:
        out.append('  與 title 最長重疊片段（去空格比對；候選 --filter 值）：')
        for size, frag, i, t in lcs[:6]:
            out.append(f'    - 「{frag}」({size}) → `{i}` {t}')
    out.append('→ 依 SKILL.md Step 0 ArgTranslate 判讀：關鍵字搜尋意圖 → `--filter "kw"`＋保留旗標重跑；'
               '旗標語意（全部／還原／崩潰／象限）→ 對應旗標；意圖不明 → 向使用者確認，禁止硬塞 --filter。'
               '本提示塊為內部訊號，不貼給使用者。')
    return '\n'.join(out)


def main():
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument('--by', default='created', choices=['created', 'updated', 'name', 'turn', 'ram'])
    p.add_argument('--filter'); p.add_argument('--acs'); p.add_argument('--stale')
    for f in ('dup', 'crash', 'orphan', 'all-projects', 'json', 'resume'):
        p.add_argument('--' + f, action='store_true')
    p.add_argument('-a', '--all', action='store_true', help='含已關閉（docker ps -a 慣例）')
    p.add_argument('--quadrant', nargs='?', const='active', choices=['active', 'ongoing', 'archived', 'all'],
                   help='ACS 舊象限視圖（只看 ACS 不碰 CCS）：active(預設)|ongoing(未 concluded)|archived(含封存)|all')
    p.add_argument('--ongoing', action='store_true', help=argparse.SUPPRESS)   # 相容舊寫法 --quadrant --ongoing
    p.add_argument('--archived', action='store_true', help=argparse.SUPPRESS)
    p.add_argument('--root', default=None)
    p.add_argument('nl', nargs='*', help=argparse.SUPPRESS)  # 裸字串 → ArgTranslate 提示（非錯誤、非隱含 --filter）
    args = p.parse_args()
    args.root = args.root or find_root()
    if args.nl:
        print(arg_translate_hint(args)); sys.exit(0)  # exit 0：非零會讓 SKILL.md 的 !`…` 前置載入被判失敗，Step 0 規則不進上下文
    if args.quadrant:  # 舊寫法折回單旗標
        if args.ongoing: args.quadrant = 'ongoing'
        elif args.archived: args.quadrant = 'archived'
        args.ongoing = args.quadrant == 'ongoing'
        args.archived = args.quadrant in ('archived', 'all')
    ccs, acs, crash = build(args)
    if not args.json:  # T3 index.json = derived dump, rebuilt on every session-sort (sessions-contract)
        bi = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build-index.py')
        if os.path.exists(bi):
            subprocess.run([sys.executable, bi, '--root', args.root], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if args.quadrant:
        print(quadrant(acs, args)); return
    all_ccs = list(ccs)
    args._acs_meta = acs
    ccs = apply_filters(ccs, args)
    default_view = not (args.all or args.crash or args.stale or args.dup or args.orphan or args.filter or args.acs or args.resume)
    crashed = False
    if default_view and not ccs:  # 進程全滅（如 WSL 崩潰）→ 主表無意義，只印 Resume（與主表二選一，不重複）
        print('⚠ 無存活進程（視窗全關／WSL 重啟）→ 直接給近一天的還原清單'); crashed = True
    if args.json:
        latest, want = {}, [x.strip() for x in (args.acs or '').split(',') if x.strip()]
        for c in ccs:
            for a in c.get('star_for', []):
                if not want or any(w in a for w in want):
                    latest.setdefault(a, {})[c['model']] = c['ccs_id']
        print(json.dumps({'generated_at': datetime.now(TZ).isoformat(timespec='seconds'),
                          'latest_by_acs': latest,
                          'ccs': [{k: v for k, v in c.items() if k not in ('star_for',)} for c in ccs]},
                         ensure_ascii=False, indent=1, default=str)); return
    # Resume 與第一張表同進退：有表就有對齊該表 ACS 的 Resume；--resume／零存活 fallback 只印 Resume；--json／--quadrant 無表亦無 Resume
    print(render(ccs, acs, args, all_ccs, show_resume=True, only_resume=(args.resume or crashed), crashed=crashed))


if __name__ == '__main__':
    main()
