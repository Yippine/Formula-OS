#!/usr/bin/env python3
"""製作用量與費用（CostLaw，261209 writer 249／253）：Claude Code 對話紀錄 jsonl → 去重 tokens＋分類計價。

同一次 API 回應在紀錄裡會依內容區塊拆成多行、每行帶同一份 usage；逐行加總會多算 2.5–4 倍。
去重鍵＝(message.id, requestId)，同鍵取最後一行。費用＝五類 tokens 各乘單價（每百萬）再相加：
非快取輸入、快取讀、快取寫 5 分鐘、快取寫 1 小時、輸出（含思考）。顯示 tokens＝四類合計（與用量頁同口徑），
與費用不必成比例（費用主要來自輸出與快取寫，tokens 主要是便宜的快取讀）。

口徑：一部片＝它的製作子代理紀錄（subagents/agent-*.jsonl）；主窗調度另算、不併入。
用法：yt_usage_cost.py FILE.jsonl [...] [--prices prices.json] [--label]
"""
import argparse
import datetime as dt
import json
import sys

# 每百萬 tokens 美元；只列已核對牌價的模型，其他模型用 --prices 補（未知模型直接報錯，不猜價）
PRICES = {
    'claude-fable-5-2': {'input': 8.0, 'cache_read': 0.20, 'cache_write_5m': 10.0, 'cache_write_1h': 16.0, 'output': 40.0},
}
KINDS = ('input', 'cache_read', 'cache_write_5m', 'cache_write_1h', 'output')


def _usage_row(us):
    cc = us.get('cache_creation') or {}
    w1h = cc.get('ephemeral_1h_input_tokens', 0) or 0
    w_all = us.get('cache_creation_input_tokens', 0) or 0
    return {'input': us.get('input_tokens', 0) or 0, 'cache_read': us.get('cache_read_input_tokens', 0) or 0,
            'cache_write_5m': max(w_all - w1h, 0), 'cache_write_1h': w1h, 'output': us.get('output_tokens', 0) or 0}


def collect(paths):
    """回傳 {(id, requestId): (model, row)} 與時間戳清單、原始 usage 行數。"""
    per, ts, lines = {}, [], 0
    for p in paths:
        with open(p, encoding='utf-8') as fh:
            for raw in fh:
                try:
                    x = json.loads(raw)
                except ValueError:
                    continue
                if x.get('timestamp'):
                    ts.append(x['timestamp'])
                if x.get('type') != 'assistant':
                    continue
                m = x.get('message') or {}
                us = m.get('usage')
                if not us:
                    continue
                lines += 1
                per[(m.get('id'), x.get('requestId'))] = (m.get('model'), _usage_row(us))
    return per, ts, lines


def summarize(paths, prices=None):
    table = dict(PRICES, **(prices or {}))
    per, ts, lines = collect(paths)
    tok = dict.fromkeys(KINDS, 0)
    usd_parts = dict.fromkeys(KINDS, 0.0)
    models = {}
    for model, row in per.values():
        if model not in table:
            raise SystemExit(f'unknown model price: {model}（用 --prices 補單價，不猜）')
        models[model] = models.get(model, 0) + 1
        for k in KINDS:
            tok[k] += row[k]
            usd_parts[k] += row[k] * table[model][k] / 1e6
    out = {'tokens': tok, 'total': sum(tok.values()), 'usd': round(sum(usd_parts.values()), 2),
           'usd_parts': {k: round(v, 4) for k, v in usd_parts.items()},
           'calls': len(per), 'usage_lines': lines, 'models': models}
    if ts:
        t0, t1 = (dt.datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone() for s in (min(ts), max(ts)))
        out.update(start=t0.isoformat(timespec='minutes'), end=t1.isoformat(timespec='minutes'),
                   mins=round((t1 - t0).total_seconds() / 60))
    return out


def labels(s):
    """直版畫面與說明欄用字（與 video-shorts-frame-template bottom_rows 同格式）。"""
    m = s['total'] / 1e6
    usd = round(s['usd'])
    return {'tokens_en': f'TOKENS ≈ {m:.1f}M', 'tokens_zh': f'約 {round(m * 100):,} 萬 tokens',
            'cost_en': f'COST ≈ US${usd}', 'cost_zh': f'估算費用約 US${usd}', 'desc_tokens': f'{m:.1f}M tokens'}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('files', nargs='+')
    ap.add_argument('--prices', help='JSON：{model: {input, cache_read, cache_write_5m, cache_write_1h, output}}')
    ap.add_argument('--label', action='store_true', help='附畫面／說明欄用字')
    a = ap.parse_args(argv)
    s = summarize(a.files, json.load(open(a.prices)) if a.prices else None)
    if a.label:
        s['labels'] = labels(s)
    json.dump(s, sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == '__main__':
    main()
