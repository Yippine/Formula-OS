#!/usr/bin/env python3
"""ocr_engines.py — note-from-pdf 混合 OCR 引擎轉接層（L1 行級 OCR／L2 VLM 整頁轉錄）。

L1  RapidOCR(PP-OCRv5 server, ONNX, CPU)：  RapidOCREngine()(img_bgr) -> [((x0,y0,x1,y1), text, conf)]（像素座標）
L2  VLM（OpenAI 相容 vLLM 端點）：          VLMClient(url, key).transcribe(png_bytes) -> markdown
    VLLMServer(key) 按需啟動 `vllm serve`、等 /health、結束即關閉（釋放 GPU）；失敗拋 RuntimeError 由呼叫端降級。

路徑：OCR_ROOT = ${AI_CORE_CACHE_DIR:-~/.cache/ai-core}/ocr；{venv, vllm, models}（ocr_setup.sh 建立）。
"""
import base64
import json
import os
import re
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

OCR_ROOT = Path(os.environ.get("AI_CORE_CACHE_DIR") or Path.home() / ".cache" / "ai-core") / "ocr"
L1_TAG = "rapidocr-ppocrv5s"

OLMOCR_PROMPT = (
    "Attached is one page of a document that you must process. Just return the plain text representation of this "
    "document as if you were reading it naturally. Convert equations to LateX and tables to HTML.\n"
    "If there are any figures or charts, label them with the following markdown syntax "
    "![Alt text describing the contents of the figure](page_startx_starty_width_height.png)\n"
    "Return your output as markdown, with a front matter section on top specifying values for the primary_language, "
    "is_rotation_valid, rotation_correction, is_table, and is_diagram parameters.\n")
VERBATIM_ZH_PROMPT = (
    "把這張投影片頁面「逐字轉錄」成 Markdown。規則：\n"
    "1. 只轉錄圖中實際可見的文字，一字不改：保留繁體字形、全形／半形標點、數字與單位原樣（即使看起來像錯字也照抄）。\n"
    "2. 禁止摘要、改寫、補字、翻譯或省略；看不清的字以 □ 代替。\n"
    "3. 依人類閱讀順序輸出：先標題，再依版面由上而下、多欄或卡片時逐欄／逐卡讀完再換下一欄。\n"
    "4. 標題用 #／##／###，卡片或區塊之間空一行；項目符號用 - 。\n"
    "5. 表格用 Markdown 表格；有合併儲存格時改用 HTML <table>（rowspan／colspan）。\n"
    "6. 純裝飾圖示不輸出；只輸出轉錄內容，不要任何說明文字。\n")

# key -> HF 權重、提示、輸入影像尺寸（olmOCR 官方＝長邊 1288px；Qwen3-VL 實測 144 DPI）
VLM_MODELS = {
    "olmocr-2-7b-fp8": {"hf": "allenai/olmOCR-2-7B-1025-FP8", "prompt": OLMOCR_PROMPT, "longest_px": 1288},
    "qwen3-vl-8b": {"hf": "Qwen/Qwen3-VL-8B-Instruct-FP8", "prompt": VERBATIM_ZH_PROMPT, "dpi": 144},
}
VLM_ALIASES = {"olmocr": "olmocr-2-7b-fp8", "olmocr-2": "olmocr-2-7b-fp8", "qwen3": "qwen3-vl-8b",
               "qwen3-vl-8b-fp8": "qwen3-vl-8b"}
DEFAULT_VLM = "olmocr-2-7b-fp8"


def resolve_vlm(name):
    k = VLM_ALIASES.get(name, name)
    if k not in VLM_MODELS:
        raise ValueError(f"未知 VLM：{name}（可用：{', '.join(VLM_MODELS)}）")
    return k


# ---------------------------------------------------------------- L1
class RapidOCREngine:
    tag = L1_TAG

    def __init__(self, model_root=None):
        from rapidocr import RapidOCR, OCRVersion, ModelType
        root = Path(model_root or OCR_ROOT / "models")
        root.mkdir(parents=True, exist_ok=True)
        self.eng = RapidOCR(params={
            "Global.model_root_dir": str(root), "Global.max_side_len": 4000, "Global.log_level": "warning",
            "Det.ocr_version": OCRVersion.PPOCRV5, "Det.model_type": ModelType.SERVER,
            "Rec.ocr_version": OCRVersion.PPOCRV5, "Rec.model_type": ModelType.SERVER})

    def __call__(self, img_bgr):
        r = self.eng(img_bgr)
        if not r.txts:
            return []
        out = []
        for box, txt, sc in zip(r.boxes.tolist(), r.txts, r.scores):
            xs, ys = [p[0] for p in box], [p[1] for p in box]
            out.append(((min(xs), min(ys), max(xs), max(ys)), txt, float(sc)))
        return out


