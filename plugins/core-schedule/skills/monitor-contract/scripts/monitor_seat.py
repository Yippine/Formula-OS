"""監看登記的座位鎖與署名（monitor.py 專用）。

定義：die＝印原因後退出碼 2；card_lock＝同卡跨窗互斥；sign_changed＝替有變動的登記蓋寫入者；SaveAndExit＝拒絕操作但結局要存檔。
規則：鎖序固定＝卡鎖在外、登記簿鎖（monitor.Reg）在內；署名認不出宿主就清空，不擋登記。
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from monitor_ident import _bare
from monitor_paths import _xpkg_dirs


def die(why: str) -> None:
    print(json.dumps({"result": "錯誤", "why": why}, ensure_ascii=False))
    sys.exit(2)


class SaveAndExit(SystemExit):
    """拒絕本次操作，但已判定的結局（例：監看已交棒）仍要存檔。"""


def die_saving(why: str) -> None:
    try:
        die(why)
    except SystemExit as e:
        raise SaveAndExit(e.code) from None


CARD_LOCK_S = float(os.environ.get("MONITOR_CARD_LOCK_S") or 90)   # 持鎖者最久在跑一次終止條件（上限 60 秒）


@contextmanager
def card_lock(state_dir: Path, acs: str | None):
    """同卡跨窗互斥：先查別窗有沒有在看、再登記，兩步之間不可插隊。等太久就報錯，不無限等。"""
    if not acs:
        yield
        return
    state_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(_bare(acs).encode()).hexdigest()[:16]
    with open(state_dir / f".card-{key}.lock", "w") as f:
        deadline = time.monotonic() + CARD_LOCK_S
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    die(f"{acs} 的監看正由別窗登記中，等了 {CARD_LOCK_S:g} 秒仍沒放開；稍後再試")
                time.sleep(0.05)
        yield


def writer_fields() -> dict:
    """哪一家工具的哪個對話寫的（ai-core-contract/entity_fm）；認不出 → {}，不擋登記。"""
    try:
        for d in _xpkg_dirs("ai-core-contract", Path(__file__).resolve().parents[3]):
            f = d / "scripts" / "entity_fm.py"
            if f.is_file():
                import importlib.util as ilu
                spec = ilu.spec_from_file_location("entity_fm", str(f))
                mod = ilu.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod.writer_fields()
    except Exception:  # noqa: BLE001 — 署名是附加資訊
        pass
    return {}


def sign_changed(data: dict, before: dict) -> None:
    """只替有變動的那幾筆蓋上這次的寫入者；認不出宿主就清掉上一位的署名。"""
    sign = writer_fields()
    for name, e in data.items():
        if isinstance(e, dict) and e != before.get(name):
            for k in ("writer_host", "writer_session"):
                e.pop(k, None)
            e.update(sign)
