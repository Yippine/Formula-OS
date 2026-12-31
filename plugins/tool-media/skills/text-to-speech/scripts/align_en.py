#!/usr/bin/env python3
"""align_en.py — 詞級對時（英文詞級、中文逐字；261125 起中文也補）一鍵腳本（faster-whisper turbo CPU int8），補 preset:／重生段缺的詞級時間。
用法：python3 ${CLAUDE_SKILL_DIR}/scripts/align_en.py <voice_dir> [--only 3,5,9 | --all]
  預設只處理 words 為空的英文段（--resume 沿用段的 words 不動）；--all 全部重對；--only 指定段號。
  結果寫回各段 seg_NNN.words.json（原始段檔時間，之後 --resume 沿用）並重建 word-timeline.json。
  直譯器：目前直譯器缺 faster_whisper 時自動改用 wc-tts venv（ALIGN_PYTHON／KOKORO_PYTHON／~/.cache/venvs/wc-tts）。
  tts_segments.py 結尾預設自動呼叫本腳本（--align off 關閉），一般不必手動跑。"""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tts_align as A  # noqa: E402


def _reexec_if_needed():
    try:
        import faster_whisper  # noqa: F401
        return
    except ImportError:
        pass
    if os.environ.get("ALIGN_REEXEC"):
        raise SystemExit("找不到 faster_whisper：請用 wc-tts venv 直譯器（ALIGN_PYTHON=…）執行")
    from tts_engines import find_kokoro_python
    py = os.environ.get("ALIGN_PYTHON") or find_kokoro_python(None)
    os.execve(py, [py, str(Path(__file__).resolve()), *sys.argv[1:]], dict(os.environ, ALIGN_REEXEC="1"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("voice_dir", type=Path)
    ap.add_argument("--only", help="逗號分隔段號")
    ap.add_argument("--all", action="store_true", help="全部英文段重對")
    a = ap.parse_args(argv)
    out = a.voice_dir
    tl = [s for s in A.load_timeline(out) if s.get("kind") == "speech"]
    if a.only:
        want = {int(x) for x in a.only.split(",") if x.strip()}
    elif a.all:
        want = {s["index"] for s in tl if A.has_words(s["text"])}
    else:
        want = set(A.missing_indices(out))
    todo = [s for s in tl if s["index"] in want]
    if todo:
        _reexec_if_needed()
        from faster_whisper import WhisperModel
        m = WhisperModel("mobiuslabsgmbh/faster-whisper-large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=8)
        for s in todo:
            segs, _ = m.transcribe(str(out / s["file"]), language=A.lang_of(s["text"]), word_timestamps=True, beam_size=5, vad_filter=False,
                                  initial_prompt=s["text"][:200] if A.lang_of(s["text"]) == "zh" else None)
            ws = [(w.word, w.start, w.end) for sg in segs for w in sg.words]
            head = s.get("trim_head_sec", 0.0)
            words = A.align_tokens(s["text"], ws, s["duration_sec"] + head, head)
            (out / f"seg_{s['index']:03d}.words.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
            print(s["index"], len(words), len(ws), flush=True)
    n = A.rebuild_word_timeline(out)
    print(f"ALIGN_DONE {len(todo)} 段補齊；word-timeline.json {n} words")
    return 0


def _resgate_main(fn, *a):
    """ResourceAdmissionLaw：重運算入口取全機資源租約（紅燈排隊、黃燈降併發；已在租約內則直通）。"""
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from resgate_client import lease
    with lease("audio", mem="4G", cpu=2):
        return fn(*a)


if __name__ == "__main__":
    sys.exit(_resgate_main(main))