# ---------------------------------------------------------------- L2
def clean_vlm_md(txt):
    """去 olmOCR YAML front matter、```markdown 圍欄、VLM 自生的圖片佔位（alt 為模型描述，非原文）。"""
    t = txt.strip()
    t = re.sub(r"^```\w*\n(.*?)\n```$", r"\1", t, flags=re.S)
    t = re.sub(r"^---\n.*?\n---\n?", "", t, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\(page_[\d_]+\.png\)", "", t)
    return t.strip("\n")


class VLMClient:
    def __init__(self, base_url, key, timeout=600):
        self.base = base_url.rstrip("/")
        self.key = key
        self.spec = VLM_MODELS[key]
        self.timeout = timeout

    def served_model(self):
        with urllib.request.urlopen(self.base + "/v1/models", timeout=10) as r:
            ids = [m["id"] for m in json.load(r).get("data", [])]
        return self.key if self.key in ids else (ids[0] if ids else self.key)

    def transcribe(self, png_bytes, max_tokens=4096):
        url = "data:image/png;base64," + base64.b64encode(png_bytes).decode()
        body = {"model": self.served_model(), "temperature": 0.0, "max_tokens": max_tokens,
                "repetition_penalty": 1.05,
                "messages": [{"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": url}},
                    {"type": "text", "text": self.spec["prompt"]}]}]}
        req = urllib.request.Request(self.base + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            js = json.load(r)
        ch = js["choices"][0]
        return clean_vlm_md(ch["message"]["content"] or ""), ch.get("finish_reason")


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def gpu_free_mib():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=20).stdout.split()
        return int(out[0]) if out else None
    except Exception:  # noqa: BLE001
        return None


class VLLMServer:
    """按需啟動 vllm serve；with 區塊結束即關閉（不常駐）。"""

    def __init__(self, key, log_path=None, load_timeout=900):
        self.key = key
        self.spec = VLM_MODELS[key]
        self.bin = OCR_ROOT / "vllm" / "bin" / "vllm"
        self.log_path = Path(log_path) if log_path else OCR_ROOT / "vllm-serve.log"
        self.load_timeout = load_timeout
        self.proc = None
        self.url = None
        self.load_s = None

    def __enter__(self):
        if not self.bin.exists():
            raise RuntimeError(f"未安裝 L2 vLLM（{self.bin}）；執行 ocr_setup.sh --vllm")
        free = gpu_free_mib()
        if free is None:
            raise RuntimeError("偵測不到 GPU（nvidia-smi 失敗）")
        if free < 13000:
            raise RuntimeError(f"GPU 可用記憶體不足：{free} MiB < 13000 MiB（16 GB 卡一次只能跑一個 VLM）")
        port = _free_port()
        env = dict(os.environ, VLLM_USE_DEEP_GEMM="0")
        cmd = [str(self.bin), "serve", self.spec["hf"], "--served-model-name", self.key,
               "--host", "127.0.0.1", "--port", str(port), "--max-model-len", "7168", "--enforce-eager",
               "--gpu-memory-utilization", "0.9", "--trust-remote-code", "--disable-log-stats",
               "--limit-mm-per-prompt", json.dumps({"image": 1})]
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self._log = open(self.log_path, "w")
        t0 = time.time()
        self.proc = subprocess.Popen(cmd, stdout=self._log, stderr=subprocess.STDOUT, env=env,
                                     start_new_session=True)
        self.url = f"http://127.0.0.1:{port}"
        while time.time() - t0 < self.load_timeout:
            if self.proc.poll() is not None:
                self._close()
                raise RuntimeError(f"vllm serve 啟動失敗（exit {self.proc.returncode}）；log：{self.log_path}")
            try:
                with urllib.request.urlopen(self.url + "/health", timeout=5) as r:
                    if r.status == 200:
                        self.load_s = round(time.time() - t0, 1)
                        return self
            except (urllib.error.URLError, ConnectionError, OSError):
                pass
            time.sleep(3)
        self._close()
        raise RuntimeError(f"vllm serve 逾時 {self.load_timeout}s 未就緒；log：{self.log_path}")

    def _close(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
                self.proc.wait(timeout=60)
            except Exception:  # noqa: BLE001
                try:
                    os.killpg(self.proc.pid, signal.SIGKILL)
                except Exception:  # noqa: BLE001
                    pass
        if getattr(self, "_log", None):
            self._log.close()

    def __exit__(self, *exc):
        self._close()
        return False
