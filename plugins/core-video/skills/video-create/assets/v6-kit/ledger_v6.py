#!/usr/bin/env python3
"""i30 v6 素材入帳：為 v6 製作目錄重建 assets.ledger.json（video-assets LedgerLaw 同格式）。
- comp/ 下每個媒體檔一列（sha256 命中舊工程帳 → 沿用該列授權與 gen；否則依來源規則新建：生圖／去背／幀序列／本人照）
- 來源素材（v6/assets/frames、clips、props、cast 原檔）一列，comp 檔以 derived_from 指回
- 配樂／音效／人聲：沿用舊工程對應列（相對路徑轉絕對），人聲換成 v6 combined.wav
用法：ledger_v6.py <v6 dir> --voice-model kokoro-82m|chatterbox+kokoro-82m|edge-tts [--bgm <檔>]"""
import argparse, datetime, hashlib, json, re
from pathlib import Path
ap = argparse.ArgumentParser(); ap.add_argument('vd'); ap.add_argument('--voice-model', required=True); ap.add_argument('--bgm')
a = ap.parse_args()
VD = Path(a.vd).resolve(); PV = VD.parent; REPO = Path(__file__).resolve().parents[4]
NOW = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
old = json.load(open(PV / 'assets.ledger.json'))['rows'] if (PV / 'assets.ledger.json').exists() else []
by_sha = {r['sha256']: r for r in old if r.get('sha256')}
rows, n = [], [0]
def nid(): n[0] += 1; return 'v6a%d' % n[0]
def base(path, kind, **kw):
    r = {'id': nid(), 'path': str(path), 'sha256': sha(VD / path if not str(path).startswith('/') else path), 'kind': kind, 'origin': 'gen', 'source': 'local ComfyUI', 'source_url': None,
         'creator': 'AI generated', 'license_id': 'Apache-2.0', 'license_url': None, 'attribution_text': None, 'flags': ['generated', 'commercial_ok'], 'tier': 'L3',
         'degraded_from': None, 'degrade_reason': None, 'provider': None, 'consent': None, 'fetched_at': NOW, 'used_in': None, 'class': 'B'}
    r.update(kw); rows.append(r); return r
SELF = {'flags': ['self_authorized', 'identifiable_person', 'commercial_ok'], 'consent': 'self-authorized：使用者授權示範照片（製作聖經 v5 §7.2；i25／i28 修圖與造型）',
        'reuse_intent': '頻道主持人固定角色素材（v6 CastPathLaw：頭像、坐姿、簽名照由 design/cast.md 跨片共用，屬頻道識別）'}
ZI = {'model': 'z-image-turbo', 'engine': 'comfyui'}; QW = {'model': 'qwen-image-edit-2511-q4km+lightning8', 'engine': 'comfyui'}
WAN = {'model': 'wan2.2-i2v-a14b', 'engine': 'comfyui'}; BR = {'model': 'birefnet (rembg)', 'engine': 'rembg'}
src_rows = {}
def src_row(p, gen, **kw):
    p = Path(p).resolve(); k = str(p)
    if k in src_rows: return src_rows[k]
    s = sha(p)
    if s in by_sha:
        r = dict(by_sha[s]); r['path'] = k; r['id'] = nid(); r['used_in'] = None; rows.append(r)
    else:
        r = base(k, 'video' if p.suffix == '.mp4' else 'image', gen=gen, **kw)
    src_rows[k] = r; return r
# ---- cast（讀 cast.md 原路徑） ----
cast_src = {}
role = None
KEY = {'頭像': 'avatar', '頭像說話': 'avatar-talk', '坐姿': 'sit', '坐姿說話': 'sit-talk', '坐姿手勢': 'sit-gesture', '全身': 'stand', '照片': 'photo'}
for line in (VD / 'design/cast.md').read_text().splitlines():
    m = re.match(r'^###\s.*（(host|pet)）', line)
    if m: role = m.group(1); continue
    m = re.match(r'^\|\s*([^|]+?)\s*\|\s*(.+?)\s*\|\s*$', line)
    if m and role and m.group(1) in KEY:
        p = m.group(2).split('（')[0].strip().strip('`')
        if p not in ('—', '-', ''): cast_src[f'{role}-{KEY[m.group(1)]}'] = (REPO / p) if not p.startswith('/') else Path(p)
# ---- comp 媒體 ----
spec = json.loads(re.sub(r'^window\.SPEC = |;\s*$', '', (VD / 'comp/data/spec.js').read_text().strip()))
clipsrc = {k: v['src'] for k, v in spec.get('clips', {}).items()}
def frame_src(k):
    for d in [VD / 'assets/frames', PV / 'assets/frames', PV / 'assets/gen', PV / 'comp/img']:
        for ext in ('.png', '.jpg'):
            if (d / (k + ext)).exists(): return d / (k + ext)
