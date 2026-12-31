#!/usr/bin/env python3
"""image-create ComfyUI 線：template 庫制生成（POST /prompt + poll /history + GET /view）。

用法：
  python3 comfyui_generate.py --template avatar --positive "1girl, silver hair" \
      [--negative "..."] [--style "..."] [--content "..."] [--seed N] [--batch N] \
      [--size 1024x1024] [--out DIR] [--api http://127.0.0.1:8300]

行為：載入 references/templates/{name}.api.json → 佔位符代換 → 送單 → 等完成 →
下載圖至 --out，並存 prompt.txt（全文）+ workflow.api.json（可拖回 UI 檢視）。
exit 0=成功；2=server 未起（環境 Gate）；1=其他錯誤。
BodyGuardLaw：正向含背心／無袖／露肩 → 自動補 slender arms, not muscular（負向 muscular arms, bulky shoulders）。
送單前經 resgate_client 取全機 comfyui 租約（一次一個推理，跨視窗／repo 排隊）。
"""
import argparse, json, os, sys, time, urllib.request, urllib.error, random
from pathlib import Path

TPL_DIR = Path(__file__).resolve().parent.parent / "references" / "templates"

# BodyGuardLaw（261107 r4 QG7 S-7）：本人照編輯／人物生成時，背心／無袖／露肩類穿搭容易被模型補成健身體型（r4 造型短片 k3B／m4 手臂肩線明顯比參考照壯）
# → 正向自動補 slender arms, not muscular；負向補 muscular arms, bulky shoulders。已寫就不重複。
import re as _re
_REVEAL = _re.compile(r"tank[\s-]?top|sleeveless|off[\s-]?(the[\s-]?)?shoulder|camisole|singlet|vest top|背心|無袖|露肩|細肩帶|削肩", _re.I)
BODY_POS, BODY_NEG = "slender arms, not muscular", "muscular arms, bulky shoulders"


def body_guard(positive, negative=""):
    """→ (positive, negative, applied)。只在提示詞含露臂／露肩穿搭時補身形約束。"""
    if not _REVEAL.search(positive or ""):
        return positive, negative, False
    if "slender arms" not in positive.lower():
        positive = (positive.rstrip(", ") + ", " + BODY_POS) if positive.strip() else BODY_POS
    if "muscular arms" not in (negative or "").lower():
        negative = (negative.rstrip(", ") + ", " + BODY_NEG) if (negative or "").strip() else BODY_NEG
    return positive, negative, True


def build_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", required=True)
    ap.add_argument("--positive", default="")
    ap.add_argument("--negative", default="")
    ap.add_argument("--style", default="")
    ap.add_argument("--content", default="")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--batch", type=int, default=1)
    ap.add_argument("--size", default=None, help="WxH")
    ap.add_argument("--out", default=".")
    ap.add_argument("--api", default=None, help="省略＝COMFYUI_API ≻ COMFYUI_PORT ≻ 8300（自動避開 Windows 保留埠段）")
    ap.add_argument("--no-autostart", action="store_true", help="server 沒起時不自動拉起（舊行為：exit 2）")
    return ap


