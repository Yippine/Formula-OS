"""ledger_envelope.py — decision_ledger 拆分模組：帳本信封（EnvelopeLaw，ledgers-contract ledger-record@1）。

定義：自動裁決帳（autodecide／autodecide-log）每列＝信封 {id, ts, sv, op, by, ref, v}，業務欄位收進 v。
規則：寫端一律經 envelope()；讀端一律經 ndjson_rows()／unwrap()，舊扁平列原樣回傳（雙相容，舊列由帳本卡封存）；id＝ULID（時間有序）。
架構：被呼叫＝decision_ledger.py（re-export envelope／unwrap／ndjson_rows）、sv_autodecide.py（經 decision_ledger）；無外部相依；test=test_autodecide_p3.py
流程：業務列 → envelope(payload, script) → 追加寫 ndjson；讀檔 → ndjson_rows → unwrap 回業務列（ts 回填）。
"""
import json
import os
import time
from datetime import datetime
from pathlib import Path

_B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _ulid():
    n = (int(time.time() * 1000) << 80) | int.from_bytes(os.urandom(10), "big")
    return "".join(_B32[(n >> (5 * i)) & 31] for i in range(25, -1, -1))


def envelope(payload, script):
    """業務欄位收進 v，信封補 id／ts／sv／op／by／ref。"""
    payload = dict(payload)
    ts = payload.pop("ts", None) or datetime.now().astimezone().isoformat(timespec="seconds")
    by = "mech:" + script
    return {"id": _ulid(), "ts": ts, "sv": 1, "op": "add", "by": by, "ref": by, "v": payload}


def unwrap(rec):
    """信封列 → 業務列（ts 回填）；舊扁平列原樣。"""
    if isinstance(rec.get("v"), dict) and "sv" in rec:
        out = dict(rec["v"])
        out.setdefault("ts", rec.get("ts"))
        return out
    return rec


def ndjson_rows(p):
    p = Path(p)
    if not p.exists():
        return []
    return [unwrap(json.loads(ln)) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]
