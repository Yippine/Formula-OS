#!/usr/bin/env python3
"""261126 AttachNameLaw（自 n2p_attach 拆出以守 size 棘輪）：附件移除輪只要檔名。
NAME_LINE＝只標檔名的附件行格式（--name／--merge 非文字非圖檔／verbatim 區塊標頭同格式）；
record_name＝frontmatter attach_names {輪: 檔名 | [檔名…]} 合併寫回（相容手改的 YAML 流式寫法 {2: "x.pdf"}；
261207：一輪多附件（新格式兩行提示）值為清單；單檔仍寫字串以相容舊資料）。"""
import json, re

NAME_LINE = '📎 附件：{}'


def _parse(v):
    try:
        return json.loads(v)
    except ValueError:
        try:
            import yaml
            return yaml.safe_load(v)
        except Exception:  # 無 PyYAML：退而解析最小流式寫法 {2: "x.pdf", 3: 'y'}
            m = re.fullmatch(r'\{(.*)\}', v.strip())
            if not m:
                return None
            return {k.strip(): n.strip().strip('"\'') for k, n in (kv.split(':', 1) for kv in m.group(1).split(',') if ':' in kv)}


def record_name(fm, k, name):
    """name：str（單檔，字串格式）或 list[str]（一輪多附件）。"""
    i = next((j for j, x in enumerate(fm) if re.match(r'^attach_names:', x)), None)
    old = _parse(fm[i].split(':', 1)[1].strip()) if i is not None else None
    names = {str(a): b for a, b in old.items()} if isinstance(old, dict) else {}
    names[str(k)] = name
    line = 'attach_names: ' + json.dumps(dict(sorted(names.items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0)), ensure_ascii=False)
    if i is None: fm.append(line)
    else: fm[i] = line
