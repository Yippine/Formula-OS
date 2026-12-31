#!/usr/bin/env python3
"""ni_selftest.py — L6 AssetDirLaw 同主幹目錄判定自測（261005，零 LLM、只寫 tempdir）。
案例：規格書.pdf＋規格書/（含真文件）⇒ mixed 納入＋警告；相簿.pdf＋相簿/（全圖片）⇒ 略過；舊制 x.assets/ ⇒ 略過；一般子目錄 ⇒ 照常。
EntryLaw 金樣（i02 P1）：生成副檔名表對舊手寫表 19 種副檔名逐一等價＋影音提示指向入口＋vtt／csv 端到端。
MediaRoute（i02 P2）：TieBreak／TextDominant 門檻序／四區去向／-t 不分實體／plan 零副作用／stale 拒套用／PairCheck′／revert／衝突。
用法：ni_selftest.py"""
import contextlib, io, json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ni_dispatch, ni_plan, ni_pair_check, ni_assets  # noqa: E402


def touch(root, rel):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w').close()


def run(fn, *a):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = fn(*a)
    return rc, buf.getvalue()


# EntryLaw 金樣（i02 P1，261105）：生成表對舊手寫 ALIAS／DIRECT／KNOWN_EXTS 的 19 種副檔名逐一等價
# ext -> (mode, transcriber, 執行腳本檔名；ai／copy 為 None)
GOLDEN = {
    **{e: ("script", "note-from-pdf", "extract.py") for e in ["pdf"]},
    **{e: ("script", "note-from-docx", "extract.py") for e in ["docx", "docm", "doc"]},
    **{e: ("script", "note-from-pptx", "extract.py") for e in ["pptx"]},
    **{e: ("script", "note-from-xlsx", "extract.py") for e in ["xlsx", "xlsm", "csv"]},
    **{e: ("script", "note-from-html", "extract.py") for e in ["html", "htm"]},
    **{e: ("script", "note-from-youtube", "vtt2md.py") for e in ["vtt", "srt"]},
    **{e: ("ai", "/note-from-image", None) for e in ["png", "jpg", "jpeg", "webp", "gif"]},
    **{e: ("copy", "direct-copy", None) for e in ["md", "txt"]},
}


def golden_cases():
    out = []
    for ext, (mode, tr, script) in GOLDEN.items():
        m, t, _ = ni_dispatch.classify(ext)
        info = ni_dispatch.owner(ext) if m != "copy" else None
        got = Path(info["extract"]).name if info and info["extract"] else None
        if got and not Path(info["extract"]).is_file():
            got = "missing"
        out.append((f"金樣 .{ext} → {mode} {tr} {script or ''}".rstrip(), (m, t, got) == (mode, tr, script)))
    out.append(("金樣：19 種副檔名全在生成表", set(GOLDEN) <= set(ni_dispatch.known_exts()) and len(GOLDEN) == 19))
    for ext, want in (("mp4", "/note-from-video"), ("mov", "/note-from-video"), ("mp3", "/note-from-audio"),
                      ("wav", "/note-from-audio")):
        m, _, note = ni_dispatch.classify(ext)
        out.append((f"影音 .{ext} 提示指向 {want}、不提 note-from-{ext}",
                    m == "none" and want in note and f"note-from-{ext}" not in note))
    with tempfile.TemporaryDirectory() as T:   # 端到端：單腳本（vtt）與成對契約（csv）實跑，確認擁有者目錄解析正確
        vtt = os.path.join(T, 'a.vtt')
        open(vtt, 'w', encoding='utf-8').write('WEBVTT\n\n00:00:01.000 --> 00:00:02.000\n你好\n')
        csv = os.path.join(T, 'b.csv')
        open(csv, 'w', encoding='utf-8').write('名稱,數量\n蘋果,3\n')
        rc1, _ = run(ni_dispatch.transcribe, vtt, os.path.join(T, 'a.md'), None, True)
        rc2, _ = run(ni_dispatch.transcribe, csv, os.path.join(T, 'b.md'), None, True)
        a_md = open(os.path.join(T, 'a.md'), encoding='utf-8').read() if rc1 == 0 else ''
        b_md = open(os.path.join(T, 'b.md'), encoding='utf-8').read() if rc2 == 0 else ''
        out.append(('端到端 vtt：單腳本＋transcribed_by note-from-youtube/vtt2md',
                    '你好' in a_md and 'note-from-youtube/vtt2md' in a_md))
        out.append(('端到端 csv：extract＋convert', '蘋果' in b_md and 'note-from-xlsx' in b_md))
    return out


