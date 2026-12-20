#!/usr/bin/env python3
"""failover.py · ทดสอบ Failover ของแบบที่ 3 (แทร็ก B) ตาม protocol · SupportTriage hw-6b-lraogo

  - N_f = max(1, ⌊ความจุของ c3 × 0.5⌋) (อ่านจาก summary.json · หรือ --n)
  - ยิง closed-loop 90 วินาที ไม่มี warm-up · วินาทีที่ 0 = เวลาเริ่มยิง (level_start = t0_utc)
  - วินาทีที่ 30 เรียก `cluster.sh stop-gpu1` (หยุดพอร์ต 8002) · ใช้ t_stop จาก JSON บรรทัดสุดท้ายเป็น stop_utc
  - ไม่เปิดกลับจนครบ 90 วินาที · --restart-cmd (ถ้าตั้ง) รันหลังครบเวลา แล้วบันทึก restart_utc
  - แถวต่อท้าย loadgen_raw.jsonl ด้วย config = "failover" · เขียน failover_timeline.json แล้วสร้าง summary.json ใหม่
ตัวอย่าง: echo failover > ~/hw/PHASE && python3 ai/loadgen/failover.py
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import loadgen as L  # noqa: E402
import summarize as S  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    L.common_args(ap)
    ap.add_argument("--n", type=int, default=None, help="จำนวนผู้ใช้ (ค่าเริ่มต้นคิดจากความจุ c3 ใน summary.json)")
    ap.add_argument("--duration-s", type=float, default=90.0)
    ap.add_argument("--stop-at-s", type=float, default=30.0)
    ap.add_argument("--stop-cmd", default=f"bash {L.APP_DIR / 'ai' / 'serve' / 'cluster.sh'} stop-gpu1")
    ap.add_argument("--stopped-upstream", default="127.0.0.1:8002")
    ap.add_argument("--restart-cmd", default=None, help="คำสั่งเปิดกลับหลังครบเวลา (ไม่บังคับ)")
    a = ap.parse_args()

    tg, order, texts, raw, summ, slo = L.setup(a)
    if a.n is not None:
        n_f = a.n
    else:
        s = S.build_summary(S.read_jsonl(raw), slo, None)
        if "c3" not in s:
            raise SystemExit("ยังไม่มีผลของ c3 ใน loadgen_raw.jsonl · รัน loadgen.py --config c3 ก่อน หรือระบุ --n")
        n_f = max(1, int(s["c3"]["capacity"] * 0.5))
    run = L.next_run(raw, "failover", n_f)
    tl_path = raw.parent / "failover_timeline.json"
    timeline = {"tag": a.tag, "t0_utc": None, "stop_utc": None, "restart_utc": None,
                "stopped_upstreams": [a.stopped_upstream], "n_users": n_f, "run": run,
                "duration_s": a.duration_s, "stop_at_s": a.stop_at_s}

    def save():
        tmp = tl_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(tl_path)

    stop_state = {"done": False, "out": None}

    def do_stop():
        t_call = time.time()
        p = subprocess.run(shlex.split(a.stop_cmd), capture_output=True, text=True)
        t_stop = t_call
        for line in reversed((p.stdout or "").strip().splitlines()):
            try:
                ev = json.loads(line)
                if isinstance(ev, dict) and ev.get("t_stop") is not None:
                    t_stop = float(ev["t_stop"]); break
            except ValueError:
                continue
        timeline["stop_utc"] = S.iso_ms(t_stop)
        stop_state["out"] = p.returncode
        save()
        L.log(f"หยุดกลุ่ม GPU 1 แล้ว · stop_utc {timeline['stop_utc']} · exit {p.returncode}")

    def on_tick(rel: float):
        if not stop_state["done"] and rel >= a.stop_at_s:
            stop_state["done"] = True
            threading.Thread(target=do_stop, daemon=True).start()

    t0 = time.time()
    timeline["t0_utc"] = S.iso_ms(t0)
    save()
    L.log(f"failover N_f={n_f} run={run} · {a.duration_s:g}s · หยุด {a.stopped_upstream} ที่วินาที {a.stop_at_s:g}")
    writer = L.RawWriter(raw)
    try:
        L.run_level(tg, order, texts, writer, tag=a.tag, config="failover", n=n_f, run=run,
                    warmup_s=0.0, measure_s=a.duration_s, duration_s=a.duration_s, level_start=t0,
                    on_tick=on_tick)
    finally:
        writer.close()
    if not stop_state["done"]:
        do_stop()
    if a.restart_cmd:
        subprocess.run(shlex.split(a.restart_cmd), check=False)
        timeline["restart_utc"] = S.iso_ms(time.time())
    save()
    s = L.write_summary(raw, summ, slo)
    fo = s.get("failover", {})
    L.log(f"errors [0,30)={fo.get('errors_0_30')} [30,40)={fo.get('errors_30_40')} [40,90)={fo.get('errors_40_90')} "
          f"· stream_broken {fo.get('stream_broken_0_30')}/{fo.get('stream_broken_30_40')}/{fo.get('stream_broken_40_90')} "
          f"· {'ผ่าน' if fo.get('pass') else 'ไม่ผ่าน'} · {tl_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
