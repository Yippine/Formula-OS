#!/usr/bin/env python3
"""TurnCleanLaw（261104 使用者批次經驗）：aimode 問答 md 的三種雜輪機械清理（零 LLM，免 Gate）＋多網址合併。

① RefusalTurnLaw：AI 段＝Google 拒答／空回覆（「我無法協助…」「〔AI 回覆未載入〕」，≤200 字）
   - 該輪提問只是催促（「繼續」「請回覆 不要不回覆」）⇒ 整輪刪；
   - 該輪提問有實質內容 ⇒ 提問保留：其後第一個「催促輪」若答了 ⇒ 該提問直接接那個回答（催促提問刪）；
     否則 AI 段換成「〔Google AI 未回答此輪〕」（使用者的問題不丟）。
② DupTurnLaw：與前面某輪「提問＋回覆」逐字相同（同一對話較早分享的版本、多網址重疊）⇒ 後者刪。
③ 合併：--merge OUT A.md B.md …（依參數順序接續）⇒ frontmatter 取 A，merged_sources 記各網址，再跑 ①②。
   未獲回答又改寫重問（相似度 ≥0.8）⇒ 只留最新措辭（reask_merged）。
④ MdBlockTurnLaw（261207）：提問本質＝「請轉成 md block 感謝」（只是把上一則 AI 回覆轉成好複製的 markdown 區塊，無其他實質要求）⇒ 整輪（提問＋回覆）刪，留痕 md_block_removed。
   帶其他實質要求（如「轉成 md block 並加上表格」）不刪。觸發詞見 MD_BLOCK_* 常數。
   兜底（261207）：md-block 回答本身是 markdown，內含獨立 --- 行時會被切成多段、奇偶錯位。strip_md_block() 在配對前先處理：
   遇到 md-block 請求段，連同其後所有片段刪到「下一個真正的使用者提問」為止（is_real_question：短、純文字、無標題／表格／清單／粗體／圍欄、非
   「markdown」「請謹慎使用程式碼」等複製區塊殘留）。此為啟發式兜底；主修在抓取端（note-from-google-ai/run.py 於 render 前就剔除該輪）。
   留痕輪號：抓取端剔除者為抓取當下原輪號、此處為檔內輪號；抓取端留痕與此處留痕合併寫入 turn_clean。
留痕：frontmatter turns 同步、turn_clean: {refused_removed, prompt_kept, nudge_merged, reask_merged, dup_removed, md_block_removed}（原輪號，合併時為串接後輪號）。
turn_times：僅 md_block_removed 時依原輪號同步剔除；其他清理（輪次重排）仍整行移除。
用法：n2p_turnclean.py <md> [--dry-run]｜n2p_turnclean.py --merge <out.md> <a.md> <b.md> … [--dry-run]
exit 0＝成功（有無清理皆 0）；2＝用法錯誤。
"""
import json, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2p_common import load_md, segments

REFUSAL = re.compile(r'(?:我(?:目前|暫時)?(?:無法|不能|沒辦法)(?:協助|回答|提供|處理|回覆|針對|就)|(?:很|非常)?抱歉[，,、]?\s*(?:我)?(?:無法|不能|沒辦法)|'
                     r'超出我(?:目前)?的能力|我只是(?:一個)?(?:語言|AI)\s*模型|我還在學習|這(?:不是|超出)我能|'
                     r"I can(?:'|’)t help|I(?:'m| am) (?:not able|unable) to|I can(?:'|’)t (?:assist|answer))")
EMPTY_AI = ('〔AI 回覆未載入〕',)
NUDGE_WORDS = ['不要不回覆', '請繼續回答', '繼續回答', '再試一次', '然後呢', '繼續', '回覆', '回答', '拜託', '一下', '好嗎', '重來',
               '感謝', '謝謝', '請', '你', '呢', '啊', '吧', '快', '我']
PLACEHOLDER = '〔Google AI 未回答此輪〕'
CJK = re.compile(r'[㐀-鿿]')
# MdBlockTurnLaw 觸發詞（正規化後 fullmatch：NFKC 全半形、小寫、去空白標點）。維護：增減此處清單即可。
MD_BLOCK_PREFIX = ['請', '麻煩', '幫我', '可以', '可否', '拜託', '再', '把', '將', '上一則', '上一個', '上一篇', '上面', '上述', '以上', '剛剛',
                   '剛才', '這則', '這個', '回覆', '回答', '內容', '的', '它', '其', '也', '都', '全部', '整段', '整個']