# ---------- i02 P2 MediaRoute／plan／apply（261105）：scratch 合成測資，只寫 tempdir ----------

def _mkmedia(d):
    import subprocess
    from PIL import Image
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, '週報.md'), 'w', encoding='utf-8').write('# 週報\n\n第一行。\n')
    Image.new('RGB', (64, 48), (250, 250, 250)).save(os.path.join(d, 'IMG_text.jpg'))
    Image.new('RGB', (64, 48), (30, 120, 200)).save(os.path.join(d, 'IMG_photo.jpg'))
    Image.new('RGB', (64, 48), (250, 250, 250)).save(os.path.join(d, '白板-0401.jpg'))
    fr = [Image.new('RGB', (16, 16), c) for c in ((255, 0, 0), (0, 255, 0))]
    fr[0].save(os.path.join(d, '動圖.gif'), save_all=True, append_images=fr[1:], duration=100)
    Image.new('RGB', (16, 16)).save(os.path.join(d, '靜圖.gif'))
    ff = ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi']
    subprocess.run(ff + ['-i', 'sine=duration=1', os.path.join(d, '錄音.mp3')], check=True)
    subprocess.run(ff + ['-i', 'sine=duration=1', '-c:a', 'libopus', os.path.join(d, '純音.webm')], check=True)
    subprocess.run(ff + ['-i', 'testsrc=duration=1:size=64x48:rate=5', '-pix_fmt', 'yuv420p', os.path.join(d, '錄影.mp4')], check=True)


def _snap(*roots):
    import hashlib
    out = {}
    for r in roots:
        for dp, _, fns in os.walk(r):
            for fn in fns:
                f = os.path.join(dp, fn)
                out[f] = (hashlib.sha256(open(f, 'rb').read()).hexdigest(), os.stat(f).st_mtime_ns)
    return out


