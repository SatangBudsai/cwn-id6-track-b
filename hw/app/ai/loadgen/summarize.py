#!/usr/bin/env python3
"""summarize.py · คำนวณ summary.json จาก loadgen_raw.jsonl (+ failover_timeline.json) ตามนิยามของ hw_checker

นิยาม (README_hw.md · การวัด Serving · แทร็ก B):
  - คำขอที่นับของ 1 ขั้น = t_start ∈ [level_start + warmup, level_start + warmup + measure)
  - error rate = error ที่นับ ÷ คำขอที่นับ × 100
  - percentile nearest-rank บนคำขอที่นับและสำเร็จ: xs เรียงน้อยไปมาก · p(q) = xs[ceil(q·len) − 1]
  - throughput = สำเร็จที่นับ ÷ measure · tokens_per_s = Σ completion_tokens ของสำเร็จที่นับ ÷ measure
  - ttft_ms = t_first − t_start · speed_tps = (completion_tokens − 1) ÷ max(t_end − t_first, 0.001) วินาที
  - SLO ผ่าน = ttft p95 ≤ slo.ttft_p95_ms และ speed p5 ≥ slo.speed_p5_tps และ error rate < 1%
  - ความจุ = N สูงสุดที่ผ่าน (ใช้รอบแรก run=1 ของแต่ละขั้น) · ไม่มีขั้นผ่าน = 0
ทุกค่าคิดจากเวลาแบบสตริง ISO ละเอียดมิลลิวินาทีที่อยู่ในไฟล์ จึงคำนวณซ้ำได้ตรงจากข้อมูลดิบ

ใช้:  python3 summarize.py --raw results/serving/loadgen_raw.jsonl --out results/serving/summary.json
      python3 summarize.py --selftest      (ตรวจนิยาม percentile กับตัวอย่าง 20 ค่าในโจทย์)
      python3 summarize.py --check results/serving/summary.json --raw ...   (เทียบค่าที่รายงานกับค่าที่คำนวณซ้ำ)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

SLO_DEFAULT = {"ttft_p95_ms": 2000, "speed_p5_tps": 15.0, "error_rate_pct_lt": 1.0}
WARMUP_S = 10
MEASURE_S = 60
CONFIGS = ("c1", "c2", "c3")


# ---------------------------------------------------------------- เวลา
def iso_ms(ts: float) -> str:
    """epoch วินาที → '2026-12-20T08:15:30.123Z' (ปัดลงระดับมิลลิวินาที)"""
    ms = int(math.floor(ts * 1000))
    dt = datetime.fromtimestamp(ms // 1000, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S") + f".{ms % 1000:03d}Z"


def parse_ms(s: str | None) -> int | None:
    """สตริง ISO UTC → epoch มิลลิวินาที (จำนวนเต็ม · คำนวณซ้ำได้ตรง)"""
    if s is None:
        return None
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    # timestamp() ของ datetime ที่มีไมโครวินาที → ปัดให้เป็น ms จำนวนเต็มแบบไม่คลาด
    whole = int(dt.replace(microsecond=0).timestamp())
    return whole * 1000 + dt.microsecond // 1000


# ---------------------------------------------------------------- ค่าต่อคำขอ
def percentile(xs: list[float], q) -> float | None:
    """nearest-rank: xs เรียงน้อยไปมาก · p(q) = xs[ceil(q × len(xs)) − 1] (q เป็นทศนิยมฐานสิบ เช่น '0.95')"""
    if not xs:
        return None
    ys = sorted(xs)
    k = math.ceil(Fraction(str(q)) * len(ys))
    k = min(max(k, 1), len(ys))
    return ys[k - 1]


def is_error(r: dict) -> bool:
    if r.get("error"):
        return True
    if r.get("status") != 200 or r.get("stream_broken"):
        return True
    if r.get("t_first") is None or r.get("t_end") is None:
        return True
    ct = r.get("completion_tokens")
    return ct is None or ct < 2


def ttft_ms(r: dict) -> int:
    return parse_ms(r["t_first"]) - parse_ms(r["t_start"])


def speed_tps(r: dict) -> float:
    dt = max((parse_ms(r["t_end"]) - parse_ms(r["t_first"])) / 1000.0, 0.001)
    return (r["completion_tokens"] - 1) / dt


# ---------------------------------------------------------------- ค่าต่อขั้น
def level_window(rows: list[dict], warmup_s: float, measure_s: float) -> tuple[int, int]:
    ls = parse_ms(rows[0]["level_start"])
    return ls + int(round(warmup_s * 1000)), ls + int(round((warmup_s + measure_s) * 1000))


def level_stats(rows: list[dict], slo: dict, warmup_s: float = WARMUP_S, measure_s: float = MEASURE_S) -> dict:
    """rows = ทุกคำขอของ (config, n, run) เดียวกัน"""
    a, b = level_window(rows, warmup_s, measure_s)
    counted = [r for r in rows if a <= parse_ms(r["t_start"]) < b]
    ok = [r for r in counted if not is_error(r)]
    n_err = len(counted) - len(ok)
    err_pct = (n_err / len(counted) * 100.0) if counted else 100.0
    ttft_p95 = percentile([ttft_ms(r) for r in ok], "0.95")
    speed_p5 = percentile([speed_tps(r) for r in ok], "0.05")
    tokens = sum(r["completion_tokens"] for r in ok)
    passed = bool(counted) and ttft_p95 is not None and speed_p5 is not None \
        and ttft_p95 <= slo["ttft_p95_ms"] and speed_p5 >= slo["speed_p5_tps"] \
        and err_pct < slo.get("error_rate_pct_lt", 1.0)
    return {
        "n": rows[0]["n"], "run": rows[0]["run"],
        "requests": len(counted), "errors": n_err, "ok": len(ok),
        "error_rate_pct": round(err_pct, 4),
        "throughput_rps": round(len(ok) / measure_s, 4),
        "ttft_p95_ms": ttft_p95,
        "speed_p5_tps": None if speed_p5 is None else round(speed_p5, 4),
        "tokens_per_s": round(tokens / measure_s, 4),
        "pass": passed,
    }


def group_levels(rows: list[dict], config: str) -> dict[tuple[int, int], list[dict]]:
    g: dict[tuple[int, int], list[dict]] = {}
    for r in rows:
        if r.get("config") == config:
            g.setdefault((int(r["n"]), int(r["run"])), []).append(r)
    return g


def config_summary(rows: list[dict], config: str, slo: dict, warmup_s=None, measure_s=None) -> dict | None:
    g = group_levels(rows, config)
    if not g:
        return None
    levels = []
    for (n, run), rs in sorted(g.items()):
        w = warmup_s if warmup_s is not None else rs[0].get("warmup_s", WARMUP_S)
        m = measure_s if measure_s is not None else rs[0].get("measure_s", MEASURE_S)
        levels.append(level_stats(rs, slo, w, m))
    first = [lv for lv in levels if lv["run"] == 1]
    cap = max((lv["n"] for lv in first if lv["pass"]), default=0)
    return {"capacity": cap, "levels": levels}


# ---------------------------------------------------------------- failover
def failover_summary(rows: list[dict], timeline: dict | None, run: int = 1) -> dict | None:
    fo = [r for r in rows if r.get("config") == "failover" and int(r.get("run", 1)) == run]
    if not fo:
        return None
    t0 = parse_ms(timeline["t0_utc"]) if timeline and timeline.get("t0_utc") else parse_ms(fo[0]["level_start"])
    stop = parse_ms(timeline["stop_utc"]) if timeline and timeline.get("stop_utc") else t0 + 30_000
    out = {"n_users": int(fo[0]["n"]), "run": run, "requests": len(fo)}
    for k in ("0_30", "30_40", "40_90"):
        out[f"errors_{k}"] = 0
        out[f"stream_broken_{k}"] = 0
        out[f"requests_{k}"] = 0
    for r in fo:
        ts = parse_ms(r["t_start"])
        rel = ts - t0
        te = parse_ms(r["t_end"]) if r.get("t_end") else None
        if rel < 30_000:
            # เริ่มก่อนวินาทีที่ 30 แต่ยังไม่จบตอนหยุด upstream → นับเป็นช่วง [30, 40)
            k = "30_40" if (ts < stop and (te is None or te > stop)) else "0_30"
        elif rel < 40_000:
            k = "30_40"
        elif rel < 90_000:
            k = "40_90"
        else:
            continue
        out[f"requests_{k}"] += 1
        if is_error(r):
            out[f"errors_{k}"] += 1
        if r.get("stream_broken"):
            out[f"stream_broken_{k}"] += 1
    out["pass"] = out["errors_40_90"] == 0 and out["requests_40_90"] > 0
    return out


# ---------------------------------------------------------------- รวม
def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def build_summary(rows: list[dict], slo: dict, timeline: dict | None, tag: str | None = None,
                  warmup_s=None, measure_s=None) -> dict:
    s: dict = {"tag": tag or (rows[0].get("tag") if rows else None), "slo": slo}
    for c in CONFIGS:
        cs = config_summary(rows, c, slo, warmup_s, measure_s)
        if cs is not None:
            s[c] = cs
    fo = failover_summary(rows, timeline)
    if fo is not None:
        s["failover"] = fo
    return s


def compare(reported: dict, recomputed: dict) -> list[str]:
    """เทียบค่าตามเกณฑ์ hw_checker: ต่างไม่เกิน 1% · capacity และจำนวน error ต้องเท่ากันพอดี"""
    bad = []

    def close(a, b):
        if a is None or b is None:
            return a == b
        if isinstance(a, bool) or isinstance(b, bool):
            return a == b
        return abs(a - b) <= 0.01 * abs(b) + 1e-9

    for c in CONFIGS:
        if c not in recomputed:
            continue
        if c not in reported:
            bad.append(f"{c}: ไม่มีใน summary"); continue
        if reported[c]["capacity"] != recomputed[c]["capacity"]:
            bad.append(f"{c}.capacity {reported[c]['capacity']} != {recomputed[c]['capacity']}")
        rl = {(lv["n"], lv["run"]): lv for lv in reported[c]["levels"]}
        for lv in recomputed[c]["levels"]:
            r = rl.get((lv["n"], lv["run"]))
            if r is None:
                bad.append(f"{c} n={lv['n']} run={lv['run']}: ไม่มีใน summary"); continue
            for k, v in lv.items():
                if k in ("errors", "requests", "ok", "pass", "n", "run"):
                    if r.get(k) != v:
                        bad.append(f"{c} n={lv['n']} {k}: {r.get(k)} != {v}")
                elif not close(r.get(k), v):
                    bad.append(f"{c} n={lv['n']} {k}: {r.get(k)} != {v}")
    if "failover" in recomputed:
        for k, v in recomputed["failover"].items():
            if reported.get("failover", {}).get(k) != v:
                bad.append(f"failover.{k}: {reported.get('failover', {}).get(k)} != {v}")
    return bad


def selftest() -> None:
    xs = [float(v) for v in range(1, 21)]   # 20 ค่า: 1..20
    import random
    sh = xs[:]
    random.Random(0).shuffle(sh)
    assert percentile(sh, "0.95") == 19.0, "p95 ของ 20 ค่าต้องเป็นค่าลำดับที่ 19"
    assert percentile(sh, "0.05") == 1.0, "p5 ของ 20 ค่าต้องเป็นค่าลำดับที่ 1"
    assert percentile([5.0], "0.95") == 5.0 and percentile([], "0.95") is None
    assert percentile(list(range(1, 101)), "0.95") == 95 and percentile(list(range(1, 101)), "0.05") == 5
    assert percentile(list(range(1, 22)), "0.95") == 20   # ceil(19.95)=20
    assert percentile(list(range(1, 22)), "0.05") == 2    # ceil(1.05)=2
    t = 1766220930.1239
    assert iso_ms(t) == "2025-12-20T08:55:30.123Z" and parse_ms(iso_ms(t)) == 1766220930123
    print("selftest PASS · 20 ค่า: p95 = ค่าลำดับที่ 19 · p5 = ค่าลำดับที่ 1")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--raw", default="results/serving/loadgen_raw.jsonl")
    ap.add_argument("--timeline", default=None, help="failover_timeline.json (ค่าเริ่มต้น: ข้าง raw)")
    ap.add_argument("--out", default=None, help="summary.json (ค่าเริ่มต้น: ข้าง raw)")
    ap.add_argument("--slo-ttft-ms", type=float, default=SLO_DEFAULT["ttft_p95_ms"])
    ap.add_argument("--slo-speed-tps", type=float, default=SLO_DEFAULT["speed_p5_tps"])
    ap.add_argument("--warmup-s", type=float, default=None, help="ทับค่าในไฟล์ (ปกติอ่านจากแถว · ไม่มี = 10)")
    ap.add_argument("--measure-s", type=float, default=None, help="ทับค่าในไฟล์ (ปกติอ่านจากแถว · ไม่มี = 60)")
    ap.add_argument("--check", metavar="SUMMARY", help="ไม่เขียนไฟล์ · เทียบ SUMMARY กับค่าที่คำนวณซ้ำ")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest(); return 0
    raw = Path(a.raw)
    rows = read_jsonl(raw)
    tl_path = Path(a.timeline) if a.timeline else raw.parent / "failover_timeline.json"
    timeline = json.loads(tl_path.read_text()) if tl_path.exists() else None
    slo = {"ttft_p95_ms": a.slo_ttft_ms, "speed_p5_tps": a.slo_speed_tps, "error_rate_pct_lt": 1.0}
    rep = json.loads(Path(a.check).read_text()) if a.check else None
    if rep and isinstance(rep.get("slo"), dict):
        slo = rep["slo"]   # เทียบด้วย SLO ชุดที่รายงานไว้
    s = build_summary(rows, slo, timeline, warmup_s=a.warmup_s, measure_s=a.measure_s)
    if a.check:
        bad = compare(rep, s)
        if bad:
            print("CHECK FAIL"); [print("  -", b) for b in bad]; return 1
        print(f"CHECK PASS · {a.check} ตรงกับค่าที่คำนวณซ้ำจาก {raw} ({len(rows)} แถว)")
        return 0
    out = Path(a.out) if a.out else raw.parent / "summary.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out)
    caps = " · ".join(f"{c}={s[c]['capacity']}" for c in CONFIGS if c in s)
    print(f"summary → {out} · ความจุ {caps or '-'}" + (f" · failover pass={s['failover']['pass']}" if "failover" in s else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
