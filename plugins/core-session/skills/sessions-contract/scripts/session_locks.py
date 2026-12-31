"""SESSION.md 讀改寫共用鎖。"""
import contextlib
from pathlib import Path

DEVELOP_CLAIM_LOCK = ".develop-claim.lock"


@contextlib.contextmanager
def session_lock(directory, apply=True):
    """整卡鎖序固定為開發座位、取號、薄殼。"""
    from sv_turn_store import _card_lock
    from sv_relay import TURN_LOCK_NAME
    d = Path(directory)
    if apply:
        with _card_lock(d / DEVELOP_CLAIM_LOCK), _card_lock(d / TURN_LOCK_NAME):
            yield
    else:
        yield