def p2_cases():
    out = []
    mp = ni_dispatch.load_module('ai-core-contract', 'scripts/media_plan.py')
    ie = ni_dispatch.load_module('images-contract', 'scripts/image_entity.py')
    cfg = {'r_text': 0.79, 'r_image': 0.05, 'n_text': 15}
    out.append(('P2 TextDominant 門檻序：招牌夜景（r=1.5%，16 框）→ 圖', ie.td_verdict(0.015, 16, cfg)[0] == 'image'))
    out.append(('P2 TextDominant：投影片翻拍（r=10%，65 框）→ 文', ie.td_verdict(0.10, 65, cfg)[0] == 'text'))
    out.append(('P2 TextDominant：中段少框 → 灰區（交 AI 看圖）', ie.td_verdict(0.16, 9, cfg)[0] == 'uncertain'))
    out.append(('P2 TextDominant：校準檔存在且已固化', ie.td_cfg().get('calibrated') is True))
    with tempfile.TemporaryDirectory() as T:
        src = os.path.join(T, 'src'); _mkmedia(src)
        root = os.path.join(T, 'kc', '.ai-core'); os.makedirs(os.path.join(root, 'tasks', 'p2'))
        os.environ['AI_CORE_ROOT'] = root
        try:
            k = {n: mp.kind(os.path.join(src, n)) for n in ('動圖.gif', '靜圖.gif', '純音.webm', '錄影.mp4', '錄音.mp3')}
            out.append(('P2 TieBreak：動態 gif→video、靜態 gif→image、純音 webm→audio',
                        k == {'動圖.gif': 'video', '靜圖.gif': 'image', '純音.webm': 'audio', '錄影.mp4': 'video', '錄音.mp3': 'audio'}))
            r = ie.classify_text([Path(src, '白板-0401.jpg')], use_ocr=False)[0]
            out.append(('P2 T0 檔名「白板」→ 文（零成本，不跑 OCR）', r['verdict'] == 'text' and r['tier'] == 'T0'))
            os.remove(os.path.join(src, '靜圖.gif'))
            P = os.path.join(T, 'job', 'plan.json')
            args = [src, '-n', 'life', '--plan-out', P, '--route', 'IMG_text.jpg=notes', '--route', 'IMG_photo.jpg=images']
            before = _snap(src, os.path.join(T, 'kc'))
            rc, txt = run(ni_plan.main, args)
            plan = json.load(open(P, encoding='utf-8'))
            zones = sorted((it['entity'], it['rename_from']) for it in plan['items'])
            out.append(('P2 無容器：四區去向全對（照片→images、錄音／純音→audio、錄影／動圖→videos）',
                        zones == [('audio', '純音.webm'), ('audio', '錄音.mp3'), ('images', 'IMG_photo.jpg'),
                                  ('videos', '動圖.gif'), ('videos', '錄影.mp4')]))
            out.append(('P2 無容器：文件＋文字翻拍＋白板留 notes', all(x in txt for x in ('週報.md', 'IMG_text.jpg', '白板-0401.jpg'))
                        and 'IMG_photo.jpg    <-' not in txt))
            out.append(('P2 確認畫面四區＋末行預告「改動會停下重出計畫」', all(z in txt for z in ('🖼 images', '🎧 audio', '🎬 videos'))
                        and mp.STALE_LINE in txt and 'video-fetch 卡建置中' in txt))
            out.append(('P2 plan 階段零檔案變動（雜湊＋mtime 快照一致）', rc == 0 and _snap(src, os.path.join(T, 'kc')) == before))
            with open(os.path.join(src, '錄音.mp3'), 'ab') as fh:
                fh.write(b'x')
            rc, txt = run(mp.main, ['apply', '--plan', P])
            out.append(('P2 plan 後改動來源 → apply 拒絕並指名該檔、未動任何檔',
                        rc == 4 and '錄音.mp3' in txt and not os.path.exists(os.path.join(root, 'audio'))))
            run(ni_plan.main, args)
            before = _snap(src, os.path.join(T, 'kc'))
            open(os.path.join(src, '新增.jpg'), 'w').close()
            rc, txt = run(mp.main, ['check', '--plan', P])
            out.append(('P2 plan 後新增檔案 → check 停下並指名', rc == 4 and '新增.jpg' in txt))
            os.remove(os.path.join(src, '新增.jpg'))
            rc, txt = run(mp.main, ['apply', '--plan', P, '--imported-by', 'note-import'])
            rc2, txt2 = run(ni_pair_check.main, ['--plan', P])
            out.append(('P2 apply 後 PairCheck′ 跨三實體全成對', rc == 0 and rc2 == 0 and '5/5' in txt2))
            vmd = [it['dest_reference'] for it in plan['items'] if it['rename_from'] == '錄影.mp4'][0]
            out.append(('P2 影片主檔：只登記、逐字稿 pending', 'transcript: "pending"' in open(vmd, encoding='utf-8').read()))
            rc, txt = run(mp.main, ['plan', '--entity', 'images', os.path.join(src, 'IMG_text.jpg'), '-n', 'life',
                                     '--rename', 'IMG_text.jpg=IMG_photo.jpg', '--out', os.path.join(T, 'job', 'c.json')])
            out.append(('P2 目的地已存在 → plan 標衝突（exit 3）', rc == 3 and '目的地已存在' in txt))
            rc, _ = run(mp.main, ['revert', '--journal', os.path.join(T, 'job', 'apply-journal.jsonl')])
            out.append(('P2 journal revert 還原（快照一致、實體目錄清空）', rc == 0 and _snap(src, os.path.join(T, 'kc')) == before))
            rc, txt = run(ni_plan.main, [src, '-t', 'p2', '--plan-out', os.path.join(T, 'job', 't.json'),
                                         '--route', 'IMG_text.jpg=notes', '--route', 'IMG_photo.jpg=images'])
            tp = json.load(open(os.path.join(T, 'job', 't.json'), encoding='utf-8'))
            out.append(('P2 有 -t：全部進 task resources／references、不分實體',
                        tp['route'] == 'container' and not tp['items'] and all(f'{n}.md' in txt for n in ('錄音', '錄影', '動圖', 'IMG_photo', '週報'))
                        and '🖼 images' not in txt))
            tw = os.path.join(T, 'tw.md')
            rc, _ = run(ni_dispatch.main, ['--media-twin', os.path.join(src, '錄音.mp3'), tw])
            t = open(tw, encoding='utf-8').read()
            out.append(('P2 容器內媒體登記孿生（media_kind＋逐字稿 pending）', rc == 0 and 'media_kind: "audio"' in t and '## 逐字稿' in t))
        finally:
            os.environ.pop('AI_CORE_ROOT', None)
    return out


