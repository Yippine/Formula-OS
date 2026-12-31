#!/usr/bin/env python3
"""ledger_schema — JSON Schema 2020-12 驗證（jsonschema 有則用；無則最小子集，FOS 不新增硬依賴）。

$$\\text{validate}(x,s)\\to[\\text{錯誤字串}]\\;（\\text{空＝通過}）；\\;\\text{fallback}=\\{type,enum,const,required,properties,additionalProperties,items,\\text{長度},\\text{範圍},pattern\\}$$
"""
import json
import re
from pathlib import Path

_TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list,
          "null": type(None)}


def _type_ok(v, t):
    for x in (t if isinstance(t, list) else [t]):
        if x in ("integer", "number") and isinstance(v, bool):
            continue
        if isinstance(v, _TYPES.get(x, object)):
            return True
    return False


def _scalar(v, s, path, errs):
    if "enum" in s and v not in s["enum"]:
        errs.append("%s: 不在 %s" % (path or "$", s["enum"]))
    if "const" in s and v != s["const"]:
        errs.append("%s: 應為 %r" % (path or "$", s["const"]))


def _string(v, s, path, errs):
    if "maxLength" in s and len(v) > s["maxLength"]:
        errs.append("%s: 超過 %d 字" % (path, s["maxLength"]))
    if "minLength" in s and len(v) < s["minLength"]:
        errs.append("%s: 少於 %d 字" % (path, s["minLength"]))
    if "pattern" in s and not re.search(s["pattern"], v):
        errs.append("%s: 不符 %s" % (path, s["pattern"]))


def _number(v, s, path, errs):
    if "minimum" in s and v < s["minimum"]:
        errs.append("%s: 小於 %s" % (path, s["minimum"]))
    if "maximum" in s and v > s["maximum"]:
        errs.append("%s: 大於 %s" % (path, s["maximum"]))


def _array(v, s, path, errs):
    if "maxItems" in s and len(v) > s["maxItems"]:
        errs.append("%s: 超過 %d 項" % (path, s["maxItems"]))
    if "minItems" in s and len(v) < s["minItems"]:
        errs.append("%s: 少於 %d 項" % (path, s["minItems"]))
    for i, x in enumerate(v):
        _mini(x, s.get("items"), "%s[%d]" % (path, i), errs)


def _object(v, s, path, errs):
    for k in s.get("required", []):
        if k not in v:
            errs.append("%s: 缺必填 %s" % (path or "$", k))
    props = s.get("properties", {})
    for k, x in v.items():
        if k in props:
            _mini(x, props[k], "%s.%s" % (path, k) if path else k, errs)
        elif s.get("additionalProperties") is False:
            errs.append("%s: 不允許的欄位 %s" % (path or "$", k))


def _mini(v, s, path, errs):
    if not isinstance(s, dict):
        return
    if "type" in s and not _type_ok(v, s["type"]):
        errs.append("%s: 型別應為 %s" % (path or "$", s["type"]))
        return
    _scalar(v, s, path, errs)
    if isinstance(v, str):
        _string(v, s, path, errs)
    elif isinstance(v, (int, float)) and not isinstance(v, bool):
        _number(v, s, path, errs)
    elif isinstance(v, list):
        _array(v, s, path, errs)
    elif isinstance(v, dict):
        _object(v, s, path, errs)


def validate(instance, schema):
    """回傳錯誤字串列（空＝通過）。"""
    try:
        import jsonschema
    except ImportError:
        errs = []
        _mini(instance, schema, "", errs)
        return errs
    v = jsonschema.Draft202012Validator(schema)
    return ["%s: %s" % (".".join(str(x) for x in e.path) or "$", e.message)
            for e in sorted(v.iter_errors(instance), key=lambda e: list(e.path))]


def schema_errors(schema):
    """schema 本身是否合法（型別 fields 寫錯時擋建）。"""
    try:
        import jsonschema
        jsonschema.Draft202012Validator.check_schema(schema)
    except ImportError:
        return [] if isinstance(schema, dict) else ["fields 必須是物件"]
    except Exception as e:  # jsonschema.SchemaError
        return [str(getattr(e, "message", e))]
    return []


def meta_schema_at(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
