#!/usr/bin/env python3
"""ตรวจว่ารหัส TC ในแผน · ผลรัน Playwright · TEST-REPORT · GIF ตรงกันครบ และ GIF อยู่ในเพดาน

ใช้: python3 hw/test/e2e/scripts/check_counts.py
  - แผน: แถวตาราง "| TC-… |" ในหัวข้อ 3 ของ hw/test/TEST-PLAN.md
  - ผลรัน: hw/test/e2e/test-results/results.json (JSON reporter ของ Playwright)
  - รายงาน: แถว "| TC-… |" ในตาราง "ผลรายข้อ" ของ hw/test/TEST-REPORT.md
  - GIF: hw/evidence/gif/TC-*.gif · 10 fps · กว้าง 960 · ≤ 3 MB · ≤ 20 วินาที · รวม ≤ 60 MB
ออกด้วยรหัส 0 เมื่อผ่านทุกข้อ · 1 เมื่อมีข้อไม่ผ่าน
"""
import json
import re
import sys
from pathlib import Path

E2E = Path(__file__).resolve().parents[1]
TEST = E2E.parent
HW = TEST.parent
TC_RE = r"TC-[A-Z0-9]+-[0-9]+"


def plan_ids():
    s = (TEST / "TEST-PLAN.md").read_text(encoding="utf-8")
    sec = s[s.index("\n## 3. Test Case"):s.index("\n## 4. Traceability")]
    return re.findall(rf"^\| ({TC_RE}) \|", sec, flags=re.M)


def run_results():
    data = json.loads((E2E / "test-results" / "results.json").read_text(encoding="utf-8"))
    out = {}

    def walk(suite):
        for s in suite.get("suites", []):
            walk(s)
        for sp in suite.get("specs", []):
            m = re.match(rf"^({TC_RE}) ", sp["title"])
            if not m:
                continue
            for t in sp.get("tests", []):
                r = t["results"][-1] if t.get("results") else {}
                out.setdefault(m.group(1), []).append(r.get("status", "notrun"))
    walk(data)
    return out


def report_rows():
    p = TEST / "TEST-REPORT.md"
    if not p.exists():
        return {}
    s = p.read_text(encoding="utf-8")
    start = s.find("## 2. ผลรายข้อ")
    end = s.find("\n## ", start + 5)
    sec = s[start:end if end > 0 else None]
    rows = {}
    for line in sec.splitlines():
        m = re.match(rf"^\| ({TC_RE}) \|(.*)$", line)
        if m:
            rows.setdefault(m.group(1), []).append(m.group(2))
    return rows


def gif_info(path: Path):
    """อ่าน header ของ GIF: กว้าง สูง จำนวนเฟรม ความยาว (วินาที) และ delay ที่ใช้"""
    b = path.read_bytes()
    w, h = int.from_bytes(b[6:8], "little"), int.from_bytes(b[8:10], "little")
    i = 13
    if b[10] & 0x80:
        i += 3 * (2 ** ((b[10] & 7) + 1))
    frames, total_cs, delays = 0, 0, set()
    while i < len(b):
        c = b[i]
        if c == 0x21:  # extension
            label = b[i + 1]
            i += 2
            if label == 0xF9:
                d = int.from_bytes(b[i + 2:i + 4], "little")
                total_cs += d
                delays.add(d)
            while b[i] != 0:
                i += b[i] + 1
            i += 1
        elif c == 0x2C:  # image
            frames += 1
            flags = b[i + 9]
            i += 10
            if flags & 0x80:
                i += 3 * (2 ** ((flags & 7) + 1))
            i += 1  # LZW min code size
            while b[i] != 0:
                i += b[i] + 1
            i += 1
        elif c == 0x3B:
            break
        else:
            break
    return {"w": w, "h": h, "frames": frames, "sec": total_cs / 100, "delays": sorted(delays), "bytes": len(b)}