def sens_cases():
    """NoAiPaths（261123 i03-fix-sensitivity）：敏感路徑零 AI 機械閘——tempdir＋假檔，不讀任何真實檔內容。"""
    import types
    from unittest import mock
    out = []
    old = os.environ.get('NOAI_PATHS_FILE')
    os.environ['NOAI_PATHS_FILE'] = '/nonexistent/no-ai-paths.local.json'   # 隔離使用者名單，只測內建規則
    try:
        with tempfile.TemporaryDirectory() as T:
            S = os.path.join(T, 'src')
            for rel in ['履歷/a.md', '履歷/p.png', '履歷/b.pdf', 'plain/c.md', 'plain/d.png', 'plain/Resume_scan.jpg', '履歷/錄音.mp3']:
                touch(S, rel)
            open(os.path.join(S, '履歷', 'a.md'), 'w', encoding='utf-8').write('# 假履歷\n假內容\n')
            open(os.path.join(S, 'plain', 'c.md'), 'w', encoding='utf-8').write('# ok\n')
            out.append(('NoAi 內建規則命中履歷／Resume、不誤傷 plain', ni_dispatch.no_ai(os.path.join(S, '履歷', 'a.md'))[0]
                        and ni_dispatch.no_ai(os.path.join(S, 'plain', 'Resume_scan.jpg'))[0]
                        and not ni_dispatch.no_ai(os.path.join(S, 'plain', 'c.md'))[0]))
            o = os.path.join(T, 'o1.md')
            rc, _ = run(ni_dispatch.main, [os.path.join(S, '履歷', 'a.md'), o])
            t1 = open(o, encoding='utf-8').read()
            out.append(('NoAi md 轉出 frontmatter 寫 sensitivity: no-ai（不傳 --fm 也寫）', rc == 0 and t1.startswith('---') and 'sensitivity: "no-ai"' in t1))
            o = os.path.join(T, 'o2.md')
            rc, _ = run(ni_dispatch.main, [os.path.join(S, 'plain', 'c.md'), o])
            out.append(('NoAi 非敏感 md 不寫 sensitivity、不強制 frontmatter', rc == 0 and 'sensitivity' not in open(o, encoding='utf-8').read()))
            o = os.path.join(T, 'o3.md')
            rc, txt = run(ni_dispatch.main, [os.path.join(S, '履歷', 'p.png'), o])
            out.append(('NoAi 敏感圖片拒絕 AI --twin（exit 4、不印 AI-MODE）', rc == 4 and 'AI-MODE' not in txt and not os.path.exists(o)))
            rc, txt = run(ni_dispatch.main, [os.path.join(S, 'plain', 'd.png'), os.path.join(T, 'o4.md')])
            out.append(('NoAi 非敏感圖片仍走 AI-MODE exit 2', rc == 2 and 'AI-MODE' in txt))
            tw = os.path.join(T, 'tw.md')
            rc, _ = run(ni_dispatch.main, ['--media-twin', os.path.join(S, '履歷', '錄音.mp3'), tw])
            out.append(('NoAi --media-twin 孿生也標 sensitivity: no-ai', rc == 0 and 'sensitivity: "no-ai"' in open(tw, encoding='utf-8').read()))
            # PDF 分支：攔 subprocess，確認敏感時 NFP_VISION=0＋--vlm none（呼叫端 --vlm 被剝除）、非敏感不動
            calls = []

            def fake(cmd, **kw):
                calls.append((list(cmd), kw.get('env')))
                return types.SimpleNamespace(returncode=0, stdout='{}', stderr='')
            with mock.patch.object(ni_dispatch.subprocess, 'run', fake):
                ni_dispatch._run_pdf('x.py', 'a.pdf', ('--vlm', 'big'), True)
                ni_dispatch._run_pdf('x.py', 'a.pdf', ('--vlm', 'big'), False)
            out.append(('NoAi PDF：敏感 ⇒ env NFP_VISION=0；非敏感不覆寫 env', calls[0][1] and calls[0][1].get('NFP_VISION') == '0' and calls[1][1] is None))
            out.append(('NoAi PDF：--vlm 一律改 none（剝呼叫端值、含 --vlm-url）',
                        ni_dispatch._strip_vlm(['--vlm', 'big', '--vlm-url', 'http://x', '--no-hybrid']) == ['--no-hybrid', '--vlm', 'none']))
            # ni_plan：敏感圖不進灰區／不 OCR；Gate 標「敏感：零 AI」＋原因
            P = os.path.join(T, 'job', 'plan.json')
            os.environ['AI_CORE_ROOT'] = os.path.join(T, 'kc', '.ai-core'); os.makedirs(os.environ['AI_CORE_ROOT'])
            try:
                rc, txt = run(ni_plan.main, [os.path.join(S, '履歷'), '-n', 'life', '--plan-out', P])
                plan = json.load(open(P, encoding='utf-8'))
                imgs = [it for it in plan['items'] if it['rename_from'] == 'p.png']
                out.append(('NoAi Gate：標「🔒 敏感：零 AI」＋命中原因，且敏感圖不進灰區', rc == 0 and '🔒 敏感：零 AI' in txt and '內建規則：含「履歷」' in txt
                            and '❓' not in txt and imgs and imgs[0]['entity'] == 'images'))
                rc, txt = run(ni_plan.main, [os.path.join(S, '履歷'), '-t', 'x'])
                out.append(('NoAi Gate（綁 task）：圖片註記為登記孿生而非 ai-ocr，文件行帶 🔒', 'ai-ocr' not in txt and '🔒敏感：零 AI｜' in txt))
                M = os.path.join(T, 'mdsrc'); os.makedirs(M)
                for n in ('履歷.md', 'plain.md'):
                    open(os.path.join(M, n), 'w', encoding='utf-8').write('x')
                rc, txt = run(ni_plan.main, [M, '-t', 'x'])
                hit = [ln for ln in txt.splitlines() if '🔒敏感：零 AI｜' in ln]
                out.append(('NoAi Gate：來源就是 md 也列入敏感清單並在樹內標 🔒，一般 md 不標',
                            '🔒 敏感：零 AI（1）' in txt and len(hit) == 1 and '履歷.md' in hit[0]))
            finally:
                os.environ.pop('AI_CORE_ROOT', None)
    finally:
        if old is None:
            os.environ.pop('NOAI_PATHS_FILE', None)
        else:
            os.environ['NOAI_PATHS_FILE'] = old
    return out


