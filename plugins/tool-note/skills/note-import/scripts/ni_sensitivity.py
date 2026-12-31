#!/usr/bin/env python3
"""ni_dispatch 的 NoAiPaths 敏感（零 AI）輔助：判定、--vlm 剝除、閘門、frontmatter 標記。
SSOT 判定＝notes-contract/scripts/sensitivity.py（呼叫端須先把其目錄放進 sys.path）。"""
import sys

import sensitivity  # NoAiPaths 敏感路徑判定（notes-contract SSOT）


def no_ai(path):
    """NoAiPaths：-> (bool, reason)。"""
    return sensitivity.is_no_ai(path)


def strip_vlm(opts):
    """敏感檔：移除呼叫端 --vlm／--vlm-url／--vlm-cache（連同值），改強制 --vlm none。"""
    out, i = [], 0
    while i < len(opts):
        if opts[i] in ("--vlm", "--vlm-url", "--vlm-cache") and i + 1 < len(opts):
            i += 2
        else:
            out.append(opts[i]); i += 1
    return out + ["--vlm", "none"]


def tag(src, d):
    """src 敏感 ⇒ d 加 sensitivity: no-ai（回新 dict）；否則原樣。"""
    return {**d, "sensitivity": "no-ai"} if no_ai(src)[0] else d


def gate(src, mode, tr, fm, pdf_opts, with_fm):
    """transcribe 前置閘：-> (rc|None, sens, fm, pdf_opts, with_fm)；rc 非 None ⇒ 呼叫端直接回傳。"""
    sens, why = no_ai(src)
    if not sens:
        return None, False, fm, pdf_opts, with_fm
    if mode == "ai":
        print(f"NO-AI: 敏感：零 AI〔{why}〕——禁 {tr} --twin（AI 看圖／OCR）；改用 --media-twin 只登記孿生，或使用者自行處理", file=sys.stderr)
        return 4, True, fm, pdf_opts, with_fm
    sys.stderr.write(f"敏感：零 AI〔{why}〕：VisionPass 關閉、VLM 關閉、md 寫 sensitivity: no-ai\n")
    return None, True, {**fm, "sensitivity": "no-ai"}, strip_vlm(pdf_opts or []), True


def check_suffix(path):
    """--check 輸出尾註。"""
    sens, why = no_ai(path)
    return f"  〔敏感：零 AI；{why}〕" if sens else ""
