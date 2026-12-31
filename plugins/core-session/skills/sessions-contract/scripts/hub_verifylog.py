"""VerifyLogOut（261111 人格卡轉交 372）：
子卡／中心 T1 裡只報「測試幾項通過、本輪 commit hash、發佈版本／發佈被擋（不需要你動作）」的流水帳 Q／S 單位，所有中心卷軸一律不列；
只藏不刪，展開看得到；每次全量重排對既有單位重判＝回溯。

判準（寧可少藏）：
① 單位為 Q／S，ai 原檔同編號行「→」前標題（或 plain 同編號標題）只由驗證／測試／提交／commit／發佈／發布／版本／收尾 這類詞組成；
② 標題不含功能題目詞（規則、機制、設計、修正、bug、卷軸、為什麼、怎麼、哪、根因）；
③ 單位本文沒有要你動手的事（⊢ 待裁／待批／推翻／你、要你決定／要你做、請你、需要你…；「不需要你／不用你」不算）、也沒有真的失敗
   （「N 失敗／failed」N>0 且不是「既有／拆分前就有」）。
「發佈被擋，等他窗提交後補發，不需要你動作」仍算流水帳——使用者點名的 062 Q7 正是這種（人格卡交辦原寫「被擋仍上卷軸」，依原話樣本收窄為「要你動手才上」）。
"""
import re
from pathlib import Path

VERIFY_TAG = "驗證流水帳"
_WORD = r"(?:驗證|測試|提交|commit|Commit|發佈|發布|版本|收尾|本輪|結果|FOS|KC|與|和|、|／|/|＋|\+|\s)"
VERIFY_TITLE_RE = re.compile(r"^" + _WORD + r"*(?:驗證|測試|提交|commit|Commit|發佈|發布)" + _WORD + r"*$")
VERIFY_EXEMPT_RE = re.compile(r"規則|機制|設計|修正|bug|Bug|卷軸|為什麼|怎麼|哪|根因")
ASK_RE = re.compile(r"⊢\s*(?:待裁|待批|推翻|裁決)|⚖️?\s*裁決\s*[：:]|⊢\s*你\s*[:：]\s*(?!無\s*$)\S|要你決定|要你做|請你|(?<![不無])(?:需要|要)你(?:動手|處理|確認|回|執行|手動)")
FAIL_RE = re.compile(r"([1-9]\d*)\s*(?:項|個)?\s*(?:失敗|failed|FAILED|fail)")
FAIL_OLD_RE = re.compile(r"既有|拆分前|原本就|先前就|舊的")
ITEM_OK_RE = re.compile(r"^(?:[QN]\d*|S)$")   # 類別字母標題（261114）：N＝通知顯示字母


def _real_fail(text):
    """有 N>0 的失敗且同句沒說是既有失敗 → True。"""
    for m in FAIL_RE.finditer(text):
        seg = text[max(0, m.start() - 20): m.end() + 30]
        if not FAIL_OLD_RE.search(seg):
            return True
    return False


def is_verify_title(title):
    t = (title or "").strip().strip("：:").strip()
    return bool(t) and len(t) <= 16 and bool(VERIFY_TITLE_RE.match(t)) and not VERIFY_EXEMPT_RE.search(t)


def verify_unit(e, ledger_dir):
    """VerifyLogOut 判定 → True＝純驗證／commit／發佈流水帳單位（不上任何中心卷軸）。判不出 → False（寧顯示勿誤藏）。"""
    item = str(e.get("item") or "")
    if e.get("group") == "待批" or not ITEM_OK_RE.match(item):
        return False
    import hub_handoff as hh
    import hub_seen as hs
    hit, texts = False, []
    f = hs._turn_ai_file(e, ledger_dir)
    if f is not None:
        got = hh._ai_line(f, item)
        if got:
            hit = is_verify_title(got[0])
            texts.append(got[1])
    try:
        pb = hh._plain_block(e, ledger_dir)
    except Exception:  # noqa: BLE001
        pb = None
    if pb:   # 卷軸上畫的是 plain 塊：以它的標題為準（回報副本的 ai 檔編號可能與 plain 不同，例 1365 Q3）
        hit = is_verify_title(pb[0]) if pb[0] else hit
        texts = [pb[1]]
    if not hit or not texts:
        return False
    body = "\n".join(texts)
    return not (ASK_RE.search(body) or _real_fail(body))
