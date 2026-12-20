#!/usr/bin/env python3
"""dashboard/server.py · Live Training Dashboard (1280 × 720 · 4 ช่อง) รันบนเครื่องเรา อ่านข้อมูลเครื่องที่เช่าผ่าน SSH

ช่อง 1 ซ้ายบน  : ภาพล่าสุดของหน้า Instances ของ Vast.ai (capture.py เขียน static/vast_latest.jpg ที่เบลอแล้ว)
ช่อง 2 ขวาบน  : nvidia-smi ของ GPU 2 ใบ (util · หน่วยความจำ) · หน้าเว็บดึงทุก 2 วินาที (≤ 5 วินาที)
ช่อง 3 ซ้ายล่าง: train loss · val loss · val_metric จาก train-log.csv / val-log.csv
ช่อง 4 ขวาล่าง : ช่วง eval: ตอบแล้ว ÷ ทั้งหมด · error · จำนวนคำตอบต่อ upstream ของ baseline_predictions.jsonl และ predictions.jsonl
มุมจอ         : นาฬิกา UTC (วินาที) · nonce · sha สั้นของ commit ล่าสุดใน ~/evidence · phase

ใช้: python3 dashboard/server.py --nonce <nonce> --remote "ssh -p 40123 root@1.2.3.4" [--port 8765]
     ไม่ใส่ --remote = อ่านไฟล์ในเครื่องนี้ (ใช้ทดสอบ หรือรันบนเครื่องที่เช่าแล้วเปิดผ่าน tunnel)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import shlex
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
GPU_QUERY = "nvidia-smi --query-gpu=index,name,utilization.gpu,memory.used,memory.total --format=csv,noheader,nounits"


class Source:
    def __init__(self, remote: str | None, hw: str, evidence: str):
        self.remote = shlex.split(remote) if remote else None
        self.hw, self.evidence = hw, evidence
        self.cache: dict[str, tuple[float, object]] = {}
        self.lock = threading.Lock()

    def sh(self, cmd: str, timeout: float = 8) -> str:
        argv = self.remote + [cmd] if self.remote else ["bash", "-lc", cmd]
        try:
            return subprocess.run(argv, capture_output=True, text=True, timeout=timeout).stdout
        except Exception:
            return ""

    def cached(self, key: str, ttl: float, fn):
        with self.lock:
            hit = self.cache.get(key)
            if hit and time.time() - hit[0] < ttl:
                return hit[1]
        v = fn()
        with self.lock:
            self.cache[key] = (time.time(), v)
        return v

    # ---- ช่อง 2
    def gpu(self):
        def f():
            rows = []
            for line in self.sh(GPU_QUERY, 4).strip().splitlines():
                p = [x.strip() for x in line.split(",")]
                if len(p) >= 5:
                    rows.append({"index": p[0], "name": p[1], "util": _num(p[2]), "mem_used": _num(p[3]),
                                 "mem_total": _num(p[4])})
            return rows
        return self.cached("gpu", 1.5, f)

    # ---- ช่อง 3
    def train(self):
        def f():
            r = f"{self.hw}/results/train"
            out = self.sh(f"cat {r}/train-log.csv 2>/dev/null; echo '@@SPLIT@@'; cat {r}/val-log.csv 2>/dev/null")
            tl, _, vl = out.partition("@@SPLIT@@")
            tr = [x for x in csv.DictReader(io.StringIO(tl.strip()))]
            va = [x for x in csv.DictReader(io.StringIO(vl.strip()))]
            if len(tr) > 600:   # ย่อจุดของกราฟ
                k = len(tr) // 600 + 1
                tr = tr[::k] + [tr[-1]]
            return {"train": [{"step": _num(x.get("step")), "loss": _num(x.get("train_loss"))} for x in tr],
                    "val": [{"step": _num(x.get("step")), "epoch": _num(x.get("epoch")),
                             "loss": _num(x.get("val_loss")), "metric": _num(x.get("val_metric"))} for x in va]}
        return self.cached("train", 8, f)

    # ---- ช่อง 4
    def eval(self):
        def f():
            q = f"{self.hw}/results/quality"
            py = ("import json,sys,collections\n"
                  "q=sys.argv[1];out={}\n"
                  "try: total=max(0,sum(1 for l in open(q+'/manifest.csv') if l.strip())-1)\n"
                  "except Exception: total=None\n"
                  "for name in ('baseline_predictions.jsonl','predictions.jsonl'):\n"
                  "  d={'done':0,'errors':0,'per_upstream':collections.Counter()}\n"
                  "  try:\n"
                  "    for l in open(q+'/'+name):\n"
                  "      if not l.strip(): continue\n"
                  "      r=json.loads(l);d['done']+=1;d['errors']+=1 if r.get('error') else 0\n"
                  "      d['per_upstream'][(r.get('x_upstream') or 'none').split(',')[-1].strip()]+=1\n"
                  "  except FileNotFoundError: pass\n"
                  "  d['per_upstream']=dict(d['per_upstream']);out[name]=d\n"
                  "print(json.dumps({'total':total,'files':out}))\n")
            txt = self.sh(f"python3 -c {shlex.quote(py)} {shlex.quote(q)}")
            try:
                return json.loads(txt)
            except ValueError:
                return {"total": None, "files": {}}
        return self.cached("eval", 3, f)

    # ---- มุมจอ
    def meta(self):
        def f():
            out = self.sh(f"cat {self.hw}/PHASE 2>/dev/null; echo '@@'; git -C {self.evidence} rev-parse --short HEAD 2>/dev/null")
            ph, _, sha = out.partition("@@")
            return {"phase": ph.strip() or "-", "evidence_sha": sha.strip() or "-"}
        return self.cached("meta", 5, f)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def make_handler(src: Source, nonce: str, tag: str):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/state":
                st = {"nonce": nonce, "tag": tag, "server_utc": time.time(), **src.meta(),
                      "gpu": src.gpu(), "train": src.train(), "eval": src.eval(),
                      "vast_mtime": (STATIC / "vast_latest.jpg").stat().st_mtime
                      if (STATIC / "vast_latest.jpg").exists() else None}
                return self.send(200, json.dumps(st).encode(), "application/json")
            if path in ("/", "/index.html"):
                return self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
            if path.startswith("/static/"):
                p = (STATIC / path[len("/static/"):]).resolve()
                if p.is_file() and STATIC.resolve() in p.parents:
                    ct = "image/jpeg" if p.suffix in (".jpg", ".jpeg") else "image/png"
                    return self.send(200, p.read_bytes(), ct)
            return self.send(404, b"not found", "text/plain")
    return H


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--nonce", required=True)
    ap.add_argument("--tag", default="hw-6b-lraogo")
    ap.add_argument("--remote", default=None, help='คำสั่ง ssh ไปเครื่องที่เช่า เช่น "ssh -p 40123 root@1.2.3.4"')
    ap.add_argument("--hw", default="~/hw", help="โฟลเดอร์ hw บนเครื่องที่เช่า (มี PHASE และ results/)")
    ap.add_argument("--evidence", default="~/evidence")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    STATIC.mkdir(exist_ok=True)
    src = Source(a.remote, a.hw, a.evidence)
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(src, a.nonce, a.tag))
    print(f"dashboard → http://{a.host}:{a.port}/", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