MD_BLOCK_VERB = ['轉成', '轉', '轉為', '轉換成', '轉換為', '改成', '改為', '整理成', '輸出成', '輸出為', '變成', '用', '以', '做成', '包成', '放進', '放入']
MD_BLOCK_TARGET = ['markdownblock', 'markdown區塊', 'markdown程式碼區塊', 'markdown格式', 'markdown語法', 'markdowncodeblock',
                   'mdcodeblock', 'mdblock', 'md區塊', 'md程式碼區塊', 'md格式', 'md語法', 'md', 'markdown', '區塊']
MD_BLOCK_SUFFIX = ['感謝', '謝謝', '多謝', '謝', 'thanks', 'thankyou', 'thx', '喔', '哦', '吧', '啊', '呀', '唷', '嗎', '好嗎', '可以嗎', '一下']
_MD_ALT = lambda xs: '(?:' + '|'.join(re.escape(x) for x in sorted(xs, key=len, reverse=True)) + ')'
MD_BLOCK_RE = re.compile(f'{_MD_ALT(MD_BLOCK_PREFIX)}*{_MD_ALT(MD_BLOCK_VERB)}{_MD_ALT(MD_BLOCK_PREFIX)}*{_MD_ALT(MD_BLOCK_TARGET)}{_MD_ALT(MD_BLOCK_SUFFIX)}*')
squash = lambda xs: re.sub(r'\s+', '', '\n'.join(xs))


def is_refusal(lines):
    t = '\n'.join(x for x in lines if x.strip()).strip()
    if not t or any(e in t for e in EMPTY_AI) and len(CJK.findall(t.replace(EMPTY_AI[0], ''))) < 10:
        return True
    return len(CJK.findall(t)) <= 200 and bool(REFUSAL.search(t)) and '#' not in t


def is_md_block_request(lines):
    """MdBlockTurnLaw：提問正規化後完整符合「請轉成 md block（感謝）」類；多餘實質要求則不符。"""
    import unicodedata
    t = unicodedata.normalize('NFKC', '\n'.join(lines)).lower()
    t = re.sub(r'[\s，,。．.！!？?～~、…:：;；]', '', t)
    return bool(t) and len(t) <= 40 and bool(MD_BLOCK_RE.fullmatch(t))


def is_nudge(lines):
    t = re.sub(r'[\s，,。．.！!？?～~、…]', '', '\n'.join(lines))
    if not t or len(t) > 20:
        return False
    for w in NUDGE_WORDS:
        t = t.replace(w, '')
    return not t


def split_fm(raw):
    if raw and raw[0].strip() == '---':
        end = next((i for i in range(1, len(raw)) if raw[i].strip() == '---'), None)
        if end is not None:
            return raw[1:end], raw[end + 1:]
    return [], raw


MD_RESIDUE = re.compile(r'^(markdown|md|text|複製|copy|程式碼)$|請謹慎使用程式碼', re.I)
MD_STRUCT = re.compile(r'^(#{1,6}\s|\||\s*[*\-+]\s|\s*\d+[.)]\s|```|>)|\*\*')


def is_real_question(seg):
    """啟發式：像使用者提問（≤8 行、≤300 字、純文字、不含 markdown 結構、非複製區塊殘留）。"""
    ls = [x.strip() for x in seg if x.strip()]
    if not ls or len(ls) > 8 or sum(len(x) for x in ls) > 300:
        return False
    return not any(MD_STRUCT.search(x) or MD_RESIDUE.search(x) for x in ls)


def strip_md_block(segs):
    """兜底：segs＝切段後各段行清單 → (剩餘段, 被刪的輪號)。md-block 請求段起刪到下一個真正提問前（見模組說明）。"""
    out, removed, turn, i = [], [], 0, 0
    while i < len(segs):
        if is_md_block_request(segs[i]):
            removed.append(turn + 1); turn += 1; i += 1
            while i < len(segs) and not is_real_question(segs[i]):
                i += 1
            continue
        out.append(segs[i]); turn += 1 if len(out) % 2 == 1 else 0; i += 1
    return out, removed


class Pairs(list):
    md_removed = ()


def pairs_of(md):
    raw = open(md, encoding='utf-8').read().replace('\r\n', '\n').split('\n')
    L = load_md(md)
    trim = lambda a, b: (lambda xs: xs[next((i for i, x in enumerate(xs) if x.strip()), len(xs)):len(xs) - next((i for i, x in enumerate(reversed(xs)) if x.strip()), 0)])(L[a:b])
    tx, removed = strip_md_block([trim(a, b) for a, b in segments(L)])
    ps = Pairs((tx[i], tx[i + 1] if i + 1 < len(tx) else [PLACEHOLDER]) for i in range(0, len(tx), 2))
    ps.md_removed = removed
    return split_fm(raw)[0], ps


