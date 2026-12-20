#!/usr/bin/env python3
"""dashboard/capture.py · จับภาพ Live Training Dashboard ทุก 20 วินาที (ช่วง train และ eval) แล้วส่งขึ้นเครื่องที่เช่าทันที

ทุกรอบ (ทุก --interval วินาที · ค่าเริ่มต้น 20):
  1. เปิด https://cloud.vast.ai/instances/ ด้วย storage state ของตัวเอง · ฉีด CSS/JS เบลออีเมล ยอดเงิน และ API key
     ก่อนจับ → dashboard/static/vast_latest.jpg (ช่อง 1 ของ dashboard)
  2. จับหน้า dashboard 1280 × 720 เป็น JPEG quality 70 → <frames>/<phase>_<NNNN>.jpg (เลขต่อจากภาพที่มีอยู่)
     ภาพเกิน 150 KB จะลด quality ทีละ 5 จนไม่เกิน (ไม่ต่ำกว่า 40)
  3. scp ภาพไปที่ ~/evidence/evidence/live/timelapse/frames/ ของเครื่องที่เช่า
  phase อ่านจาก ~/hw/PHASE บนเครื่องที่เช่า · จับเฉพาะ phase ที่อยู่ใน --phases (train,eval)

ใช้: python3 dashboard/capture.py --storage-state ~/secrets/vast_state.json \
        --ssh "ssh -p 40123 root@1.2.3.4" --scp "scp -P 40123" --scp-dest root@1.2.3.4:~/evidence/evidence/live/timelapse/frames/
ต้องมี: pip install playwright && playwright install chromium
storage state เก็บนอก repository · ห้าม commit และห้ามคัดลอกขึ้นเครื่องที่เช่า
"""
from __future__ import annotations

import argparse
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
VAST_URL = "https://cloud.vast.ai/instances/"
MAX_BYTES = 150 * 1024

# เบลอทุกอย่างที่อาจเป็นอีเมล ยอดเงิน หรือ key: selector ที่รู้ + เดินทุก text node แล้วเบลอ element ที่ข้อความเข้ารูปแบบ
REDACT_CSS = """
input, textarea, [type=password],
[class*="email" i], [class*="balance" i], [class*="credit" i], [class*="billing" i], [class*="account" i],
[class*="api" i][class*="key" i], [class*="apikey" i], [class*="token" i], [class*="user" i][class*="menu" i],
[data-redact] { filter: blur(8px) !important; }
"""
REDACT_JS = r"""
() => {
  const pats = [
    /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i,                 // อีเมล
    /(balance|credit|ยอด)/i,                                   // ป้ายยอดเงิน
    /\$\s?-?\d[\d,]*(\.\d+)?(?!\s*\/\s*h)/i,                    // ยอดเงิน (ยกเว้นราคาต่อชั่วโมง $x/hr)
    /\b[a-f0-9]{32,}\b/i, /\b[A-Za-z0-9_\-]{40,}\b/,           // API key / token
    /(api[ _-]?key|github_pat_|ssh-rsa|ssh-ed25519)/i,
  ];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n, c = 0;
  while ((n = w.nextNode())) {
    const t = n.nodeValue || "";
    if (t.trim() && pats.some(p => p.test(t)) && n.parentElement) {
      n.parentElement.style.setProperty("filter", "blur(8px)", "important"); c++;
    }
  }
  return c;
}
"""


def sh(argv: list[str], timeout: float = 15) -> str:
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def next_index(frames: Path, phase: str) -> int:
    nums = [int(m.group(1)) for p in frames.glob(f"{phase}_*.jpg") if (m := re.match(rf"{phase}_(\d+)\.jpg$", p.name))]
    return max(nums, default=0) + 1


