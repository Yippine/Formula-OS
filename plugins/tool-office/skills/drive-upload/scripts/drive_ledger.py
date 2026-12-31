"""Drive 上傳帳本的鎖與三方合併。呼叫端可在鎖外做雲端操作。"""
import copy
import fcntl
import json


_MISSING = object()


class Ledger(dict):
    def __init__(self, data):
        super().__init__(data)
        self.base = copy.deepcopy(data)


def load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data.setdefault("reminded", {})
    data.setdefault("uploaded", {})
    return Ledger(data)


def _upload_identity(row):
    return row.get("file_id"), row.get("sha256")


def _merge(base, edited, latest, uploaded=False):
    result = dict(latest)
    for key in dict.fromkeys([*base, *edited]):
        before, after, current = (row.get(key, _MISSING) for row in (base, edited, latest))
        if before == after:
            continue
        if after is _MISSING:
            if current == before:
                result.pop(key, None)
            continue
        if current is _MISSING and before is not _MISSING:
            continue   # 另一行程已刪除這筆
        if isinstance(after, dict) and isinstance(current, dict) and (before is _MISSING or isinstance(before, dict)):
            if uploaded and before is not _MISSING:
                if _upload_identity(after) != _upload_identity(before):
                    result[key] = after   # 換檔時不帶舊檔的收回欄位
                    continue
                if _upload_identity(current) != _upload_identity(before):
                    continue   # 收回／改名紀錄只屬於原來的檔
            result[key] = _merge({} if before is _MISSING else before, after, current, uploaded=key == "uploaded")
        else:
            result[key] = after
    return result


def save(path, ledger):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".json.lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        latest = load(path)
        merged = _merge(getattr(ledger, "base", {}), ledger, latest)
        if merged != latest or not path.is_file():
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            tmp.replace(path)
        if isinstance(ledger, Ledger):
            ledger.base = copy.deepcopy(dict(ledger))
