#!/usr/bin/env python3
"""ตรวจ TEST-PLAN.md: รหัสไม่ซ้ำ · จำนวน 40–70 · TC ขั้นต่ำครบ · ทุก FR/BR มี TC · Traceability อ้าง TC ที่มีจริง

ใช้: python3 hw/test/check_plan.py [TEST-PLAN.md] [REQUIREMENTS.md]
ออกด้วยรหัส 0 เมื่อผ่านทุกข้อ · 1 เมื่อมีข้อไม่ผ่าน
"""
import re
import sys
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
plan_path = Path(sys.argv[1]) if len(sys.argv) > 1 else here / "TEST-PLAN.md"
req_path = Path(sys.argv[2]) if len(sys.argv) > 2 else here.parent / "docs" / "REQUIREMENTS.md"
plan = plan_path.read_text(encoding="utf-8")
req = req_path.read_text(encoding="utf-8")

TC_RE = r"TC-[A-Z0-9]+-[0-9]+"

def section(text, start, end):
    s = text.index(start)
    e = text.index(end, s + len(start))
    return text[s:e]

# 1) Test Case = แถวตารางในหัวข้อ 3 ที่ขึ้นต้นด้วย "| TC-"
tc_section = section(plan, "\n## 3. Test Case", "\n## 4. Traceability")
tc_ids = re.findall(rf"^\| ({TC_RE}) \|", tc_section, flags=re.M)
counts = Counter(tc_ids)
dups = sorted(k for k, v in counts.items() if v > 1)
defined = set(tc_ids)

# 2) Requirement ใน REQUIREMENTS.md (ตัวหนา) · FR และ BR (G1–G12 · R1–R4)
frs = sorted(set(re.findall(r"\*\*(FR-\d{2})\*\*", req)), key=lambda x: int(x[3:]))
brs = sorted(set(re.findall(r"\*\*([GR]\d{1,2})\*\*", req)), key=lambda x: (x[0], int(x[1:])))

# 3) Traceability: แถวที่ขึ้นต้นด้วยรหัส requirement ในหัวข้อ 4.1 และ 4.2
trace = section(plan, "\n## 4. Traceability", "\n### 4.3")
trace_map = {}
for line in trace.splitlines():
    m = re.match(r"^\| ((?:FR-\d{2})|(?:[GR]\d{1,2}))\b[^|]*\|([^|]*)\|", line)
    if m:
        trace_map.setdefault(m.group(1), set()).update(re.findall(TC_RE, m.group(2)))

MANDATORY = (
    [f"TC-R1-{i}" for i in range(1, 6)] + [f"TC-R2-{i}" for i in range(1, 4)]
    + [f"TC-R3-{i}" for i in range(1, 4)] + [f"TC-R4-{i}" for i in range(1, 5)]
    + ["TC-PRI-1", "TC-PRI-2", "TC-SSE-1"]
)

checks = []
checks.append(("รหัส TC ไม่ซ้ำ", not dups, f"{len(tc_ids)} รหัส · ซ้ำ {dups or 0}"))
checks.append(("จำนวน TC อยู่ในช่วง 40–70", 40 <= len(defined) <= 70, f"{len(defined)} ข้อ"))
miss_mand = [t for t in MANDATORY if t not in defined]
checks.append(("TC ขั้นต่ำของโจทย์ครบ 18", not miss_mand, f"ขาด {miss_mand or 0}"))
for kind, reqs in (("FR", frs), ("BR", brs)):
    missing = [r for r in reqs if not (trace_map.get(r, set()) & defined)]
    checks.append((f"ทุก {kind} ({len(reqs)} ข้อ: {reqs[0]}…{reqs[-1]}) มี TC ≥ 1", not missing, f"ไม่มี TC: {missing or 0}"))
    # TC ในแถวของ requirement ต้องอ้างถึง requirement นั้นในคอลัมน์อ้างอิงของ TC ด้วย
    mism = []
    for r in reqs:
        for t in sorted(trace_map.get(r, set())):
            row = re.search(rf"^\| {re.escape(t)} \|.*$", tc_section, flags=re.M)
            if row and not re.search(rf"(?<![A-Z0-9-]){re.escape(r)}(?![0-9])", row.group(0).rsplit("|", 3)[1]):
                mism.append(f"{r}→{t}")
    checks.append((f"Traceability ของ {kind} ตรงกับคอลัมน์อ้างอิงของ TC", not mism, f"ไม่ตรง: {mism or 0}"))
traced = set().union(*trace_map.values()) if trace_map else set()
ghost = sorted(traced - defined)
checks.append(("TC ที่อ้างใน Traceability มีอยู่จริง", not ghost, f"ไม่มีในหัวข้อ 3: {ghost or 0}"))
orphan = sorted(defined - traced)
checks.append(("ทุก TC ถูกอ้างใน Traceability", not orphan, f"ไม่ถูกอ้าง: {orphan or 0}"))

ok_all = True
for name, ok, detail in checks:
    ok_all &= ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name} · {detail}")
by_prefix = Counter(re.match(r"TC-([A-Z]+)", t).group(1) for t in tc_ids)
print("จำนวนตามกลุ่ม:", " · ".join(f"{k} {v}" for k, v in sorted(by_prefix.items())))
print("สรุป:", "ผ่านทุกข้อ" if ok_all else "มีข้อไม่ผ่าน")
sys.exit(0 if ok_all else 1)