def similar(u, v):
    import difflib
    a, b = squash(u), squash(v)
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


FILE_LABEL = re.compile(r'^#{1,6}\s*「[^」]{1,20}」的 AI 模式回覆\s*$')
FILE_ONLY = '📎 附件：（這一輪只上傳檔案，沒有打字）'


def clean(ps):
    """→ (新 pairs, 留痕 dict)；輪號 1 起（輸入順序）。"""
    out, log, pend = [], {'refused_removed': [], 'prompt_kept': [], 'nudge_merged': [], 'dup_removed': [], 'md_block_removed': []}, None
    for k, (u, a) in enumerate(ps, 1):
        if a and FILE_LABEL.match(a[0]):  # 261208 FileLabelLaw：Google 頁面標籤「「檔案無法使用」的 AI 模式回覆」不是回覆內容
            a = a[1:]
            while a and not a[0].strip():
                a = a[1:]
            if not any(x.strip() for x in u):  # 該輪只上傳檔案沒打字 ⇒ 提問欄寫明，不留空白泡泡
                u = [FILE_ONLY]
            log.setdefault('file_label_removed', []).append(k)
        if is_md_block_request(u):  # MdBlockTurnLaw：整輪（提問＋回覆）不收錄
            log['md_block_removed'].append(k); continue
        if is_refusal(a):
            if is_nudge(u):
                log['refused_removed'].append(k); continue
            if pend and similar(pend[1], u):  # 未獲回答又改寫重問 ⇒ 只留最新措辭
                log.setdefault('reask_merged', []).append([pend[0], k])
            elif pend:
                out.append((pend[1], [PLACEHOLDER])); log['prompt_kept'].append(pend[0])
            pend = (k, u); continue
        if pend and is_nudge(u):
            out.append((pend[1], a)); log['nudge_merged'].append([pend[0], k]); pend = None; continue
        if pend:
            out.append((pend[1], [PLACEHOLDER])); log['prompt_kept'].append(pend[0]); pend = None
        out.append((u, a))
    if pend:
        out.append((pend[1], [PLACEHOLDER])); log['prompt_kept'].append(pend[0])
    seen, ded = set(), []
    for n, (u, a) in enumerate(out):
        key = (squash(u), squash(a))
        if key in seen:  # 未回答的重問（同一提問連問三次）亦只留一份
            log['dup_removed'].append(n + 1); continue
        seen.add(key); ded.append((u, a))
    return ded, {k: v for k, v in log.items() if v}


def fm_put(fm, key, val):
    line = f'{key}: {json.dumps(val, ensure_ascii=False) if not isinstance(val, int) else val}'
    for i, x in enumerate(fm):
        if re.match(rf'^{key}:', x):
            fm[i] = line; return fm
    return fm + [line]


def sync_turn_times(fm, log):
    """只刪整輪（md_block_removed）、無重排 ⇒ turn_times 依原輪號剔除；其他清理輪次重排 ⇒ 整行移除（fetched_at 仍在）。"""
    if not log:
        return fm
    if set(log) != {'md_block_removed'}:
        return [x for x in fm if not re.match(r'^turn_times:', x)]
    drop, out = set(log['md_block_removed']), []
    for x in fm:
        m = re.match(r'^turn_times:\s*(.*)$', x)
        if not m:
            out.append(x); continue
        try:
            tt = json.loads(m.group(1))
        except ValueError:
            continue
        out.append('turn_times: ' + json.dumps([t for j, t in enumerate(tt) if j + 1 not in drop], ensure_ascii=False))
    return out


def render(fm, ps):
    body = '\n\n---\n\n'.join('\n'.join(u) + '\n\n---\n\n' + '\n'.join(a) for u, a in ps)
    return '---\n' + '\n'.join(fm) + '\n---\n' + body + '\n'


def load_merge(srcs):
    """--merge：依參數順序接續多份 → (fm, pairs, 抓取端前置刪的 md-block 輪號)；frontmatter 取第一份、merged_sources 記各網址。"""
    fm, ps, ms, mdr = None, [], [], []
    for f in srcs:
        f_fm, f_ps = pairs_of(f)
        fm = fm if fm is not None else [x for x in f_fm if not re.match(r'^(turns|turn_times|turn_clean):', x)]
        url = next((x.split(':', 1)[1].strip() for x in f_fm if x.startswith('source_url:')), os.path.basename(f))
        ms.append({'url': url, 'rounds': f'{len(ps) + 1}-{len(ps) + len(f_ps)}'})
        mdr += [len(ps) + k for k in f_ps.md_removed]
        ps += f_ps
    return fm_put(fm, 'merged_sources', ms), ps, mdr