def shot_jpeg(page, path: Path, quality: int = 70) -> int:
    q = quality
    while True:
        page.screenshot(path=str(path), type="jpeg", quality=q, full_page=False)
        size = path.stat().st_size
        if size <= MAX_BYTES or q <= 40:
            return q
        q -= 5


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dashboard", default="http://127.0.0.1:8765/")
    ap.add_argument("--storage-state", default=None, help="Playwright storage state ที่ล็อกอิน Vast.ai (ไม่ใส่ = ข้ามช่อง 1)")
    ap.add_argument("--ssh", default=None, help='คำสั่ง ssh ไปเครื่องที่เช่า (อ่าน PHASE) เช่น "ssh -p 40123 root@1.2.3.4"')
    ap.add_argument("--phase-file", default="~/hw/PHASE")
    ap.add_argument("--phase", default=None, help="บังคับ phase (ไม่อ่านจากเครื่องที่เช่า)")
    ap.add_argument("--phases", default="train,eval")
    ap.add_argument("--scp", default=None, help='คำสั่ง scp เช่น "scp -P 40123" (ไม่ใส่ = ไม่ส่งขึ้น)')
    ap.add_argument("--scp-dest", default=None, help="ปลายทาง เช่น root@1.2.3.4:~/evidence/evidence/live/timelapse/frames/")
    ap.add_argument("--frames", default=str(HERE / "frames"))
    ap.add_argument("--interval", type=float, default=20.0)
    ap.add_argument("--count", type=int, default=0, help="จับกี่รอบแล้วหยุด (0 = ไม่หยุด)")
    a = ap.parse_args()

    from playwright.sync_api import sync_playwright

    frames = Path(a.frames)
    frames.mkdir(parents=True, exist_ok=True)
    (HERE / "static").mkdir(exist_ok=True)
    phases = {p.strip() for p in a.phases.split(",") if p.strip()}
    done = 0
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        dash = br.new_context(viewport={"width": 1280, "height": 720}).new_page()
        vast = None
        if a.storage_state:
            vctx = br.new_context(viewport={"width": 1280, "height": 720}, storage_state=a.storage_state)
            vctx.add_init_script(f"document.addEventListener('DOMContentLoaded',()=>{{const s=document.createElement('style');"
                                 f"s.textContent={REDACT_CSS!r};document.head.appendChild(s);}});")
            vast = vctx.new_page()
        dash.goto(a.dashboard, wait_until="networkidle")
        next_at = time.time()
        while True:
            phase = a.phase or (sh(shlex.split(a.ssh) + [f"cat {a.phase_file}"]).strip() if a.ssh else "")
            if phase in phases:
                t_cap = datetime.now(timezone.utc).strftime("%H:%M:%SZ")
                if vast is not None:
                    try:
                        vast.goto(VAST_URL, wait_until="networkidle", timeout=30000)
                        vast.add_style_tag(content=REDACT_CSS)
                        n_red = vast.evaluate(REDACT_JS)
                        vast.wait_for_timeout(300)
                        vast.screenshot(path=str(HERE / "static" / "vast_latest.jpg"), type="jpeg", quality=70)
                    except Exception as e:  # ไม่ให้หยุด timelapse เพราะหน้า Vast.ai ช้า
                        n_red = f"error {type(e).__name__}"
                else:
                    n_red = "-"
                dash.reload(wait_until="networkidle")
                dash.wait_for_timeout(1500)   # รอ poll /api/state รอบแรก
                idx = next_index(frames, phase)
                out = frames / f"{phase}_{idx:04d}.jpg"
                q = shot_jpeg(dash, out)
                sent = "-"
                if a.scp and a.scp_dest:
                    r = subprocess.run(shlex.split(a.scp) + [str(out), a.scp_dest], capture_output=True, timeout=30)
                    sent = "ok" if r.returncode == 0 else f"fail {r.returncode}"
                print(f"[capture {t_cap}] {out.name} {out.stat().st_size // 1024} KB q={q} · blur {n_red} · scp {sent}",
                      flush=True)
                done += 1
                if a.count and done >= a.count:
                    break
            next_at += a.interval
            time.sleep(max(0.0, next_at - time.time()))
        br.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
