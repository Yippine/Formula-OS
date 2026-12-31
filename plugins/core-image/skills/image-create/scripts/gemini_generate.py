#!/usr/bin/env python3
"""⛔ 已停用（GeminiBan 261008，見下方 kill switch）

image-create Gemini 線：Interactions API 生成（自然語言 prompt，無負向）。

用法：
  python3 gemini_generate.py --prompt "..." [--model gemini-3.1-flash-image] \
      [--n 3] [--ar 1:1] [--size 1K] [--ref img1.png ...] [--out DIR]

模型路由（v1.1 路由表）：figure→gemini-3-pro-image（NB Pro）；avatar/card/deck→gemini-3.1-flash-image（NB2）。
exit 0=成功；3=quota/429（降級信號 → ComfyUI 線）；1=其他錯誤。
每張圖旁存 prompt.txt 全文。API key 讀 .ai-core/config/.env（SSOT，優先於 shell env）。
"""
import argparse, base64, json, os, sys, urllib.request, urllib.error

# ⛔ GeminiBan（261008 使用者裁決）：Gemini 付費 API 全面禁用，本腳本停用。
# 不得移除此段、不得反註解 .env 的 GEMINI_API_KEY；恢復須使用者明確親口同意。
if __name__ == "__main__":
    sys.stderr.write("⛔ gemini_generate.py 已停用（GeminiBan 261008）：Gemini 付費 API 禁止使用，請改走 comfyui_generate.py 或 Mermaid/HTML/SVG。\n")
    sys.exit(4)
from pathlib import Path

# >>> PersonaPortsLoader v2（SSOT＝core-foundation hooks/persona_paths.py；XpkgLocateLaw kind=hooks 候選序：同根→工作樹→快取最高版）
def _persona_paths():
    import importlib.util as _u, re as _re, sys as _s
    from pathlib import Path as _P
    if "persona_paths" not in _s.modules:
        r, v = _P(__file__).resolve().parents[3], _re.compile(r"^\d+(?:\.\d+)+")
        c = [r / "hooks" / "persona_paths.py"] + (sorted(r.parent.glob("*/hooks/persona_paths.py")) if r.parent.name == "plugins" else
             sorted((p for p in r.parents[1].glob("*/*/hooks/persona_paths.py") if v.match(r.name) and v.match(p.parents[1].name)),
                    key=lambda p: [int(x) for x in _re.findall(r"\d+", p.parents[1].name)], reverse=True))
        f = next((p for p in c if p.is_file()), None)
        if f is None:
            raise ImportError("XPKG_MISSING hooks/persona_paths.py（core-foundation 未安裝或過舊 → /formula-os-deploy）")
        m = _u.module_from_spec(_u.spec_from_file_location("persona_paths", str(f)))
        m.__spec__.loader.exec_module(m)
        _s.modules["persona_paths"] = m
    return _s.modules["persona_paths"]


PP = _persona_paths()
# <<< PersonaPortsLoader

API = "https://generativelanguage.googleapis.com/v1beta/interactions"

def get_key():
    # SSOT（.ai-core/config/.env）優先於 shell env：環境變數殘留舊 key 會 shadow 新 key（r06 陷阱實證）
    env = PP.secret_env_path(Path(__file__).resolve().parents[3].parent / ".ai-core")  # SSOT
    for cand in (env, PP.secret_env_path(Path.cwd() / ".ai-core")):
        if cand.exists():
            for line in cand.read_text().splitlines():
                if line.startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip()
    return os.environ.get("GEMINI_API_KEY")

def find_images(o, acc):
    if isinstance(o, dict):
        if isinstance(o.get("data"), str) and len(o["data"]) > 1000:
            acc.append(o)
        else:
            for v in o.values():
                find_images(v, acc)
    elif isinstance(o, list):
        for v in o:
            find_images(v, acc)
    return acc

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--model", default="gemini-3.1-flash-image")
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--ar", default="1:1")
    ap.add_argument("--size", default="1K", choices=["512px", "1K", "2K", "4K"])
    ap.add_argument("--ref", nargs="*", default=[], help="參考圖（≤14 張，deck 風格參考包/角色一致性用）")
    ap.add_argument("--out", default=".")
    a = ap.parse_args()

    key = get_key()
    if not key:
        print("GEMINI_API_KEY missing（env-setup 未跑）", file=sys.stderr); return 1

    inputs = [{"type": "text", "text": a.prompt}]
    for r in a.ref[:14]:
        p = Path(r)
        mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
        inputs.append({"type": "image", "data": base64.b64encode(p.read_bytes()).decode(), "mime_type": mime})

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    saved = []
    for i in range(a.n):
        body = {"model": a.model, "input": inputs,
                "response_format": {"type": "image", "mime_type": "image/jpeg",
                                    "aspect_ratio": a.ar, "image_size": a.size}}
        req = urllib.request.Request(API, data=json.dumps(body).encode(),
                                     headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            resp = json.load(urllib.request.urlopen(req, timeout=300))
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode(errors="replace")
            print(f"HTTP {e.code}: {msg}", file=sys.stderr)
            if e.code == 429:
                return 3  # 降級信號：quota 盡 → ComfyUI template 線
            return 1
        imgs = find_images(resp, [])
        if not imgs:
            print("no image in response:", json.dumps(resp)[:300], file=sys.stderr); return 1
        for img in imgs:
            fp = out / f"gemini_{a.model.replace('.', '_')}_{len(saved)+1:02d}.jpg"
            fp.write_bytes(base64.b64decode(img["data"]))
            saved.append(str(fp))
    (out / "prompt.txt").write_text(
        f"model: {a.model}\nn: {a.n}\naspect_ratio: {a.ar}\nimage_size: {a.size}\nrefs: {a.ref}\nprompt: {a.prompt}\n",
        encoding="utf-8")
    print(json.dumps({"images": saved}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