for f in sorted((VD / 'comp').rglob('*')):
    if f.suffix.lower() not in ('.jpg', '.png', '.mp4', '.webp') or not f.is_file(): continue
    rel = f.relative_to(VD); s = sha(f)
    if s in by_sha and 'cast' not in f.parts:
        r = dict(by_sha[s]); r.update(id=nid(), path=str(rel), used_in=['comp']); rows.append(r); continue
    name = f.stem
    if 'cast' in f.parts:
        key = name; src = cast_src.get(key)
        if key == 'host-photo' or key.startswith('host-'):
            sr = src_row(src, QW, source='i25／i28 示範照修圖與造型（Qwen-Image-Edit）', creator='經授權的照片＋Qwen-Image-Edit-2511', **SELF) if src else None
            base(rel, 'image', gen=QW, derived_from=sr and sr['id'], used_in=['comp'], source='design/cast.md 主持人素材', **SELF)
        else:
            sr = src_row(src, QW, source='i28 大 UU 賽博龐克機器人 R1 坐墊機甲（Qwen-Image-Edit＋birefnet 去背）', provider='local-comfyui') if src else None
            base(rel, 'image', gen=QW, derived_from=sr and sr['id'], used_in=['comp'], source='design/cast.md AI 寵物大 UU 素材')
    elif f.parent.name == 'img' and name == 'sofa':
        sr = src_row(REPO / spec.get('sofa_src', '.ai-core/tasks/260101-demo-245d0a/references/i28-review-pack/scene/gen/bgA-wood-window-notable-s19.png'), ZI, source='i28 客廳背景 bgA（Z-Image Turbo）', provider='Z-Image Turbo')
        base(rel, 'image', gen=ZI, derived_from=sr['id'], used_in=['comp'], provider='Z-Image Turbo')
    elif 'clips' in f.parts:
        cid = f.parent.name; mp4 = Path(clipsrc[cid]); mp4 = mp4 if mp4.is_absolute() else REPO / mp4
        sr = src_row(mp4, WAN, source='local ComfyUI WAN 2.2 i2v', provider='WAN 2.2 I2V A14B Q5 GGUF + Lightning LoRA')
        base(rel, 'image', gen=WAN, derived_from=sr['id'], used_in=['comp'], provider='WAN 2.2 I2V A14B Q5 GGUF + Lightning LoRA')
    elif name == 'strawberry' or (VD / 'assets/props' / f.name).exists():
        sr = src_row(VD / 'assets/props' / f.name, BR, source='去背小物件（Z-Image Turbo 生圖→birefnet）')
        base(rel, 'image', gen=BR, derived_from=sr['id'], used_in=['comp'])
    else:
        k = re.sub(r'-(far|mid|near)$', '', name); fs = frame_src(k)
        g = dict(ZI); seed = None
        for lg in [VD / 'assets/frames/gen-log.json', PV / 'assets/frames/gen-log.json', PV / 'assets/gen/gen-log.json']:
            if lg.exists():
                L = json.load(open(lg))
                if k in L: seed = L[k].get('seed'); g['log'] = str(lg); break
        if seed is not None: g['seed'] = seed
        sr = src_row(fs, g, provider='Z-Image Turbo') if fs else None
        if name != k: g = {'model': 'depth-anything-v2-small (onnx)', 'engine': 'onnxruntime'}
        base(rel, 'image', gen=g, derived_from=sr and sr['id'], used_in=['comp'], provider='Z-Image Turbo')
# ---- 配樂／音效（舊帳沿用、路徑轉絕對） ----
def absrow(r):
    r = dict(r); p = r.get('path') or ''
    if p and not p.startswith('/'): r['path'] = str((PV / p).resolve())
    if isinstance(r.get('derived_from'), list):  # ledger._used_ids 不收 list（多首接力）：主來源放 derived_from，全部留 derived_from_all
        r['derived_from_all'] = r['derived_from']; r['derived_from'] = r['derived_from'][0] if r['derived_from'] else None
    return r
keep = [r for r in old if r.get('kind') in ('bgm', 'sfx') or (r.get('kind') == 'audio' and r.get('origin') == 'take')]
for r in keep: rows.append(absrow(r))
if a.bgm:
    bs = sha(a.bgm)
    if not any(r.get('sha256') == bs for r in rows):
        r = next((x for x in old if x.get('sha256') == bs), None)
        if r: rows.append(absrow(r))
# ---- 人聲 ----
vm = a.voice_model
lic, cls, flags = ('Apache-2.0', 'B', ['generated', 'commercial_ok'])
if vm.startswith('chatterbox'): lic = 'MIT'
if vm.startswith('gpt-sovits'): lic, flags = 'MIT', ['generated', 'commercial_ok', 'self_authorized', 'voice_clone']
if vm.startswith('edge'): lic, cls, flags = ('edge-tts', 'O', ['generated'])
base('audio/voice/combined.wav', 'audio', gen={'model': vm, 'engine': vm.split('+')[0]}, used_in=['voice'], license_id=lic, **{'class': cls, 'flags': flags, 'source': 'text-to-speech（v6 暫用 AI 語音，i31 人聲升級後整批換）' if not vm.startswith('gpt-sovits') else 'GPT-SoVITS v2ProPlus 零樣本複製經授權的錄音（i31 參考音；複製聲試用版）', 'consent': 'self-authorized：VoiceIdentityLaw（本人授權本人、只用於本人頻道、上傳勾「變造或合成」）' if vm.startswith('gpt-sovits') else None})
json.dump({'version': 1, 'rows': rows}, open(VD / 'assets.ledger.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps({'rows': len(rows), 'reused_by_sha': sum(1 for r in rows if not str(r['id']).startswith('v6a'))}))
