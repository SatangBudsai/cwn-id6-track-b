#!/usr/bin/env python3
"""check_evidence.py · ตรวจหลักฐานแบบ hw_checker ด้วยตัวเอง (K1 K2 K3 K4 K5 K7 K8 K9 K10 K11 K15) จากไฟล์ผลจริง

เขียนแยกจากโค้ดที่สร้างไฟล์ (ไม่ import ai/loadgen · ai/train) เพื่อไม่ให้ "ตรวจด้วยสูตรเดียวกับที่เขียน" · ใช้แค่ไลบรารีมาตรฐาน
นิยามตาม README_hw.md (การวัดคุณภาพ · การวัด Serving · ระบบหลักฐาน · K1–K15) และ PROBLEM.md ข้อ 4 ข้อ 6 ของ SupportTriage

  python3 check_evidence.py --results ~/hw/results --evidence ~/evidence [--app ~/hw/app] [--nonce …] [--tag …]
        [--hidden-truth truth.csv]  (id,category[,intent] · ไม่มีเฉลยลับจริง จึงใช้กับข้อมูลซ้อม หรือข้ามส่วนคะแนน)
        [--only K5,K7] [--json out.json] [--nginx-tz-offset-h 0]
exit 0 = ไม่มี FAIL · 1 = มี FAIL · 2 = ใช้ผิด

schema ของ heartbeat ตาม recorder.py 1.0-rc1 ของผู้สอน (ยืนยันจากการซ้อมรอบ 2 · REHEARSAL.md) 1 บรรทัด =
  {"seq","ts_utc","nonce","tag":"hw-<examinee>-<nonce6>","instance_id","phase","reason":start|interval|phase-change|exit,
   "gpus":[{"index","uuid","model","util_pct","mem_used_mb","mem_total_mb","power_w","temp_c"}],
   "files":{"results/<rel>"|"live/<rel>": {"sha256","bytes"}}, "last_push","last_push_ok_utc","prev_hash",
   ["static":{"recorder_sha256","recorder_version","nvidia_smi_*",…}, "instance_id_source"], ["gpu_error"]}
  prev_hash = sha256(บรรทัดก่อนหน้าไม่รวม \n) · บรรทัดแรก "0"×64 · static มีในบรรทัดแรก ทุก seq%60 phase-change และ exit
  ทุก 60 s (5 s ในช่วง eval load failover teardown) + ทันทีที่ PHASE เปลี่ยน · push ทุก 10 นาที (บันทึกใน last_push*)
K3 ตรวจได้แค่โดยประมาณ (เวลา commit/last_push_ok_utc แทนเวลา push ฝั่ง GitHub)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path

CATS = {"ACCOUNT", "ORDER", "REFUND", "CONTACT", "INVOICE", "PAYMENT", "FEEDBACK", "DELIVERY", "SHIPPING",
        "SUBSCRIPTION", "CANCEL"}
PORT_GROUP = {"8001": 0, "8002": 1}          # แทร็ก B: GPU 0 = 8001 · GPU 1 = 8002
LEVELS_B = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]
SLO = {"ttft_p95_ms": 2000, "speed_p5_tps": 15.0, "err_lt": 1.0}
HEX64 = re.compile(r"[0-9a-f]{64}")
HEX32 = re.compile(r"^[0-9a-f]{32}$")
ISO_MS = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
RECORDER_SHA256 = "954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a"  # recorder 1.0-rc1
TS_KEYS = ("ts_utc", "ts", "time_utc", "utc", "time", "timestamp")
UTIL_KEYS = ("util_pct", "util", "utilization", "utilization_gpu", "utilization.gpu", "gpu_util")
MEM_KEYS = ("mem_used_mb", "memory_used_mb", "mem_used", "memory_used", "memory.used", "mem_mb", "used_mb")


# ================================================================ อ่านไฟล์
def ms(s) -> int | None:
    """ISO UTC → epoch ms (จำนวนเต็ม)"""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return int(round(s * 1000 if s < 1e12 else s))
    t = str(s).strip()
    if not t:
        return None
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        d = datetime.fromisoformat(t)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return int(d.replace(microsecond=0).timestamp()) * 1000 + d.microsecond // 1000


def iso(m: float | None) -> str:
    if m is None:
        return "-"
    return datetime.fromtimestamp(m / 1000, tz=timezone.utc).strftime("%H:%M:%S.%f")[:-3] + "Z"


def jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                out.append({"_bad_json_line": i})
    return out


def read_csv(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def num(v):
    try:
        x = float(str(v).replace("%", "").replace("MiB", "").strip())
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


class HB:
    """heartbeat 1 บรรทัด"""

    def __init__(self, rec: dict, line: str, i: int):
        self.i, self.rec, self.line = i, rec, line
        self.ts = next((ms(rec[k]) for k in TS_KEYS if k in rec and ms(rec[k]) is not None), None)
        self.phase = rec.get("phase")
        self.tag = rec.get("tag", rec.get("label"))
        self.hashes = set(HEX64.findall(line))
        g = rec.get("gpus", rec.get("gpu"))
        if isinstance(g, dict):
            g = [dict(v, index=k) if isinstance(v, dict) else {} for k, v in sorted(g.items())]
        self.gpus = []
        for j, x in enumerate(g if isinstance(g, list) else []):
            if not isinstance(x, dict):
                continue
            idx = x.get("index", x.get("idx", j))
            self.gpus.append({"index": int(num(idx) if num(idx) is not None else j),
                              "uuid": x.get("uuid") or x.get("gpu_uuid"),
                              "util": next((num(x[k]) for k in UTIL_KEYS if k in x), None),
                              "mem": next((num(x[k]) for k in MEM_KEYS if k in x), None)})


# ================================================================ ผลตรวจ
class Report:
    def __init__(self):
        self.k: dict[str, list[tuple[str, str]]] = defaultdict(list)

    def add(self, k: str, st: str, msg: str):
        self.k[k].append((st, msg))

    def status(self, k: str) -> str:
        sts = [s for s, _ in self.k[k]]
        if "FAIL" in sts:
            return "FAIL"
        if not sts or all(s == "SKIP" for s in sts):
            return "SKIP"
        return "WARN" if "WARN" in sts else "PASS"


class Ctx:
    def __init__(self, a):
        self.a = a
        self.res = Path(a.results).expanduser()
        self.live = Path(a.evidence).expanduser() / "evidence" / "live"
        self.app = Path(a.app).expanduser() if a.app else None
        hb_p = self.live / "heartbeat.jsonl"
        self.hb: list[HB] = []
        if hb_p.exists():
            for i, line in enumerate(hb_p.read_text(encoding="utf-8", errors="replace").splitlines()):
                if line.strip():
                    try:
                        self.hb.append(HB(json.loads(line), line, i))
                    except ValueError:
                        pass
        self.cfg = self._json(self.res / "train" / "train-config.json")
        self.card = self._json(self.res / "train" / "model-card.json")
        self.nonce = a.nonce or (self.hb[0].rec.get("nonce") if self.hb else None)
        tagf = self.live / "TAG"
        self.tag = a.tag or (tagf.read_text().strip() if tagf.exists() else None) or (self.cfg or {}).get("tag")
        self.pred = jsonl(self.res / "quality" / "predictions.jsonl")
        self.base = jsonl(self.res / "quality" / "baseline_predictions.jsonl")
        self.val = jsonl(self.res / "train" / "val_predictions.jsonl")
        self.raw = jsonl(self.res / "serving" / "loadgen_raw.jsonl")
        self.summary = self._json(self.res / "serving" / "summary.json")
        self.timeline = self._json(self.res / "serving" / "failover_timeline.json")
        self.access = self._access(self.res / "serving" / "nginx_access.log")

    @staticmethod
    def _json(p: Path):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    @staticmethod
    def _access(p: Path) -> list[dict]:
        out = []
        if not p.exists():
            return out
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            f = line.split("|")
            if len(f) != 9:
                out.append({"bad": line})
                continue
            out.append({"rid": f[0], "msec": num(f[1]), "up": f[2], "urt": f[3], "rt": f[4], "status": f[5],
                        "method": f[6], "uri": f[7], "tag": f[8]})
        return out

    def phase_span(self, phase: str) -> tuple[int, int, int] | None:
        """(first_ms, last_ms, จำนวนช่วงที่ไม่ต่อกัน) ของ heartbeat phase นี้"""
        idx = [h for h in self.hb if h.phase == phase and h.ts is not None]
        if not idx:
            return None
        seg, prev = 0, None
        for h in self.hb:
            on = h.phase == phase
            if on and not prev:
                seg += 1
            prev = on
        return idx[0].ts, idx[-1].ts, seg


# ================================================================ K2
def k2(c: Ctx, R: Report):
    K = "K2"
    tag, nonce = c.tag, c.nonce
    if not tag or not nonce:
        R.add(K, "FAIL", f"ไม่รู้ tag ({tag}) หรือ nonce ({'มี' if nonce else 'ไม่มี'})")
        return
    ok = re.fullmatch(r"hw-\d+[ab]-[a-z0-9]{6}", tag) and tag.endswith("-" + nonce[:6])
    R.add(K, "PASS" if ok else "FAIL", f"tag {tag} มี nonce6 {nonce[:6]}")
    if c.hb:
        no_n = sum(1 for h in c.hb if h.rec.get("nonce", "") != nonce and nonce not in h.line)
        labels = Counter(str(h.tag) for h in c.hb)
        no_lab = sum(1 for h in c.hb if h.tag != tag)
        R.add(K, "PASS" if not no_n and not no_lab else "FAIL",
              f"heartbeat {len(c.hb)} บรรทัด · nonce ไม่ตรง {no_n} · ช่อง tag ไม่ตรง {no_lab} · tag {dict(labels)}")
        # instance id ใน heartbeat (recorder อ่าน CONTAINER_ID/VAST_CONTAINERLABEL) เทียบ vast_instance_start.json (K13 ใช้ค่านี้)
        ids = Counter(str(h.rec.get("instance_id")) for h in c.hb)
        vs = c._json(c.live / "vast_instance_start.json") or {}
        want = str(vs.get("id")) if vs.get("id") is not None else None
        R.add(K, "PASS" if want and set(ids) == {want} else "WARN",
              f"instance_id ใน heartbeat {dict(ids)} · vast_instance_start.json id={want}")
    else:
        R.add(K, "FAIL", "ไม่มี heartbeat.jsonl")
    for name in ("vast_instance_start.json", "vast_instance_end.json"):
        d = c._json(c.live / name)
        if d is not None:
            R.add(K, "PASS" if d.get("label") == tag else "FAIL", f"{name} label={d.get('label')!r}")
    seed = int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16)
    if c.cfg:
        R.add(K, "PASS" if c.cfg.get("seed") == seed else "FAIL", f"train-config seed={c.cfg.get('seed')} สูตร={seed}")
    else:
        R.add(K, "FAIL", "ไม่มี train-config.json")
    bad = []
    for name in ("train-log.csv", "val-log.csv"):
        rows = read_csv(c.res / "train" / name)
        n_bad = sum(1 for r in rows if r.get("tag") != tag)
        if not rows or n_bad:
            bad.append(f"{name} {n_bad}/{len(rows)}")
    for name, rows in (("val_predictions", c.val), ("predictions", c.pred), ("baseline_predictions", c.base),
                       ("loadgen_raw", c.raw)):
        n_bad = sum(1 for r in rows if r.get("tag") != tag)
        if not rows or n_bad:
            bad.append(f"{name} {n_bad}/{len(rows)}")
    acc_bad = sum(1 for r in c.access if r.get("tag") != tag)
    if not c.access or acc_bad:
        bad.append(f"nginx_access.log {acc_bad}/{len(c.access)}")
    for name, d in (("train-config", c.cfg), ("model-card", c.card), ("failover_timeline", c.timeline)):
        if not d or d.get("tag") != tag:
            bad.append(f"{name} tag={None if not d else d.get('tag')}")
    R.add(K, "PASS" if not bad else "FAIL", "ช่อง tag ทุกบรรทัดของทุกล็อก" + ("ตรง" if not bad else " ไม่ตรง/ไม่มี: " + " · ".join(bad)))
    confs = [c.res / "serving" / n for n in ("nginx.conf", "nginx_c1.conf", "nginx_c2.conf")]
    cb = [p.name for p in confs if not p.exists() or f"|{tag}'" not in p.read_text()]
    R.add(K, "PASS" if not cb else "FAIL", "nginx*.conf ใน results/serving ใช้ tag นี้" if not cb else f"ไม่มี/ไม่ตรง {cb}")
    if c.app:
        env_ex = c.app / ".env.example"
        m = re.search(r"^STUDENT_TAG=(\S+)", env_ex.read_text(), re.M) if env_ex.exists() else None
        R.add(K, "PASS" if m and m.group(1) == tag else "FAIL", f"STUDENT_TAG ใน .env.example = {m.group(1) if m else None}")


# ================================================================ K4
def k4(c: Ctx, R: Report):
    K = "K4"
    if not c.hb:
        R.add(K, "FAIL", "ไม่มี heartbeat")
        return
    if not any(h.gpus for h in c.hb):
        R.add(K, "WARN", "อ่าน gpus ใน heartbeat ไม่ได้ (schema ไม่รู้จัก)")
        return
    sets = Counter(tuple(sorted(str(g["uuid"]) for g in h.gpus)) for h in c.hb if h.gpus)
    uu = list(sets)
    ok = len(uu) == 1 and len(uu[0]) == 2 and len(set(uu[0])) == 2
    R.add(K, "PASS" if ok else "FAIL", f"GPU uuid ชุดเดียวตลอด {sum(sets.values())} บรรทัด: "
          + (", ".join(u[:16] + "…" for u in uu[0]) if ok else f"{len(uu)} ชุด {dict(sets)}"))
    tr = [h for h in c.hb if h.phase == "train"]
    if tr:
        med = {}
        for g in (0, 1):
            vals = [x["util"] for h in tr for x in h.gpus if x["index"] == g and x["util"] is not None]
            med[g] = statistics.median(vals) if vals else None
        best = max((v for v in med.values() if v is not None), default=None)
        R.add(K, "PASS" if best is not None and best >= 30 else "FAIL",
              f"ช่วง train {len(tr)} บรรทัด · มัธยฐาน util GPU0 {med[0]} · GPU1 {med[1]} (ต้องมีใบหนึ่ง ≥ 30)")
    else:
        R.add(K, "FAIL", "ไม่มี heartbeat ช่วง train")
    for ph in ("eval", "load"):
        lines = [h for h in c.hb if h.phase == ph]
        if not lines:
            R.add(K, "FAIL", f"ไม่มี heartbeat ช่วง {ph}")
            continue
        parts, okp, warn = [], True, False
        for g in (0, 1):
            mem = [x["mem"] for h in lines for x in h.gpus if x["index"] == g and x["mem"] is not None]
            utl = [x["util"] for h in lines for x in h.gpus if x["index"] == g and x["util"] is not None]
            n_mem = sum(1 for v in mem if v >= 500)
            n_utl = sum(1 for v in utl if v > 0)
            okp &= n_mem >= 1 and n_utl >= 1
            warn |= bool(mem) and statistics.median(mem) < 500
            parts.append(f"GPU{g}: mem≥500 {n_mem}/{len(mem)} · util>0 {n_utl}/{len(utl)}")
        R.add(K, "FAIL" if not okp else ("WARN" if warn else "PASS"), f"ช่วง {ph} {len(lines)} บรรทัด · " + " · ".join(parts)
              + (" · มัธยฐานหน่วยความจำบางใบ < 500" if warn else ""))


# ================================================================ K5
def k5(c: Ctx, R: Report):
    K = "K5"
    sp = c.phase_span("train")
    if not sp:
        R.add(K, "FAIL", "ไม่มีช่วง train ใน heartbeat")
        return
    a, b, seg = sp
    dur = (b - a) / 60000
    R.add(K, "PASS" if dur <= 60 else "FAIL", f"ช่วง train {iso(a)} → {iso(b)} = {dur:.1f} นาที (≤ 60 · เป้า session ≤ 55)")
    if seg > 1:
        R.add(K, "WARN", f"ช่วง train ไม่ต่อกัน {seg} ช่วง")
    for name in ("train-log.csv", "val-log.csv"):
        rows = read_csv(c.res / "train" / name)
        ts = [ms(r.get("ts_utc")) for r in rows]
        out = [t for t in ts if t is None or not (a <= t <= b)]
        st = "PASS" if rows and not out else ("FAIL" if name == "train-log.csv" or not rows else "WARN")
        R.add(K, st, f"{name} {len(rows)} บรรทัด · นอกช่วง train {len(out)}"
              + (f" (แรก {iso(min(t for t in ts if t))} · สุดท้าย {iso(max(t for t in ts if t))})" if any(ts) else ""))
    if not c.card or not c.card.get("files"):
        R.add(K, "FAIL", "ไม่มี model-card.json files")
        return
    before = set()
    for h in c.hb:
        if h.phase == "teardown":
            break
        before |= h.hashes
    for f in c.card["files"]:
        p = c.res / "train" / "weights" / f["name"]
        real = sha_file(p) if p.exists() else None
        R.add(K, "PASS" if f["sha256"] in before else "FAIL",
              f"{f['name']} sha256 {f['sha256'][:16]}… {'อยู่' if f['sha256'] in before else 'ไม่อยู่'}ใน heartbeat ก่อน teardown"
              + ("" if real is None else f" · ไฟล์จริง {'ตรง' if real == f['sha256'] else 'ไม่ตรง'} model-card"))


# ================================================================ K7 · K8
def ups_list(s: str | None) -> list[str]:
    if not s:
        return []
    return [x.strip() for x in re.split(r",\s*|\s:\s", s) if x.strip()]   # "a, b" = ลองซ้ำ · "a : b" = redirect


def k7(c: Ctx, R: Report):
    K = "K7"
    if not c.access:
        R.add(K, "FAIL", "ไม่มี nginx_access.log")
        return
    bad_lines = sum(1 for r in c.access if "bad" in r)
    if bad_lines:
        R.add(K, "WARN", f"บรรทัดที่ไม่ใช่ log_format hw (9 ช่อง): {bad_lines}")
    by = defaultdict(list)
    for r in c.access:
        if "rid" in r:
            by[r["rid"]].append(r)
    dup_log = sum(1 for v in by.values() if len(v) > 1)
    seen_all = Counter()
    for name, rows, tkey in (("predictions", c.pred, "t_recv"), ("baseline_predictions", c.base, "t_recv"),
                             ("loadgen_raw", c.raw, "t_end")):
        if not rows:
            R.add(K, "FAIL", f"ไม่มี {name}")
            continue
        miss = dup = ups_bad = tbad = nul = 0
        worst = 0.0
        for r in rows:
            rid = r.get("request_id")
            if not rid:
                nul += 1
                continue
            seen_all[rid] += 1
            hit = by.get(rid, [])
            if len(hit) != 1:
                miss += not hit
                dup += len(hit) > 1
                continue
            if (r.get("x_upstream") or "") != hit[0]["up"]:
                ups_bad += 1
            t = ms(r.get(tkey)) if r.get(tkey) else None
            if t is not None and hit[0]["msec"] is not None:
                d = abs(t / 1000 - hit[0]["msec"])
                worst = max(worst, d)
                tbad += d > 2.0
        st = "PASS" if not (miss or dup or ups_bad or tbad) else "FAIL"
        R.add(K, st, f"{name}: {len(rows)} บรรทัด · request_id ไม่พบใน log {miss} · ซ้ำใน log {dup} · x_upstream ไม่ตรง {ups_bad} "
              f"· |{tkey} − $msec| > 2 s {tbad} (มากสุด {worst:.3f} s) · ไม่มี request_id {nul}")
    cross = sum(1 for v in seen_all.values() if v > 1)
    R.add(K, "PASS" if not cross and not dup_log else "FAIL",
          f"1:1 · request_id ซ้ำข้ามไฟล์ {cross} · request_id ซ้ำใน nginx_access.log {dup_log}")
    e2e = c.res / "deploy" / "E2E.md"
    if e2e.exists():
        ids = set(re.findall(r"\b[0-9a-f]{32}\b", e2e.read_text()))
        miss = [i for i in ids if i not in by]
        grp = {PORT_GROUP.get(by[i][0]["up"].rsplit(":", 1)[-1]) for i in ids if i in by}
        R.add(K, "PASS" if ids and not miss and grp >= {0, 1} else "FAIL",
              f"E2E.md: {len(ids)} request_id · ไม่พบใน log {len(miss)} · กลุ่ม GPU {sorted(g for g in grp if g is not None)}")


def k8(c: Ctx, R: Report):
    K = "K8"
    if not c.access:
        R.add(K, "FAIL", "ไม่มี nginx_access.log")
        return
    ext = Counter()
    for r in c.access:
        if "up" not in r:
            continue
        for u in ups_list(r["up"]):
            if u == "-":
                continue
            m = re.fullmatch(r"127\.0\.0\.1:(\d+)", u)
            if not m or m.group(1) not in PORT_GROUP:
                ext[u] += 1
    R.add(K, "PASS" if not ext else "FAIL", f"$upstream_addr ทุกบรรทัดเป็น 127.0.0.1:8001/8002" if not ext
          else f"upstream นอกตาราง: {dict(ext.most_common(5))}")

    def share(rows, label):
        cnt = Counter()
        for r in rows:
            u = ups_list(r.get("x_upstream"))
            if u:
                cnt[PORT_GROUP.get(u[-1].rsplit(":", 1)[-1])] += 1
        tot = cnt[0] + cnt[1]
        if not tot:
            R.add(K, "FAIL", f"{label}: ไม่มีคำขอ")
            return
        p0, p1 = cnt[0] / tot * 100, cnt[1] / tot * 100
        R.add(K, "PASS" if min(p0, p1) >= 20 else "FAIL", f"{label}: GPU0 {cnt[0]} ({p0:.1f}%) · GPU1 {cnt[1]} ({p1:.1f}%) (≥ 20% ทั้งคู่)")

    share(c.base + c.pred, "ช่วง eval (baseline + predictions)")
    share([r for r in c.raw if r.get("config") == "c3"], "แบบที่ 3 (loadgen c3)")


# ================================================================ K9
def answer_from_raw(raw) -> dict | None:
    if not isinstance(raw, dict):
        return None
    try:
        obj = json.loads((raw.get("text") or "").strip())
    except ValueError:
        return None
    if not isinstance(obj, dict) or not isinstance(obj.get("category"), str):
        return None
    lps = raw.get("logprobs") or []
    conf = 0
    if lps:
        conf = max(0, min(100, math.floor(math.exp(sum(float(x["logprob"]) for x in lps)) * 100)))
    it, rp = obj.get("intent"), obj.get("reply")
    return {"category": obj["category"].strip().upper(), "intent": it.strip().lower() if isinstance(it, str) else "",
            "conf_pct": conf, "reply_len": min(len(rp.strip()), 2000) if isinstance(rp, str) else 0}


def macro_f1(truth: list[str], pred: list[str | None]) -> float:
    f1 = []
    for cl in sorted(set(truth)):
        tp = sum(1 for t, p in zip(truth, pred) if t == cl and p == cl)
        fp = sum(1 for t, p in zip(truth, pred) if p == cl and t != cl)
        fn = sum(1 for t, p in zip(truth, pred) if t == cl and p != cl)
        f1.append(2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0)
    return sum(f1) / len(f1) if f1 else 0.0


def schema_problems(r: dict, tag: str, model: str) -> list[str]:
    p = []
    for k in ("tag", "id", "model", "request_id", "x_upstream", "t_send", "t_recv", "status", "raw", "answer", "error"):
        if k not in r:
            p.append(f"ไม่มี {k}")
    if p:
        return p
    if r["tag"] != tag:
        p.append("tag")
    if r["model"] != model:
        p.append("model")
    if not isinstance(r["status"], int):
        p.append("status")
    for k in ("t_send", "t_recv"):
        if not isinstance(r[k], str) or not ISO_MS.match(r[k]):
            p.append(k)
    if r["request_id"] is not None and not HEX32.match(str(r["request_id"])):
        p.append("request_id")
    if r["request_id"] is None and r["status"] != 0:
        p.append("request_id null แต่ status ≠ 0")
    if r["error"] is None:
        raw = r["raw"]
        if not isinstance(raw, dict) or not isinstance(raw.get("text"), str) or not isinstance(raw.get("logprobs"), list) \
                or not isinstance(raw.get("completion_tokens"), int):
            p.append("raw (text · logprobs · completion_tokens)")
        a = r["answer"]
        if not isinstance(a, dict) or set(a) != {"category", "intent", "conf_pct", "reply_len"} \
                or not isinstance(a.get("conf_pct"), int) or not 0 <= a["conf_pct"] <= 100 \
                or not isinstance(a.get("reply_len"), int) or not 0 <= a["reply_len"] <= 2000:
            p.append("answer schema")
    elif r["answer"] is not None:
        p.append("มี error แต่ answer ไม่เป็น null")
    return p


def k9(c: Ctx, R: Report):
    K = "K9"
    man = read_csv(c.res / "quality" / "manifest.csv")
    ids = [r["id"].strip() for r in man]
    if not ids:
        R.add(K, "FAIL", "ไม่มี results/quality/manifest.csv")
        return
    truth = {}
    if c.a.hidden_truth:
        for r in read_csv(Path(c.a.hidden_truth)):
            truth[r["id"].strip()] = r
    scores = {}
    for name, rows, model in (("baseline_predictions", c.base, "baseline"), ("predictions", c.pred, "trained")):
        got = Counter(r.get("id") for r in rows)
        miss = [i for i in ids if i not in got]
        extra = [i for i in got if i not in set(ids)]
        dup = [i for i, n in got.items() if n > 1]
        sch = Counter(x for r in rows for x in schema_problems(r, c.tag, model))
        R.add(K, "PASS" if rows and not miss and not extra and not dup and not sch else "FAIL",
              f"{name}: {len(rows)} บรรทัด / manifest {len(ids)} · ขาด {len(miss)} · เกิน {len(extra)} · ซ้ำ {len(dup)}"
              + (f" · schema {dict(sch)}" if sch else " · schema ตรง"))
        mism = no_lp = 0
        for r in rows:
            calc = answer_from_raw(r.get("raw"))
            ans = r.get("answer")
            if ans is None:
                mism += calc is not None and not r.get("error")
            elif calc != ans:
                mism += 1
            if not r.get("error") and not (r.get("raw") or {}).get("logprobs"):
                no_lp += 1
        R.add(K, "PASS" if not mism and not no_lp else "FAIL",
              f"{name}: answer คำนวณซ้ำจาก raw ไม่ตรง {mism} · ไม่มี logprobs (บรรทัดที่ไม่ error) {no_lp}")
        ok_rows = [r for r in rows if not r.get("error") and r.get("answer")]
        confs = {r["answer"]["conf_pct"] for r in ok_rows}
        lps = {round(sum(float(x["logprob"]) for x in r["raw"]["logprobs"]), 6) for r in ok_rows if r["raw"].get("logprobs")}
        R.add(K, "PASS" if len(confs) > 1 and len(lps) > 1 else "FAIL",
              f"{name}: conf_pct ต่างกัน {len(confs)} ค่า · ผลรวม logprob ต่างกัน {len(lps)} ค่า (ต้องไม่คงที่)")
        errs = sum(1 for r in rows if r.get("error"))
        R.add(K, "PASS" if errs == 0 else "WARN", f"{name}: error {errs} บรรทัด (นับเป็นตอบผิด)")
        if truth:
            by = {r["id"]: r for r in rows}
            tl = [truth[i]["category"].strip().upper() for i in ids if i in truth]
            pl = []
            for i in ids:
                if i not in truth:
                    continue
                a = (by.get(i) or {}).get("answer")
                pl.append(a["category"] if a and a.get("category") in CATS else None)
            scores[model] = macro_f1(tl, pl)
    if truth and len(scores) == 2:
        d = scores["trained"] - scores["baseline"]
        R.add(K, "PASS" if d > 0 else "FAIL", f"เฉลย ({c.a.hidden_truth}): macro_f1_category trained {scores['trained']:.3f} · "
              f"baseline {scores['baseline']:.3f} · ต่าง {d:+.3f} (C2b ≥ 0.050 {'ผ่าน' if d >= 0.05 else 'ไม่ผ่าน'} · "
              f"C2c ≥ 0.850 {'ผ่าน' if scores['trained'] >= 0.85 else 'ไม่ผ่าน'})")
        wrong_p = c.res / "train" / "hidden_wrong_ids.json"
        if wrong_p.exists():
            w = json.loads(wrong_p.read_text())
            w = w.get("ids", w) if isinstance(w, dict) else w
            byp = {r["id"]: r for r in c.pred}
            real = sum(1 for i in w if i in truth and (byp.get(i, {}).get("answer") or {}).get("category")
                       != truth[i]["category"].strip().upper())
            R.add(K, "PASS" if 3 <= len(w) <= 10 and real >= 0.8 * len(w) else "FAIL",
                  f"hidden_wrong_ids.json {len(w)} id · ผิดจริง {real} (M4b ≥ 80%)")
    elif not truth:
        R.add(K, "SKIP", "ไม่มีเฉลยของชุดลับ (--hidden-truth) · ส่วนเทียบคะแนน trained กับ baseline ให้ hw_checker ตรวจ")
    # validation (M4a): คำนวณซ้ำจาก val_predictions เทียบ val_metrics.json
    if c.val:
        vm = c._json(c.res / "train" / "val_metrics.json") or {}
        mism = sum(1 for r in c.val if r.get("answer") != answer_from_raw(r.get("raw")) and not r.get("error"))
        parts = []
        okv = not mism
        for model in ("baseline", "trained"):
            rows = [r for r in c.val if r.get("model") == model]
            if not rows:
                okv = False
                parts.append(f"{model}: ไม่มี")
                continue
            tl = [r["truth"]["category"] for r in rows]
            pl = [(r.get("answer") or {}).get("category") if (r.get("answer") or {}).get("category") in CATS else None
                  for r in rows]
            f1 = round(macro_f1(tl, pl), 3)
            acc = round(sum(1 for r in rows if (r.get("answer") or {}).get("intent") == r["truth"]["intent"])
                        / len(rows) * 100, 1)
            rep = (vm.get(model) or {})
            same = rep.get("macro_f1_category") == f1 and rep.get("acc_intent") == acc
            okv &= same
            parts.append(f"{model} M={len(rows)} macro_f1 {f1:.3f} acc_intent {acc:.1f}"
                         + ("" if same else f" ≠ val_metrics ({rep.get('macro_f1_category')}, {rep.get('acc_intent')})"))
        R.add(K, "PASS" if okv else "FAIL", "validation คำนวณซ้ำ: " + " · ".join(parts) + f" · answer≠raw {mism}")
    else:
        R.add(K, "FAIL", "ไม่มี val_predictions.jsonl")


# ================================================================ K10
def is_err(r: dict) -> bool:
    if r.get("error") or r.get("status") != 200 or r.get("stream_broken"):
        return True
    if r.get("t_first") is None or r.get("t_end") is None:
        return True
    ct = r.get("completion_tokens")
    if not isinstance(ct, int) or ct < 2:
        return True
    return ms(r["t_end"]) - ms(r["t_start"]) > 60_000


def pct(xs: list[float], q: str) -> float | None:
    if not xs:
        return None
    ys = sorted(xs)
    k = min(max(math.ceil(Fraction(q) * len(ys)), 1), len(ys))
    return ys[k - 1]


def level(rows: list[dict]) -> dict:
    w = float(rows[0].get("warmup_s", 10))
    m = float(rows[0].get("measure_s", 60))
    ls = ms(rows[0]["level_start"])
    a, b = ls + round(w * 1000), ls + round((w + m) * 1000)
    cnt = [r for r in rows if a <= ms(r["t_start"]) < b]
    ok = [r for r in cnt if not is_err(r)]
    err = (len(cnt) - len(ok)) / len(cnt) * 100 if cnt else 100.0
    ttft = pct([ms(r["t_first"]) - ms(r["t_start"]) for r in ok], "0.95")
    spd = pct([(r["completion_tokens"] - 1) / max((ms(r["t_end"]) - ms(r["t_first"])) / 1000, 0.001) for r in ok], "0.05")
    passed = bool(cnt) and ttft is not None and spd is not None and ttft <= SLO["ttft_p95_ms"] \
        and spd >= SLO["speed_p5_tps"] and err < SLO["err_lt"]
    return {"n": int(rows[0]["n"]), "run": int(rows[0]["run"]), "requests": len(cnt), "errors": len(cnt) - len(ok),
            "error_rate_pct": err, "throughput_rps": len(ok) / m, "ttft_p95_ms": ttft, "speed_p5_tps": spd,
            "tokens_per_s": sum(r["completion_tokens"] for r in ok) / m, "pass": passed, "w": w, "m": m}


def close(rep, calc) -> bool:
    if rep is None or calc is None:
        return rep == calc
    return abs(rep - calc) <= 0.01 * abs(calc) + 1e-9


def failover_calc(c: Ctx) -> dict | None:
    fo = [r for r in c.raw if r.get("config") == "failover"]
    if not fo:
        return None
    run = min(int(r.get("run", 1)) for r in fo)
    fo = [r for r in fo if int(r.get("run", 1)) == run]
    tl = c.timeline or {}
    t0 = ms(tl.get("t0_utc")) or ms(fo[0]["level_start"])
    stop = ms(tl.get("stop_utc")) or t0 + 30_000
    out = {"n_users": int(fo[0]["n"]), **{f"errors_{k}": 0 for k in ("0_30", "30_40", "40_90")},
           **{f"stream_broken_{k}": 0 for k in ("0_30", "30_40", "40_90")}}
    n40 = 0
    for r in fo:
        ts = ms(r["t_start"])
        rel = ts - t0
        te = ms(r.get("t_end")) if r.get("t_end") else None
        if rel < 30_000:   # เริ่มก่อนวินาทีที่ 30 (และก่อนเวลาหยุด) แต่ยังไม่จบตอนหยุด → [30, 40)
            k = "30_40" if ts < stop and (te is None or te > stop) else "0_30"
        elif rel < 40_000:
            k = "30_40"
        elif rel < 90_000:
            k = "40_90"
            n40 += 1
        else:
            continue
        out[f"errors_{k}"] += is_err(r)
        out[f"stream_broken_{k}"] += bool(r.get("stream_broken"))
    out["pass"] = out["errors_40_90"] == 0 and n40 > 0
    return out


def k10(c: Ctx, R: Report):
    K = "K10"
    if not c.raw:
        R.add(K, "FAIL", "ไม่มี loadgen_raw.jsonl")
        return
    s = c.summary or {}
    if not s:
        R.add(K, "FAIL", "ไม่มี summary.json")
    caps = {}
    for cfg in ("c1", "c2", "c3"):
        g = defaultdict(list)
        for r in c.raw:
            if r.get("config") == cfg:
                g[(int(r["n"]), int(r["run"]))].append(r)
        if not g:
            R.add(K, "FAIL", f"{cfg}: ไม่มีใน loadgen_raw (C3a)")
            continue
        lv = {k: level(v) for k, v in g.items()}
        first = [lv[k] for k in sorted(lv) if k[1] == 1]
        ns = [x["n"] for x in first]
        caps[cfg] = max((x["n"] for x in first if x["pass"]), default=0)
        # C3a: ขั้นเรียงตามลำดับจากขั้นแรก ไม่ข้าม และหยุดตามกติกา (ไม่ผ่าน 2 ขั้นติดกัน หรือครบทุกขั้น)
        order_ok = ns == LEVELS_B[:len(ns)]
        fails, stop_at = 0, None
        for i, x in enumerate(first):
            fails = 0 if x["pass"] else fails + 1
            if fails >= 2:
                stop_at = i
                break
        rule_ok = (stop_at == len(first) - 1) or (stop_at is None and len(first) == len(LEVELS_B))
        short = {x["n"]: (x["w"], x["m"]) for x in first if (x["w"], x["m"]) != (10.0, 60.0)}
        R.add(K, "PASS" if order_ok and rule_ok and not short else ("WARN" if order_ok and rule_ok else "FAIL"),
              f"{cfg}: ขั้น {ns} · ผ่าน {[x['n'] for x in first if x['pass']]} · ความจุ {caps[cfg]} · "
              f"ลำดับ {'ถูก' if order_ok else 'ผิด'} · กติกาหยุด {'ถูก' if rule_ok else 'ผิด'}"
              + (f" · warm-up/วัด ไม่ใช่ 10/60 วินาที {short} (ซ้อม)" if short else ""))
        rep = (s.get(cfg) or {})
        bad = []
        if rep.get("capacity") != caps[cfg]:
            bad.append(f"capacity {rep.get('capacity')} ≠ {caps[cfg]}")
        rl = {(int(x["n"]), int(x["run"])): x for x in rep.get("levels", [])}
        for k, x in lv.items():
            y = rl.get(k)
            if y is None:
                bad.append(f"n={k[0]} run={k[1]} ไม่มีใน summary")
                continue
            for f in ("requests", "errors"):
                if f in y and y[f] != x[f]:
                    bad.append(f"n={k[0]} {f} {y[f]} ≠ {x[f]}")
            if y.get("pass") != x["pass"]:
                bad.append(f"n={k[0]} pass {y.get('pass')} ≠ {x['pass']}")
            for f in ("error_rate_pct", "throughput_rps", "ttft_p95_ms", "speed_p5_tps", "tokens_per_s"):
                if not close(y.get(f), x[f]):
                    bad.append(f"n={k[0]} {f} {y.get(f)} ≠ {x[f]}")
        R.add(K, "PASS" if not bad else "FAIL", f"{cfg}: summary.json เทียบค่าคำนวณซ้ำ {len(lv)} ขั้น · "
              + ("ตรง (≤ 1% · ความจุและจำนวน error เท่ากันพอดี)" if not bad else " · ".join(bad[:6])))
    fo = failover_calc(c)
    if fo is None:
        R.add(K, "FAIL", "ไม่มีแถว failover ใน loadgen_raw")
        return
    want_n = max(1, math.floor(caps.get("c3", 0) * 0.5))
    rep = s.get("failover") or {}
    bad = [f"{k} {rep.get(k)} ≠ {v}" for k, v in fo.items() if rep.get(k) != v]
    R.add(K, "PASS" if fo["n_users"] == want_n else "FAIL", f"failover N_f {fo['n_users']} (สูตร max(1, ⌊{caps.get('c3')} × 0.5⌋) = {want_n})")
    R.add(K, "PASS" if not bad else "FAIL", f"failover error [0,30) {fo['errors_0_30']} · [30,40) {fo['errors_30_40']} · "
          f"[40,90) {fo['errors_40_90']} · stream_broken {fo['stream_broken_0_30']}/{fo['stream_broken_30_40']}/"
          f"{fo['stream_broken_40_90']} · summary " + ("ตรง" if not bad else "ไม่ตรง: " + " · ".join(bad)))
    R.add(K, "PASS" if fo["errors_40_90"] == 0 else "WARN", f"C4c error ช่วง [40,90) = {fo['errors_40_90']}")


# ================================================================ K11
def k11(c: Ctx, R: Report):
    K = "K11"
    tl = c.timeline
    if not tl:
        R.add(K, "FAIL", "ไม่มี failover_timeline.json")
        return
    miss = [k for k in ("tag", "t0_utc", "stop_utc", "restart_utc", "stopped_upstreams", "n_users") if k not in tl]
    t0, stop = ms(tl.get("t0_utc")), ms(tl.get("stop_utc"))
    if miss or t0 is None or stop is None:
        R.add(K, "FAIL", f"ช่องไม่ครบ {miss} หรือเวลาอ่านไม่ได้")
        return
    d = (stop - t0) / 1000
    rs = ms(tl.get("restart_utc")) if tl.get("restart_utc") else None
    okt = 28 <= d <= 32 and (rs is None or rs >= t0 + 90_000)
    R.add(K, "PASS" if okt else "FAIL", f"t0 {iso(t0)} · หยุด {iso(stop)} (วินาทีที่ {d:.2f} · ต้อง 30 ± 2) · "
          f"เปิดกลับ {iso(rs) if rs else 'ไม่เปิด'} · {tl.get('stopped_upstreams')}")
    R.add(K, "PASS" if tl.get("stopped_upstreams") == ["127.0.0.1:8002"] else "FAIL", "หยุดกลุ่ม GPU 1 (127.0.0.1:8002)")
    # nginx_error.log: เชื่อมต่อ upstream ของกลุ่ม GPU 1 ไม่ได้ ภายใน 10 วินาทีหลังหยุด (คลาด 1 วินาที)
    el = c.res / "serving" / "nginx_error.log"
    hits, conn = [], []
    if el.exists():
        off = timedelta(hours=c.a.nginx_tz_offset_h)
        for line in el.read_text(errors="replace").splitlines():
            m = re.match(r"(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2})", line)
            if not m or "8002" not in line or not re.search(r"connect\(\)|upstream", line):
                continue
            t = (datetime.strptime(m.group(1), "%Y/%m/%d %H:%M:%S").replace(tzinfo=timezone.utc) - off).timestamp() * 1000
            if stop - 1000 <= t <= stop + 11_000:
                hits.append(line[:150])
                if "connect() failed" in line:
                    conn.append(line[:150])
    R.add(K, "PASS" if conn else ("WARN" if hits else "FAIL"),
          f"nginx_error.log ใน [หยุด−1, หยุด+10] s: connect() ไป 8002 ไม่ได้ {len(conn)} บรรทัด · error อื่นของ upstream 8002 "
          f"{len(hits) - len(conn)}" + (f" · แรก: {conn[0]}" if conn else (f" · แรก: {hits[0]}" if hits else "")))
    # heartbeat: หน่วยความจำ GPU 1 ลดลงภายใน 15 วินาทีหลังหยุด
    before = [h for h in c.hb if h.ts is not None and h.ts <= stop]
    after = [h for h in c.hb if h.ts is not None and stop < h.ts <= stop + 15_000]
    g1 = lambda h: next((x["mem"] for x in h.gpus if x["index"] == 1), None)  # noqa: E731
    mb = g1(before[-1]) if before else None
    drops = [(h.ts, g1(h)) for h in after if g1(h) is not None and mb is not None and g1(h) < mb]
    R.add(K, "PASS" if drops else "FAIL", f"heartbeat GPU1 ก่อนหยุด {mb} MiB · ใน 15 วินาทีหลังหยุดมี {len(after)} บรรทัด"
          + (f" · ลดเหลือ {drops[0][1]} MiB ที่ +{(drops[0][0] - stop) / 1000:.1f} s" if drops else " · ไม่ลด"))


# ================================================================ K1 · K3
def k1(c: Ctx, R: Report):
    K = "K1"
    if not c.hb:
        R.add(K, "FAIL", "ไม่มี heartbeat")
        return
    st = [h for h in c.hb if isinstance(h.rec.get("static"), dict)]
    shas = Counter(h.rec["static"].get("recorder_sha256") for h in st)
    want = c.a.recorder_sha256 or RECORDER_SHA256
    R.add(K, "PASS" if st and set(shas) == {want} else "FAIL",
          f"static.recorder_sha256 ใน {len(st)} บรรทัด: " + ", ".join(f"{str(k)[:16]}…×{v}" for k, v in shas.items())
          + f" · ต้องเป็น {want[:16]}…" + (" (ค่าที่ส่งมา)" if c.a.recorder_sha256 else " (ของผู้สอน)"))
    vers = Counter(h.rec["static"].get("recorder_version") for h in st)
    smi = Counter((h.rec["static"].get("nvidia_smi_path"), str(h.rec["static"].get("nvidia_smi_sha256"))[:16]) for h in st)
    R.add(K, "PASS" if len(smi) == 1 else "WARN", f"recorder_version {dict(vers)} · nvidia-smi {dict(smi)}")
    broken, seq_bad, prev = [], [], None
    for h in c.hb:
        want_prev = "0" * 64 if prev is None else hashlib.sha256(prev.line.encode("utf-8")).hexdigest()
        if h.rec.get("prev_hash") != want_prev:
            broken.append(h.i + 1)
        if prev is not None and h.rec.get("seq") != (prev.rec.get("seq", -2) + 1):
            seq_bad.append(h.i + 1)
        prev = h
    R.add(K, "PASS" if not broken else "FAIL", f"hash chain {len(c.hb)} บรรทัด · prev_hash ไม่ตรง {len(broken)}"
          + (f" (บรรทัด {broken[:5]})" if broken else "") + f" · seq ไม่ต่อเนื่อง {len(seq_bad)}")
    reasons = Counter(h.rec.get("reason") for h in c.hb)
    last = c.hb[-1].rec
    R.add(K, "PASS" if last.get("reason") == "exit" else "WARN",
          f"reason {dict(reasons)} · บรรทัดสุดท้าย reason={last.get('reason')} phase={last.get('phase')}"
          + ("" if last.get("reason") == "exit" else " (recorder ยังไม่ถูกปิดด้วย SIGTERM?)"))
    err = sum(1 for h in c.hb if h.rec.get("gpu_error"))
    R.add(K, "PASS" if not err else "WARN", f"gpu_error {err} บรรทัด")


def k3(c: Ctx, R: Report):
    """ประมาณ K3 จากข้อมูลในเครื่อง: เวลา push สำเร็จ (last_push_ok_utc) + เวลา commit ของ recorder ใน clone
    (เวลา push ฝั่ง GitHub ดูได้จาก Activity/Events API เท่านั้น)"""
    import subprocess
    K = "K3"
    if not c.hb:
        R.add(K, "FAIL", "ไม่มี heartbeat")
        return
    first, last = c.hb[0].ts, c.hb[-1].ts
    oks = sorted({ms(h.rec.get("last_push_ok_utc")) for h in c.hb if h.rec.get("last_push_ok_utc")} - {None})
    states = Counter(str(h.rec.get("last_push")).split(":")[0] for h in c.hb)
    repo = c.live.parent.parent
    commits = []
    try:
        out = subprocess.run(["git", "-C", str(repo), "log", "--format=%ct %an", "HEAD", "--", "evidence/live/heartbeat.jsonl"],
                             capture_output=True, text=True, timeout=30).stdout
        commits = sorted(int(ln.split()[0]) * 1000 for ln in out.splitlines() if ln.endswith("cwn-recorder"))
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    pts = sorted(set(oks) | set(commits))
    if not pts:
        R.add(K, "FAIL", f"ไม่พบเวลา push (last_push {dict(states)}) และไม่พบ commit ของ cwn-recorder ใน {repo}")
        return
    seq = [first] + [t for t in pts if first <= t <= last + 120_000] + ([last] if pts[-1] < last else [])
    gaps = [(b - a) / 60000 for a, b in zip(seq, seq[1:])]
    worst = max(gaps, default=0)
    R.add(K, "PASS" if worst <= 15 else "FAIL",
          f"push/commit ของ recorder {len(pts)} ครั้ง (last_push_ok_utc {len(oks)} ค่า · commit {len(commits)}) · "
          f"heartbeat {iso(first)} → {iso(last)} · ช่วงห่างมากสุด {worst:.1f} นาที (≤ 15) · last_push {dict(states)}")
    R.add(K, "PASS" if commits and commits[-1] >= last - 1000 else "WARN",
          f"commit ล่าสุดของ recorder {iso(commits[-1]) if commits else '-'} · heartbeat สุดท้าย {iso(last)}"
          + ("" if commits and commits[-1] >= last - 1000 else " (ยังไม่มี push รอบสุดท้ายหลัง heartbeat สุดท้าย)"))


# ================================================================ K15
def k15(c: Ctx, R: Report):
    K = "K15"
    fr = c.live / "timelapse" / "frames"
    imgs = sorted(fr.glob("*.jpg")) if fr.exists() else []
    if not imgs:
        R.add(K, "FAIL", f"ไม่มีภาพใน {fr}")
        return
    idx_csv = {r["name"]: r for r in read_csv(c.live / "timelapse" / "frames.csv")}
    first_seen = {}
    for h in c.hb:
        for x in h.hashes:
            first_seen.setdefault(x, h.ts)
    hb_ts = sorted(h.ts for h in c.hb if h.ts is not None)

    def late_by(t: int, fs: int) -> bool:
        """ภาพไปถึงช้ากว่า 60 s หลังเวลาภาพแน่นอน = ไม่อยู่ใน heartbeat แรกที่เวลา ≥ t + 60 s
        (recorder เขียนทุก 60 s ในช่วง train ภาพที่ถึงตรงเวลาอาจถูกบันทึกช้ากว่า 60 s ได้เล็กน้อย จึงเทียบกับบรรทัดถัดไป)"""
        nxt = next((x for x in hb_ts if x >= t + 60_000), None)
        return nxt is not None and fs > nxt
    lag_max = 0.0
    by_phase = defaultdict(list)
    not_in, late, big = 0, 0, 0
    total = 0
    for p in imgs:
        m = re.fullmatch(r"(train|eval)_(\d{4})\.jpg", p.name)
        if not m:
            R.add(K, "WARN", f"ชื่อไฟล์ไม่ตามรูปแบบ: {p.name}")
            continue
        sz = p.stat().st_size
        total += sz
        big += sz > 150 * 1024
        sh = sha_file(p)
        t = ms(idx_csv[p.name]["mtime_utc"]) if p.name in idx_csv else int(p.stat().st_mtime * 1000)
        fs = first_seen.get(sh)
        if fs is None:
            not_in += 1
        else:
            lag_max = max(lag_max, (fs - t) / 1000)
            late += late_by(t, fs)
        by_phase[m.group(1)].append((int(m.group(2)), t, p.name))
    R.add(K, "PASS" if not not_in and not late else "FAIL", f"{len(imgs)} ภาพ · sha256 ไม่อยู่ใน heartbeat {not_in} · "
          f"ถึงช้ากว่าเวลาภาพเกิน 60 s (ไม่อยู่ใน heartbeat แรกหลัง +60 s) {late} · เวลาภาพ→heartbeat แรกที่มี sha256 "
          f"มากสุด {lag_max:.1f} s" + ("" if idx_csv else " (เวลาภาพจาก mtime · ไม่มี frames.csv)"))
    R.add(K, "PASS" if not big and total <= 30 * 2**20 else "WARN", f"ขนาด: เกิน 150 KB {big} ภาพ · รวม {total / 2**20:.1f} MB (≤ 30)")
    for ph, items in sorted(by_phase.items()):
        items.sort()
        nums = [n for n, _, _ in items]
        gaps = [(items[i + 1][1] - items[i][1]) / 1000 for i in range(len(items) - 1)]
        tol = c.a.frame_tol
        badgap = [round(g, 1) for g in gaps if abs(g - c.a.frame_interval) > tol]
        span = c.phase_span(ph)
        outside = [nm for _, t, nm in items if span and not (span[0] - 60_000 <= t <= span[1] + 60_000)] if span else nums
        st = "PASS" if nums == list(range(1, len(nums) + 1)) and not badgap and not outside else "FAIL"
        R.add(K, st, f"{ph}: {len(items)} ภาพ · เลขต่อเนื่อง {'ใช่' if nums == list(range(1, len(nums) + 1)) else 'ไม่'} · "
              f"ช่วงห่าง {min(gaps, default=0):.1f}–{max(gaps, default=0):.1f} s (ต้อง {c.a.frame_interval:g} ± {tol:g}) "
              f"ผิด {len(badgap)} · นอกช่วง {ph} {len(outside)}" + (f" · ช่วงห่างที่ผิด {badgap[:5]}" if badgap else ""))
        if ph == "train" and len(items) > 180:
            R.add(K, "FAIL", f"train {len(items)} ภาพ > 180")
    for v in ("train.mp4", "eval.mp4"):
        p = c.live / "timelapse" / v
        if not p.exists():
            R.add(K, "FAIL", f"ไม่มี {v}")
            continue
        sh = sha_file(p)
        R.add(K, "PASS" if p.stat().st_size <= 10 * 2**20 and sh in first_seen else "WARN",
              f"{v} {p.stat().st_size / 1024:.0f} KB · sha256 {'อยู่' if sh in first_seen else 'ไม่อยู่'}ใน heartbeat")


# ================================================================ main
CHECKS = {"K1": k1, "K2": k2, "K3": k3, "K4": k4, "K5": k5, "K7": k7, "K8": k8, "K9": k9, "K10": k10, "K11": k11, "K15": k15}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", required=True, help="โฟลเดอร์ hw/results")
    ap.add_argument("--evidence", required=True, help="clone ของ branch evidence-live (มี evidence/live/)")
    ap.add_argument("--app", default=None, help="โฟลเดอร์ hw/app (ตรวจ STUDENT_TAG ใน .env.example)")
    ap.add_argument("--nonce", default=None)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--recorder-sha256", default=None, help="sha256 ที่คาดของ recorder.py (ค่าเริ่ม = ของผู้สอน 1.0-rc1)")
    ap.add_argument("--hidden-truth", default=None, help="CSV id,category[,intent] (ซ้อมเท่านั้น · ของจริงไม่มีเฉลย)")
    ap.add_argument("--frame-interval", type=float, default=20.0)
    ap.add_argument("--frame-tol", type=float, default=5.0)
    ap.add_argument("--nginx-tz-offset-h", type=float, default=0.0, help="TZ ของ nginx_error.log เทียบ UTC (เครื่องเช่าปกติ 0)")
    ap.add_argument("--only", default=None)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    c = Ctx(a)
    R = Report()
    keys = [k.strip().upper() for k in a.only.split(",")] if a.only else list(CHECKS)
    print(f"check_evidence · tag {c.tag} · results {c.res} · heartbeat {len(c.hb)} บรรทัด")
    for k in keys:
        if k not in CHECKS:
            print(f"ไม่รู้จัก {k}", file=sys.stderr)
            return 2
        try:
            CHECKS[k](c, R)
        except Exception as e:  # ตรวจข้อหนึ่งพังต้องไม่ทำให้ข้ออื่นไม่ถูกตรวจ
            R.add(k, "FAIL", f"ตรวจไม่ได้: {type(e).__name__}: {e}")
        print(f"\n{k}: {R.status(k)}")
        for st, msg in R.k[k]:
            print(f"  {st:<4} {msg}")
    summ = {k: R.status(k) for k in keys}
    print("\nสรุป: " + " · ".join(f"{k} {v}" for k, v in summ.items()))
    if a.json:
        Path(a.json).write_text(json.dumps({"summary": summ, "details": {k: R.k[k] for k in keys}},
                                           ensure_ascii=False, indent=1))
    return 1 if "FAIL" in summ.values() else 0


if __name__ == "__main__":
    sys.exit(main())
