#!/usr/bin/env python3
"""steplib.py · ตัวช่วยของ session.sh (ใช้แค่ไลบรารีมาตรฐาน · รันบนเครื่องที่เช่า)

คำสั่งย่อย (ทุกคำสั่งออก exit 0 = ใช่/สำเร็จ · 1 = ไม่ใช่/ไม่ครบ · 2 = ใช้ผิด):
  hb-wait      --live D --phase P --after EPOCH --timeout S   รอจน heartbeat มีบรรทัดของ phase P ที่เวลา > EPOCH
  hb-age       --live D                                       อายุ (วินาที) ของ heartbeat บรรทัดล่าสุด
  hb-has       --live D --sha a,b [--not-phase teardown]      sha256 ทุกค่าปรากฏใน heartbeat แล้ว
  hb-push      --live D [--max-age-min 11]                    push ล่าสุดของ recorder สำเร็จและไม่เก่าเกิน (ช่อง last_push*)
  remote-hb    --repo E --phase P [--timeout S]               fetch origin/evidence-live จนไฟล์ heartbeat บน remote มี phase P
  last-ts      --csv F [--col ts_utc]                         epoch ของเวลาล่าสุดในคอลัมน์
  data-done    --results R --work W --seed S --tag T [--fake] ข้อมูลของขั้น data ครบและเป็นของ SEED นี้
  train-done   --results R --tag T                            ผลเทรนครบ (model-card · adapter.tar.gz sha ตรง · log)
  eval-status  --results R --manifest M [--fake]              สถานะไฟล์ผลของช่วง eval (JSON)
  load-next    --raw F --config C [--levels ..]               ขั้น N ถัดไปของแบบ C ตามกติกาหยุด หรือ done
  failover-status --serving D                                 none · partial · done
  c1-items     --hidden H --manifest M --nonce N --out F --ids F   10 รายการแรกของ ORDER (ขั้น C1)
  frames-index --frames D --out F                             ตาราง name,sha256,bytes,mtime_utc ของภาพ timelapse
  results-vs-hb --results R --live D                          sha256 ปัจจุบันของทุกไฟล์ใน results อยู่ใน heartbeat
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
AI_DIR = HERE.parent
sys.path.insert(0, str(AI_DIR / "loadgen"))
sys.path.insert(0, str(AI_DIR / "train"))

HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
TS_KEYS = ("ts_utc", "ts", "time_utc", "utc", "time", "timestamp")
LEVELS_B = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]


# ---------------------------------------------------------------- เวลา · hash
def parse_ts(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) / (1000.0 if v > 1e12 else 1.0)
    s = str(v).strip()
    if not s:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return parse_ts(float(s))
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()


def iso(ts: float) -> str:
    d = datetime.fromtimestamp(ts, tz=timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{d.microsecond // 1000:03d}Z"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- heartbeat
def hb_lines(live: Path) -> list[tuple[dict, str]]:
    p = live / "heartbeat.jsonl"
    out = []
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            out.append((json.loads(line), line))
        except ValueError:
            continue
    return out


def hb_ts(rec: dict) -> float | None:
    for k in TS_KEYS:
        if k in rec:
            t = parse_ts(rec[k])
            if t is not None:
                return t
    return None


def cmd_hb_wait(a) -> int:
    live, deadline = Path(a.live), time.time() + a.timeout
    while True:
        for rec, _ in reversed(hb_lines(live)[-200:]):
            t = hb_ts(rec)
            if rec.get("phase") == a.phase and t is not None and t > a.after:
                print(f"heartbeat phase={a.phase} {iso(t)}")
                return 0
        if time.time() >= deadline:
            print(f"ไม่พบ heartbeat phase={a.phase} หลัง {iso(a.after)} ภายใน {a.timeout:.0f} วินาที", file=sys.stderr)
            return 1
        time.sleep(2)


def cmd_hb_age(a) -> int:
    lines = hb_lines(Path(a.live))
    t = hb_ts(lines[-1][0]) if lines else None
    if t is None:
        print(-1)
        return 1
    print(int(time.time() - t))
    return 0


def cmd_hb_has(a) -> int:
    want = {s.strip().lower() for s in a.sha.split(",") if s.strip()}
    seen = set()
    for rec, line in hb_lines(Path(a.live)):
        if a.not_phase and rec.get("phase") == a.not_phase:
            break
        seen.update(HEX64.findall(line))
    miss = sorted(want - seen)
    for s in sorted(want):
        print(("พบ " if s in seen else "ไม่พบ ") + s)
    return 0 if not miss else 1


def cmd_hb_push(a) -> int:
    """recorder 1.0-rc1 เขียน last_push (ok · push-failed: … · commit-failed: … · none) และ last_push_ok_utc ทุกบรรทัด"""
    lines = hb_lines(Path(a.live))
    if not lines:
        print("ไม่มี heartbeat")
        return 1
    rec = lines[-1][0]
    st, ok_ts = rec.get("last_push"), parse_ts(rec.get("last_push_ok_utc"))
    age = (time.time() - ok_ts) / 60 if ok_ts else None
    print(f"last_push={st} · push สำเร็จล่าสุด {iso(ok_ts) if ok_ts else '-'}"
          + (f" ({age:.1f} นาทีก่อน)" if age is not None else ""))
    return 0 if st == "ok" and age is not None and age <= a.max_age_min else 1


def cmd_remote_hb(a) -> int:
    import subprocess
    g = ["git", "-C", a.repo]
    deadline, msg = time.time() + a.timeout, ""
    while True:
        r = subprocess.run(g + ["fetch", "-q", "origin", "evidence-live"], capture_output=True, text=True, timeout=90)
        if r.returncode != 0:
            msg = "fetch ไม่สำเร็จ: " + r.stderr.strip()[:200]
        else:
            r = subprocess.run(g + ["show", "origin/evidence-live:evidence/live/heartbeat.jsonl"],
                               capture_output=True, text=True, timeout=60)
            n = sum(1 for ln in r.stdout.splitlines() if f'"phase":"{a.phase}"' in ln or f'"phase": "{a.phase}"' in ln)
            msg = f"origin/evidence-live: heartbeat {len(r.stdout.splitlines())} บรรทัด · phase={a.phase} {n} บรรทัด"
            if n:
                print(msg)
                return 0
        if time.time() >= deadline:
            print(msg, file=sys.stderr)
            return 1
        time.sleep(5)


# ---------------------------------------------------------------- train / data
def read_csv(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cmd_last_ts(a) -> int:
    ts = [parse_ts(r.get(a.col)) for r in read_csv(Path(a.csv))]
    ts = [t for t in ts if t is not None]
    if not ts:
        print(0)
        return 1
    print(f"{max(ts):.3f}")
    return 0


def cmd_data_done(a) -> int:
    res, work = Path(a.results), Path(a.work)
    try:
        meta = json.loads((work / "data-meta.json").read_text())
        split = json.loads((res / "train" / "split.json").read_text())
    except (OSError, ValueError) as e:
        print(f"ยังไม่มีข้อมูล: {e}")
        return 1
    want = (64, 16) if a.fake else (8000, 800)
    ok = (meta.get("seed") == a.seed and meta.get("tag") == a.tag and bool(meta.get("smoke")) == a.fake
          and (len(split.get("train", [])), len(split.get("val", []))) == want
          and (work / "train.jsonl").exists() and (work / "val.jsonl").exists())
    print(f"data seed={meta.get('seed')} tag={meta.get('tag')} train={len(split.get('train', []))} "
          f"val={len(split.get('val', []))} → {'ครบ' if ok else 'ไม่ตรง'}")
    return 0 if ok else 1


def cmd_train_done(a) -> int:
    tr = Path(a.results) / "train"
    try:
        card = json.loads((tr / "model-card.json").read_text())
        cfg = json.loads((tr / "train-config.json").read_text())
    except (OSError, ValueError) as e:
        print(f"ยังไม่ครบ: {e}")
        return 1
    probs = []
    if card.get("tag") != a.tag or cfg.get("tag") != a.tag:
        probs.append("tag ไม่ตรง")
    if not cfg.get("selected_checkpoint"):
        probs.append("train-config ยังไม่มี selected_checkpoint")
    for f in card.get("files", []):
        p = tr / "weights" / f["name"]
        if not p.exists():
            probs.append(f"ไม่มี {p}")
        elif p.stat().st_size != f.get("bytes") or sha256_file(p) != f.get("sha256"):
            probs.append(f"{p.name} sha256/ขนาดไม่ตรง model-card")
    if not card.get("files"):
        probs.append("model-card ไม่มี files")
    if not (tr / "weights" / "adapter" / "adapter_config.json").exists():
        probs.append("ไม่มี weights/adapter/adapter_config.json")
    if len(read_csv(tr / "train-log.csv")) < 1 or len(read_csv(tr / "val-log.csv")) < 1:
        probs.append("train-log.csv หรือ val-log.csv ว่าง")
    print("train ครบ" if not probs else "train ไม่ครบ: " + " · ".join(probs))
    return 0 if not probs else 1


# ---------------------------------------------------------------- eval
def manifest_ids(p: Path) -> list[str]:
    with open(p, newline="", encoding="utf-8") as f:
        return [r["id"].strip() for r in csv.DictReader(f)]


def jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                out.append({"_bad": True})
    return out


def cmd_eval_status(a) -> int:
    res = Path(a.results)
    ids = set(manifest_ids(Path(a.manifest)))
    st = {}
    for name in ("baseline_predictions.jsonl", "predictions.jsonl"):
        rows = jsonl(res / "quality" / name)
        got = [r.get("id") for r in rows]
        st[name] = {"lines": len(rows), "complete": set(got) == ids and len(got) == len(ids),
                    "dup": len(got) - len(set(got)), "errors": sum(1 for r in rows if r.get("error"))}
    n_val = 16 if a.fake else 800
    vrows = jsonl(res / "train" / "val_predictions.jsonl")
    st["val_predictions.jsonl"] = {"lines": len(vrows),
                                   "complete": len(vrows) == 2 * n_val and (res / "train" / "val_metrics.json").exists(),
                                   "errors": sum(1 for r in vrows if r.get("error"))}
    st["all_complete"] = all(v["complete"] for v in st.values() if isinstance(v, dict))
    print(json.dumps(st, ensure_ascii=False))
    return 0 if st["all_complete"] else 1


# ---------------------------------------------------------------- load
def cmd_load_next(a) -> int:
    import summarize as S  # นิยามเดียวกับ loadgen/summarize.py
    rows = [r for r in S.read_jsonl(Path(a.raw)) if r.get("config") == a.config] if Path(a.raw).exists() else []
    levels = [int(x) for x in a.levels.split(",")]
    slo = {"ttft_p95_ms": a.slo_ttft_ms, "speed_p5_tps": a.slo_speed_tps, "error_rate_pct_lt": 1.0}
    fails = 0
    for n in levels:
        lv = [r for r in rows if int(r.get("n", -1)) == n and int(r.get("run", 1)) == 1]
        if not lv:
            later = [m for m in levels if m > n and any(int(r.get("n", -1)) == m for r in rows)]
            if later:
                print(f"ผิดลำดับ: มีขั้น {later} แต่ไม่มีขั้น {n}", file=sys.stderr)
            print(n)
            return 0
        w = float(lv[0].get("warmup_s", S.WARMUP_S))
        m = float(lv[0].get("measure_s", S.MEASURE_S))
        st = S.level_stats(lv, slo, w, m)
        fails = 0 if st["pass"] else fails + 1
        print(f"  {a.config} N={n}: นับ {st['requests']} · {'ผ่าน' if st['pass'] else 'ไม่ผ่าน'}", file=sys.stderr)
        if fails >= 2:
            break
    print("done")
    return 0


def cmd_failover_status(a) -> int:
    d = Path(a.serving)
    tl_p, raw_p = d / "failover_timeline.json", d / "loadgen_raw.jsonl"
    if not tl_p.exists():
        print("none")
        return 1
    try:
        tl = json.loads(tl_p.read_text())
    except ValueError:
        print("partial")
        return 1
    rows = [r for r in jsonl(raw_p) if r.get("config") == "failover" and int(r.get("run", 0)) == 1]
    t0 = parse_ts(tl.get("t0_utc"))
    last = max((parse_ts(r.get("t_start")) or 0 for r in rows), default=0)
    ok = bool(tl.get("stop_utc")) and t0 is not None and rows and last >= t0 + float(tl.get("duration_s", 90)) - 10
    print("done" if ok else "partial")
    return 0 if ok else 1


# ---------------------------------------------------------------- C1
def cmd_c1_items(a) -> int:
    import loadgen as L
    order, texts = L.load_items(Path(a.hidden), Path(a.manifest), a.nonce)
    first = order[:a.n]
    with open(a.out, "w", encoding="utf-8") as f:
        for i in first:
            t = " ".join(texts[i].split())     # 1 บรรทัดต่อ 1 ข้อความใน submit-text
            if t != texts[i].strip():
                print(f"[warn] {i}: ยุบขึ้นบรรทัดใหม่/ช่องว่างในข้อความเพื่อวางเป็น 1 บรรทัด", file=sys.stderr)
            f.write(t + "\n")
    Path(a.ids).write_text("\n".join(first) + "\n", encoding="utf-8")
    os.chmod(a.out, 0o600)
    print(f"{len(first)} รายการแรกของ ORDER → {a.out}")
    return 0


# ---------------------------------------------------------------- pack
def cmd_frames_index(a) -> int:
    d = Path(a.frames)
    rows = []
    for p in sorted(d.glob("*.jpg")):
        st = p.stat()
        rows.append({"name": p.name, "sha256": sha256_file(p), "bytes": st.st_size, "mtime_utc": iso(st.st_mtime)})
    tmp = Path(a.out + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["name", "sha256", "bytes", "mtime_utc"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(a.out)
    print(f"{len(rows)} ภาพ → {a.out}")
    return 0


def cmd_results_vs_hb(a) -> int:
    seen = set()
    for _, line in hb_lines(Path(a.live)):
        seen.update(HEX64.findall(line))
    bad, n = [], 0
    for p in sorted(Path(a.results).rglob("*")):
        if not p.is_file() or p.is_symlink() or p.name.endswith(".tmp"):
            continue
        n += 1
        if sha256_file(p) not in seen:
            bad.append(str(p.relative_to(a.results)))
    print(f"ไฟล์ใน results {n} ไฟล์ · sha256 ปัจจุบันยังไม่อยู่ใน heartbeat {len(bad)} ไฟล์")
    for b in bad[:30]:
        print("  - " + b)
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("hb-wait"); p.add_argument("--live", required=True); p.add_argument("--phase", required=True)
    p.add_argument("--after", type=float, required=True); p.add_argument("--timeout", type=float, default=90)
    p = sub.add_parser("hb-age"); p.add_argument("--live", required=True)
    p = sub.add_parser("hb-has"); p.add_argument("--live", required=True); p.add_argument("--sha", required=True)
    p.add_argument("--not-phase", default=None)
    p = sub.add_parser("hb-push"); p.add_argument("--live", required=True); p.add_argument("--max-age-min", type=float, default=11)
    p = sub.add_parser("remote-hb"); p.add_argument("--repo", required=True); p.add_argument("--phase", required=True)
    p.add_argument("--timeout", type=float, default=90)
    p = sub.add_parser("last-ts"); p.add_argument("--csv", required=True); p.add_argument("--col", default="ts_utc")
    p = sub.add_parser("data-done"); p.add_argument("--results", required=True); p.add_argument("--work", required=True)
    p.add_argument("--seed", type=int, required=True); p.add_argument("--tag", required=True)
    p.add_argument("--fake", action="store_true")
    p = sub.add_parser("train-done"); p.add_argument("--results", required=True); p.add_argument("--tag", required=True)
    p = sub.add_parser("eval-status"); p.add_argument("--results", required=True)
    p.add_argument("--manifest", required=True); p.add_argument("--fake", action="store_true")
    p = sub.add_parser("load-next"); p.add_argument("--raw", required=True); p.add_argument("--config", required=True)
    p.add_argument("--levels", default=",".join(map(str, LEVELS_B)))
    p.add_argument("--slo-ttft-ms", type=float, default=2000.0); p.add_argument("--slo-speed-tps", type=float, default=15.0)
    p = sub.add_parser("failover-status"); p.add_argument("--serving", required=True)
    p = sub.add_parser("c1-items"); p.add_argument("--hidden", required=True); p.add_argument("--manifest", required=True)
    p.add_argument("--nonce", required=True); p.add_argument("--out", required=True); p.add_argument("--ids", required=True)
    p.add_argument("--n", type=int, default=10)
    p = sub.add_parser("frames-index"); p.add_argument("--frames", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("results-vs-hb"); p.add_argument("--results", required=True); p.add_argument("--live", required=True)
    a = ap.parse_args()
    fn = {"hb-wait": cmd_hb_wait, "hb-age": cmd_hb_age, "hb-has": cmd_hb_has, "hb-push": cmd_hb_push, "remote-hb": cmd_remote_hb,
          "last-ts": cmd_last_ts,
          "data-done": cmd_data_done, "train-done": cmd_train_done, "eval-status": cmd_eval_status,
          "load-next": cmd_load_next, "failover-status": cmd_failover_status, "c1-items": cmd_c1_items,
          "frames-index": cmd_frames_index, "results-vs-hb": cmd_results_vs_hb}[a.cmd]
    return fn(a)


if __name__ == "__main__":
    sys.exit(main())
