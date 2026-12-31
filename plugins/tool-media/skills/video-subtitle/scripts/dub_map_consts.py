#!/usr/bin/env python3
"""dub_map 共用常數（SizeLaw 拆檔 I45，自 dub_map.py 逐字搬出；常數只留這一份定義）。"""
import os
import sys

# 重唸偵測共用核心 takecore 與 marker 清理同住 video-rough-cut（上游站）；相對路徑 import
_RC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "video-rough-cut", "scripts")
sys.path.insert(0, os.path.abspath(_RC))
import takecore as _tc  # noqa: E402

GATE_TH = 0.8            # IntelligibilityGate 相似度門檻（video-subtitle Step 2b 同源）
MISMATCH_TH = 0.5        # pickup 切分歸位最低可信度：低於此=對不上，標 mismatch 不猜
JUNK_FLOOR = 0.25        # DP junk 抑制：run 相似度低於此視同無貢獻
PICKUP_MAX_SEGS = 3      # V9b: 補錄批次段數上限（超過建議整支重錄）
PICKUP_MAX_RATIO = 0.30  # V9b: 待補段佔全片比例上限
DUBFIT_GREEN, DUBFIT_YELLOW = 5.0, 10.0  # V7 時長落差色帶（%）

DISTILL_VAD_MS = 400            # distill 專用 VAD 最小靜音（ms）：唸到標點停頓 0.4-1s 也要能切開
CLUSTER_TH = _tc.CLUSTER_TH               # 重唸簇聚類：相鄰段 fuzz.ratio >= 此門檻視為同一簇（傳遞式）
GHOST_SPAN = _tc.GHOST_SPAN                # 幻覺鬼段：span 小於此秒數直接棄（VAD 誤切雜訊）
SPLICE_PAD = 0.05                # 拼接時每段前後 padding 秒數（夾在鄰段邊界內）
SPLICE_FADE = 0.015              # 拼接 fade in/out 秒數，避免接點爆音
LAST_TAKE_LEN_GUARD = _tc.LAST_TAKE_LEN_GUARD        # 護欄：末 take 文字長度 < 簇中位長度 * 此比例 -> 改選對稿最佳匹配
GAP_SPLIT = 0.35                 # 詞間隙重切門檻秒數；使用者標點停頓 median 0.6s/p25 0.46s，intra-phrase 詞距 ~0.1-0.2s
SIL_NOISE_DB = -35               # v3 SilenceLattice：silencedetect 噪音門檻（dB），能量域切點權威（word-ts ±500ms 翻案）
SIL_MIN_D = 0.25                 # v3 SilenceLattice：silencedetect 最小靜音時長（秒），短於此不算切點
MARGIN_CAP = 0.35                # v3 chunk 每側留白上限（秒）：靜音 >0.7s 時 chunk 邊=speech 邊 ±此值，否則取靜音中點
PHRASE_ANCHOR_TH = 0.55          # v3 script-anchored 聚簇：chunk 對 script 短語 sim >= 此值才算錨定
PAUSE_PHRASE = 0.30              # v3 分級停頓：同 block 相鄰單元最小總靜音（TTS 業界 300ms 慣例）
PAUSE_BLOCK = 0.60               # v3 分級停頓：block 變換或任一未錨定單元最小總靜音（Audible 分級停頓慣例）
OVERSIZE_S = 6.0                 # v3.1 oversized chunk 門檻（秒）：speech span 超過即細分（先軟閾值靜音再詞 gap）
SIL_SOFT_DB = -30                # v3.1 軟閾值二次 silencedetect 噪音門檻（dB）：只用於 oversized chunk 細分
SIL_SOFT_D = 0.2                 # v3.1 軟閾值二次 silencedetect 最小靜音時長（秒）
MIN_CLIP_S = 0.25                # v3.1 防禦：speech span 短於此的 lattice chunk 直接判 junk（短於此無法承載一個詞）
PARTIAL_TH = _tc.PARTIAL_TH                  # v3.1c 聚簇雙鎖：same-anchor join 需 ratio>=CLUSTER_TH*100 或 partial_ratio>=此值（保部分 take）
HALLUC_TH = 0.30                 # v3.1c 幻覺棄置：unanchored 且 num_norm 後 best_phrase_sim 低於此=whisper 呼吸幻覺候選
DRIFT_WIN = 1.5                  # v4 順序單調對齊漂移窗（秒）：word-ts 相對 lattice 的容許漂移，mid 超過 chunk.e+此值才推進 cursor
MERGE_GAP = 1.0                  # v5 相鄰破碎單元合併窗（秒）：gap 小於此的相鄰單元才嘗試 concat 錨定（"Send"+"query."）
RESCUE_TH = 0.40                 # v5 順序窗救回門檻：unanchored 單元在前後錨定夾出的短語窗內 sim >= 此值 -> 救回（誤聽句非幻覺）
DUR_EXCESS = _tc.DUR_EXCESS                 # v5 藏語音判準：span/期望時長 >= 此倍數 = 單元含未轉錄語音（whisper 重唸抑制訊號）
WORD_SEC = _tc.WORD_SEC                  # v5 期望時長模型：每詞秒數
UNIT_PAD = _tc.UNIT_PAD                   # v5 期望時長模型：單元固定開銷（兩側 margin+呼吸）
TRIM_MIN = 0.5                   # v5 靜音錨定修邊：head/tail 無詞區 >= 此秒數才嘗試修邊
COVER_TH = 0.50                  # v5 覆蓋誠實線：dp_align run 相似度低於此仍列未覆蓋（floor 0.25 曾掩蓋整句消失）
PROBE_SIM = 0.65                 # v6 claim-shift：錨定 sim 低於此的單元才做行為探針驗證（低信單元）
JUNK_GAP = 1.0                   # v6 claim-shift：無詞 junk chunk 與低信單元的相鄰窗（秒）
PROBE_MARGIN = 0.1               # v6 claim-shift：junk 側探針 sim 須勝過單元側探針 sim 的幅度
ORPHAN_SEP = 0.3                 # v6 孤兒 lead burst 與後續語音的最小分離靜音（秒）
ORPHAN_LEAD_MAX = 0.8            # v6 孤兒 lead burst 時長上限（咳嗽/口癖/假起手皆短促）
CUT_TOL = 0.02                   # v6 lead-cut 行為驗證：切除 lead burst 後 sim 容許下降幅度