def main():
    ok = 0; cases = []
    with tempfile.TemporaryDirectory() as T:
        src = os.path.join(T, 'src')
        for rel in ['規格書.pdf', '規格書/附錄A.docx', '規格書/圖1.png', '相簿.pdf', '相簿/01.jpg', '相簿/sub/02.png',
                    '相簿/.DS_Store', '報告.pdf', '報告/p.png', '報告/note-to-notebooklm/a.md', '舊.pdf', '舊.assets/a.png', '一般/說明.pdf']:
            touch(src, rel)
        sib = {'規格書', '相簿', '舊', '報告'}
        cases += [
            ('mixed 同主幹', ni_dispatch.asset_dir_kind(src, '規格書', sib) == 'mixed'),
            ('全圖片同主幹（含 .DS_Store、巢狀）', ni_dispatch.asset_dir_kind(src, '相簿', sib) == 'assets'),
            ('notebooklm 打包子目錄視為附屬', ni_dispatch.asset_dir_kind(src, '報告', sib) == 'assets'),
            ('舊制 .assets', ni_dispatch.asset_dir_kind(src, '舊.assets', sib) == 'assets'),
            ('一般目錄', ni_dispatch.asset_dir_kind(src, '一般', sib) is None),
        ]
        ni_plan.MIXED_WARN.clear()
        files = ni_plan.list_dir_files(src)
        cases += [
            ('plan 納入 規格書/附錄A.docx', '規格書/附錄A.docx' in files),
            ('plan 略過 相簿/', not any(f.startswith('相簿/') for f in files)),
            ('plan 略過 舊.assets/', not any(f.startswith('舊.assets/') for f in files)),
            ('plan 警告 規格書', ni_plan.MIXED_WARN == ['規格書']),
        ]
        _, out = run(ni_plan.main, [src, '-t', 'x'])
        cases.append(('Gate 輸出含警告', '⚠ 規格書/' in out))
        C = os.path.join(T, 'c')
        for rel in ['resources/規格書.pdf', 'resources/規格書/附錄A.docx', 'resources/相簿.pdf', 'resources/相簿/01.jpg',
                    'references/規格書.md', 'references/相簿.md']:
            touch(C, rel)
        rc, out = run(ni_pair_check.main, [C])
        cases += [('pair_check：mixed 內檔需孿生 ⇒ FAIL', rc == 1 and '附錄A.docx' in out and 'Warn: 1 same-stem' in out)]
        touch(C, 'references/規格書/附錄A.md')
        rc, out = run(ni_pair_check.main, [C])
        cases += [('pair_check：補孿生後 Pass、相簿 豁免', rc == 0 and '- 相簿' in out)]
        # MdAssetCarryLaw（261020）：md 旁 {stem}/ 與 附件/ 連結隨 md 進 resources/{stem}/，連結改寫
        I = os.path.join(T, 'inbox')
        touch(I, '問答/抖音 影片.jpeg'); touch(I, '附件/地圖.jpeg')
        md = os.path.join(I, '問答.md')
        open(md, 'w', encoding='utf-8').write('# x\n![抖音](<問答/抖音 影片.jpeg>)\n![地圖](附件/地圖.jpeg)\n[官網](https://a.b/c.png)\n')
        items, miss = ni_assets.collect(md)
        cases.append(('assets：收 {stem}/＋附件 連結、略過網址', sorted(i['rel'] for i in items) == ['地圖.jpeg', '抖音 影片.jpeg'] and not miss))
        R = os.path.join(T, 'n', 'references'); os.makedirs(R)
        fin = os.path.join(R, '問答.md'); open(fin, 'w', encoding='utf-8').write(open(md, encoding='utf-8').read())
        rc, out = run(ni_assets.carry, md, fin, os.path.join(T, 'n', 'resources', '問答'), 'mv', True)
        txt = open(fin, encoding='utf-8').read()
        cases += [('assets：搬檔＋改寫連結＋清空來源目錄', rc == 0 and '(<../resources/問答/地圖.jpeg>)' in txt
                   and '(<../resources/問答/抖音 影片.jpeg>)' in txt and not os.path.exists(os.path.join(I, '問答'))
                   and 'https://a.b/c.png' in txt)]
        rc, out = run(ni_pair_check.main, [os.path.join(T, 'n')])
        cases.append(('pair_check：resources/{stem}/ 對到 references/{stem}.md ⇒ 豁免', rc == 0 and '- 問答' in out))
    cases += golden_cases()
    cases += p2_cases()
    cases += sens_cases()
    for name, passed in cases:
        ok += passed
        print(('✅ ' if passed else '❌ ') + name)
    print(f'ni_selftest {ok}/{len(cases)}')
    return 0 if ok == len(cases) else 1


if __name__ == '__main__':
    sys.exit(main())
