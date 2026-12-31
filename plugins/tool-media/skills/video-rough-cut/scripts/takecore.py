#!/usr/bin/env python3
"""TakeCore：重唸（retake）偵測共用核心（i35，規格 i27 r01 §4 + i23 r01）。

歸屬 video-rough-cut（較上游站）；video-subtitle/dub_map.py 與本 skill 的 reshoot.py 皆呼叫此檔。
純函式、無 I/O、只依賴 rapidfuzz；語言差異（en/zh）一律以 norm 函式參數注入，核心不寫死。

鏈：ASR 段 -> ghost_filter -> cluster_segs（相似度 ⊕ DUR_EXCESS 時間軸訊號）-> choose_take
    （預設末 take，護欄改選對稿最佳）-> energy_veto（切點須落在靜音內，否則否決）。

九條教訓中本檔承載：
  ④ 文字軸 dedup 天生盲（Whisper 會把重唸抑制成單段）-> duration_excess 時間軸訊號、cluster_segs(time_signal=True)
  ⑨ 切點能量否決 -> energy_veto / snap_to_silence / veto_cuts（word-ts 邊界會漂 ±500ms，能量域靜音才是切點權威）
其餘（SilenceLattice、claim-shift 等）屬 dub_map 專用，不上提。
"""
import re
import statistics

from rapidfuzz import fuzz

CLUSTER_TH = 0.70         # 相鄰段 ratio >= 此值視為同一重唸簇（傳遞式）
PARTIAL_TH = 85           # time_signal 啟用時：partial_ratio >= 此值且有藏語音嫌疑也入簇
GHOST_SPAN = 0.15         # 幻覺鬼段：span 小於此秒數直接棄
GHOST_DUP_SPAN = 0.2      # 與前一存活段同文且 span 小於此 -> 鬼段
LAST_TAKE_LEN_GUARD = 0.6  # 末 take norm 長度 < 簇中位長 * 此比例 -> 改選對稿最佳
DUR_EXCESS = 2.0          # span / 期望時長 >= 此倍數 = 單元含未轉錄語音
WORD_SEC = 0.32           # 期望時長：每詞秒數（en）
ZH_CHAR_SEC = 0.25        # 期望時長：每字秒數（zh）
UNIT_PAD = 0.8            # 期望時長：單元固定開銷
VETO_TOL = 0.05           # 能量否決：切點可落在靜音區邊界外的容差（秒）


def norm_en(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def norm_zh(s):
    """只清標點空白，保留 CJK（en 版 `[^a-z0-9 ]` 會把中文全清空）。"""
    return re.sub(r"[\s，。,.！!？?、「」『』：:；;（）()]+", "", s.lower())


def sim(a, b, norm=norm_en):
    """兩文字相似度 0-1（norm 後 fuzz.ratio）。"""
    return fuzz.ratio(norm(a), norm(b)) / 100.0


def ghost_filter(segs, norm=norm_en):
    """幻覺鬼段過濾：span < GHOST_SPAN，或與前一存活段同文且 span < GHOST_DUP_SPAN -> 棄。
    segs=[(start,end,text)]；回傳 (存活段, 棄段數)。"""
    survivors, ghosts = [], 0
    for s in segs:
        a, b, t = s
        span = b - a
        if span < GHOST_SPAN:
            ghosts += 1
            continue
        if survivors and span < GHOST_DUP_SPAN and norm(t) == norm(survivors[-1][2]):
            ghosts += 1
            continue
        survivors.append(s)
    return survivors, ghosts


def expected_dur(text, norm=norm_en, lang="en"):
    """期望時長粗估：en=詞數×WORD_SEC，zh=字數×ZH_CHAR_SEC，再加 UNIT_PAD。"""
    n = norm(text)
    body = (ZH_CHAR_SEC * max(1, len(n))) if lang == "zh" else (WORD_SEC * max(1, len(n.split())))
    return body + UNIT_PAD


def duration_excess(unit, norm=norm_en, lang="en"):
    """unit=(lo,hi,text) -> span / 期望時長。>= DUR_EXCESS 即藏語音嫌疑（時間軸訊號，補文字軸盲點）。"""
    return (unit[1] - unit[0]) / expected_dur(unit[2], norm, lang)


def hidden_speech(unit, norm=norm_en, lang="en", th=DUR_EXCESS):
    return duration_excess(unit, norm, lang) >= th


def cluster_segs(segs, norm=norm_en, th=CLUSTER_TH, time_signal=False, lang="en"):
    """重唸簇聚類：相鄰段與簇尾 ratio >= th*100 入簇（傳遞式）。
    time_signal=True（教訓④）：文字相似度不足時，若 partial_ratio >= PARTIAL_TH 且簇尾或本段
    有 DUR_EXCESS 嫌疑（Whisper 把重唸抑制成單段），仍視為同簇。預設關閉以保向下相容。"""
    if not segs:
        return []
    clusters = [[segs[0]]]
    for s in segs[1:]:
        tail = clusters[-1][-1]
        a, b = norm(tail[2]), norm(s[2])
        join = fuzz.ratio(a, b) >= th * 100
        if (not join and time_signal and fuzz.partial_ratio(a, b) >= PARTIAL_TH
                and (hidden_speech(tail, norm, lang) or hidden_speech(s, norm, lang))):
            join = True
        if join:
            clusters[-1].append(s)
        else:
            clusters.append([s])
    return clusters


def choose_take(cluster, best_sim=None, norm=norm_en):
    """簇內選 take：預設最後一次（"last"）；末 take norm 長度 < 簇中位長 * LAST_TAKE_LEN_GUARD
    -> 護欄，改選 best_sim(text) 最高者（"guard-best"）。best_sim=None 時護欄退化為選最長。
    回傳 (pick_seg, reason, dropped_count)。"""
    if len(cluster) == 1:
        return cluster[0], "last", 0
    dropped = len(cluster) - 1
    lengths = [len(norm(t)) for _, _, t in cluster]
    median_len = statistics.median(lengths)
    last = cluster[-1]
    if median_len > 0 and len(norm(last[2])) < median_len * LAST_TAKE_LEN_GUARD:
        if best_sim is None:
            return max(cluster, key=lambda s: len(norm(s[2]))), "guard-best", dropped
        best, best_s = last, -1.0
        for seg in cluster:
            v = best_sim(seg[2])
            if v > best_s:
                best, best_s = seg, v
        return best, "guard-best", dropped
    return last, "last", dropped


def energy_veto(t, silences, tol=VETO_TOL):
    """切點能量否決（教訓⑨）：t 落在任一靜音區間 [s-tol, e+tol] 內 -> 回傳 t；否則否決（None）。
    silences 為 None 表無能量資料 -> 不否決（回傳 t）。"""
    if silences is None:
        return t
    for s, e in silences:
        if s - tol <= t <= e + tol:
            return t
    return None


def snap_to_silence(t, silences, max_shift=0.5):
    """切點 t 不在靜音內時，吸附到 max_shift 秒內最近靜音的中點；找不到回 None（否決）。"""
    if energy_veto(t, silences) is not None:
        return t
    best, best_d = None, max_shift + 1e-9
    for s, e in silences:
        d = min(abs(t - s), abs(t - e))
        if d <= max_shift and d < best_d:
            best, best_d = (s + e) / 2, d
    return best


def veto_cuts(cuts, silences, max_shift=0.5):
    """批次：每個切點吸附/否決。回傳 [(原切點, 新切點或 None)]。"""
    return [(c, snap_to_silence(c, silences, max_shift)) for c in cuts]
