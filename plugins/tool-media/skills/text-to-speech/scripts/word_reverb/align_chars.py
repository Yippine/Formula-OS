"""逐字對齊：stable-ts(faster-whisper large-v3) 以已知文字 align → 每個漢字一段 [t0,t1]。
多字詞依 50 Hz 能量包絡谷點均分切開。用法：align_chars.py texts.json out.json wav...
"""
import sys, json, os, re, numpy as np
import subprocess
def load16(f):
    b=subprocess.run(['ffmpeg','-v','quiet','-i',f,'-ac','1','-ar','16000','-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(b,np.float32), 16000
import stable_whisper
texts = json.load(open(sys.argv[1])); out = sys.argv[2]
m = stable_whisper.load_faster_whisper("large-v3", device=os.environ.get("DEV", "cuda"), compute_type="float16")
HAN = re.compile(r"[一-鿿〇]")
res = {}
for f in sys.argv[3:]:
    k = os.path.basename(f); text = texts[k]
    r = m.align(f, text, language="zh")
    x, sr = load16(f)
    hop = sr // 100; e = np.array([np.sum(x[i:i+hop*2]**2) for i in range(0, len(x), hop)]) + 1e-12
    e = np.convolve(10*np.log10(e), np.ones(3)/3, "same")
    chars = []
    for w in r.all_words():
        cs = HAN.findall(w.word)
        if not cs: continue
        a, b = w.start, w.end; n = len(cs)
        cuts = [a]
        for j in range(1, n):
            tgt = a + (b-a)*j/n; lo = tgt-(b-a)/(3*n); hi = tgt+(b-a)/(3*n)
            i0, i1 = int(lo*100), max(int(lo*100)+1, int(hi*100))
            cuts.append((i0 + int(np.argmin(e[i0:i1])))/100 if i1 <= len(e) else tgt)
        cuts.append(b)
        for j, c in enumerate(cs): chars.append({"ch": c, "t0": round(cuts[j], 3), "t1": round(cuts[j+1], 3), "p": round(w.probability or 0, 3)})
    res[k] = chars; print(k, "".join(c["ch"] for c in chars), len(chars), flush=True)
json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
