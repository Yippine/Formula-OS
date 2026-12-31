#!/usr/bin/env python3
"""261207 AttachMissLaw：Google 分享頁「附件被移除」提示的偵測（n2p_attach／n2p_build 共用 SSOT）。
兩種格式：
  舊格式：單行「檔案無法使用…」／「上傳的檔案…已移除」。
  新格式：兩行一對 ——「{檔名}」＋「無法使用檔案」（檔名取自前一行）。
第三種：ATTACH_ONLY 佔位單行（空提問輪）。
提供：MISS（舊單行正則）、miss_len（build 顯示層用：自第 i 行起吃幾行）、miss_items（attach 用：逐項 idx＋檔名）。"""
import re

MISS = re.compile(r'^(檔案無法使用|上傳的檔案.{0,20}已移除)')
NEW_NOTICE = re.compile(r'^無法使用檔案\s*$')
ATTACH_ONLY = '〔提問僅含附件，未擷取〕'  # 261207：note-from-google-ai 在使用者只傳附件沒打字的輪寫入的佔位（視同移除提示）


def miss_len(texts, i):
    """texts[i:] 開頭若是移除提示，回傳佔幾行（0＝不是）：舊單行＝1；新格式「檔名＋無法使用檔案」＝2；孤立的「無法使用檔案」＝1。"""
    s = texts[i].strip()
    if not s:
        return 0
    if MISS.match(s) or NEW_NOTICE.match(s) or s == ATTACH_ONLY:
        return 1
    if i + 1 < len(texts) and NEW_NOTICE.match(texts[i + 1].strip()):
        return 2
    return 0


def miss_items(L, a, b):
    """[a, b) 內逐項移除提示 → [{'idx': [行號…], 'name': 檔名或 ''}]（依出現序）；新格式 idx＝[檔名行, 提示行]。"""
    items, used = [], set()
    for j in range(a, b):
        s = L[j].strip()
        if j in used:
            continue
        if MISS.match(s) or s == ATTACH_ONLY:
            items.append({'idx': [j], 'name': ''}); used.add(j)
        elif NEW_NOTICE.match(s):
            p = j - 1
            if p >= a and p not in used and L[p].strip() and not MISS.match(L[p].strip()) and not NEW_NOTICE.match(L[p].strip()):
                items.append({'idx': [p, j], 'name': L[p].strip()}); used.update((p, j))
            else:
                items.append({'idx': [j], 'name': ''}); used.add(j)
    items.sort(key=lambda x: x['idx'][0])
    return items