def merge_old_log(fm, log):
    """抓取端（run.py）已留的 turn_clean（md_block_removed 等）併入本次留痕，不覆蓋。"""
    old = next((x.split(':', 1)[1].strip() for x in fm if x.startswith('turn_clean:')), '')
    try:
        old = json.loads(old) if old else {}
    except ValueError:
        old = {}
    for k, v in old.items():
        if isinstance(v, list) and isinstance(log.get(k), list):
            log[k] = old[k] + [x for x in log[k] if x not in old[k]]
        else:
            log.setdefault(k, v)
    return fm_put(fm, 'turn_clean', log)


def main(argv):
    dry = '--dry-run' in argv
    args = [a for a in argv if a != '--dry-run']
    merging = args[:1] == ['--merge']
    if merging and len(args) >= 4:
        out_md = args[1]
        fm, ps, pre = load_merge(args[2:])
    elif len(args) == 1 and not args[0].startswith('--'):
        out_md = args[0]
        fm, ps = pairs_of(out_md)
        pre = list(ps.md_removed)
        if not any(re.match(r'^format:\s*aimode-turns', x) for x in fm):
            print('TurnClean：略過（非 aimode-turns 問答 md）'); return 0
    else:
        print(__doc__, file=sys.stderr); return 2
    new, log = clean(ps)
    if pre:  # 兜底前置步驟（strip_md_block）刪掉的 md-block 輪
        log['md_block_removed'] = sorted(set(log.get('md_block_removed', [])) | set(pre))
    if not log and not merging:
        print('TurnClean：0 輪'); return 0
    fm = sync_turn_times(fm_put(fm, 'turns', len(new)), log)  # 先用「本次」留痕判斷 turn_times 同步，再併入抓取端既有 turn_clean
    if log:
        fm = merge_old_log(fm, log)
    print(f'TurnClean：{len(ps)} → {len(new)} 輪 {json.dumps(log, ensure_ascii=False)}' + ('（dry-run）' if dry else ''))
    if not dry:
        open(out_md, 'w', encoding='utf-8').write(render(fm, new))
    return 0


def _selftest():
    assert is_nudge(['繼續']) and is_nudge(['請回覆 不要不回覆']) and is_nudge(['請繼續回答？'])
    assert not is_nudge(['那我母親的命盤呢？']) and not is_nudge(['繼續分析我的流年'])
    assert is_refusal(['我無法協助處理這項要求。']) and is_refusal(['〔AI 回覆未載入〕']) and is_refusal([])
    assert not is_refusal(['## 一、命盤總覽', '我無法保證每個流年都準，但從十神來看……'])
    ps = [(['八字宮位怎麼看？'], ['我無法回答這個問題。']), (['繼續'], ['## 宮位', '年柱看祖上……']),
          (['那子女呢？'], ['時柱看子女。']), (['請回覆 不要不回覆'], ['抱歉，我無法提供這方面的資訊。']),
          (['那子女呢？'], ['時柱看子女。']), (['他的命盤呢？'], ['我無法協助。'])]
    new, log = clean(ps)
    assert new[0] == (['八字宮位怎麼看？'], ['## 宮位', '年柱看祖上……']), new[0]
    assert log == {'refused_removed': [4], 'prompt_kept': [6], 'nudge_merged': [[1, 2]], 'dup_removed': [3]}, log
    assert new[-1] == (['他的命盤呢？'], [PLACEHOLDER]) and len(new) == 3
    re_ask = [(['信義區那間呢？'], ['〔AI 回覆未載入〕']), (['繼續'], ['〔AI 回覆未載入〕']), (['信義區那間呢？'], ['〔AI 回覆未載入〕'])]
    assert clean(re_ask)[0] == [(['信義區那間呢？'], [PLACEHOLDER])], '同一提問重問三次只留一份'
    print('n2p_turnclean._selftest: RefusalTurn／DupTurn 10/10 OK')


if __name__ == '__main__':
    if '--selftest' in sys.argv:
        _selftest(); sys.exit(0)
    rc = main(sys.argv[1:])
    single = [a for a in sys.argv[1:] if not a.startswith('--')]
    if rc == 0 and len(single) == 1 and '--merge' not in sys.argv and '--dry-run' not in sys.argv and os.path.isfile(single[0]):
        import n2p_inlinejoin  # 261208 InlineJoinLaw／TripleQuoteLaw：run.py 抓完存檔只呼叫本檔，順帶接回被拆開的行內詞（aimode-turns 才處理）
        if 'format: aimode-turns' in open(single[0], encoding='utf-8').read(2000):
            n2p_inlinejoin.main([single[0]])
    sys.exit(rc)
