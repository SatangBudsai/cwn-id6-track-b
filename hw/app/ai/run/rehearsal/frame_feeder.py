#!/usr/bin/env python3
"""frame_feeder.py · แทน dashboard/capture.py + scp ในการซ้อม (ไม่มี Playwright/Vast.ai ใน container)

ทุก --interval วินาที (ค่าเริ่ม 20 เหมือนของจริง) ถ้า PHASE เป็น train หรือ eval: สร้างภาพ JPEG 1280×720 ด้วย ffmpeg
(testsrc2 + เวลา) แล้ววางที่ <live>/timelapse/frames/<phase>_<NNNN>.jpg แบบเขียนไฟล์ชั่วคราวแล้ว rename (เหมือน scp ถึงปลายทาง)
"""
from __future__ import annotations

import argparse
import subprocess
import time
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hw-root", required=True)
    ap.add_argument("--live", required=True)
    ap.add_argument("--interval", type=float, default=20.0)
    a = ap.parse_args()
    frames = Path(a.live) / "timelapse" / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    phase_file = Path(a.hw_root) / "PHASE"
    count = {"train": 0, "eval": 0}
    nxt = time.time()
    while True:
        try:
            ph = phase_file.read_text().strip()
        except OSError:
            ph = ""
        if ph in count:
            count[ph] += 1
            out = frames / f"{ph}_{count[ph]:04d}.jpg"
            tmp = frames / f".{out.name}.part.jpg"
            k = sum(count.values())
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                            f"testsrc2=size=1280x720:rate=1:duration={k + 1}", "-ss", str(k), "-frames:v", "1",
                            "-q:v", "9", str(tmp)], check=False)
            if tmp.exists():
                tmp.rename(out)
                print(f"{time.strftime('%H:%M:%S', time.gmtime())}Z {out.name} {out.stat().st_size // 1024} KB", flush=True)
        nxt += a.interval
        time.sleep(max(0.0, nxt - time.time()))


if __name__ == "__main__":
    raise SystemExit(main())