def main():
    checks = []
    plan = plan_ids()
    plan_set = set(plan)
    checks.append(("รหัส TC ในแผนไม่ซ้ำ", len(plan) == len(plan_set), f"{len(plan)} รหัส"))

    try:
        run = run_results()
    except FileNotFoundError:
        run = {}
    run_set = set(run)
    dup_run = sorted(k for k, v in run.items() if len(v) > 1)
    checks.append(("ทุก TC ในแผนมี test ใน Playwright (ชื่อขึ้นต้นด้วยรหัส)", plan_set <= run_set, f"ขาด {sorted(plan_set - run_set) or 0}"))
    checks.append(("ไม่มี test ที่ไม่อยู่ในแผน และไม่มีรหัสซ้ำ", run_set <= plan_set and not dup_run, f"เกิน {sorted(run_set - plan_set) or 0} · ซ้ำ {dup_run or 0}"))
    not_run = sorted(k for k, v in run.items() if v[-1] not in ("passed", "failed", "timedOut"))
    checks.append(("ทุก test รันจริง (passed/failed)", not not_run, f"ไม่ได้รัน {not_run or 0}"))

    rep = report_rows()
    rep_set = set(rep)
    checks.append(("TEST-REPORT มีผลครบทุก TC ในแผน", plan_set <= rep_set, f"{len(rep_set)} แถว · ขาด {sorted(plan_set - rep_set) or 0}"))
    checks.append(("TEST-REPORT ไม่มี TC เกินหรือซ้ำ", rep_set <= plan_set and all(len(v) == 1 for v in rep.values()), f"เกิน {sorted(rep_set - plan_set) or 0}"))
    mism = []
    for tc, cells in rep.items():
        if tc not in run:
            continue
        txt = cells[0]
        rep_pass = "ผ่าน" in txt and "ไม่ผ่าน" not in txt
        if rep_pass != (run[tc][-1] == "passed"):
            mism.append(tc)
    checks.append(("ผล ผ่าน/ไม่ผ่าน ใน TEST-REPORT ตรงกับ results.json", not mism, f"ไม่ตรง {mism or 0}"))
    links = [tc for tc, cells in rep.items() if f"evidence/gif/{tc}.gif" not in cells[0]]
    checks.append(("ทุกแถวใน TEST-REPORT ลิงก์ GIF ของตัวเอง", not links, f"ไม่มีลิงก์ {links or 0}"))

    gdir = HW / "evidence" / "gif"
    gifs = {p.stem: p for p in sorted(gdir.glob("TC-*.gif"))}
    gif_set = set(gifs)
    checks.append(("GIF ครบ 1 ไฟล์ต่อ 1 TC", gif_set == plan_set, f"{len(gif_set)} ไฟล์ · ขาด {sorted(plan_set - gif_set) or 0} · เกิน {sorted(gif_set - plan_set) or 0}"))
    bad, total = [], 0
    for tc, p in gifs.items():
        g = gif_info(p)
        total += g["bytes"]
        problems = []
        if g["w"] != 960:
            problems.append(f"กว้าง {g['w']}")
        if g["bytes"] > 3 * 1024 * 1024:
            problems.append(f"{g['bytes'] / 1048576:.2f} MB")
        if g["sec"] > 20.0:
            problems.append(f"{g['sec']:.1f} s")
        if g["delays"] and g["delays"] != [10]:
            problems.append(f"delay {g['delays']} (ไม่ใช่ 10 fps)")
        if g["frames"] < 10:
            problems.append(f"{g['frames']} เฟรม")
        if problems:
            bad.append(f"{tc}: {', '.join(problems)}")
    checks.append(("GIF ทุกไฟล์ 960 px · 10 fps · ≤ 3 MB · ≤ 20 วินาที", not bad, f"ไม่ผ่าน {bad or 0}"))
    checks.append(("GIF รวม ≤ 60 MB", total <= 60 * 1024 * 1024, f"{total / 1048576:.1f} MB"))

    ok_all = True
    for name, ok, detail in checks:
        ok_all &= ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name} · {detail}")
    passed = sum(1 for v in run.values() if v[-1] == "passed")
    print(f"จำนวน: แผน {len(plan_set)} · Playwright {len(run_set)} (ผ่าน {passed} · ไม่ผ่าน {len(run_set) - passed}) · TEST-REPORT {len(rep_set)} · GIF {len(gif_set)}")
    print("สรุป:", "ตรงกันครบ" if ok_all else "มีข้อไม่ผ่าน")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
