#!/usr/bin/env python3
"""preflight.py · ตรวจเครื่องที่เช่าก่อนเริ่มช่วง train (session.sh preflight · ใช้แค่ไลบรารีมาตรฐาน)

ตรวจ: torch.cuda + 2 GPU (venv เทรนและ venv vLLM) · /usr/bin/nvidia-smi · ดิสก์ว่าง · nginx ffmpeg (libx264)
      · recorder ยังทำงาน heartbeat สด และ push ล่าสุดสำเร็จ · sha256 ของ recorder.py · nonce และ tag ตรงกันทุกจุด
      · hidden_eval ตรง manifest.csv ทุก sha256 · โมเดลอยู่ใน HF cache · พอร์ต 8080/8001/8002 ว่าง
ผล: ตาราง PASS / WARN / FAIL / SKIP · exit 1 เมื่อมี FAIL
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

RECORDER_SHA256 = "954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a"  # recorder 1.0-rc1 (README_hw)
SMI = "/usr/bin/nvidia-smi"
TS_KEYS = ("ts_utc", "ts", "time_utc", "utc", "time", "timestamp")

results: list[tuple[str, str, str]] = []


def rec(status: str, name: str, detail: str) -> None:
    results.append((status, name, detail))
    print(f"{status:<5} {name:<18} {detail}", flush=True)


def run(argv: list[str], timeout: float = 30, env: dict | None = None) -> tuple[int, str, str]:
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, env=env)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, "", str(e)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def parse_ts(v) -> float | None:
    if isinstance(v, (int, float)):
        return float(v) / (1000.0 if v > 1e12 else 1.0)
    if not isinstance(v, str) or not v.strip():
        return None
    s = v.strip().replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


# ---------------------------------------------------------------- GPU
def check_torch(py: str, label: str, fake: bool) -> None:
    if fake:
        rec("SKIP", f"torch.cuda ({label})", "FAKE_MODEL=1 · ไม่มี GPU ในการซ้อม")
        return
    code = ("import json,torch;n=torch.cuda.device_count();"
            "print(json.dumps({'v':torch.__version__,'ok':torch.cuda.is_available(),'n':n,"
            "'names':[torch.cuda.get_device_name(i) for i in range(n)],"
            "'mem':[torch.cuda.get_device_properties(i).total_memory for i in range(n)]}))")
    rc, out, err = run([py, "-c", code], timeout=120)
    if rc != 0:
        rec("FAIL", f"torch.cuda ({label})", f"{py}: {err.strip().splitlines()[-1] if err.strip() else rc}")
        return
    d = json.loads(out.strip().splitlines()[-1])
    gb = [round(m / 2**30, 1) for m in d["mem"]]
    ok = d["ok"] and d["n"] == 2 and len(set(d["names"])) == 1 and all(m >= 22 * 2**30 for m in d["mem"])
    rec("PASS" if ok else "FAIL", f"torch.cuda ({label})",
        f"torch {d['v']} · is_available={d['ok']} · {d['n']} GPU · {d['names']} · {gb} GiB")


def check_smi(fake: bool) -> None:
    p = Path(SMI)
    if not (p.exists() and os.access(p, os.X_OK)):
        rec("FAIL", "nvidia-smi", f"ไม่พบ {SMI} (recorder เรียกด้วยพาธเต็มนี้)")
        return
    rc, out, err = run([SMI, "--query-gpu=index,uuid,name,memory.total", "--format=csv,noheader,nounits"])
    rows = [[x.strip() for x in ln.split(",")] for ln in out.strip().splitlines() if ln.strip()]
    ok = rc == 0 and len(rows) == 2 and len({r[2] for r in rows}) == 1 and len({r[1] for r in rows}) == 2
    note = " (stub ของการซ้อม)" if fake else ""
    rec("PASS" if ok else "FAIL", "nvidia-smi",
        f"{SMI}{note} · " + " · ".join(f"GPU{r[0]} {r[2]} {r[3]} MiB {r[1][:12]}…" for r in rows) if rows else err.strip())
    rc, out, _ = run([SMI, "--query-compute-apps=pid,used_memory", "--format=csv,noheader"])
    busy = [ln for ln in out.strip().splitlines() if ln.strip()]
    rec("PASS" if not busy else "WARN", "GPU ว่าง", "ไม่มี process ใช้ GPU" if not busy else
        f"มี process ใช้ GPU {len(busy)} ตัว: {busy[:3]} (เช่น VLLM::EngineCore ค้าง · ปิดก่อนเทรน)")


# ---------------------------------------------------------------- เครื่องมือ · ดิสก์ · พอร์ต
def check_disk(home: Path, min_gb: float) -> None:
    free = shutil.disk_usage(home).free / 2**30
    rec("PASS" if free >= min_gb else "FAIL", "ดิสก์ว่าง", f"{free:.1f} GiB ที่ {home} (ต้อง ≥ {min_gb:g})")


def check_tools() -> None:
    nginx = shutil.which("nginx")
    if not nginx:
        rec("FAIL", "nginx", "ไม่พบ (session.sh install)")
    else:
        _, out, err = run([nginx, "-v"])
        m = re.search(r"nginx/(\d+)\.(\d+)\.(\d+)", out + err)
        ok = bool(m) and (int(m.group(1)), int(m.group(2))) >= (1, 18)
        rec("PASS" if ok else "FAIL", "nginx", f"{nginx} · {(out + err).strip()} (ต้อง ≥ 1.18)")
    ff = shutil.which("ffmpeg")
    if not ff:
        rec("FAIL", "ffmpeg", "ไม่พบ (session.sh install)")
    else:
        _, out, _ = run([ff, "-hide_banner", "-encoders"])
        rec("PASS" if "libx264" in out else "FAIL", "ffmpeg", f"{ff} · libx264 {'มี' if 'libx264' in out else 'ไม่มี'}")
    miss = [t for t in ("git", "curl", "setsid", "flock", "pgrep", "sha256sum", "tar") if not shutil.which(t)]
    rec("PASS" if not miss else "FAIL", "เครื่องมืออื่น", "ครบ" if not miss else f"ขาด {miss}")


def check_ports(app: Path) -> None:
    busy = []
    for port in (8080, 8001, 8002):
        s = socket.socket()
        s.settimeout(0.5)
        if s.connect_ex(("127.0.0.1", port)) == 0:
            busy.append(port)
        s.close()
    ours = (app / "ai" / "serve" / ".run" / "nginx.pid").exists() or any(
        (app / "ai" / "serve" / ".run").glob("replica_*.pid"))
    if not busy:
        rec("PASS", "พอร์ต", "8080 8001 8002 ว่าง")
    else:
        rec("WARN" if ours else "FAIL", "พอร์ต", f"มีบริการที่พอร์ต {busy} "
            + ("(ของ cluster.sh)" if ours else "(ไม่ใช่ของ cluster.sh · ปิดก่อน)"))


# ---------------------------------------------------------------- recorder · evidence
def find_recorder() -> list[tuple[int, list[str], Path]]:
    out = []
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            argv = (d / "cmdline").read_bytes().decode(errors="replace").split("\0")
            cwd = Path(os.readlink(d / "cwd"))
        except OSError:
            continue
        if any(a.endswith("recorder.py") for a in argv) and "python" in Path(argv[0]).name:
            out.append((int(d.name), [a for a in argv if a], cwd))
    return out


def argval(argv: list[str], key: str) -> str | None:
    for i, a in enumerate(argv):
        if a == key and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith(key + "="):
            return a.split("=", 1)[1]
    return None


def same_path(a: str | None, b: Path, cwd: Path) -> bool:
    if not a:
        return False
    p = Path(os.path.expanduser(a))
    p = p if p.is_absolute() else cwd / p
    try:
        return p.resolve() == b.resolve()
    except OSError:
        return False


def check_recorder(a, nonce: str | None, tag: str | None) -> None:
    hw, evid = Path(a.hw), Path(a.evidence)
    live = evid / "evidence" / "live"
    procs = find_recorder()
    if not procs:
        rec("FAIL", "recorder", "ไม่พบ process python … recorder.py (เปิดเป็นงานแรกบนเครื่อง · README ขั้นที่ 2)")
    else:
        pid, argv, cwd = procs[0]
        script = next(x for x in argv if x.endswith("recorder.py"))
        sp = Path(script) if Path(script).is_absolute() else cwd / script
        want = a.recorder_sha256 or RECORDER_SHA256
        got = sha256_file(sp) if sp.exists() else "ไม่พบไฟล์"
        rec("PASS" if got == want else "FAIL", "recorder sha256",
            f"{sp} · {got[:16]}… {'ตรง' if got == want else 'ไม่ตรงกับ ' + want[:16] + '…'}"
            + (" (ค่าของการซ้อม)" if a.recorder_sha256 else ""))
        probs = []
        if nonce and argval(argv, "--nonce") != nonce:
            probs.append(f"--nonce {argval(argv, '--nonce')!r} ≠ NONCE")
        if tag and argval(argv, "--examinee") and not tag.startswith(f"hw-{argval(argv, '--examinee')}-"):
            probs.append(f"--examinee {argval(argv, '--examinee')} ไม่ตรงกับ tag {tag}")
        if not same_path(argval(argv, "--watch"), hw / "results", cwd):
            probs.append(f"--watch {argval(argv, '--watch')} ≠ {hw / 'results'}")
        if not same_path(argval(argv, "--phase-file"), hw / "PHASE", cwd):
            probs.append(f"--phase-file {argval(argv, '--phase-file')} ≠ {hw / 'PHASE'}")
        if not same_path(argval(argv, "--repo"), evid, cwd):
            probs.append(f"--repo {argval(argv, '--repo')} ≠ {evid}")
        rec("PASS" if not probs else "FAIL", "recorder args", f"pid {pid} · " + ("ตรง" if not probs else " · ".join(probs)))

    hb = live / "heartbeat.jsonl"
    lines = [ln for ln in hb.read_text(errors="replace").splitlines() if ln.strip()] if hb.exists() else []
    if not lines:
        rec("FAIL", "heartbeat", f"ไม่มี {hb}")
    else:
        last = json.loads(lines[-1])
        t = next((parse_ts(last[k]) for k in TS_KEYS if k in last and parse_ts(last[k])), None)
        age = time.time() - t if t else 1e9
        rec("PASS" if age <= 150 else "FAIL", "heartbeat", f"{len(lines)} บรรทัด · ล่าสุดเมื่อ {age:.0f} วินาทีก่อน "
            f"· phase={last.get('phase')}")
        problems = []
        if nonce and last.get("nonce") != nonce:
            problems.append(f"nonce={last.get('nonce')!r}")
        if tag and last.get("tag") != tag:          # recorder: tag = hw-<--examinee>-<nonce[:6]>
            problems.append(f"tag={last.get('tag')!r} ≠ {tag}")
        rec("PASS" if not problems else "FAIL", "heartbeat nonce/tag",
            f"nonce และ tag {tag} ตรง" if not problems else " · ".join(problems))
        iid = last.get("instance_id")
        src = next((json.loads(x).get("instance_id_source") for x in reversed(lines) if '"instance_id_source"' in x), "-")
        rec("PASS" if iid else "WARN", "heartbeat instance_id",
            f"{iid} (อ่านจาก {src})" if iid
            else "recorder หา instance id ไม่ได้ (CONTAINER_ID/VAST_CONTAINERLABEL) · เปิดใหม่ด้วย --instance-id <id>")
        gerr = last.get("gpu_error")
        rec("FAIL" if gerr else "PASS", "heartbeat gpus", gerr or f"{len(last.get('gpus') or [])} GPU · "
            + ", ".join(f"{g.get('index')}:{str(g.get('uuid'))[:12]}…" for g in last.get("gpus") or []))
        # K1: static.recorder_sha256 (บรรทัดแรก · ทุก seq%60 · phase-change · exit) และ hash chain = sha256(บรรทัดก่อนหน้า)
        recs = [json.loads(x) for x in lines]
        st = [r["static"].get("recorder_sha256") for r in recs if isinstance(r.get("static"), dict)]
        want = a.recorder_sha256 or RECORDER_SHA256
        rec("PASS" if st and set(st) == {want} else "FAIL", "heartbeat static.recorder_sha256",
            f"{len(st)} บรรทัด · {sorted(set(s[:16] for s in st if s))}")
        broken = sum(1 for i, r in enumerate(recs)
                     if r.get("prev_hash") != ("0" * 64 if i == 0 else hashlib.sha256(lines[i - 1].encode()).hexdigest()))
        rec("PASS" if not broken else "FAIL", "hash chain", f"{len(lines)} บรรทัด · prev_hash ไม่ตรง {broken}")
        lp = last.get("last_push")
        rec("PASS" if lp == "ok" else ("WARN" if lp == "none" else "FAIL"), "heartbeat last_push",
            f"{lp} · สำเร็จล่าสุด {last.get('last_push_ok_utc')}" + (" (ยังไม่ถึงรอบ push แรก)" if lp == "none" else ""))

    # push ล่าสุดสำเร็จ: fetch แล้ว HEAD ต้องไม่มี commit ค้างนานเกินรอบ push · commit ล่าสุดบน remote ≤ 15 นาที (K3)
    if not (evid / ".git").exists():
        rec("FAIL", "push", f"{evid} ไม่ใช่ git clone ของ evidence-live")
        return
    g = ["git", "-C", str(evid)]
    br = run(g + ["rev-parse", "--abbrev-ref", "HEAD"])[1].strip()
    rc, _, err = run(g + ["fetch", "-q", "origin", br], timeout=60)
    if rc != 0:
        rec("FAIL", "push", f"git fetch ไม่สำเร็จ: {err.strip()[:200]}")
        return
    ahead = run(g + ["rev-list", "--count", f"origin/{br}..HEAD"])[1].strip() or "?"
    oldest = run(g + ["log", "--reverse", "--format=%ct", f"origin/{br}..HEAD"])[1].split()
    remote_ct = int(run(g + ["log", "-1", "--format=%ct", f"origin/{br}"])[1].strip() or 0)
    remote_age = time.time() - remote_ct
    pending_age = time.time() - int(oldest[0]) if oldest else 0
    status = "PASS"
    if br != "evidence-live":
        status = "FAIL"
    elif pending_age > 11 * 60:
        status = "FAIL"
    elif remote_age > 15 * 60:
        status = "WARN" if len(lines) <= 12 else "FAIL"
    tail_log = ""
    rl = Path(a.recorder_log).expanduser()
    if rl.exists():
        pl = [ln for ln in rl.read_text(errors="replace").splitlines() if "push" in ln.lower()]
        if pl:
            tail_log = f" · recorder.log: {pl[-1].strip()[:120]}"
            if re.search(r"fail|error|denied|rejected", pl[-1], re.I) and status == "PASS":
                status = "WARN"
    rec(status, "push", f"branch {br} · commit บน remote ล่าสุด {remote_age / 60:.1f} นาทีก่อน · ค้างยังไม่ push {ahead} commit"
        + (f" (เก่าสุด {pending_age / 60:.1f} นาที)" if oldest else "") + tail_log)

    tagf = live / "TAG"
    if tag:
        got = tagf.read_text().strip() if tagf.exists() else None
        rec("PASS" if got == tag else "FAIL", "evidence TAG", f"{tagf}: {got!r}")
    vs = live / "vast_instance_start.json"
    if vs.exists():
        try:
            d = json.loads(vs.read_text())
            secret = [k for k in ("extra_env", "jupyter_token", "onstart", "ssh_key") if d.get(k)]
            lab = d.get("label")
            ok = (not tag or lab == tag) and not secret
            rec("PASS" if ok else "FAIL", "vast_instance_start", f"label={lab!r}"
                + (f" · ยังมีค่าลับ {secret}" if secret else " · ไม่มีค่าลับ"))
        except ValueError:
            rec("FAIL", "vast_instance_start", "ไม่ใช่ JSON")
    else:
        rec("WARN", "vast_instance_start", f"ยังไม่มี {vs} (วางจากเครื่องเรา · local.md)")


def check_identity(a, nonce: str | None, tag: str | None) -> None:
    if not nonce or not re.fullmatch(r"[a-z0-9]{12}", nonce):
        rec("FAIL", "NONCE", f"{nonce!r} ไม่ใช่ 12 ตัว a-z0-9")
        return
    seed = int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16)
    ok = bool(tag) and re.fullmatch(r"hw-\d+[ab]-[a-z0-9]{6}", tag) and tag.endswith("-" + nonce[:6])
    rec("PASS" if ok else "FAIL", "tag", f"STUDENT_TAG={tag} · nonce6={nonce[:6]} · SEED={seed}")
    app = Path(a.app)
    bad = []
    for name in ("nginx.conf", "nginx_c1.conf", "nginx_c2.conf"):
        p = app / "ai" / "serve" / name
        if not p.exists() or f"|{tag}'" not in p.read_text():
            bad.append(name)
    rec("PASS" if not bad else "FAIL", "tag ใน log_format", "nginx*.conf ใช้ tag นี้" if not bad else f"ไม่ตรง: {bad}")
    common = app / "ai" / "train" / "common.py"
    m = re.search(r'DEFAULT_TAG\s*=\s*"([^"]+)"', common.read_text()) if common.exists() else None
    env_ex = app / ".env.example"
    m2 = re.search(r"^STUDENT_TAG=(\S+)", env_ex.read_text(), re.M) if env_ex.exists() else None
    probs = []
    if m and m.group(1) != tag:
        probs.append(f"common.DEFAULT_TAG={m.group(1)}")
    if m2 and m2.group(1) != tag:
        probs.append(f".env.example STUDENT_TAG={m2.group(1)}")
    rec("PASS" if not probs else "WARN", "tag ในโค้ด", "ตรง" if not probs else " · ".join(probs)
        + ("" if probs else f" (common.py · .env.example{'' if env_ex.exists() else ' ไม่ได้ส่งขึ้นเครื่อง'})"))


def check_hidden(a, fake: bool) -> None:
    hid = Path(a.hidden).expanduser()
    res = Path(a.hw) / "results"
    try:
        hid.resolve().relative_to(res.resolve())
        rec("FAIL", "hidden_eval ที่อยู่", f"{hid} อยู่ใต้ results (ห้าม commit input ของชุดลับ)")
    except ValueError:
        rec("PASS", "hidden_eval ที่อยู่", f"{hid} อยู่นอก results")
    man = hid / "manifest.csv"
    if not man.exists():
        rec("FAIL", "hidden_eval", f"ไม่มี {man}")
        return
    with open(man, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    ids = [r["id"].strip() for r in rows]
    bad, missing = [], []
    for r in rows:
        p = hid / f"{r['id'].strip()}.txt"
        if not p.exists():
            missing.append(r["id"])
        elif sha256_file(p) != r["sha256"].strip().lower():
            bad.append(r["id"])
    extra = sorted({p.stem for p in hid.iterdir() if p.is_file() and p.name != "manifest.csv"} - set(ids))
    n_ok = len(rows) == 200 or fake
    ok = not bad and not missing and len(set(ids)) == len(ids) and n_ok
    rec("PASS" if ok else "FAIL", "hidden_eval sha256",
        f"{len(rows)} รายการ{'' if len(rows) == 200 else ' (โจทย์กำหนด 200)'} · sha256 ไม่ตรง {len(bad)} · ไม่มีไฟล์ {len(missing)} "
        f"· id ซ้ำ {len(ids) - len(set(ids))} · ไฟล์เกิน {len(extra)}")
    rc = res / "quality" / "manifest.csv"
    if rc.exists():
        same = rc.read_bytes() == man.read_bytes()
        rec("PASS" if same else "FAIL", "manifest ใน results", "ตรงกับ hidden_eval/manifest.csv" if same else "ไม่ตรง")


def check_model_cache(a, fake: bool) -> None:
    if fake:
        rec("SKIP", "HF cache", "FAKE_MODEL=1 ใช้โมเดลจิ๋ว")
        vb = Path(a.app) / "ai" / "serve" / "fake_vllm.py"
        rec("PASS" if vb.exists() else "FAIL", "vLLM", f"FAKE_MODEL=1 · {vb}")
        return
    code = ("from huggingface_hub import try_to_load_from_cache as t;import sys;"
            "r=[t('Qwen/Qwen3-4B-Instruct-2507',f) for f in ('config.json','model.safetensors.index.json','tokenizer.json')];"
            "print(all(isinstance(x,str) for x in r))")
    rc, out, err = run([a.py_train, "-c", code], timeout=60)
    rec("PASS" if out.strip() == "True" else "FAIL", "HF cache", "Qwen/Qwen3-4B-Instruct-2507 อยู่ใน cache"
        if out.strip() == "True" else f"ยังไม่ดาวน์โหลด ({err.strip()[-150:]}) · session.sh install")
    vb = Path(os.path.expanduser(a.vllm_bin))
    if not vb.exists():
        rec("FAIL", "vLLM", f"ไม่พบ {vb} (session.sh install)")
        return
    rc, out, err = run([str(vb.parent / "python"), "-c", "import vllm;print(vllm.__version__)"], timeout=180)
    rec("PASS" if rc == 0 else "FAIL", "vLLM", f"{vb} · {out.strip() or err.strip()[-150:]}")
    check_torch(str(vb.parent / "python"), "venv-vllm", False)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hw", default=os.path.expanduser("~/hw"))
    ap.add_argument("--app", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--hidden", default=os.path.expanduser("~/hidden_eval"))
    ap.add_argument("--evidence", default=os.path.expanduser("~/evidence"))
    ap.add_argument("--recorder-log", default="~/recorder.log")
    ap.add_argument("--recorder-sha256", default=None, help="ค่าที่คาด (ค่าเริ่มต้นของผู้สอน · ใช้ค่าอื่นได้เฉพาะการซ้อม)")
    ap.add_argument("--py-train", default=os.path.expanduser("~/venv-train/bin/python"))
    ap.add_argument("--vllm-bin", default=os.path.expanduser("~/venv-vllm/bin/vllm"))
    ap.add_argument("--nonce", default=os.environ.get("NONCE"))
    ap.add_argument("--tag", default=os.environ.get("STUDENT_TAG"))
    ap.add_argument("--min-disk-gb", type=float, default=40.0)
    ap.add_argument("--fake", action="store_true")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    if a.recorder_sha256 and not a.fake:
        print("--recorder-sha256 ใช้ได้เฉพาะ --fake (งานจริงต้องเป็นของผู้สอน)", file=sys.stderr)
        return 2
    print(f"preflight {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} · {'FAKE_MODEL=1 (ซ้อม)' if a.fake else 'GPU จริง'}")
    check_torch(a.py_train if Path(a.py_train).exists() else "python3", "venv-train", a.fake)
    check_smi(a.fake)
    check_disk(Path.home(), a.min_disk_gb)
    check_tools()
    check_ports(Path(a.app))
    check_identity(a, a.nonce, a.tag)
    check_recorder(a, a.nonce, a.tag)
    check_hidden(a, a.fake)
    check_model_cache(a, a.fake)
    n = {s: sum(1 for r in results if r[0] == s) for s in ("PASS", "WARN", "FAIL", "SKIP")}
    print(f"สรุป: PASS {n['PASS']} · WARN {n['WARN']} · FAIL {n['FAIL']} · SKIP {n['SKIP']}")
    if a.json:
        Path(a.json).write_text(json.dumps({"results": [dict(zip(("status", "check", "detail"), r)) for r in results],
                                            "counts": n}, ensure_ascii=False, indent=1))
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
