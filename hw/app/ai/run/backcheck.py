#!/usr/bin/env python3
"""backcheck.py · อัดวิดีโอย้อนตรวจ vast_backcheck.mp4 (README ขั้นที่ 7 ลำดับ 4) บนเครื่องเรา ภายใน 60 นาทีหลังลบเครื่อง

วิดีโอต่อเนื่อง 1 ไฟล์ (≤ 60 วินาที · 1280×720 · H.264 · ≤ 10 MB):
  หน้า Billing ที่เห็นรายการของ instance ป้ายเครื่องนี้ (เวลาเริ่ม เวลาจบ ยอด) → หน้า Instances ที่ว่าง
  มุมจอมีนาฬิกา UTC (วินาที) · nonce · ป้ายเครื่อง · เบลออีเมล ยอดเงินคงเหลือ และ API key ก่อนทุกเฟรม
  (ไม่เบลอยอดของแต่ละรายการในบิล เพราะผู้ตรวจต้องเห็น) · ตรวจวิดีโอด้วยตาก่อน push ทุกครั้ง

ใช้ (Windows Git Bash · มี pip install playwright && playwright install chromium · ffmpeg ใน PATH):
  python hw/app/ai/run/backcheck.py --storage-state "$HOME/secrets/vast_state.json" --nonce <NONCE> \
      --tag hw-6b-<nonce6> --out "$HOME/hw-local/vast_backcheck.mp4"
storage state อยู่นอก repository · ห้าม commit
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BILLING_URL = "https://cloud.vast.ai/billing/"
INSTANCES_URL = "https://cloud.vast.ai/instances/"

OVERLAY_JS = """
(([nonce, tag]) => {
  const put = () => {
    if (!document.body || document.getElementById('hw-overlay')) return;
    const d = document.createElement('div');
    d.id = 'hw-overlay';
    d.style.cssText = 'position:fixed;top:8px;right:8px;z-index:2147483647;background:rgba(0,0,0,.82);color:#fff;' +
      'font:600 18px/1.35 monospace;padding:8px 12px;border-radius:6px;pointer-events:none;text-align:right';
    document.body.appendChild(d);
    const tick = () => { d.textContent = new Date().toISOString().replace(/\\.\\d{3}Z$/, 'Z') + ' UTC'
      + '\\nnonce ' + nonce + ' · ' + tag; d.style.whiteSpace = 'pre'; };
    tick(); setInterval(tick, 250);
  };
  document.addEventListener('DOMContentLoaded', put); setInterval(put, 500);
})
"""

# เบลอเฉพาะ อีเมล · ยอดเงินคงเหลือ/เครดิต · API key/token (ยอดของรายการในบิลต้องอ่านได้)
REDACT_JS = r"""
() => {
  const css = document.getElementById('hw-redact') || document.createElement('style');
  css.id = 'hw-redact';
  css.textContent = `[class*="email" i], [class*="balance" i], [class*="credit" i], [class*="apikey" i],
    [class*="api-key" i], [class*="token" i], [class*="user" i][class*="menu" i], input, textarea
    { filter: blur(8px) !important; }`;
  document.head.appendChild(css);
  const pats = [/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i, /\b[a-f0-9]{32,}\b/i, /\b[A-Za-z0-9_\-]{40,}\b/,
                /(api[ _-]?key|github_pat_|ssh-(rsa|ed25519))/i, /(balance|credit|ยอดคงเหลือ)/i];
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n, c = 0;
  while ((n = w.nextNode())) {
    const t = n.nodeValue || '';
    if (t.trim() && pats.some(p => p.test(t)) && n.parentElement) {
      let el = n.parentElement;
      if (/(balance|credit|ยอดคงเหลือ)/i.test(t) && el.parentElement) el = el.parentElement;  // ป้าย + ตัวเลขข้างกัน
      el.style.setProperty('filter', 'blur(8px)', 'important'); c++;
    }
  }
  return c;
}
"""


def show(page, url: str, tag: str, seconds: float, find_tag: bool) -> str:
    page.goto(url, wait_until="domcontentloaded", timeout=45000)
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    n = page.evaluate(REDACT_JS)
    note = f"{url} · เบลอ {n} จุด"
    if find_tag:
        loc = page.get_by_text(tag, exact=False)
        if loc.count():
            loc.first.scroll_into_view_if_needed()
            loc.first.evaluate("e => e.style.outline = '3px solid #ff0'")
            note += f" · พบ {tag}"
        else:
            note += f" · ไม่พบข้อความ {tag} (ตรวจวิดีโอด้วยตา)"
    t, step = 0.0, 1.0
    while t < seconds:
        page.wait_for_timeout(step * 1000)
        page.evaluate(REDACT_JS)          # ข้อมูลที่โหลดตามมาทีหลังก็ต้องถูกเบลอ
        t += step
    return note


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--storage-state", required=True)
    ap.add_argument("--nonce", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--billing-url", default=BILLING_URL)
    ap.add_argument("--instances-url", default=INSTANCES_URL)
    ap.add_argument("--billing-s", type=float, default=25.0)
    ap.add_argument("--instances-s", type=float, default=12.0)
    ap.add_argument("--headed", action="store_true")
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        print("ต้องมี ffmpeg ใน PATH", file=sys.stderr)
        return 2
    from playwright.sync_api import sync_playwright

    tmp = Path(tempfile.mkdtemp(prefix="backcheck-"))
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=not a.headed)
        ctx = br.new_context(viewport={"width": 1280, "height": 720}, storage_state=a.storage_state,
                             record_video_dir=str(tmp), record_video_size={"width": 1280, "height": 720})
        ctx.add_init_script(f"{OVERLAY_JS}({[a.nonce, a.tag]!r})")
        page = ctx.new_page()
        print(show(page, a.billing_url, a.tag, a.billing_s, True))
        print(show(page, a.instances_url, a.tag, a.instances_s, False))
        video = Path(page.video.path())
        ctx.close()
        br.close()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(video), "-t", "58",
                        "-vf", "scale=1280:720", "-c:v", "libx264", "-crf", "30", "-preset", "slow",
                        "-pix_fmt", "yuv420p", "-an", str(out)])
    shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode != 0:
        return 1
    mb = out.stat().st_size / 2**20
    print(f"{out} · {mb:.1f} MB (≤ 10) · เปิดดูทุกเฟรมว่าอีเมล ยอดคงเหลือ และ key ถูกเบลอ ก่อน push")
    return 0 if mb <= 10 else 1


if __name__ == "__main__":
    sys.exit(main())
