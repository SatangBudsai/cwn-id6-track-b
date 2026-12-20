#!/usr/bin/env python3
"""loadgen.py · ยิงโหลดแบบสตรีม (แทร็ก B) ผ่าน NGINX ตาม protocol การวัด Serving · SupportTriage hw-6b-lraogo

protocol (README_hw.md · การวัด Serving · แทร็ก B):
  - ยิงไปที่ http://127.0.0.1:8080 เสมอ (ผ่าน NGINX) · closed-loop think time 0 · stream true · temperature 0
    max_tokens 256 · stream_options.include_usage · logprobs true · top_logprobs 1 · system prompt เดียวกับ eval
  - ผู้ใช้ u ส่งคำขอครั้งที่ j ด้วย ORDER[(u + j) % len(ORDER)] · ORDER = sorted(ids, key=sha256(f"{NONCE}:{id}"))
  - ขั้น N = 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 · warm-up 10 วินาที + วัด 60 วินาที
  - กติกาหยุด: รันจากขั้นแรก หยุดเมื่อไม่ผ่าน SLO 2 ขั้นติดกัน หรือครบทุกขั้น
  - timeout 60 วินาที นับถึง chunk สุดท้าย · error = HTTP ไม่ใช่ 200 · timeout · เชื่อมต่อไม่ได้
    · สตรีมขาดก่อน [DONE] · completion_tokens < 2
  - เขียน 1 บรรทัดต่อ 1 คำขอ (รวม warm-up และ error) ต่อท้าย results/serving/loadgen_raw.jsonl ขณะรัน
  - ขั้นเดิมของแบบเดิมที่รันซ้ำ → run = 2, 3, … (hw_checker ใช้รอบแรก)
  - หลังทุกขั้นเขียน summary.json ใหม่จาก loadgen_raw.jsonl ทั้งไฟล์ (summarize.py) จึงคำนวณซ้ำได้ตรง

ตัวอย่าง (บนเครื่องที่เช่า · เปลี่ยน phase เป็น load ก่อน):
  bash ai/serve/cluster.sh up-c1 && python3 ai/loadgen/loadgen.py --config c1
  bash ai/serve/cluster.sh up-c2 && python3 ai/loadgen/loadgen.py --config c2
  bash ai/serve/cluster.sh up-c3 && python3 ai/loadgen/loadgen.py --config c3
  หรือรวดเดียว: python3 ai/loadgen/loadgen.py --config c1,c2,c3 --switch-cmd "bash ai/serve/cluster.sh up-{config}"
ทดสอบสั้น: --warmup-s 1 --measure-s 4 --levels 1,2,4
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import json
import os
import shlex
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
APP_DIR = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(APP_DIR / "ai" / "train"))

import summarize as S  # noqa: E402

try:  # system prompt / tag / max_tokens เดียวกับ train และ eval (B09)
    import common as C  # noqa: E402
    DEFAULT_TAG = C.DEFAULT_TAG
    MAX_TOKENS = C.MAX_TOKENS
    HW_ROOT = C.HW_ROOT
except Exception:  # pragma: no cover
    C = None
    DEFAULT_TAG, MAX_TOKENS = "hw-6b-lraogo", 256
    HW_ROOT = Path(os.environ.get("HW_ROOT") or APP_DIR.parent)

LEVELS_B = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
TIMEOUT_S = 60.0
DEFAULT_URL = "http://127.0.0.1:8080"


# ---------------------------------------------------------------- ข้อมูลและ ORDER
def load_manifest(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return [{"id": r["id"].strip(), "sha256": (r.get("sha256") or "").strip()} for r in csv.DictReader(f)]


def make_order(ids: list[str], nonce: str) -> list[str]:
    return sorted(ids, key=lambda i: hashlib.sha256(f"{nonce}:{i}".encode()).hexdigest())


def load_items(hidden_dir: Path, manifest: Path, nonce: str, verify: bool = True) -> tuple[list[str], dict[str, str]]:
    """คืน (ORDER, {id: ข้อความ}) · ตรวจ sha256 ของไฟล์กับ manifest (ไม่ตรง = หยุด)"""
    rows = load_manifest(manifest)
    texts: dict[str, str] = {}
    bad = []
    for r in rows:
        p = hidden_dir / f"{r['id']}.txt"
        if not p.exists():
            cand = sorted(hidden_dir.glob(f"{r['id']}.*"))
            if not cand:
                raise SystemExit(f"ไม่พบไฟล์ของ id {r['id']} ใน {hidden_dir}")
            p = cand[0]
        b = p.read_bytes()
        if verify and r["sha256"] and hashlib.sha256(b).hexdigest() != r["sha256"]:
            bad.append(r["id"])
        texts[r["id"]] = b.decode("utf-8")
    if bad:
        raise SystemExit(f"sha256 ไม่ตรงกับ manifest {len(bad)} ไฟล์ เช่น {bad[:3]}")
    return make_order([r["id"] for r in rows], nonce), texts


def resolve_nonce(cli: str | None) -> str:
    v = cli or os.environ.get("NONCE")
    if not v:
        f = HW_ROOT / "NONCE"
        if f.exists():
            v = f.read_text().strip()
    if not v:
        raise SystemExit("ต้องระบุ --nonce หรือ env NONCE")
    return v


def resolve_api_key(cli: str | None) -> str | None:
    if cli:
        return cli
    if os.environ.get("AI_API_KEY"):
        return os.environ["AI_API_KEY"]
    f = APP_DIR / "ai" / "serve" / ".secrets" / "api_key"
    return f.read_text().strip() if f.exists() else None


def system_prompt() -> str:
    if C is not None:
        return C.load_system_prompt()
    return (APP_DIR / "ai" / "train" / "system_prompt.txt").read_text(encoding="utf-8").strip()


# ---------------------------------------------------------------- คำขอสตรีม 1 ครั้ง
class Target:
    def __init__(self, url: str, api_key: str | None, model: str, sys_prompt: str, max_tokens: int,
                 timeout_s: float = TIMEOUT_S):
        u = urlsplit(url)
        self.host, self.port = u.hostname or "127.0.0.1", u.port or 80
        self.path = (u.path.rstrip("/") or "") + "/v1/chat/completions"
        self.api_key, self.model, self.sys_prompt = api_key, model, sys_prompt
        self.max_tokens, self.timeout_s = max_tokens, timeout_s

    def body(self, text: str) -> bytes:
        return json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": self.sys_prompt},
                         {"role": "user", "content": text.strip()}],
            "stream": True, "stream_options": {"include_usage": True},
            "temperature": 0, "max_tokens": self.max_tokens,
            "logprobs": True, "top_logprobs": 1,
        }, ensure_ascii=False).encode("utf-8")


def stream_request(tg: Target, text: str) -> dict:
    """ส่ง 1 คำขอ คืน dict ของเวลา (epoch วินาที) และผล · ไม่ลองซ้ำ"""
    res = {"status": 0, "request_id": None, "x_upstream": None, "t_start": None, "t_first": None,
           "t_end": None, "completion_tokens": None, "stream_broken": False, "error": None}
    body = tg.body(text)
    headers = {"Content-Type": "application/json", "Accept": "text/event-stream"}
    if tg.api_key:
        headers["Authorization"] = f"Bearer {tg.api_key}"
    conn = http.client.HTTPConnection(tg.host, tg.port, timeout=tg.timeout_s)
    t0 = time.time()
    res["t_start"] = t0
    deadline = t0 + tg.timeout_s
    got_done = False
    started = False
    try:
        conn.request("POST", tg.path, body=body, headers=headers)
        resp = conn.getresponse()
        res["status"] = resp.status
        res["request_id"] = resp.getheader("X-Request-Id")
        res["x_upstream"] = resp.getheader("X-Upstream")
        if resp.status != 200:
            resp.read()
            res["t_end"] = time.time()
            res["error"] = f"http_{resp.status}"
            return res
        started = True
        usage_tokens = None
        n_content = 0
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                raise socket.timeout("deadline")
            if conn.sock is not None:
                conn.sock.settimeout(remaining)
            line = resp.readline()
            if not line:
                break  # ปิดการเชื่อมต่อก่อน [DONE]
            line = line.strip()
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                res["t_end"] = time.time()
                got_done = True
                break
            try:
                obj = json.loads(data)
            except ValueError:
                continue
            for ch in obj.get("choices") or []:
                c = (ch.get("delta") or {}).get("content")
                if c:
                    n_content += 1
                    if res["t_first"] is None:
                        res["t_first"] = time.time()
            u = obj.get("usage")
            if u and u.get("completion_tokens") is not None:
                usage_tokens = int(u["completion_tokens"])
        res["completion_tokens"] = usage_tokens if usage_tokens is not None else (n_content or None)
        if not got_done:
            res["stream_broken"] = True
            res["error"] = "stream_broken"
        elif res["completion_tokens"] is None or res["completion_tokens"] < 2:
            res["error"] = "completion_tokens_lt_2"
        elif res["t_first"] is None:
            res["error"] = "no_content"
    except (socket.timeout, TimeoutError):
        res["error"] = "timeout"
        if started:
            res["stream_broken"] = False  # timeout แยกจากสตรีมขาด
    except (ConnectionError, OSError, http.client.HTTPException) as e:
        if started:
            res["stream_broken"] = True
            res["error"] = f"stream_broken: {type(e).__name__}"
        else:
            res["error"] = f"connect_error: {type(e).__name__}: {e}"
    finally:
        try:
            conn.close()
        except Exception:
            pass
    return res


# ---------------------------------------------------------------- ผู้เขียนไฟล์ raw
class RawWriter:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.f = open(path, "a", encoding="utf-8")
        self.lock = threading.Lock()

    def write(self, row: dict) -> None:
        line = json.dumps(row, ensure_ascii=False) + "\n"
        with self.lock:
            self.f.write(line)
            self.f.flush()

    def close(self):
        self.f.close()


def next_run(raw: Path, config: str, n: int) -> int:
    runs = [int(r["run"]) for r in S.read_jsonl(raw) if r.get("config") == config and int(r.get("n", -1)) == n]
    return max(runs, default=0) + 1


def to_row(tag: str, config: str, n: int, run: int, user: int, item_id: str, level_start: float,
           r: dict, warmup_s: float, measure_s: float) -> dict:
    iso = lambda t: None if t is None else S.iso_ms(t)  # noqa: E731
    row = {
        "tag": tag, "config": config, "n": n, "run": run, "user": user, "item_id": item_id,
        "level_start": S.iso_ms(level_start),
        "request_id": r["request_id"], "x_upstream": r["x_upstream"], "status": r["status"],
        "t_start": iso(r["t_start"]), "t_first": iso(r["t_first"]), "t_end": iso(r["t_end"]),
        "completion_tokens": r["completion_tokens"], "stream_broken": bool(r["stream_broken"]),
        "error": r["error"], "warmup_s": warmup_s, "measure_s": measure_s,
    }
    # ค่าช่วยอ่าน (คิดจากสตริงเวลาในแถวเดียวกัน จึงตรงกับที่ summarize คำนวณซ้ำ)
    if not S.is_error(row):
        row["ttft_ms"] = S.ttft_ms(row)
        row["speed_tps"] = round(S.speed_tps(row), 4)
    return row


# ---------------------------------------------------------------- 1 ขั้น (closed-loop)
def run_level(tg: Target, order: list[str], texts: dict[str, str], writer: RawWriter, *, tag: str,
              config: str, n: int, run: int, warmup_s: float, measure_s: float,
              duration_s: float | None = None, level_start: float | None = None,
              on_tick=None) -> list[dict]:
    """ผู้ใช้ n คนส่งแบบ closed-loop จนครบเวลา · คำขอที่เริ่มก่อนหมดเวลาจะรอจนจบ (≤ timeout)
    คืนแถวที่เขียนของขั้นนี้"""
    total = duration_s if duration_s is not None else warmup_s + measure_s
    ls = level_start if level_start is not None else time.time()
    end_at = ls + total
    rows: list[dict] = []
    rows_lock = threading.Lock()

    def user_loop(u: int):
        j = 0
        while time.time() < end_at:
            item = order[(u + j) % len(order)]
            r = stream_request(tg, texts[item])
            row = to_row(tag, config, n, run, u, item, ls, r, warmup_s, measure_s)
            writer.write(row)
            with rows_lock:
                rows.append(row)
            j += 1

    ths = [threading.Thread(target=user_loop, args=(u,), daemon=True) for u in range(n)]
    for t in ths:
        t.start()
    while any(t.is_alive() for t in ths):
        if on_tick:
            on_tick(time.time() - ls)
        time.sleep(0.2)
    return rows


def write_summary(raw: Path, out: Path, slo: dict) -> dict:
    rows = S.read_jsonl(raw)
    tl = raw.parent / "failover_timeline.json"
    timeline = json.loads(tl.read_text()) if tl.exists() else None
    s = S.build_summary(rows, slo, timeline)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    return s


def common_args(ap: argparse.ArgumentParser) -> None:
    res = HW_ROOT / "results"
    ap.add_argument("--url", default=os.environ.get("LOADGEN_URL", DEFAULT_URL),
                    help="NGINX (ตาม protocol ต้องเป็น http://127.0.0.1:8080)")
    ap.add_argument("--hidden-dir", default=str(HW_ROOT / "hidden_eval"))
    ap.add_argument("--manifest", default=None, help="ค่าเริ่มต้น <hidden-dir>/manifest.csv")
    ap.add_argument("--nonce", default=None, help="หรือ env NONCE / ไฟล์ <hw>/NONCE")
    ap.add_argument("--tag", default=os.environ.get("TAG", DEFAULT_TAG))
    ap.add_argument("--model", default="triage", help="ชื่อโมเดลใน vLLM (triage = โมเดลที่เทรน)")
    ap.add_argument("--api-key", default=None, help="หรือ env AI_API_KEY / ai/serve/.secrets/api_key")
    ap.add_argument("--max-tokens", type=int, default=MAX_TOKENS)
    ap.add_argument("--timeout-s", type=float, default=TIMEOUT_S)
    ap.add_argument("--out-dir", default=str(res / "serving"))
    ap.add_argument("--slo-ttft-ms", type=float, default=S.SLO_DEFAULT["ttft_p95_ms"])
    ap.add_argument("--slo-speed-tps", type=float, default=S.SLO_DEFAULT["speed_p5_tps"])
    ap.add_argument("--no-verify", action="store_true", help="ไม่ตรวจ sha256 ของไฟล์กับ manifest")


def setup(a) -> tuple[Target, list[str], dict[str, str], Path, Path, dict]:
    hidden = Path(a.hidden_dir)
    manifest = Path(a.manifest) if a.manifest else hidden / "manifest.csv"
    order, texts = load_items(hidden, manifest, resolve_nonce(a.nonce), verify=not a.no_verify)
    tg = Target(a.url, resolve_api_key(a.api_key), a.model, system_prompt(), a.max_tokens, a.timeout_s)
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    slo = {"ttft_p95_ms": a.slo_ttft_ms, "speed_p5_tps": a.slo_speed_tps, "error_rate_pct_lt": 1.0}
    return tg, order, texts, out_dir / "loadgen_raw.jsonl", out_dir / "summary.json", slo


def log(msg: str) -> None:
    print(f"[loadgen {time.strftime('%H:%M:%S', time.gmtime())}Z] {msg}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    common_args(ap)
    ap.add_argument("--config", default="c3", help="c1 · c2 · c3 หรือหลายค่าคั่นด้วย comma")
    ap.add_argument("--levels", default=",".join(map(str, LEVELS_B)))
    ap.add_argument("--warmup-s", type=float, default=float(S.WARMUP_S))
    ap.add_argument("--measure-s", type=float, default=float(S.MEASURE_S))
    ap.add_argument("--switch-cmd", default=None,
                    help='คำสั่งเปลี่ยนแบบก่อนเริ่มแต่ละ config เช่น "bash ai/serve/cluster.sh up-{config}"')
    ap.add_argument("--fail-stop", type=int, default=2, help="หยุดเมื่อไม่ผ่าน SLO ติดกันกี่ขั้น (protocol = 2)")
    a = ap.parse_args()

    tg, order, texts, raw, summ, slo = setup(a)
    levels = [int(x) for x in a.levels.split(",") if x.strip()]
    configs = [c.strip() for c in a.config.split(",") if c.strip()]
    for c in configs:
        if c not in S.CONFIGS:
            raise SystemExit(f"config ไม่รู้จัก: {c}")
    if (a.warmup_s, a.measure_s) != (S.WARMUP_S, S.MEASURE_S):
        log(f"คำเตือน: warm-up {a.warmup_s}s + วัด {a.measure_s}s ไม่ใช่ protocol (10 + 60) · ใช้ทดสอบเท่านั้น")
    log(f"เป้าหมาย {a.url} · โมเดล {a.model} · {len(order)} รายการ · raw → {raw}")
    writer = RawWriter(raw)
    try:
        for cfg in configs:
            if a.switch_cmd:
                cmd = a.switch_cmd.format(config=cfg)
                log(f"เปลี่ยนเป็น {cfg}: {cmd}")
                subprocess.run(shlex.split(cmd), check=True)
            fails = 0
            for n in levels:
                run = next_run(raw, cfg, n)
                log(f"{cfg} N={n} run={run} เริ่ม (warm-up {a.warmup_s:g}s + วัด {a.measure_s:g}s)")
                rows = run_level(tg, order, texts, writer, tag=a.tag, config=cfg, n=n, run=run,
                                 warmup_s=a.warmup_s, measure_s=a.measure_s)
                st = S.level_stats(rows, slo, a.warmup_s, a.measure_s)
                log(f"{cfg} N={n}: นับ {st['requests']} · error {st['error_rate_pct']}% · "
                    f"ttft p95 {st['ttft_p95_ms']} ms · speed p5 {st['speed_p5_tps']} tok/s · "
                    f"{st['throughput_rps']} rps · {'ผ่าน' if st['pass'] else 'ไม่ผ่าน'}")
                write_summary(raw, summ, slo)
                fails = 0 if st["pass"] else fails + 1
                if fails >= a.fail_stop:
                    log(f"{cfg}: ไม่ผ่าน SLO {fails} ขั้นติดกัน → หยุด")
                    break
    finally:
        writer.close()
    s = write_summary(raw, summ, slo)
    log("summary → " + str(summ) + " · " + " · ".join(f"{c} ความจุ {s[c]['capacity']}" for c in S.CONFIGS if c in s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
