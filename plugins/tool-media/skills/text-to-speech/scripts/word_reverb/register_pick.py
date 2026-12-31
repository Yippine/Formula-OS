"""登記混響挑選：splice 換入 seg_NNN 後執行，讓 tts_segments --resume 視為有效（不重合成、不重配速）。
用法：register_pick.py <out 目錄> <seg 檔名…>　例：register_pick.py audio/voice seg_012.wav"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tts_segments import register_wr_pick  # noqa: E402

out = Path(sys.argv[1])
for n in sys.argv[2:]:
    print(n, register_wr_pick(out, out / n))
