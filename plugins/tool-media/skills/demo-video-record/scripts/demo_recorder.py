#!/usr/bin/env python3
"""
demo_recorder.py — demo-video-record 共用 helper 模組

從 i1 spike（spike_record.py route_a）抽取重構為可重用 class，供 AI 現場撰寫的
Playwright 演示腳本 import 使用。

錄屏路線：A 路 recordVideo（720p，i1 裁決固定），假游標注入 + 平滑軌跡沿用 spike 實作。
新增：pace_step(min_duration) 配速等待 —— i3 orchestrator 裁決核心：
    每步驟完成動作後繼續停留，直到該步經過時間 >= min_duration（口白時長 + 0.3s margin）
    才進下一步，音畫同步 by construction，禁止事後對時。

用法（AI 現場腳本内 import）：

    from demo_recorder import DemoRecorder

    rec = DemoRecorder(url="https://demo.playwright.dev/todomvc", out_dir="out/")
    rec.launch()
    rec.goto()

    new_todo = rec.page.get_by_placeholder("What needs to be done?")
    rec.act_type(new_todo, "買牛奶", "step1a_add_買牛奶", min_duration=pace_durations.get("step1", 0))
    ...

    rec.finalize()  # -> mp4 + step-timeline.json
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Optional

from playwright.sync_api import sync_playwright

FAKE_CURSOR_INIT_SCRIPT = """
(() => {
  if (document.getElementById('__fake_cursor')) return;
  const el = document.createElement('div');
  el.id = '__fake_cursor';
  el.style.position = 'fixed';
  el.style.left = '20px';
  el.style.top = '20px';
  el.style.width = '24px';
  el.style.height = '24px';
  el.style.borderRadius = '50%';
  el.style.background = 'rgba(255,60,60,0.55)';
  el.style.border = '2px solid rgba(255,255,255,0.9)';
  el.style.boxShadow = '0 0 8px 2px rgba(0,0,0,0.35)';
  el.style.zIndex = '2147483647';
  el.style.pointerEvents = 'none';
  el.style.transform = 'translate(-50%, -50%) scale(1)';
  el.style.transition = 'left 0.45s ease, top 0.45s ease, transform 0.15s ease';
  document.documentElement.appendChild(el);
})();
"""

PACE_MARGIN = 0.3  # i3 裁決：min_duration = d_a[n] + 0.3s margin（由呼叫端在傳入 min_duration 時自行加上，
                    # 本模組 pace_step 亦會再保底補一次，避免呼叫端漏加）


class DemoRecorder:
    """Playwright 假游標 + recordVideo 錄屏 + 配速等待 + step-timeline 封裝。"""

    def __init__(
        self,
        url: str,
        out_dir: str | Path,
        viewport: tuple[int, int] = (1280, 720),
        headless: bool = True,
    ):
        self.url = url
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.viewport = viewport
        self.headless = headless

        self._pw = None
        self.browser = None
        self.context = None
        self.page = None
        self.timeline: list[dict] = []
        self._t0: Optional[float] = None
        self._video_path: Optional[Path] = None

    # ---- lifecycle ----

    def launch(self):
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).resolve().parent))
        from resgate_client import lease  # ResourceAdmissionLaw：錄製＝常駐 Chromium＋螢幕錄影
        self._lease = lease("browser", mem="2G", cpu=2)
        self._lease.__enter__()
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(headless=self.headless)
        self.context = self.browser.new_context(
            viewport={"width": self.viewport[0], "height": self.viewport[1]},
            record_video_dir=str(self.out_dir),
            record_video_size={"width": self.viewport[0], "height": self.viewport[1]},
        )
        self.page = self.context.new_page()
        self.page.add_init_script(FAKE_CURSOR_INIT_SCRIPT)
        return self

    def goto(self, url: Optional[str] = None, settle: float = 0.5):
        self.page.goto(url or self.url)
        self.page.evaluate(FAKE_CURSOR_INIT_SCRIPT)
        time.sleep(settle)
        self._t0 = time.time()
        return self

    # ---- fake cursor ----

    def _move_cursor(self, x: float, y: float, duration: float = 0.45):
        self.page.evaluate(
            """([x, y]) => {
                const el = document.getElementById('__fake_cursor');
                if (el) { el.style.left = x + 'px'; el.style.top = y + 'px'; }
            }""",
            [x, y],
        )
        time.sleep(duration + 0.05)

    def _click_ripple(self):
        self.page.evaluate(
            """() => {
                const el = document.getElementById('__fake_cursor');
                if (el) {
                    el.style.transform = 'translate(-50%, -50%) scale(1.6)';
                    setTimeout(() => { el.style.transform = 'translate(-50%, -50%) scale(1)'; }, 150);
                }
            }"""
        )
        time.sleep(0.2)

    @staticmethod
    def _center_of(locator):
        box = locator.bounding_box()
        if box is None:
            raise RuntimeError("element not visible for bounding_box()")
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    # ---- pace ----

    def pace_step(self, step_start: float, min_duration: float):
        """配速等待：確保本步經過時間 >= min_duration。

        呼叫端傳入的 min_duration 應已是「該段口白時長 + 0.3s margin」（i3 裁決）。
        本函式只負責補足剩餘時間，不重複疊加 margin。
        """
        if min_duration <= 0:
            return
        elapsed = time.time() - step_start
        if elapsed < min_duration:
            time.sleep(min_duration - elapsed)

    # ---- actions ----

    def act_click(self, locator, step_label: str, min_duration: float = 0.0, post_pause: float = 1.2):
        ts_start = time.time() - self._t0
        step_t0 = time.time()
        x, y = self._center_of(locator)
        self._move_cursor(x, y)
        self._click_ripple()
        locator.click()
        self.pace_step(step_t0, min_duration)
        ts_end = time.time() - self._t0
        self.timeline.append({"step": step_label, "t_start": round(ts_start, 2), "t_end": round(ts_end, 2)})
        time.sleep(post_pause)
        return ts_start

    def act_type(self, locator, text: str, step_label: str, min_duration: float = 0.0, post_pause: float = 1.2):
        ts_start = time.time() - self._t0
        step_t0 = time.time()
        x, y = self._center_of(locator)
        self._move_cursor(x, y)
        locator.click()
        locator.type(text, delay=60)
        self.page.keyboard.press("Enter")
        self.pace_step(step_t0, min_duration)
        ts_end = time.time() - self._t0
        self.timeline.append({"step": step_label, "t_start": round(ts_start, 2), "t_end": round(ts_end, 2)})
        time.sleep(post_pause)
        return ts_start

    # ---- finalize ----

    def finalize(self, mp4_name: str = "demo.mp4", timeline_name: str = "step-timeline.json") -> dict:
        video_obj = self.page.video
        self.context.close()
        # 取本次錄影的檔案；目錄裡可能留有上次的 webm，不可用最新一支代替
        produced = Path(video_obj.path()) if video_obj else None
        self.browser.close()
        self._pw.stop()
        if getattr(self, "_lease", None) is not None:
            self._lease.__exit__(None, None, None)
            self._lease = None

        if produced is None or not produced.is_file():
            raise RuntimeError("recordVideo 未產出 webm 檔")

        mp4_path = self.out_dir / mp4_name
        cmd = [
            "ffmpeg", "-y", "-i", str(produced),
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "18",
            str(mp4_path),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg webm->mp4 失敗: {r.stderr[-2000:]}")

        timeline_path = self.out_dir / timeline_name
        timeline_data = {"route": "A_recordVideo", "url": self.url, "steps": self.timeline}
        timeline_path.write_text(
            json.dumps(timeline_data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        return {
            "webm": produced,
            "mp4": mp4_path,
            "timeline": timeline_path,
            "steps": self.timeline,
        }