def main(a):

    tpl_path = Path(a.template) if a.template.endswith(".json") else TPL_DIR / f"{a.template}.api.json"
    if not tpl_path.exists():
        print(f"template not found: {tpl_path}", file=sys.stderr); return 1
    doc = json.loads(tpl_path.read_text(encoding="utf-8"))
    a.positive, a.negative, guarded = body_guard(a.positive, a.negative)
    if guarded:
        print("BodyGuard: 露臂／露肩穿搭 → 補「%s」" % BODY_POS, file=sys.stderr)
    wf_text = json.dumps(doc["prompt"])
    for k, v in (("{POSITIVE_TAGS}", a.positive), ("{NEGATIVE_TAGS}", a.negative),
                 ("{STYLE_TAGS}", a.style), ("{CONTENT_TAGS}", a.content)):
        wf_text = wf_text.replace(k, v.replace("\\", "").replace('"', "'"))
    wf = json.loads(wf_text)
    # 清掉未使用佔位符留下的懸空逗號樣式（空值代換後的 ", ," ）
    for n in wf.values():
        t = n.get("inputs", {}).get("text")
        if isinstance(t, str):
            n["inputs"]["text"] = ", ".join(s.strip() for s in t.split(",") if s.strip())

    seed = a.seed if a.seed is not None else random.randrange(2**31)
    for n in wf.values():
        if n["class_type"] == "KSampler":
            n["inputs"]["seed"] = seed
        if n["class_type"] in ("EmptyLatentImage", "EmptySD3LatentImage"):
            n["inputs"]["batch_size"] = a.batch
            if a.size:
                w, h = a.size.lower().split("x")
                n["inputs"]["width"], n["inputs"]["height"] = int(w), int(h)

    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request(
            a.api + "/prompt", data=json.dumps({"prompt": wf}).encode(),
            headers={"Content-Type": "application/json"}), timeout=30))
    except (urllib.error.URLError, ConnectionError) as e:
        print(f"ComfyUI server not reachable at {a.api} ({e}) — 環境 Gate：依 image-create 環境 Gate 從 WSL 啟動", file=sys.stderr)
        return 2
    if r.get("node_errors"):
        print("node_errors:", json.dumps(r["node_errors"])[:500], file=sys.stderr); return 1
    pid = r["prompt_id"]

    deadline = time.time() + 600
    while time.time() < deadline:
        time.sleep(4)
        h = json.load(urllib.request.urlopen(f"{a.api}/history/{pid}", timeout=15))
        if pid not in h:
            continue
        st = h[pid].get("status", {})
        if st.get("status_str") == "error":
            print("generation error:", json.dumps(st)[:500], file=sys.stderr); return 1
        if st.get("completed"):
            out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
            saved = []
            for o in h[pid]["outputs"].values():
                for img in o.get("images", []):
                    q = urllib.parse.urlencode({"filename": img["filename"], "type": img["type"], "subfolder": img.get("subfolder", "")})
                    dst = out / img["filename"]
                    dst.write_bytes(urllib.request.urlopen(f"{a.api}/view?{q}", timeout=60).read())
                    saved.append(str(dst))
            pos = next(n["inputs"]["text"] for n in wf.values()
                       if n["class_type"] == "CLIPTextEncode" and "worst quality" not in n["inputs"]["text"])
            neg = next((n["inputs"]["text"] for n in wf.values()
                        if n["class_type"] == "CLIPTextEncode" and "worst quality" in n["inputs"]["text"]), "")
            ckpt = next((n["inputs"]["ckpt_name"] for n in wf.values()
                         if n["class_type"] == "CheckpointLoaderSimple"), None) or next((n["inputs"]["unet_name"] for n in wf.values()
                         if n["class_type"] == "UNETLoader"), "unknown")
            ks = next((n["inputs"] for n in wf.values() if n["class_type"] == "KSampler"), {})
            latent = next((n["inputs"] for n in wf.values() if n["class_type"] in ("EmptyLatentImage", "EmptySD3LatentImage")), {})
            (out / "prompt.txt").write_text(
                f"template: {tpl_path.name}\nseed: {seed}\npositive: {pos}\nnegative: {neg}\n"
                f"checkpoint: {ckpt}\n"
                f"steps: {ks.get('steps', 'unknown')}\ncfg: {ks.get('cfg', 'unknown')}\n"
                f"sampler_name: {ks.get('sampler_name', 'unknown')}\nscheduler: {ks.get('scheduler', 'unknown')}\n"
                f"width: {latent.get('width', 'unknown')}\nheight: {latent.get('height', 'unknown')}\n"
                f"batch_size: {latent.get('batch_size', 'unknown')}\n", encoding="utf-8")
            (out / "workflow.api.json").write_text(json.dumps(wf, indent=2), encoding="utf-8")
            print(json.dumps({"seed": seed, "images": saved}))
            return 0
    print("timeout (600s)", file=sys.stderr); return 1

if __name__ == "__main__":
    import urllib.parse
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from resgate_client import lease
    args = build_parser().parse_args()  # -h／參數錯誤在此結束，不取租約
    if not args.api:
        import comfyui_autostart as AS
        args.api = AS.default_api()
    # ComfyUIUpGate（261128 斷電防護）＋AutoStart（261129）：server 沒起 → 自動拉起（含 --reserve-vram、顯存不足等 resgate、不強殺語音服務）；
    # 拉不起來才在取租約前 exit 2。只關自己拉起的，原本就在跑的不關。--no-autostart／COMFYUI_NO_AUTOSTART=1 退回舊行為。
    proc = None
    if not (args.no_autostart or os.environ.get("COMFYUI_NO_AUTOSTART")):
        import comfyui_autostart as AS
        try:
            proc = AS.ensure_server(args.api)
        except AS.AutostartError as e:
            print(f"ComfyUI 自動啟動失敗：{e}", file=sys.stderr)
            sys.exit(2)
    try:
        urllib.request.urlopen(args.api + "/system_stats", timeout=5).read(1)
    except Exception as e:
        print(f"ComfyUI server not reachable at {args.api} ({e}) — 環境 Gate；未啟動前不得生圖", file=sys.stderr)
        sys.exit(2)
    try:
        # ResourceAdmissionLaw：ComfyUI＝機器全域單例（singleton）＋整張卡 VRAM＋WSL 下 Windows 端主機 RAM；取代 per-job gpu.lock
        with lease("comfyui"):
            rc = main(args)
    finally:
        if proc is not None:
            import comfyui_autostart as AS
            AS.shutdown(proc, args.api)
    sys.exit(rc)
