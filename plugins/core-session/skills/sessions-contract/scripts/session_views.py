#!/usr/bin/env python3
"""session_views.py — agent views 腳本（P3；單一檔隔離所有非公開介面）

非公開介面（升版可能失效，故集中於此檔、讀回驗證、失敗降級）：
  * ~/.claude/jobs/{id}/state.json          的 name / nameSource（RenameAdapter）
  * ~/.claude/sessions/{pid}.json           的 startedAt（毫秒整數；OrderAdapter）
  * ~/.claude/jobs/pins.json                job id 陣列＝agent view Pinned 區（ctrl+T 同檔；PinAdapter）
公開介面：claude agents --json --all / claude --bg / claude stop / claude rm

所有會改動外部狀態的子命令預設 dry-run，需 --apply（spawn 為 --run）。
cards 寫入器為行級最小 patch（保留註解與 4 格縮排），不使用 yaml.dump 重寫整檔。
"""

# ---------------------------------------------------------------- 拆分外觀（facade）
# 261111 交辦 365：原 8.5k 行上帝檔逐字拆成 sv_*.py（各模組 ≤ 1000 行）；本檔只負責
#   ① 依原檔順序載入各 sv_* 模組並 re-export 全部頂層名稱（含底線名稱）→ `import session_views as sv; sv.xxx` 不變；
#   ② CLI 入口不變：`python3 session_views.py <子指令>`；
#   ③ monkeypatch 轉送：`sv.foo = x`／mock.patch.object(sv, "foo") 會同步改寫所有持有同一物件的 sv_* 模組，
#      內部呼叫跟著變（等同原單檔語意）。
# 改程式請直接改對應 sv_* 模組（`grep -n "^def foo" sv_*.py` 找位置）；新增公開名稱免改本檔（自動 re-export）。
import os as _sv_os
import sys
import types as _sv_types

sys.path.insert(0, _sv_os.path.dirname(_sv_os.path.abspath(__file__)))

import sv_config  # noqa: E402
import sv_cards_write  # noqa: E402
import sv_modes  # noqa: E402
import sv_identity  # noqa: E402
import sv_order  # noqa: E402
import sv_pins  # noqa: E402
import sv_notify_state  # noqa: E402
import sv_notify_plan  # noqa: E402
import sv_notify_run  # noqa: E402
import sv_host_bell  # noqa: E402
import sv_busy  # noqa: E402
import sv_relay  # noqa: E402
import sv_pointer  # noqa: E402
import sv_autodecide  # noqa: E402
import sv_develop  # noqa: E402
import sv_develop_close  # noqa: E402
import sv_discuss  # noqa: E402
import sv_plain  # noqa: E402
import sv_cli  # noqa: E402
import sv_intake  # noqa: E402

_SV_PARTS = (sv_config, sv_cards_write, sv_modes, sv_identity, sv_order, sv_pins, sv_notify_state, sv_notify_plan, sv_host_bell,
    sv_notify_run, sv_busy, sv_relay, sv_pointer, sv_autodecide, sv_develop, sv_develop_close, sv_discuss, sv_plain, sv_cli, sv_intake)

for _sv_m in _SV_PARTS:
    for _sv_k, _sv_v in vars(_sv_m).items():
        if not (_sv_k.startswith("__") and _sv_k.endswith("__")):
            globals()[_sv_k] = _sv_v
del _sv_m, _sv_k, _sv_v
_SV_MISSING = object()


class _SessionViewsFacade(_sv_types.ModuleType):
    """setattr／delattr 轉送：凡 sv_* 模組持有同名且同一物件者一併改寫（單檔時代 patch 一處即全域生效）。"""

    def __setattr__(self, name, value):
        old = self.__dict__.get(name, _SV_MISSING)
        super().__setattr__(name, value)
        if old is not _SV_MISSING:
            for m in _SV_PARTS:
                if m.__dict__.get(name, _SV_MISSING) is old:
                    setattr(m, name, value)

    def __delattr__(self, name):
        old = self.__dict__.get(name, _SV_MISSING)
        super().__delattr__(name)
        if old is not _SV_MISSING:
            for m in _SV_PARTS:
                if m.__dict__.get(name, _SV_MISSING) is old:
                    delattr(m, name)


_sv_self = sys.modules.get(__name__)   # spec_from_file_location 未登記 sys.modules（h7 hub_alias）→ 免轉送，照常可用
if _sv_self is not None and vars(_sv_self) is globals():
    _sv_self.__class__ = _SessionViewsFacade
del _sv_self


if __name__ == "__main__":
    import host_seat
    host_seat.adopt()   # 本窗是 Codex／agy → 用它自己的對話編號
    sys.exit(main())
