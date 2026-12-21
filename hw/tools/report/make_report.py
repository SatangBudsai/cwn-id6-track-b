#!/usr/bin/env python3
"""make_report.py · สร้างกราฟและรายงานของ SupportTriage (hw-6b-lraogo) จากไฟล์ผลดิบจริง

อ่านไฟล์ผลที่เครื่องเช่าสร้าง (ไม่แก้ไฟล์ใดใน hw/results) แล้วเขียน
    hw/results/train/COMPARE.md        Baseline เทียบโมเดลที่เทรน บน validation · loss/metric · Overfitting · รายการที่ตอบผิด
    hw/results/serving/SERVING.md      ความจุ 3 แบบ · p95 · throughput · error · TTFT · ค่าที่ตั้งจริง · Failover · คอขวด
    hw/DELIVERY.md                     สรุปผู้บริหาร · User Story → Requirement → Test Case → ผล · Exit Criteria
    hw/evidence/charts/*.png           กราฟทั้งหมด (พื้นทึบ · ชุดสีเดียว · ไม่มีแกน y คู่)

ไม่มีตัวเลขผลที่พิมพ์ด้วยมือ: ทุกค่าคำนวณจากไฟล์ดิบ · ถ้าไฟล์ผลที่ต้องใช้ยังไม่มีจะหยุดโดยไม่เขียนอะไร และบอกว่าขาดไฟล์ใด (exit 2)
ค่าคงที่ที่ฝังไว้มีเฉพาะ "ค่าจากโจทย์" (11 หมวด · เกณฑ์ 0.050 / 0.850 · SLO สำรอง) ซึ่งไม่ใช่ผลวัด

ใช้:
    python3 make_report.py                       # ทั้งหมด (ต้องมีไฟล์ผลครบ)
    python3 make_report.py --only train|serving|delivery
    python3 make_report.py --hw /tmp/synth/hw     # ชี้โฟลเดอร์ hw อื่น (ใช้ทดสอบด้วยข้อมูลสังเคราะห์)
    python3 make_report.py --candidates 15        # แสดง id ชุดลับที่โมเดลไม่มั่นใจที่สุด ช่วยคนเลือกดูด้วยตา (ไม่ใช่ข้อสรุปว่าผิด)
ต้องมี matplotlib (pip install matplotlib) · ฟอนต์ไทย: Garuda · Loma · Waree (ชุด tlwg) หรือ Noto Sans Thai / Sarabun
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from pathlib import Path

# ----------------------------------------------------------------------------- ค่าจากโจทย์ (ไม่ใช่ผลวัด)
CATEGORIES = ["ACCOUNT", "ORDER", "REFUND", "CONTACT", "INVOICE", "PAYMENT",
              "FEEDBACK", "DELIVERY", "SHIPPING", "SUBSCRIPTION", "CANCEL"]
MIN_GAIN_F1 = Fraction(50, 1000)       # trained − baseline ≥ 0.050 (PROBLEM.md หัวข้อ 7)
TARGET_F1 = Fraction(850, 1000)        # ชุดวัดผลลับ ≥ 0.850
SLO_FALLBACK = {"ttft_p95_ms": 2000, "speed_p5_tps": 15.0, "error_rate_pct_lt": 1.0}   # PROBLEM.md หัวข้อ 8
WARMUP_S, MEASURE_S = 10, 60
WRONG_MIN, WRONG_MAX = 3, 10           # M4b
TZ_TH = timezone(timedelta(hours=7))

# ----------------------------------------------------------------------------- ชุดสี (dataviz reference · 3 slot แรก validate แล้ว --pairs all)
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, SURF = "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
BAD = "#d03b3b"          # สถานะ critical (ใช้คู่กับไอคอนและข้อความเสมอ)
C_BASE, C_TRAIN, C_VAL = ORANGE, BLUE, AQUA
C_CFG = {"c1": BLUE, "c2": ORANGE, "c3": AQUA}
CFG_NAME = {"c1": "แบบที่ 1 (c1)", "c2": "แบบที่ 2 (c2)", "c3": "แบบที่ 3 (c3)"}
CFG_DESC = {"c1": "1 replica · GPU 0 · max-num-seqs 1",
            "c2": "1 replica · GPU 0 · Continuous Batching",
            "c3": "2 replica · GPU 0+1 · NGINX least_conn"}
CFG_SHORT = {"c1": "1 GPU · ทีละคำขอ", "c2": "1 GPU · batching", "c3": "2 GPU · least_conn"}

OK_I, NO_I, WARN_I = "✅", "❌", "⚠️"


# ============================================================================= เครื่องมือทั่วไป
class Missing(Exception):
    def __init__(self, files):
        self.files = files


def read_jsonl(p: Path) -> list[dict]:
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def read_csv(p: Path) -> list[dict]:
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def rhu(x: Fraction, nd: int) -> str:
    """ปัดครึ่งขึ้นเป็นทศนิยม nd ตำแหน่งแบบแน่นอน (ไม่มีความคลาดของ float) → สตริง"""
    scaled = math.floor(x * 10 ** nd + Fraction(1, 2))
    sign = "-" if scaled < 0 else ""
    scaled = abs(scaled)
    s = str(scaled).rjust(nd + 1, "0")
    return sign + (s[:-nd] + "." + s[-nd:] if nd else s)


def esc(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def mdtable(header: list[str], rows: list[list], align: list[str] | None = None) -> str:
    al = align or ["---"] * len(header)
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(al) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def md_cells(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def md_section(text: str, heading_re: str) -> str:
    """เนื้อหาของหัวข้อแรกที่ตรง regex จนถึงหัวข้อระดับเท่ากันหรือสูงกว่าถัดไป"""
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m and re.search(heading_re, m.group(2)):
            lvl = len(m.group(1))
            j = i + 1
            while j < len(lines):
                m2 = re.match(r"^(#{1,6})\s", lines[j])
                if m2 and len(m2.group(1)) <= lvl:
                    break
                j += 1
            return "\n".join(lines[i + 1:j])
    return ""


def md_table_rows(section: str) -> list[list[str]]:
    rows, started = [], False
    for ln in section.splitlines():
        if ln.strip().startswith("|"):
            cells = md_cells(ln)
            if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                started = True
                continue
            if started:
                rows.append(cells)
        elif started and ln.strip() == "":
            if rows:
                break
    return rows


def parse_ms(s: str | None) -> int | None:
    if s is None:
        return None
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.replace(microsecond=0).timestamp()) * 1000 + dt.microsecond // 1000


def pctile(xs, q: str):
    """nearest-rank ตามโจทย์: xs[ceil(q × len) − 1]"""
    if not xs:
        return None
    ys = sorted(xs)
    k = min(max(math.ceil(Fraction(q) * len(ys)), 1), len(ys))
    return ys[k - 1]


def need(paths: list[Path], hw: Path) -> list[str]:
    return [str(p.relative_to(hw)) if p.is_relative_to(hw) else str(p) for p in paths if not p.exists()]


def rel(frm: Path, to: Path) -> str:
    import os
    return os.path.relpath(to, frm.parent).replace("\\", "/")


# ============================================================================= matplotlib
_plt = None


def plt_setup():
    global _plt
    if _plt is not None:
        return _plt
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    have = {f.name for f in fm.fontManager.ttflist}
    prefer = ["Noto Sans Thai", "Sarabun", "Garuda", "Loma", "Waree", "Laksaman", "Umpush", "Tlwg Typo", "Leelawadee UI", "Leelawadee", "Tahoma"]  # Linux · Windows
    fonts = [f for f in prefer if f in have]
    if not fonts:
        print("คำเตือน: ไม่พบฟอนต์ไทย (Garuda/Loma/Noto Sans Thai/Sarabun) · ตัวอักษรไทยในกราฟจะไม่แสดง", file=sys.stderr)
    plt.rcParams.update({
        "font.family": fonts + ["DejaVu Sans"], "axes.unicode_minus": False,
        "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
        "savefig.edgecolor": SURF, "figure.dpi": 100, "savefig.dpi": 150,
        "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.edgecolor": AXIS, "axes.linewidth": 1.0,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
        "axes.axisbelow": True, "axes.titlesize": 12, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.labelsize": 10.5, "xtick.labelsize": 10, "ytick.labelsize": 10,
        "legend.frameon": False, "legend.fontsize": 10, "lines.linewidth": 2.0,
        "hatch.linewidth": 1.2, "text.parse_math": False,
    })
    _plt = plt
    return plt


def fig_title(fig, title: str, sub: str | None = None):
    fig.text(0.015, 0.975, title, fontsize=15, fontweight="bold", color=INK, ha="left", va="top")
    if sub:
        fig.text(0.015, 0.925, sub, fontsize=10.5, color=INK2, ha="left", va="top")


def save_fig(fig, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, facecolor=SURF)
    _plt.close(fig)


def bar_labels(ax, bars, fmts, dy=4, color=INK, size=10.5, weight="bold"):
    for b, t in zip(bars, fmts):
        h = b.get_height()
        ax.annotate(t, (b.get_x() + b.get_width() / 2, h), xytext=(0, dy), textcoords="offset points",
                    ha="center", va="bottom", fontsize=size, color=color, fontweight=weight)


# ============================================================================= ส่วนที่ 1: เทรน / เปรียบเทียบบน validation
def prf(rows: list[dict]) -> dict:
    """ตัวชี้วัดตามโจทย์ข้อ 5 (หัวข้อ 6): macro_f1_category · acc_intent · json_valid_pct (ใช้ Fraction ไม่มีความคลาดของ float)"""
    m = len(rows)
    labels = sorted({r["truth"]["category"] for r in rows})
    tp, fp, fn = Counter(), Counter(), Counter()
    intent_ok = valid = 0
    for r in rows:
        t = r["truth"]["category"]
        a = r.get("answer")
        if a is not None:
            valid += 1
        pred = a.get("category") if isinstance(a, dict) else None
        pred = pred if pred in CATEGORIES else None
        if pred == t:
            tp[t] += 1
        else:
            fn[t] += 1
            if pred is not None:
                fp[pred] += 1
        if isinstance(a, dict) and a.get("intent") == r["truth"].get("intent"):
            intent_ok += 1
    f1 = {}
    for c in labels:
        d = 2 * tp[c] + fp[c] + fn[c]
        f1[c] = Fraction(2 * tp[c], d) if d else Fraction(0)
    macro = sum(f1.values(), Fraction(0)) / len(labels) if labels else Fraction(0)
    return {"M": m, "labels": labels, "tp": tp, "fp": fp, "fn": fn, "f1": f1, "macro": macro,
            "acc_intent": Fraction(100 * intent_ok, m) if m else Fraction(0),
            "json_valid": Fraction(100 * valid, m) if m else Fraction(0),
            "n_err": sum(1 for r in rows if r.get("error") or r.get("status") != 200)}


def train_inputs(hw: Path) -> list[Path]:
    t = hw / "results" / "train"
    return [t / "val_predictions.jsonl", t / "train-log.csv", t / "val-log.csv",
            hw / "results" / "quality" / "predictions.jsonl"]


def per_epoch(trainlog: list[dict], vallog: list[dict]) -> list[dict]:
    by = defaultdict(list)
    for r in trainlog:
        e = max(1, math.ceil(float(r["epoch"]) - 1e-9))
        by[e].append(float(r["train_loss"]))
    out = []
    for v in sorted(vallog, key=lambda x: float(x["epoch"])):
        e = int(round(float(v["epoch"])))
        tl = by.get(e)
        out.append({"epoch": e, "step": int(float(v["step"])), "train_loss": statistics.fmean(tl) if tl else None,
                    "n_steps": len(tl) if tl else 0, "val_loss": float(v["val_loss"]), "val_metric": float(v["val_metric"])})
    return out


def analyse_overfit(eps: list[dict]) -> dict:
    res = {"n_epochs": len(eps), "ok": len(eps) >= 2}
    if len(eps) < 2:
        res["verdict"] = "ไม่พอสรุป"
        return res
    best = min(eps, key=lambda e: e["val_loss"])
    last = eps[-1]
    after = [e for e in eps if e["epoch"] > best["epoch"]]
    rising = bool(after) and last["val_loss"] > best["val_loss"] + 1e-12
    tl_falling = (last["train_loss"] is not None and best["train_loss"] is not None
                  and last["train_loss"] < best["train_loss"])
    gap_first = (eps[0]["val_loss"] - eps[0]["train_loss"]) if eps[0]["train_loss"] is not None else None
    gap_last = (last["val_loss"] - last["train_loss"]) if last["train_loss"] is not None else None
    metric_drop = after and last["val_metric"] < max(e["val_metric"] for e in eps) - 1e-12
    res.update(best=best, last=last, rising=rising, tl_falling=tl_falling, gap_first=gap_first, gap_last=gap_last,
               metric_drop=bool(metric_drop))
    if rising and tl_falling:
        res["verdict"] = "พบสัญญาณ Overfitting"
    elif rising:
        res["verdict"] = "val_loss ขึ้นแต่ train_loss ไม่ลด · ยังไม่ชัดว่าเป็น Overfitting"
    else:
        res["verdict"] = "ไม่พบ Overfitting"
    return res


def load_wrong_ids(hw: Path):
    p = hw / "results" / "train" / "hidden_wrong_ids.json"
    if not p.exists():
        return None, p
    return read_json(p), p


def smooth(xs, w):
    if w <= 1:
        return list(xs)
    out, s = [], 0.0
    q = []
    for x in xs:
        q.append(x)
        s += x
        if len(q) > w:
            s -= q.pop(0)
        out.append(s / len(q))
    return out


def chart_train_curves(path: Path, trainlog, eps, base_macro: Fraction, trained_macro: Fraction, tag: str):
    plt = plt_setup()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.4), gridspec_kw={"width_ratios": [1.25, 1]})
    fig.subplots_adjust(left=0.065, right=0.985, top=0.80, bottom=0.14, wspace=0.22)
    fig_title(fig, "กราฟ loss และตัวชี้วัดระหว่างเทรน",
              f"เครื่อง {tag} · เส้นบาง = train_loss ทุก step · เส้นหนา = ค่าเฉลี่ยเลื่อน · จุด = ค่าที่วัดบน validation ท้าย epoch")
    xs = [float(r["epoch"]) for r in trainlog]
    ys = [float(r["train_loss"]) for r in trainlog]
    l1, = a1.plot(xs, ys, color=C_TRAIN, alpha=0.28, lw=1.0, label="train loss ทุก step")
    w = max(1, len(ys) // 25)
    sm = smooth(ys, w)
    l2, = a1.plot(xs, sm, color=C_TRAIN, lw=2.4, label=f"train loss (เฉลี่ยเลื่อน) · ท้ายสุด {sm[-1]:.3f}")
    ex = [e["epoch"] for e in eps]
    vl = [e["val_loss"] for e in eps]
    l3, = a1.plot(ex, vl, color=C_VAL, lw=2.4, marker="s", ms=8, mec=SURF, mew=1.5, label="val loss (ท้าย epoch)")
    for e in eps:
        a1.annotate(f"{e['val_loss']:.3f}", (e["epoch"], e["val_loss"]), xytext=(0, 10), textcoords="offset points",
                    ha="center", fontsize=9.5, color=INK, fontweight="bold")
    if eps:
        best = min(eps, key=lambda e: e["val_loss"])
        a1.axvline(best["epoch"], color=MUTED, ls=":", lw=1.4)
        a1.annotate(f"epoch ที่ val loss ต่ำสุด = {best['epoch']}", (best["epoch"], 0.33), xycoords=("data", "axes fraction"),
                    xytext=(6, 0), textcoords="offset points", va="center", fontsize=9.5, color=INK2)
    a1.legend(handles=[l1, l2, l3], loc="upper right", fontsize=9.5, frameon=True, framealpha=1, facecolor=SURF, edgecolor="none")
    a1.set_xlabel("epoch (ทศนิยม = ความคืบหน้าในรอบนั้น)")
    a1.set_ylabel("loss (cross-entropy ต่อ token)")
    a1.set_title("loss: เทรนเทียบ validation")
    a1.set_ylim(bottom=0)
    # panel 2: ตัวชี้วัดหลักบน validation ต่อ epoch
    vm = [e["val_metric"] for e in eps]
    a2.plot(ex, vm, color=C_TRAIN, lw=2.4, marker="o", ms=8, mec=SURF, mew=1.5)
    for e in eps:
        a2.annotate(f"{e['val_metric']:.3f}", (e["epoch"], e["val_metric"]), xytext=(0, -20), textcoords="offset points",
                    ha="center", fontsize=9.5, color=INK, fontweight="bold")
    bm = float(base_macro)
    a2.axhline(bm, color=C_BASE, ls="--", lw=2.0)
    a2.annotate(f"Baseline (ไม่ใส่ adapter) = {bm:.3f}", (1, bm), xycoords=("axes fraction", "data"),
                xytext=(-4, 6), textcoords="offset points", ha="right", color=C_BASE, fontsize=10, fontweight="bold")
    tm = float(trained_macro)
    a2.axhline(tm, color=C_TRAIN, ls=":", lw=2.0)
    a2.annotate(f"โมเดลที่เทรน (val_predictions.jsonl) = {tm:.3f}", (0, tm), xycoords=("axes fraction", "data"),
                xytext=(4, 6), textcoords="offset points", ha="left", color=C_TRAIN, fontsize=10, fontweight="bold")
    a2.set_xlabel("epoch")
    a2.set_ylabel("macro_f1_category บน validation (0–1)")
    a2.set_title("ตัวชี้วัดหลักบน validation ต่อ epoch")
    lo = min(vm + [bm, 0.0]) if vm else 0
    a2.set_ylim(max(0.0, min(lo, 0.0)), 1.12)
    a2.set_xticks(ex)
    a1.set_xlim(left=0)
    save_fig(fig, path)


def chart_val_compare(path: Path, mb: dict, mt: dict, tag: str):
    plt = plt_setup()
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 5.0))
    fig.subplots_adjust(left=0.06, right=0.985, top=0.76, bottom=0.14, wspace=0.28)
    fig_title(fig, "Baseline เทียบโมเดลที่เทรน บน validation",
              f"เครื่อง {tag} · M = {mt['M']} ข้อความ · คำนวณจาก val_predictions.jsonl ด้วยสูตรของโจทย์")
    specs = [("macro_f1_category (ตัวชี้วัดหลัก)", "macro", 3, (0, 1.12), "ค่า 0–1"),
             ("acc_intent", "acc_intent", 1, (0, 112), "ร้อยละ (%)"),
             ("json_valid_pct", "json_valid", 1, (0, 112), "ร้อยละ (%)")]
    for ax, (ttl, k, nd, yl, yu) in zip(axes, specs):
        vals = [float(mb[k]), float(mt[k])]
        bars = ax.bar([0, 1], vals, width=0.58, color=[C_BASE, C_TRAIN], edgecolor=SURF, linewidth=2)
        bars[0].set_hatch("//")
        bars[0].set_edgecolor("#ffffff")
        bar_labels(ax, bars, [rhu(mb[k], nd), rhu(mt[k], nd)])
        ax.set_xticks([0, 1], ["Baseline\n(ไม่ใส่ adapter)", "โมเดลที่เทรน\n(LoRA)"])
        ax.set_ylim(*yl)
        ax.set_title(ttl)
        ax.set_ylabel(yu)
        if k != "macro":
            ax.set_yticks([0, 25, 50, 75, 100])
        ax.spines["bottom"].set_color(AXIS)
        diff = mt[k] - mb[k]
        ax.annotate(f"ผลต่าง {'+' if diff >= 0 else ''}{rhu(diff, nd)}", (0.5, 0.97), xycoords="axes fraction",
                    ha="center", va="top", fontsize=10, color=INK2)
    save_fig(fig, path)


def chart_per_cat(path: Path, mb: dict, mt: dict, tag: str):
    plt = plt_setup()
    cats = sorted(mt["labels"], key=lambda c: (float(mt["f1"][c]), c))
    n = len(cats)
    fig, ax = plt.subplots(figsize=(10.5, max(4.8, 0.52 * n + 2.2)))
    fig.subplots_adjust(left=0.2, right=0.93, top=0.84 if n > 6 else 0.8, bottom=0.12)
    fig_title(fig, "F1 รายหมวดบน validation", f"เครื่อง {tag} · หมวดที่โมเดลที่เทรนได้ F1 ต่ำสุดอยู่บนสุด · n = จำนวนข้อความของหมวดในเฉลย")
    h = 0.36
    ys = list(range(n))
    nsup = {c: mt["tp"][c] + mt["fn"][c] for c in cats}
    b1 = ax.barh([y + h / 2 for y in ys], [float(mb["f1"].get(c, 0)) for c in cats], height=h, color=C_BASE,
                 hatch="//", edgecolor="#ffffff", linewidth=1.5, label="Baseline")
    b2 = ax.barh([y - h / 2 for y in ys], [float(mt["f1"][c]) for c in cats], height=h, color=C_TRAIN,
                 edgecolor=SURF, linewidth=1.5, label="โมเดลที่เทรน")
    for bars, src in ((b1, mb), (b2, mt)):
        for b, c in zip(bars, cats):
            v = float(src["f1"].get(c, 0))
            ax.annotate(f"{v:.3f}", (v, b.get_y() + b.get_height() / 2), xytext=(4, 0), textcoords="offset points",
                        va="center", fontsize=9, color=INK)
    ax.set_yticks(ys, [f"{c}  (n={nsup[c]})" for c in cats])
    ax.set_xlim(0, 1.12)
    ax.invert_yaxis()
    ax.set_xlabel("F1 ของหมวด (0–1)")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.legend(loc="lower right", ncols=2, bbox_to_anchor=(1.0, 1.0))
    save_fig(fig, path)


def build_compare(hw: Path, charts: Path, ctx: dict) -> str:
    tdir = hw / "results" / "train"
    out_md = tdir / "COMPARE.md"
    vp = read_jsonl(tdir / "val_predictions.jsonl")
    trainlog = read_csv(tdir / "train-log.csv")
    vallog = read_csv(tdir / "val-log.csv")
    cfg = read_json(tdir / "train-config.json") if (tdir / "train-config.json").exists() else {}
    card = read_json(tdir / "model-card.json") if (tdir / "model-card.json").exists() else {}
    tag = (cfg.get("tag") or card.get("tag") or (vp[0].get("tag") if vp else "?"))
    base = [r for r in vp if r.get("model") == "baseline"]
    trn = [r for r in vp if r.get("model") == "trained"]
    problems = []
    for nm, rows in (("baseline", base), ("trained", trn)):
        if not rows:
            raise Missing([f"results/train/val_predictions.jsonl (ไม่มีบรรทัด model={nm})"])
        ids = [r["id"] for r in rows]
        if len(set(ids)) != len(ids):
            problems.append(f"model={nm} มี id ซ้ำ {len(ids) - len(set(ids))} บรรทัด")
        if any("truth" not in r for r in rows):
            raise Missing([f"results/train/val_predictions.jsonl (model={nm} มีบรรทัดที่ไม่มี truth)"])
    if {r["id"] for r in base} != {r["id"] for r in trn}:
        problems.append("ชุด id ของ baseline กับ trained ไม่ตรงกัน")
    mb, mt = prf(base), prf(trn)
    eps = per_epoch(trainlog, vallog)
    ov = analyse_overfit(eps)
    gain = mt["macro"] - mb["macro"]
    gain_ok = rhu(mt["macro"], 3) and (Fraction(rhu(mt["macro"], 3)) - Fraction(rhu(mb["macro"], 3)) >= MIN_GAIN_F1)

    chart_train_curves(charts / "train_curves.png", trainlog, eps, mb["macro"], mt["macro"], tag)
    chart_val_compare(charts / "val_compare.png", mb, mt, tag)
    chart_per_cat(charts / "val_per_category.png", mb, mt, tag)
    img = lambda n, alt: f"![{alt}]({rel(out_md, charts / n)})"

    L = []
    L.append(f"# COMPARE · Baseline เทียบโมเดลที่เทรน (validation) · {tag}\n")
    L.append("> สร้างอัตโนมัติโดย `hw/tools/report/make_report.py` จากไฟล์ใน `results/train/` · "
             "ทุกตัวเลขคำนวณซ้ำได้ด้วยคำสั่งท้ายเอกสาร · "
             f"สร้างเมื่อ {datetime.now(TZ_TH):%Y-%m-%d} (เวลาไทย)\n")
    rows = [["โมเดลตั้งต้น", f"`{cfg.get('base_model') or card.get('base_model') or '—'}`"],
            ["วิธีเทรน", f"{cfg.get('method', '—')} · lora_rank {cfg.get('lora_rank', '—')}"],
            ["epoch · batch · learning rate", f"{cfg.get('epochs', '—')} · {cfg.get('batch_size', '—')} · {cfg.get('learning_rate', '—')}"],
            ["seed · GPU", f"{cfg.get('seed', '—')} · {cfg.get('gpus', '—')}"],
            ["checkpoint ที่เลือก (จาก validation)", cfg.get("selected_checkpoint", "—")],
            ["เวลาเทรน", (f"{card['train_seconds']:,.0f} วินาที ({card['train_seconds'] / 60:.1f} นาที)"
                          if isinstance(card.get("train_seconds"), (int, float)) else "—")],
            ["จำนวนข้อความ validation (M)", f"{mt['M']} (Baseline {mb['M']})"]]
    L.append(mdtable(["รายการ", "ค่า (จาก train-config.json · model-card.json)"], rows) + "\n")
    if problems:
        L.append("> " + WARN_I + " **พบความผิดปกติของไฟล์ผล:** " + " · ".join(problems) + "\n")

    # --- 1
    L.append("## 1. ตัวชี้วัดบน validation\n")
    L.append("สูตรตามโจทย์: `macro_f1_category` = ค่าเฉลี่ย F1 ของหมวดที่มีในเฉลย (ทศนิยม 3 ตำแหน่ง · เฉลี่ยค่าที่ยังไม่ปัดแล้วปัดครั้งเดียว) · "
             "`acc_intent` และ `json_valid_pct` ทศนิยม 1 ตำแหน่ง · `answer` เป็น `null` หรือหมวดนอก 11 หมวด นับเป็นตอบผิด\n")
    f = lambda m, k, nd: rhu(m[k], nd)
    L.append(mdtable(
        ["ตัวชี้วัด", "Baseline", "โมเดลที่เทรน", "ผลต่าง (เทรน − Baseline)", "หน่วย"],
        [["**`macro_f1_category`** (ตัวชี้วัดหลัก)", f(mb, "macro", 3), f"**{f(mt, 'macro', 3)}**", f"**{'+' if gain >= 0 else ''}{rhu(gain, 3)}**", "0–1"],
         ["`acc_intent`", f(mb, "acc_intent", 1), f(mt, "acc_intent", 1), f"{'+' if mt['acc_intent'] >= mb['acc_intent'] else ''}{rhu(mt['acc_intent'] - mb['acc_intent'], 1)}", "%"],
         ["`json_valid_pct`", f(mb, "json_valid", 1), f(mt, "json_valid", 1), f"{'+' if mt['json_valid'] >= mb['json_valid'] else ''}{rhu(mt['json_valid'] - mb['json_valid'], 1)}", "%"],
         ["แถวที่ error (status ≠ 200 หรือมี `error`)", mb["n_err"], mt["n_err"], "", "แถว"]],
        ["---", "--:", "--:", "--:", "---"]) + "\n")
    L.append(f"- เกณฑ์ของโจทย์ (ใช้กับชุดวัดผลลับ): ผลต่าง `macro_f1_category` ≥ **{rhu(MIN_GAIN_F1, 3)}** · บน validation ของเรา "
             f"ผลต่าง = **{'+' if gain >= 0 else ''}{rhu(gain, 3)}** → {OK_I + ' ผ่านเกณฑ์' if gain_ok else NO_I + ' ยังไม่ถึงเกณฑ์'} "
             "(เทียบด้วยค่าที่ปัดแล้ว)\n")
    L.append(img("val_compare.png", "แท่งเทียบ Baseline กับโมเดลที่เทรนใน 3 ตัวชี้วัด") + "\n")
    L.append("### F1 รายหมวด\n")
    cats = sorted(mt["labels"], key=lambda c: (float(mt["f1"][c]), c))
    L.append(mdtable(["หมวด", "n (เฉลย)", "Baseline F1", "เทรน F1", "เทรน TP", "เทรน FP", "เทรน FN"],
                     [[c, mt["tp"][c] + mt["fn"][c], rhu(mb["f1"].get(c, Fraction(0)), 3), f"**{rhu(mt['f1'][c], 3)}**",
                       mt["tp"][c], mt["fp"][c], mt["fn"][c]] for c in cats],
                     ["---", "--:", "--:", "--:", "--:", "--:", "--:"]) + "\n")
    L.append(img("val_per_category.png", "แท่งแนวนอนเทียบ F1 รายหมวด") + "\n")

    # --- 2
    L.append("## 2. กราฟ loss และตัวชี้วัดระหว่างเทรน\n")
    L.append(img("train_curves.png", "กราฟซ้าย loss เทรนเทียบ validation · กราฟขวา macro F1 บน validation ต่อ epoch เทียบเส้น Baseline") + "\n")
    L.append("ค่าต่อ epoch (`train_loss` = ค่าเฉลี่ยของ step ทั้งหมดใน epoch นั้นจาก `train-log.csv` · `val_loss` และ `val_metric` จาก `val-log.csv`)\n")
    L.append(mdtable(["epoch", "step ที่วัด", "train_loss (เฉลี่ย)", "val_loss", "val_loss − train_loss", "val_metric (macro F1)"],
                     [[e["epoch"], e["step"], f"{e['train_loss']:.4f}" if e["train_loss"] is not None else "—", f"{e['val_loss']:.4f}",
                       f"{e['val_loss'] - e['train_loss']:+.4f}" if e["train_loss"] is not None else "—", f"{e['val_metric']:.4f}"] for e in eps],
                     ["--:"] * 6) + "\n")

    # --- 3
    L.append("## 3. Overfitting\n")
    if not ov["ok"]:
        L.append(f"{WARN_I} `val-log.csv` มีเพียง {ov['n_epochs']} epoch · ต้องมี ≥ 2 epoch จึงสรุปได้ (เกณฑ์ M4c)\n")
    else:
        b, la = ov["best"], ov["last"]
        txt = [f"- **ข้อสรุป: {ov['verdict']}**",
               f"- epoch ที่ `val_loss` ต่ำสุดคือ epoch **{b['epoch']}** (`val_loss` {b['val_loss']:.4f} · `train_loss` {b['train_loss']:.4f})" if b["train_loss"] is not None else f"- epoch ที่ `val_loss` ต่ำสุดคือ epoch **{b['epoch']}** (`val_loss` {b['val_loss']:.4f})",
               f"- epoch สุดท้ายคือ epoch **{la['epoch']}**: `train_loss` {la['train_loss']:.4f} · `val_loss` {la['val_loss']:.4f} · `val_metric` {la['val_metric']:.4f}" if la["train_loss"] is not None else f"- epoch สุดท้าย {la['epoch']}: `val_loss` {la['val_loss']:.4f}"]
        e0 = eps[0]
        if e0["train_loss"] is not None and ov.get("gap_first") is not None:
            txt.append(f"- ช่องว่าง `val_loss − train_loss`: epoch {e0['epoch']} = {ov['gap_first']:+.4f} → epoch {la['epoch']} = {ov['gap_last']:+.4f}")
        if ov["verdict"].startswith("พบ"):
            txt.append(f"- เหตุผล: หลัง epoch {b['epoch']} `val_loss` ขึ้นจาก {b['val_loss']:.4f} เป็น {la['val_loss']:.4f} ขณะที่ `train_loss` ลดต่อ "
                       f"({b['train_loss']:.4f} → {la['train_loss']:.4f})" + (f" · `val_metric` ก็ลดจากค่าสูงสุดด้วย" if ov["metric_drop"] else ""))
        elif ov["verdict"].startswith("val_loss ขึ้น"):
            txt.append(f"- `val_loss` ขึ้นจาก {b['val_loss']:.4f} เป็น {la['val_loss']:.4f} แต่ `train_loss` ไม่ลดลงตาม · ควรดูกราฟและเพิ่มจำนวน epoch ที่วัดก่อนสรุป")
        else:
            txt.append(f"- `val_loss` ไม่ขึ้นหลัง epoch ที่ดีที่สุด (epoch สุดท้าย {la['val_loss']:.4f} ≤ ต่ำสุด {b['val_loss']:.4f} + 0) และ `val_metric` ไม่ลดจากค่าสูงสุด")
        L.append("\n".join(txt) + "\n")
        L.append("**สิ่งที่ควรทำต่อ** (ผูกกับผลข้างต้น):\n")
        todo = []
        if ov["verdict"].startswith("พบ"):
            todo += [f"ใช้ checkpoint ของ epoch {b['epoch']} (หรือลดจำนวน epoch เหลือ {b['epoch']}) แทน epoch สุดท้าย",
                     "เพิ่มความสม่ำเสมอของข้อมูล: เพิ่มแถวเทรน หรือเพิ่ม `lora_dropout` / weight decay แล้วเทรนซ้ำเทียบ `val_loss`",
                     "ลด `learning_rate` หรือ `lora_rank` ถ้าช่องว่าง train–val ยังกว้าง"]
        elif ov["verdict"].startswith("val_loss ขึ้น"):
            todo += ["วัด validation ถี่ขึ้น (ทุกครึ่ง epoch) เพื่อดูว่า val_loss ขึ้นจริงหรือแกว่ง", "เทรนซ้ำด้วย seed อื่นเพื่อดูความนิ่งของ val_loss"]
        else:
            todo += ["ถ้างบเวลาเหลือ ลองเพิ่มจำนวน epoch หรือ `lora_rank` แล้วเทียบ `val_loss` ใหม่ (ยังไม่เห็นสัญญาณจำข้อมูลเทรน)",
                     "เฝ้าดูหมวดที่ F1 ต่ำสุดในตารางหัวข้อ 1 แล้วเพิ่มตัวอย่างของหมวดนั้นถ้ายังต่ำกว่าเป้า"]
        L.append("\n".join(f"{i}. {t}" for i, t in enumerate(todo, 1)) + "\n")

    # --- 4
    L.append("## 4. รายการชุดวัดผลลับที่โมเดลที่เทรนตอบผิด (ตรวจด้วยตา)\n")
    wr, wrp = load_wrong_ids(hw)
    preds = {r["id"]: r for r in read_jsonl(hw / "results" / "quality" / "predictions.jsonl")}
    wrong_state = {"n": 0, "ok": False, "found": 0}
    if wr is None:
        L.append(f"{WARN_I} **ยังไม่มีรายการ** · คนตรวจต้องเปิดดูข้อความของชุดวัดผลลับเองแล้วเติมไฟล์ `results/train/hidden_wrong_ids.json` "
                 f"({WRONG_MIN}–{WRONG_MAX} `id` พร้อมสาเหตุ) จากนั้นรัน `make_report.py --only train` ซ้ำ · "
                 "รูปแบบไฟล์ดู `hw/tools/report/README.md` · สคริปต์ไม่เดารายการให้\n")
    else:
        items = wr.get("items", [])
        wrong_state["n"] = len(items)
        ids = [it.get("id") for it in items]
        issues = []
        if not (WRONG_MIN <= len(items) <= WRONG_MAX):
            issues.append(f"จำนวน {len(items)} id (ต้อง {WRONG_MIN}–{WRONG_MAX})")
        if len(set(ids)) != len(ids):
            issues.append("มี id ซ้ำ")
        miss = [i for i in ids if i not in preds]
        if miss:
            issues.append("ไม่พบใน `quality/predictions.jsonl`: " + ", ".join(f"`{i}`" for i in miss))
        if any(not (it.get("cause") or "").strip() for it in items):
            issues.append("มีรายการที่ไม่ระบุสาเหตุ")
        wrong_state["found"] = len(ids) - len(miss)
        wrong_state["ok"] = not issues
        rv = wr.get("reviewer")
        L.append(f"ผู้ตรวจ: {esc(rv) if rv else '—'} · ตรวจด้วยตากับข้อความจริงของชุดวัดผลลับ · สคริปต์ **ไม่ได้ตรวจกับเฉลยลับ** (ผู้สอนตรวจ ≥ 80% ของ id เหล่านี้ว่าผิดจริง)\n")
        if issues:
            L.append("> " + WARN_I + " **ต้องแก้ไฟล์:** " + " · ".join(issues) + "\n")
        rowsw = []
        for it in items:
            p = preds.get(it.get("id"))
            a = (p or {}).get("answer") or {}
            rowsw.append([f"`{it.get('id')}`", esc(it.get("group", "—")),
                          esc(it.get("truth_category", "—")),
                          (f"{esc(a.get('category', '—'))} / {esc(a.get('intent', '—'))}" + (f" {WARN_I} หมวดตรงกับที่ผู้ตรวจระบุ (ตรวจว่าผิดที่เจตนาหรือไม่)" if it.get("truth_category") and it.get("truth_category") == a.get("category") else "")) if p else "—",
                          a.get("conf_pct", "—") if p else "—", esc(it.get("cause", ""))])
        L.append(mdtable(["id", "กลุ่มสาเหตุ", "หมวดที่ควรเป็น (ผู้ตรวจ)", "โมเดลตอบ (หมวด / เจตนา)", "conf_pct", "สาเหตุ"], rowsw,
                         ["---", "---", "---", "---", "--:", "---"]) + "\n")
        grp = defaultdict(list)
        for it in items:
            grp[it.get("group", "ไม่ระบุกลุ่ม")].append(f"`{it.get('id')}`")
        L.append("**จัดกลุ่มตามสาเหตุ**\n")
        L.append(mdtable(["กลุ่มสาเหตุ", "จำนวน", "id"], [[esc(g), len(v), " ".join(v)] for g, v in grp.items()], ["---", "--:", "---"]) + "\n")

    # --- 5
    L.append("## 5. คำนวณซ้ำ\n")
    L.append("```bash\npython3 hw/tools/report/make_report.py --only train\n```\n")
    L.append("สคริปต์อ่าน `val_predictions.jsonl` (แยกตามช่อง `model`) · `train-log.csv` · `val-log.csv` · `train-config.json` · `model-card.json` "
             "และเขียนกราฟที่ `hw/evidence/charts/` · ไม่แก้ไฟล์ใน `results/`\n")
    out_md.write_text("\n".join(L), encoding="utf-8")
    ctx["train"] = {"mb": mb, "mt": mt, "gain": gain, "gain_ok": gain_ok, "eps": eps, "ov": ov, "tag": tag, "cfg": cfg, "card": card,
                    "wrong": wrong_state, "problems": problems}
    return str(out_md)


# ============================================================================= ส่วนที่ 2: Serving
def serving_inputs(hw: Path) -> list[Path]:
    s = hw / "results" / "serving"
    return [s / "summary.json", s / "loadgen_raw.jsonl", s / "failover_timeline.json",
            s / "nginx.conf", s / "nginx_c1.conf", s / "nginx_c2.conf"]


def is_error(r: dict) -> bool:
    if r.get("error"):
        return True
    if r.get("status") != 200 or r.get("stream_broken"):
        return True
    if r.get("t_first") is None or r.get("t_end") is None:
        return True
    ct = r.get("completion_tokens")
    return ct is None or ct < 2


def ttft_of(r):
    return parse_ms(r["t_first"]) - parse_ms(r["t_start"])


def speed_of(r):
    return (r["completion_tokens"] - 1) / max((parse_ms(r["t_end"]) - parse_ms(r["t_first"])) / 1000.0, 0.001)


def level_stats(rows: list[dict], slo: dict) -> dict:
    warm = rows[0].get("warmup_s", WARMUP_S)
    meas = rows[0].get("measure_s", MEASURE_S)
    ls = parse_ms(rows[0]["level_start"])
    a, b = ls + int(round(warm * 1000)), ls + int(round((warm + meas) * 1000))
    counted = [r for r in rows if a <= parse_ms(r["t_start"]) < b]
    ok = [r for r in counted if not is_error(r)]
    err_pct = (len(counted) - len(ok)) / len(counted) * 100 if counted else 100.0
    t95 = pctile([ttft_of(r) for r in ok], "0.95")
    s5 = pctile([speed_of(r) for r in ok], "0.05")
    lv = {"n": int(rows[0]["n"]), "run": int(rows[0]["run"]), "requests": len(counted), "errors": len(counted) - len(ok),
          "error_rate_pct": err_pct, "throughput_rps": len(ok) / meas, "ttft_p95_ms": t95, "speed_p5_tps": s5,
          "tokens_per_s": sum(r["completion_tokens"] for r in ok) / meas}
    lv["why"] = []
    if not counted:
        lv["why"].append("ไม่มีคำขอที่นับ")
    if t95 is None or t95 > slo["ttft_p95_ms"]:
        lv["why"].append("ttft")
    if s5 is None or s5 < slo["speed_p5_tps"]:
        lv["why"].append("speed")
    if err_pct >= slo.get("error_rate_pct_lt", 1.0):
        lv["why"].append("error")
    lv["pass"] = not lv["why"]
    return lv


def recompute_serving(rows: list[dict], slo: dict, timeline: dict) -> dict:
    out = {}
    for c in ("c1", "c2", "c3"):
        g = defaultdict(list)
        for r in rows:
            if r.get("config") == c:
                g[(int(r["n"]), int(r["run"]))].append(r)
        if not g:
            continue
        levels = [level_stats(v, slo) for _, v in sorted(g.items())]
        first = [lv for lv in levels if lv["run"] == 1]
        out[c] = {"levels": levels, "capacity": max((lv["n"] for lv in first if lv["pass"]), default=0)}
    fo = [r for r in rows if r.get("config") == "failover" and int(r.get("run", 1)) == 1]
    if fo:
        t0 = parse_ms(timeline["t0_utc"]) if timeline.get("t0_utc") else parse_ms(fo[0]["level_start"])
        stop = parse_ms(timeline["stop_utc"]) if timeline.get("stop_utc") else t0 + 30000
        d = {"n_users": int(fo[0]["n"]), "requests": len(fo), "t0": t0, "stop": stop, "bins": defaultdict(lambda: [0, 0]),
             "straddle": [0, 0]}
        for k in ("0_30", "30_40", "40_90"):
            d[f"errors_{k}"] = d[f"stream_broken_{k}"] = d[f"requests_{k}"] = 0
        for r in fo:   # นิยามเดียวกับ loadgen/summarize.py failover_summary (นับช่วงตามเวลาเริ่ม · ค้างตอนหยุด → [30, 40))
            ts = parse_ms(r["t_start"])
            relt = ts - t0
            te = parse_ms(r["t_end"]) if r.get("t_end") else None
            if relt >= 90000:
                continue
            if relt < 30000:
                k = "30_40" if (ts < stop and (te is None or te > stop)) else "0_30"
            elif relt < 40000:
                k = "30_40"
            else:
                k = "40_90"
            d[f"requests_{k}"] += 1
            e = is_error(r)
            d[f"errors_{k}"] += int(e)
            d[f"stream_broken_{k}"] += int(bool(r.get("stream_broken")))
            # ไทม์ไลน์ต้องรวมได้เท่าการ์ดทุกช่วง: คำขอที่เริ่มก่อนวินาทีที่ 30 แต่ค้างตอนหยุด (นับใน [30, 40)) วางที่แท่ง 30–35
            if k == "30_40" and relt < 30000:
                b = 6
                d["straddle"][1 if e else 0] += 1
            else:
                b = min(17, max(0, relt // 5000))
            d["bins"][b][1 if e else 0] += 1
        d["pass"] = d["errors_40_90"] == 0 and d["requests_40_90"] > 0
        out["failover"] = d
    return out


def compare_summary(rep: dict, rec: dict) -> list[str]:
    """เกณฑ์ hw_checker: ต่างไม่เกิน 1% · ความจุ/จำนวน error ต้องเท่ากันพอดี"""
    bad = []

    def close(a, b):
        if a is None or b is None:
            return a == b
        return abs(a - b) <= 0.01 * abs(b) + 1e-9

    for c in ("c1", "c2", "c3"):
        if c not in rec:
            continue
        if c not in rep:
            bad.append(f"{c}: ไม่มีใน summary.json")
            continue
        if rep[c].get("capacity") != rec[c]["capacity"]:
            bad.append(f"{c}.capacity: summary.json={rep[c].get('capacity')} · คำนวณซ้ำ={rec[c]['capacity']}")
        rl = {(lv["n"], lv.get("run", 1)): lv for lv in rep[c].get("levels", [])}
        for lv in rec[c]["levels"]:
            r = rl.get((lv["n"], lv["run"]))
            if r is None:
                bad.append(f"{c} n={lv['n']} run={lv['run']}: ไม่มีใน summary.json")
                continue
            if r.get("requests") != lv["requests"]:
                bad.append(f"{c} n={lv['n']} requests: {r.get('requests')} ≠ {lv['requests']}")
            if r.get("pass") != lv["pass"]:
                bad.append(f"{c} n={lv['n']} pass: {r.get('pass')} ≠ {lv['pass']}")
            for k in ("error_rate_pct", "throughput_rps", "ttft_p95_ms", "speed_p5_tps", "tokens_per_s"):
                if k in r and not close(r[k], lv[k]):
                    bad.append(f"{c} n={lv['n']} {k}: {r[k]} ≠ {lv[k]:.4f}")
    if "failover" in rec:
        f = rep.get("failover", {})
        for k in ("n_users", "requests", "requests_0_30", "requests_30_40", "requests_40_90", "errors_0_30", "errors_30_40",
                  "errors_40_90", "stream_broken_0_30", "stream_broken_30_40", "stream_broken_40_90"):
            if "failover" in rep and f.get(k) != rec["failover"][k]:
                bad.append(f"failover.{k}: {f.get(k, 'ไม่มีช่องนี้')} ≠ {rec['failover'][k]}")
        if "failover" not in rep:
            bad.append("failover: ไม่มีใน summary.json")
        elif f.get("pass") != rec["failover"]["pass"]:
            bad.append(f"failover.pass: {f.get('pass')} ≠ {rec['failover']['pass']}")
    return bad


def parse_nginx(p: Path) -> dict:
    text = re.sub(r"#.*", "", p.read_text(encoding="utf-8", errors="replace"))
    m = re.search(r"upstream\s+\S+\s*\{(.*?)\}", text, re.S)
    blk = m.group(1) if m else ""
    servers = re.findall(r"server\s+(\S+?)((?:\s+\w+=\S+)*)\s*;", blk)
    mf = re.findall(r"max_fails=(\d+)", blk)
    ft = re.findall(r"fail_timeout=(\S+?)(?:\s|;)", blk + " ")
    tries = re.search(r"proxy_next_upstream_tries\s+(\d+)", text)
    return {"servers": [s[0] for s in servers], "least_conn": "least_conn" in blk,
            "max_fails": sorted(set(mf)), "fail_timeout": sorted(set(ft)),
            "next_tries": tries.group(1) if tries else None,
            "buffering_off": bool(re.search(r"proxy_buffering\s+off", text))}


def error_log_check(p: Path, stop_ms: int):
    """บรรทัดใน nginx_error.log ที่บอกว่าเชื่อมต่อ upstream ของ GPU 1 (พอร์ต 8002) ไม่ได้ ภายใน 10 วินาทีหลังหยุด (คลาด 1 วินาที) · ถือเวลาของล็อกเป็น UTC"""
    if not p.exists():
        return None
    hits = []
    for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) \[(\w+)\]", ln)
        if not m or ":8002" not in ln:
            continue
        if not re.search(r"connect\(\) failed|Connection refused|no live upstreams|timed out|upstream", ln):
            continue
        t = datetime.strptime(m.group(1), "%Y/%m/%d %H:%M:%S").replace(tzinfo=timezone.utc)
        hits.append(int(t.timestamp() * 1000))
    in_win = [h for h in hits if stop_ms - 1000 <= h <= stop_ms + 11000]
    return {"total": len(hits), "in_window": len(in_win),
            "first_delay_s": (min(in_win) - stop_ms) / 1000 if in_win else None}


def read_serve_settings(hw: Path) -> dict | None:
    p = hw / "results" / "serving" / "serve_settings.json"
    return read_json(p) if p.exists() else None


def reasons_text(lv: dict, slo: dict) -> str:
    out = []
    for w in lv["why"]:
        if w == "ttft":
            out.append(f"TTFT p95 {lv['ttft_p95_ms']:,.0f} ms > {slo['ttft_p95_ms']:,.0f}" if lv["ttft_p95_ms"] is not None else "ไม่มีคำขอสำเร็จ")
        elif w == "speed":
            out.append(f"speed p5 {lv['speed_p5_tps']:.2f} < {slo['speed_p5_tps']:g} tps" if lv["speed_p5_tps"] is not None else "ไม่มีคำขอสำเร็จ")
        elif w == "error":
            out.append(f"error {lv['error_rate_pct']:.2f}% ≥ {slo.get('error_rate_pct_lt', 1.0):g}%")
        else:
            out.append(w)
    return " · ".join(dict.fromkeys(out))


def chart_capacity(path: Path, rec: dict, tag: str, slo: dict):
    plt = plt_setup()
    cfgs = [c for c in ("c1", "c2", "c3") if c in rec]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 5.2))
    fig.subplots_adjust(left=0.07, right=0.985, top=0.76, bottom=0.17, wspace=0.26)
    fig_title(fig, "ความจุของ Serving 3 แบบ",
              f"เครื่อง {tag} · ความจุ = จำนวนผู้ใช้พร้อมกัน (N) สูงสุดที่ผ่าน SLO: TTFT p95 ≤ {slo['ttft_p95_ms']:,.0f} ms · speed p5 ≥ {slo['speed_p5_tps']:g} tps · error < {slo.get('error_rate_pct_lt', 1.0):g}%")
    caps = [rec[c]["capacity"] for c in cfgs]
    xs = list(range(len(cfgs)))
    bars = a1.bar(xs, caps, width=0.58, color=[C_CFG[c] for c in cfgs], edgecolor=SURF, linewidth=2)
    for b, c in zip(bars, cfgs):
        if c == "c2":
            b.set_hatch("//")
            b.set_edgecolor("#ffffff")
        if c == "c3":
            b.set_hatch("..")
            b.set_edgecolor("#ffffff")
    bar_labels(a1, bars, [f"{v:,}" for v in caps], size=12)
    a1.set_xticks(xs, [f"{CFG_NAME[c]}\n{CFG_SHORT[c]}" for c in cfgs])
    a1.set_ylabel("ความจุ (ผู้ใช้พร้อมกัน, คน)")
    a1.set_title("ความจุที่ผ่าน SLO")
    top = max(caps + [1])
    a1.set_ylim(0, top * 1.22)
    for i in range(1, len(cfgs)):
        a, b = caps[i - 1], caps[i]
        txt = f"×{b / a:.2f}" if a else "—"
        a1.annotate(f"{cfgs[i]} ÷ {cfgs[i - 1]} = {txt}", (i - 0.5, top * 1.12), ha="center", fontsize=10, color=INK2, fontweight="bold")
    # throughput ณ ความจุ
    thr, tok = [], []
    for c in cfgs:
        lv = [l for l in rec[c]["levels"] if l["run"] == 1 and l["n"] == rec[c]["capacity"]]
        thr.append(lv[0]["throughput_rps"] if lv else 0.0)
        tok.append(lv[0]["tokens_per_s"] if lv else 0.0)
    bars2 = a2.bar(xs, thr, width=0.58, color=[C_CFG[c] for c in cfgs], edgecolor=SURF, linewidth=2)
    for b, c in zip(bars2, cfgs):
        if c == "c2":
            b.set_hatch("//"); b.set_edgecolor("#ffffff")
        if c == "c3":
            b.set_hatch(".."); b.set_edgecolor("#ffffff")
    bar_labels(a2, bars2, [f"{v:.2f}\n({t:,.0f} token/วินาที)" for v, t in zip(thr, tok)], size=11)
    a2.set_xticks(xs, [CFG_NAME[c] for c in cfgs])
    a2.set_ylabel("throughput ณ ความจุ (คำขอสำเร็จ/วินาที)")
    a2.set_title("throughput ณ ขั้นที่เป็นความจุ")
    a2.set_ylim(0, max(thr + [0.1]) * 1.3)
    save_fig(fig, path)


def chart_levels(path: Path, rec: dict, tag: str, slo: dict):
    plt = plt_setup()
    from matplotlib.ticker import FuncFormatter, FixedLocator
    cfgs = [c for c in ("c1", "c2", "c3") if c in rec]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9.2))
    fig.subplots_adjust(left=0.075, right=0.985, top=0.855, bottom=0.075, wspace=0.2, hspace=0.34)
    fig_title(fig, "ผลรายขั้นของผู้ใช้พร้อมกัน (N) ทั้ง 3 แบบ",
              f"เครื่อง {tag} · จุดทึบ = ขั้นผ่าน SLO · จุดกลวง + กากบาท = ขั้นไม่ผ่าน (อาจตกที่ตัวชี้วัดของช่องอื่น) · เส้นประ = เกณฑ์ SLO · รอบแรก (run 1)")
    mk = {"c1": "o", "c2": "s", "c3": "^"}
    panels = [("ttft_p95_ms", "TTFT p95 (มิลลิวินาที · สเกลลอการิทึม)", "เวลาถึง token แรก (TTFT) p95", slo["ttft_p95_ms"], "≤"),
              ("speed_p5_tps", "speed p5 (token/วินาที)", "ความเร็วสตรีม p5 ต่อคำขอ", slo["speed_p5_tps"], "≥"),
              ("throughput_rps", "throughput (คำขอสำเร็จ/วินาที)", "throughput", None, None),
              ("error_rate_pct", "error (% ของคำขอที่นับ)", "อัตรา error", slo.get("error_rate_pct_lt", 1.0), "<")]
    allx = sorted({l["n"] for c in cfgs for l in rec[c]["levels"] if l["run"] == 1})
    for ax, (k, yl, ttl, thr, op) in zip(axes.flat, panels):
        for c in cfgs:
            lv = [l for l in rec[c]["levels"] if l["run"] == 1]
            xs = [l["n"] for l in lv]
            ys = [l[k] if l[k] is not None else float("nan") for l in lv]
            ax.plot(xs, ys, color=C_CFG[c], lw=2.2, marker=mk[c], ms=7, label=CFG_NAME[c], zorder=3)
            bad = [(l["n"], l[k]) for l in lv if not l["pass"] and l[k] is not None]
            if bad:
                ax.scatter(*zip(*bad), s=95, marker=mk[c], facecolor=SURF, edgecolor=C_CFG[c], linewidths=2, zorder=4)
                ax.scatter(*zip(*bad), s=40, marker="x", color=INK, linewidths=1.4, zorder=5)
            if lv and not (k == "error_rate_pct" and not ys[-1]):
                ax.annotate(f"{ys[-1]:,.1f}" if k != "ttft_p95_ms" else f"{ys[-1]:,.0f}", (xs[-1], ys[-1]), xytext=(6, 0),
                            textcoords="offset points", fontsize=8.8, color=INK, va="center")
        if thr is not None:
            ax.axhline(thr, color=BAD, ls="--", lw=1.6, zorder=2)
            ax.annotate(f"SLO {op} {thr:g}", (0.01, thr), xycoords=("axes fraction", "data"), xytext=(0, 5),
                        textcoords="offset points", fontsize=9.5, color=BAD, fontweight="bold")
        ax.set_xscale("log", base=2)
        ax.xaxis.set_major_locator(FixedLocator(allx))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v)}"))
        ax.xaxis.set_minor_locator(FixedLocator([]))
        ax.tick_params(axis="x", labelsize=8.5)
        ax.set_xlabel("ผู้ใช้พร้อมกัน N (คน)")
        ax.set_ylabel(yl)
        ax.set_title(ttl)
        ax.grid(axis="x", visible=True, color=GRID, lw=0.5)
        if k == "ttft_p95_ms":
            ax.set_yscale("log")
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.margins(x=0.08)
    h, l_ = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l_, loc="upper right", bbox_to_anchor=(0.985, 0.975), ncols=3, fontsize=10.5)
    save_fig(fig, path)


def chart_failover(path: Path, fo: dict, tag: str, stop_rel_s: float):
    plt = plt_setup()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5.4), gridspec_kw={"width_ratios": [1, 1.7]})
    fig.subplots_adjust(left=0.06, right=0.985, top=0.76, bottom=0.2, wspace=0.18)
    fig_title(fig, "Failover: หยุดกลุ่ม GPU 1 ระหว่างยิงโหลดแบบที่ 3",
              f"เครื่อง {tag} · ผู้ใช้ {fo['n_users']} คน · 90 วินาที · หยุด upstream ที่วินาที {stop_rel_s:.1f} · ผ่านเมื่อ error ช่วง [40, 90) = 0")
    ks = ["0_30", "30_40", "40_90"]
    labs = ["[0, 30)\nก่อนหยุด", "[30, 40)\nช่วงสลับ", "[40, 90)\nเกณฑ์ผ่าน"]
    x = list(range(3))
    err = [fo[f"errors_{k}"] for k in ks]
    sb = [fo[f"stream_broken_{k}"] for k in ks]
    w = 0.36
    b1 = a1.bar([i - w / 2 for i in x], err, width=w, color=ORANGE, edgecolor="#ffffff", hatch="//", linewidth=1.5, label="error ทั้งหมด")
    b2 = a1.bar([i + w / 2 for i in x], sb, width=w, color=BLUE, edgecolor=SURF, linewidth=1.5, label="สตรีมขาดกลางคัน (stream_broken)")
    bar_labels(a1, b1, [str(v) for v in err], size=11)
    bar_labels(a1, b2, [str(v) for v in sb], size=11)
    a1.set_xticks(x, labs)
    a1.set_ylabel("จำนวนคำขอที่ error (คำขอ)")
    a1.set_title("จำนวน error ต่อช่วงเวลา")
    a1.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    a1.set_ylim(0, max(err + sb + [3]) * 1.7)
    a1.legend(loc="upper right", fontsize=9, bbox_to_anchor=(1.0, 1.0))
    # ไทม์ไลน์ทุก 5 วินาที
    ok = [fo["bins"].get(i, [0, 0])[0] for i in range(18)]
    er = [fo["bins"].get(i, [0, 0])[1] for i in range(18)]
    xs = [i * 5 + 2.5 for i in range(18)]
    a2.bar(xs, ok, width=4.2, color=BLUE, edgecolor=SURF, linewidth=1, label="คำขอสำเร็จ")
    a2.bar(xs, er, width=4.2, bottom=ok, color=ORANGE, edgecolor="#ffffff", hatch="//", linewidth=1, label="คำขอ error")
    a2.axvline(stop_rel_s, color=BAD, ls="--", lw=2)
    a2.annotate(f"หยุด GPU 1 (วินาทีที่ {stop_rel_s:.1f})", (stop_rel_s, 0.93), xycoords=("data", "axes fraction"), xytext=(-6, 0),
                textcoords="offset points", va="center", ha="right", color=BAD, fontsize=10, fontweight="bold")
    a2.axvline(40, color=MUTED, ls=":", lw=1.5)
    a2.annotate("เริ่มช่วงเกณฑ์ผ่าน (40 วินาที)", (40, 0.93), xycoords=("data", "axes fraction"), xytext=(6, 0),
                textcoords="offset points", va="center", color=INK2, fontsize=9.5)
    a2.set_xlim(0, 90)
    a2.set_xlabel("เวลาตั้งแต่เริ่มยิง (วินาที)")
    a2.set_ylabel("จำนวนคำขอต่อช่วง 5 วินาที (คำขอ)")
    a2.set_title("คำขอต่อช่วง 5 วินาที (ตามเวลาเริ่มส่ง)")
    a2.set_ylim(0, max([o + e for o, e in zip(ok, er)] + [1]) * 1.32)
    # ผลรวม error ของแท่งในแต่ละช่วง = ตัวเลขของแท่งซ้าย (ตรวจด้วยตาได้)
    for (lo, hi), k in zip(((0, 30), (30, 40), (40, 90)), ks):
        n_er = sum(er[lo // 5:hi // 5])
        xc = (lo + hi) / 2 if hi <= 40 else 50          # [40, 90) วางทางซ้ายของ legend มุมขวาบน
        a2.text(xc, 0.80, f"error {n_er}", transform=a2.get_xaxis_transform(), ha="center", va="center",
                fontsize=9.5, fontweight="bold", color=BAD if (k == "40_90" and n_er) else INK2)
    a2.legend(loc="upper right", ncols=2, fontsize=9.5, bbox_to_anchor=(1.0, 0.88))
    st_ok, st_er = fo.get("straddle", [0, 0])
    fig.text(0.015, 0.02, "หมายเหตุ: แท่งขวานับตามเวลาที่ส่งคำขอ · คำขอที่เริ่มก่อนวินาทีที่ 30 แต่ยังไม่จบตอนหยุด upstream นับเป็นช่วง [30, 40) ตามโจทย์ "
             f"จึงวางไว้ที่แท่ง 30–35 วินาที (รอบนี้ {st_ok + st_er} คำขอ · error {st_er}) · ผลรวมแต่ละช่วงเท่าแท่งซ้าย",
             fontsize=9, color=INK2, ha="left", va="bottom")
    save_fig(fig, path)


def build_serving(hw: Path, charts: Path, ctx: dict) -> str:
    sdir = hw / "results" / "serving"
    out_md = sdir / "SERVING.md"
    summ = read_json(sdir / "summary.json")
    tl = read_json(sdir / "failover_timeline.json")
    rows = read_jsonl(sdir / "loadgen_raw.jsonl")
    slo_src = isinstance(summ.get("slo"), dict) and all(k in summ["slo"] for k in ("ttft_p95_ms", "speed_p5_tps"))
    slo = dict(summ["slo"]) if slo_src else dict(SLO_FALLBACK)
    slo.setdefault("error_rate_pct_lt", 1.0)
    tag = summ.get("tag") or tl.get("tag") or (rows[0].get("tag") if rows else "?")
    rec = recompute_serving(rows, slo, tl)
    cfgs = [c for c in ("c1", "c2", "c3") if c in rec]
    miss_cfg = [c for c in ("c1", "c2", "c3") if c not in rec]
    if miss_cfg:
        raise Missing([f"results/serving/loadgen_raw.jsonl (ไม่มีแถวของแบบ {', '.join(miss_cfg)})"])
    if "failover" not in rec:
        raise Missing(["results/serving/loadgen_raw.jsonl (ไม่มีแถว config=failover)"])
    bad = compare_summary(summ, rec)
    fo = rec["failover"]
    stop_rel = (fo["stop"] - fo["t0"]) / 1000.0
    nginx = {c: parse_nginx(sdir / f) for c, f in (("c1", "nginx_c1.conf"), ("c2", "nginx_c2.conf"), ("c3", "nginx.conf"))}
    settings = read_serve_settings(hw)
    elog = error_log_check(sdir / "nginx_error.log", fo["stop"])

    chart_capacity(charts / "serving_capacity.png", rec, tag, slo)
    chart_levels(charts / "serving_levels.png", rec, tag, slo)
    chart_failover(charts / "failover.png", fo, tag, stop_rel)
    img = lambda n, alt: f"![{alt}]({rel(out_md, charts / n)})"
    cap = {c: rec[c]["capacity"] for c in cfgs}

    def ratio(a, b):
        return f"{cap[a] / cap[b]:.2f}" if cap[b] else "—"

    L = [f"# SERVING · ความจุและ Failover · {tag}\n"]
    L.append("> สร้างอัตโนมัติโดย `hw/tools/report/make_report.py` · ตัวเลขทั้งหมดคำนวณซ้ำจาก `results/serving/loadgen_raw.jsonl` "
             "ด้วยนิยามของ `hw_checker` (nearest-rank · ช่วงวัด 60 วินาทีหลัง warm-up 10 วินาที) แล้วเทียบกับ `summary.json` (หัวข้อ 7) · "
             f"สร้างเมื่อ {datetime.now(TZ_TH):%Y-%m-%d} (เวลาไทย)\n")
    L.append(f"**SLO ของข้อนี้{'' if slo_src else ' (ค่าสำรองจากโจทย์ · summary.json ไม่มีช่อง slo)'}:** p95 ของ `ttft_ms` ≤ **{slo['ttft_p95_ms']:,.0f} ms** · "
             f"p5 ของ `speed_tps` ≥ **{slo['speed_p5_tps']:g} token/วินาที** · error rate < **{slo.get('error_rate_pct_lt', 1.0):g}%** · "
             "`max_tokens` 256 · closed-loop think time 0 วินาที\n")
    # 1
    L.append("## 1. ความจุ 3 แบบ\n")
    L.append("ความจุ = ค่า N สูงสุดในขั้นที่รันและผ่าน SLO (ไม่มีขั้นผ่าน = 0)\n")
    L.append(mdtable(["แบบ", "การเปิดระบบ", "ความจุ (ผู้ใช้พร้อมกัน)", "ขั้นที่รัน", "ขั้นแรกที่ไม่ผ่าน"],
                     [[f"**{CFG_NAME[c]}**", CFG_DESC[c], f"**{cap[c]:,}**",
                       " ".join(str(l["n"]) for l in rec[c]["levels"] if l["run"] == 1),
                       next((f"N = {l['n']} ({reasons_text(l, slo)})" for l in rec[c]["levels"] if l["run"] == 1 and not l["pass"]), "ไม่มี (ผ่านทุกขั้นที่รัน)")]
                      for c in cfgs], ["---", "---", "--:", "---", "---"]) + "\n")
    L.append(mdtable(["อัตราส่วน", "ค่า", "อ่านว่า"],
                     [["**c2 ÷ c1**", f"**{ratio('c2', 'c1')}**", "ได้อะไรจาก Continuous Batching บน GPU เดียว"],
                      ["**c3 ÷ c2**", f"**{ratio('c3', 'c2')}**", "ได้อะไรจากเพิ่ม GPU ตัวที่ 2 (อุดมคติของ 2 GPU = 2.00)"]],
                     ["---", "--:", "---"]) + "\n")
    L.append(img("serving_capacity.png", "แท่งความจุของแบบ c1 c2 c3 พร้อมอัตราส่วน และ throughput ณ ความจุ") + "\n")
    # 2
    L.append("## 2. ผลรายขั้น (p95 · throughput · error · TTFT)\n")
    L.append(img("serving_levels.png", "กราฟเส้น 4 ช่อง TTFT p95 speed p5 throughput และ error ตามจำนวนผู้ใช้พร้อมกัน") + "\n")
    for c in cfgs:
        L.append(f"### {CFG_NAME[c]} · {CFG_DESC[c]}\n")
        trs = []
        for l in rec[c]["levels"]:
            trs.append([l["n"], l["run"], f"{l['requests']:,}", f"{l['error_rate_pct']:.2f}", f"{l['throughput_rps']:.2f}",
                        f"{l['tokens_per_s']:,.1f}", f"{l['ttft_p95_ms']:,.0f}" if l["ttft_p95_ms"] is not None else "—",
                        f"{l['speed_p5_tps']:.2f}" if l["speed_p5_tps"] is not None else "—",
                        (OK_I + " ผ่าน") if l["pass"] else (NO_I + " " + reasons_text(l, slo))])
        L.append(mdtable(["N", "รอบ", "คำขอที่นับ", "error (%)", "throughput (คำขอ/วินาที)", "token/วินาที", "TTFT p95 (ms)", "speed p5 (tps)", "ผลต่อ SLO"],
                         trs, ["--:"] * 8 + ["---"]) + "\n")
    # 3 ค่าที่ตั้งจริง
    L.append("## 3. ค่าที่ตั้งจริง\n")
    rowsS = []

    def setv(c, key):
        if settings and isinstance(settings.get(c), dict) and key in settings[c]:
            return f"**{settings[c][key]}**"
        return WARN_I + " ไม่มีใน `serve_settings.json`"

    for c in cfgs:
        n = nginx[c]
        per_gpu = Counter(s.rsplit(":", 1)[-1] for s in n["servers"])
        rowsS.append([CFG_NAME[c], len(n["servers"]) or "—", "1 replica ต่อ GPU (vLLM · แทร็ก B ไม่มี `MAX_BATCH`)",
                      setv(c, "max_num_seqs"),
                      ", ".join(n["max_fails"]) or "—", ", ".join(n["fail_timeout"]) or "—",
                      ("least_conn" if n["least_conn"] else "ไม่พบ least_conn") + (f" · tries {n['next_tries']}" if n["next_tries"] else ""),
                      " ".join(f"`{s}`" for s in n["servers"])])
    L.append(mdtable(["แบบ", "จำนวน upstream (replica)", "process ต่อ GPU / MAX_BATCH", "`--max-num-seqs`", "`max_fails`", "`fail_timeout`", "การกระจายงาน", "upstream"],
                     rowsS, ["---", "--:", "---", "--:", "--:", "--:", "---", "---"]) + "\n")
    L.append("อ่านค่า `max_fails` · `fail_timeout` · upstream จาก `nginx.conf` / `nginx_c1.conf` / `nginx_c2.conf` ที่ commit ไว้ · "
             "`--max-num-seqs` อ่านจาก `results/serving/serve_settings.json` (ดู `hw/tools/report/README.md`)\n")
    # 4 failover
    L.append("## 4. Failover (แบบที่ 3)\n")
    exp_nf = max(1, int(cap["c3"] * 0.5) if cap["c3"] >= 0 else 1)
    L.append(img("failover.png", "แท่งจำนวน error 3 ช่วง และไทม์ไลน์คำขอต่อ 5 วินาที พร้อมเส้นหยุด GPU 1") + "\n")
    L.append(mdtable(["ช่วง (วินาที)", "คำขอที่นับในช่วง", "error", "สตรีมขาดกลางคัน", "ความหมาย"],
                     [["[0, 30)", fo["requests_0_30"], fo["errors_0_30"], fo["stream_broken_0_30"], "ก่อนหยุด GPU 1"],
                      ["[30, 40)", fo["requests_30_40"], fo["errors_30_40"], fo["stream_broken_30_40"], "ช่วงสลับ (รวมคำขอที่ค้างตอนหยุด)"],
                      ["**[40, 90)**", fo["requests_40_90"], f"**{fo['errors_40_90']}**", fo["stream_broken_40_90"], "**เกณฑ์ผ่าน: error = 0**"]],
                     ["---", "--:", "--:", "--:", "---"]) + "\n")
    L.append(f"- ผล Failover: {OK_I + ' **ผ่าน**' if fo['pass'] else NO_I + ' **ไม่ผ่าน**'} (error ช่วง [40, 90) = {fo['errors_40_90']} จากคำขอ {fo['requests_40_90']:,} รายการ)")
    ntxt = f"ผู้ใช้ {fo['n_users']} คน · สูตร max(1, ⌊ความจุ c3 × 0.5⌋) = {exp_nf} → {OK_I + ' ตรง' if fo['n_users'] == exp_nf else NO_I + ' ไม่ตรง'}"
    L.append(f"- {ntxt}")
    chk = []
    chk.append(f"หยุด upstream ที่วินาที {stop_rel:.1f} (ต้อง 30 ± 2) → {OK_I if abs(stop_rel - 30) <= 2 else NO_I}")
    if tl.get("restart_utc"):
        rr = (parse_ms(tl["restart_utc"]) - fo["t0"]) / 1000.0
        chk.append(f"เปิดกลับที่วินาที {rr:.1f} (ต้อง ≥ 90) → {OK_I if rr >= 90 else NO_I}")
    if tl.get("stopped_upstreams"):
        chk.append("upstream ที่หยุด: " + " ".join(f"`{u}`" for u in tl["stopped_upstreams"]))
    L.append("- " + " · ".join(chk))
    if elog is None:
        L.append(f"- {WARN_I} ไม่พบ `nginx_error.log` จึงตรวจหลักฐานฝั่ง NGINX ไม่ได้")
    elif elog["in_window"]:
        L.append(f"- `nginx_error.log` มี {elog['in_window']} บรรทัดที่บอกว่าเชื่อม `:8002` ไม่ได้ในช่วง 10 วินาทีหลังหยุด · บรรทัดแรกหลังหยุด {elog['first_delay_s']:+.1f} วินาที {OK_I} (ถือเวลาของล็อกเป็น UTC)")
    else:
        L.append(f"- {NO_I} `nginx_error.log` ไม่มีบรรทัดเชื่อม `:8002` ไม่ได้ภายใน 10 วินาทีหลังหยุด (ทั้งไฟล์มี {elog['total']} บรรทัดที่เกี่ยวกับ `:8002`)")
    L.append("")
    # 5 bottleneck
    L.append("## 5. คอขวด\n")
    L.append("อ่านจากตัวเลขของ `loadgen` เท่านั้น (ไม่ได้วัดการใช้ GPU ภายใน) · ตัวเลขทุกค่าด้านล่างอ้างจากตารางหัวข้อ 2\n")
    pts = []
    for c in cfgs:
        lv1 = [l for l in rec[c]["levels"] if l["run"] == 1]
        capl = next((l for l in lv1 if l["n"] == cap[c]), None)
        fl = next((l for l in lv1 if not l["pass"] and l["n"] > cap[c]), None) or next((l for l in lv1 if not l["pass"]), None)
        s = f"- **{CFG_NAME[c]}**: ความจุ {cap[c]:,}"
        if capl:
            s += f" (ที่ N = {capl['n']}: TTFT p95 {capl['ttft_p95_ms']:,.0f} ms · speed p5 {capl['speed_p5_tps']:.2f} tps · throughput {capl['throughput_rps']:.2f} คำขอ/วินาที)"
        pk = max(lv1, key=lambda l: l["throughput_rps"])
        s += f" · throughput สูงสุด {pk['throughput_rps']:.2f} คำขอ/วินาที (N = {pk['n']}) และขั้นสุดท้าย N = {lv1[-1]['n']} ได้ {lv1[-1]['throughput_rps']:.2f}"
        if fl:
            s += f" · ล้มที่ N = {fl['n']}: {reasons_text(fl, slo)}"
            why = set(fl["why"])
            if why == {"ttft"} or ("ttft" in why and "speed" not in why):
                s += " → **คอขวดคือคิวรอเริ่มตอบ**: ความเร็วสตรีมต่อคำขอยังผ่าน แต่ chunk แรกมาช้าเพราะต้องรอที่นั่งของ replica"
                if settings and isinstance(settings.get(c), dict) and "max_num_seqs" in settings[c]:
                    s += f" (`--max-num-seqs` = {settings[c]['max_num_seqs']})"
            elif "speed" in why and "ttft" not in why:
                s += " → **คอขวดคือความเร็วถอดรหัสต่อคำขอ**: batch ใหญ่ขึ้นทำให้แต่ละคำขอได้ token/วินาทีน้อยลง (GPU อิ่มตัวที่การคำนวณ)"
            elif "error" in why and len(why) == 1:
                s += " → **คอขวดคือความทนของระบบ**: SLO ด้านความเร็วยังผ่านแต่คำขอล้มเหลว (timeout / เชื่อมต่อไม่ได้) ดู `nginx_error.log`"
            else:
                s += " → ล้มหลายเงื่อนไขพร้อมกัน (คิว ความเร็ว และ/หรือ error) = เกินกำลังของ replica ทั้งหมด"
        else:
            s += f" · ไม่พบขั้นที่ไม่ผ่านในขั้นที่รัน → ความจุถูกจำกัดโดยขั้นสูงสุดที่ทดสอบ (N = {lv1[-1]['n']})"
        pts.append(s)
    L.append("\n".join(pts) + "\n")
    if cap["c2"] and cap["c1"] and cap["c3"]:
        t2 = next((l for l in rec["c2"]["levels"] if l["run"] == 1 and l["n"] == cap["c2"]), None)
        t3 = next((l for l in rec["c3"]["levels"] if l["run"] == 1 and l["n"] == cap["c3"]), None)
        if t2 and t3 and t2["throughput_rps"]:
            L.append(f"- **การขยายด้วย GPU ตัวที่ 2**: ความจุ ×{ratio('c3', 'c2')} (อุดมคติ ×2.00) · throughput ณ ความจุ ×{t3['throughput_rps'] / t2['throughput_rps']:.2f} "
                     f"({t2['throughput_rps']:.2f} → {t3['throughput_rps']:.2f} คำขอ/วินาที) → "
                     + ("ขยายได้ใกล้เส้นตรง" if cap["c3"] / cap["c2"] >= 1.8 else "ขยายได้ต่ำกว่าเส้นตรง · มีคอขวดร่วมนอกตัว replica (เช่น NGINX · CPU ฝั่ง loadgen · การเชื่อมต่อ)" if cap["c3"] / cap["c2"] >= 1.0 else "ไม่ดีขึ้นเมื่อเพิ่ม GPU") + "\n")
    # 6 verify
    L.append("## 6. ตรวจกับ `summary.json`\n")
    if bad:
        L.append(f"{NO_I} พบ {len(bad)} ค่าที่ `summary.json` ต่างจากค่าที่คำนวณซ้ำ (เกณฑ์: ต่างไม่เกิน 1% · ความจุและจำนวน error ต้องเท่ากันพอดี):\n")
        L.append("\n".join(f"- {esc(b)}" for b in bad[:30]) + ("\n- … (ตัดแสดง 30 รายการแรก)" if len(bad) > 30 else "") + "\n")
    else:
        L.append(f"{OK_I} ทุกค่าใน `summary.json` (ความจุ · จำนวนคำขอ · error · throughput · TTFT p95 · speed p5 · token/วินาที · ผ่าน/ไม่ผ่าน · error ของ Failover 3 ช่วง) "
                 f"ตรงกับที่คำนวณซ้ำจาก `loadgen_raw.jsonl` ({len(rows):,} แถว)\n")
    L.append("คำนวณซ้ำ: `python3 hw/tools/report/make_report.py --only serving`\n")
    out_md.write_text("\n".join(L), encoding="utf-8")
    ctx["serving"] = {"rec": rec, "cap": cap, "slo": slo, "bad": bad, "fo": fo, "tag": tag, "exp_nf": exp_nf, "stop_rel": stop_rel,
                      "elog": elog, "n_rows": len(rows), "settings": settings, "summ": summ, "ratio_c2_c1": ratio("c2", "c1"), "ratio_c3_c2": ratio("c3", "c2")}
    return str(out_md)


# ============================================================================= ส่วนที่ 3: DELIVERY
TC_RE = re.compile(r"TC-[A-Z0-9]+-\d+")


def delivery_inputs(hw: Path) -> list[Path]:
    q = hw / "results" / "quality"
    return ([hw / "docs" / "USER-STORIES.md", hw / "test" / "TEST-PLAN.md", hw / "test" / "TEST-REPORT.md", hw / "results" / "cost.md",
             q / "manifest.csv", q / "predictions.jsonl", q / "baseline_predictions.jsonl"])


def parse_stories(text: str) -> list[dict]:
    out = []
    for blk in re.split(r"(?m)^## (?=US-\d+)", text)[1:]:
        head, _, body = blk.partition("\n")
        m = re.match(r"(US-\d+)\s*·\s*(\w+)", head)
        if not m:
            continue
        who = re.search(r"ในฐานะ\s*\*\*(.+?)\*\*", body)
        want = re.search(r"ต้องการ(.+?)(?:\s+เพื่อ|\n|$)", body)
        req = re.search(r"\*\*Requirement:\*\*\s*(.+)", body)
        codes = re.findall(r"(?:NFR-\d+|FR-\d+|G\d+|R\d)(?![A-Za-z0-9])", req.group(1)) if req else []
        out.append({"id": m.group(1), "prio": m.group(2), "who": who.group(1) if who else "—",
                    "want": (want.group(1).strip() if want else "—"), "codes": codes})
    return out


def parse_trace(plan: str) -> dict[str, list[str]]:
    sec = md_section(plan, r"Traceability")
    mp: dict[str, list[str]] = {}
    for ln in sec.splitlines():
        if not ln.strip().startswith("|"):
            continue
        cells = md_cells(ln)
        if len(cells) < 2:
            continue
        m = re.match(r"(NFR-\d+|FR-\d+|G\d+|R\d)(?![A-Za-z0-9])", cells[0])
        if m:
            prev = mp.get(m.group(1), [])
            mp[m.group(1)] = list(dict.fromkeys(prev + TC_RE.findall(" ".join(cells[1:]))))
    return mp


def story_tcs(st: dict, trace: dict) -> list[str]:
    """กติกา: ถ้าเรื่องนั้นอ้างกติกาเฉพาะ (G/R) ใช้ Test Case ของกติกาเฉพาะ · ถ้าไม่มี ใช้ของ FR/NFR ที่อ้าง (ตาม Traceability ใน TEST-PLAN §4)"""
    specific = [c for c in st["codes"] if re.match(r"(G|R)\d", c)]
    use = specific or st["codes"]
    ids: list[str] = []
    for c in use:
        for t in trace.get(c, []):
            if t not in ids:
                ids.append(t)
    return ids


def parse_report(text: str) -> dict:
    res, titles = {}, {}
    for cells in (md_cells(l) for l in md_section(text, r"ผลรายข้อ").splitlines() if l.strip().startswith("|")):
        if cells and cells[0].startswith("TC-") and len(cells) >= 3:
            res[cells[0]] = "fail" if "ไม่ผ่าน" in cells[2] else ("pass" if "ผ่าน" in cells[2] else "skip")
            titles[cells[0]] = cells[1]
    fails = []
    for l in md_section(text, r"ข้อที่ไม่ผ่านและสาเหตุ").splitlines():
        if l.strip().startswith("|"):
            c = md_cells(l)
            if c and c[0].startswith("TC-"):
                fails.append(c)
    ecs = []
    for l in md_section(text, r"เทียบ Exit Criteria").splitlines():
        if l.strip().startswith("|"):
            c = md_cells(l)
            if c and re.match(r"EC-\d+", c[0]):
                ecs.append(c)
    return {"res": res, "titles": titles, "fails": fails, "ecs": ecs}


def parse_plan_ec(plan: str) -> list[list[str]]:
    out = []
    for l in md_section(plan, r"Exit Criteria").splitlines():
        if l.strip().startswith("|"):
            c = md_cells(l)
            if c and re.match(r"EC-\d+", c[0]):
                out.append(c)
    return out


def parse_cost(text: str):
    lines = [l for l in text.splitlines() if l.strip().startswith("|")]
    hdr_i = None
    for i, l in enumerate(lines):
        if "ยอดรวม" in l:
            hdr_i = i
            break
    total = None
    if hdr_i is not None:
        cols = md_cells(lines[hdr_i])
        ci = next(i for i, c in enumerate(cols) if "ยอดรวม" in c)
        vals, tot_row = [], None
        for l in lines[hdr_i + 2:]:
            cells = md_cells(l)
            if len(cells) <= ci:
                continue
            m = re.search(r"\$?\s*([0-9][0-9,]*\.?[0-9]*)", cells[ci])
            if not m:
                continue
            v = Fraction(m.group(1).replace(",", ""))
            if "รวม" in cells[0]:
                tot_row = v
            else:
                vals.append(v)
        total = tot_row if tot_row is not None else (sum(vals, Fraction(0)) if vals else None)
        n_rows = len(vals)
    else:
        m = re.search(r"ยอดรวม[^0-9$]*\$?\s*([0-9][0-9,]*\.?[0-9]*)", text)
        total = Fraction(m.group(1).replace(",", "")) if m else None
        n_rows = 0
    return {"total": total, "rows": n_rows, "table": "\n".join(lines)}


def predictions_check(path: Path, manifest_ids: list[str], model: str) -> dict:
    rows = read_jsonl(path)
    ids = [r["id"] for r in rows]
    c = Counter(ids)
    return {"lines": len(rows), "dups": sum(v - 1 for v in c.values() if v > 1),
            "missing": len(set(manifest_ids) - set(ids)), "extra": len(set(ids) - set(manifest_ids)),
            "errors": sum(1 for r in rows if r.get("error") or r.get("status") != 200),
            "null_answer": sum(1 for r in rows if r.get("answer") is None),
            "wrong_model": sum(1 for r in rows if r.get("model") not in (None, model)),
            "ok": not (len(set(manifest_ids) - set(ids)) or len(set(ids) - set(manifest_ids)) or any(v > 1 for v in c.values()))}


def chart_summary(path: Path, d: dict):
    plt = plt_setup()
    fig, axs = plt.subplots(2, 2, figsize=(13, 8.4))
    fig.subplots_adjust(left=0.075, right=0.985, top=0.85, bottom=0.085, wspace=0.24, hspace=0.5)
    verdict = "ส่งมอบได้" if d["verdict_ok"] else "ส่งมอบไม่ได้ในสภาพปัจจุบัน"
    fig_title(fig, f"สรุปส่งมอบ SupportTriage · {verdict} {'✓' if d['verdict_ok'] else '✗'}",
              f"เครื่อง {d['tag']} · {d['sub']}")
    # 1 test cases
    ax = axs[0, 0]
    p, f_, s_ = d["tc_pass"], d["tc_fail"], d["tc_skip"]
    ax.barh([0], [p], color=BLUE, height=0.5, edgecolor=SURF, linewidth=2)
    if f_:
        ax.barh([0], [f_], left=[p], color=BAD, height=0.5, hatch="//", edgecolor="#ffffff", linewidth=1.5)
    if s_:
        ax.barh([0], [s_], left=[p + f_], color=MUTED, height=0.5, edgecolor=SURF)
    tot = p + f_ + s_
    ax.annotate(f"ผ่าน {p}", (p / 2, 0), ha="center", va="center", color="#ffffff", fontsize=13, fontweight="bold")
    if f_:
        ax.annotate(f"ไม่ผ่าน {f_}", (p + f_ / 2, 0.25), xytext=(10, 30), textcoords="offset points", ha="left", va="center", color=BAD, fontsize=11, fontweight="bold",
                    arrowprops=dict(arrowstyle="-", color=BAD, lw=1.2))
    ax.set_xlim(0, tot * 1.1)
    ax.set_ylim(-0.6, 0.9)
    ax.set_yticks([])
    ax.set_xlabel("จำนวน Test Case (ข้อ)")
    ax.set_title(f"Test Case ของเว็บ: ผ่าน {p} / {tot}")
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.text(0.99, 0.06, f"User Story ที่ผ่านทุก Test Case: Must {d['must_ok']}/{d['must_n']}", transform=ax.transAxes, ha="right", va="bottom", fontsize=10, color=INK2)
    # 2 f1
    ax = axs[0, 1]
    labs, vals, cols, hat = ["Baseline\n(validation)", "โมเดลที่เทรน\n(validation)"], [float(d["f1_b"]), float(d["f1_t"])], [C_BASE, C_TRAIN], ["//", ""]
    if d.get("hid_b") is not None:
        labs += ["Baseline\n(ชุดลับ)", "โมเดลที่เทรน\n(ชุดลับ)"]
        vals += [float(d["hid_b"]), float(d["hid_t"])]
        cols += [C_BASE, C_TRAIN]
        hat += ["//", ""]
    xs = list(range(len(vals)))
    bars = ax.bar(xs, vals, width=0.58, color=cols, edgecolor=SURF, linewidth=2)
    for b, h in zip(bars, hat):
        if h:
            b.set_hatch(h); b.set_edgecolor("#ffffff")
    bar_labels(ax, bars, [f"{v:.3f}" for v in vals], size=12)
    ax.set_xticks(xs, labs, fontsize=9.5)
    if d.get("hid_b") is not None:
        ax.axhline(float(TARGET_F1), color=BAD, ls="--", lw=1.5)
        ax.annotate(f"เป้าชุดลับ ≥ {float(TARGET_F1):.3f}", (0.0, float(TARGET_F1)), xycoords=("axes fraction", "data"), xytext=(4, 5), textcoords="offset points",
                    ha="left", color=BAD, fontsize=9.5, fontweight="bold")
    else:
        # บรรทัดเดียวกลางขอบบน เหนือป้ายตัวเลขของแท่งที่สูงสุด 1.0 (ไม่ทับป้ายของแท่งใด)
        ax.annotate(f"ชุดวัดผลลับ: รอผู้สอนแจ้ง (เป้า ≥ {float(TARGET_F1):.3f})", (0.5, 0.97), xycoords="axes fraction", ha="center", va="top", fontsize=10,
                    color=INK2, bbox=dict(boxstyle="round,pad=0.35", fc=SURF, ec=AXIS))
    ax.set_ylim(0, 1.15 if d.get("hid_b") is not None else 1.32)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("macro_f1_category (0–1)")
    ax.set_title(f"คุณภาพโมเดล: ผลต่าง {'+' if d['gain'] >= 0 else ''}{float(d['gain']):.3f} (เกณฑ์ ≥ {float(MIN_GAIN_F1):.3f})")
    # 3 capacity
    ax = axs[1, 0]
    cfgs = ["c1", "c2", "c3"]
    caps = [d["cap"][c] for c in cfgs]
    bars = ax.bar(range(3), caps, width=0.58, color=[C_CFG[c] for c in cfgs], edgecolor=SURF, linewidth=2)
    bars[1].set_hatch("//"); bars[1].set_edgecolor("#ffffff")
    bars[2].set_hatch(".."); bars[2].set_edgecolor("#ffffff")
    bar_labels(ax, bars, [f"{v:,}" for v in caps], size=12)
    ax.set_xticks(range(3), [f"{CFG_NAME[c]}" for c in cfgs])
    ax.set_ylim(0, max(caps + [1]) * 1.25)
    ax.set_ylabel("ความจุ (ผู้ใช้พร้อมกัน, คน)")
    ax.set_title(f"ความจุผ่าน SLO · c2÷c1 = {d['r21']} · c3÷c2 = {d['r32']}")
    # 4 failover
    ax = axs[1, 1]
    fo = d["fo"]
    ks = ["0_30", "30_40", "40_90"]
    err = [fo[f"errors_{k}"] for k in ks]
    bars = ax.bar(range(3), err, width=0.58, color=[ORANGE, ORANGE, BLUE if fo["pass"] else BAD], edgecolor="#ffffff", linewidth=1.5)
    for b in bars:
        b.set_hatch("//")
    bar_labels(ax, bars, [str(v) for v in err], size=12)
    ax.set_xticks(range(3), ["[0, 30)\nก่อนหยุด", "[30, 40)\nช่วงสลับ", "[40, 90)\nเกณฑ์ผ่าน"])
    ax.set_ylim(0, max(err + [3]) * 1.3)
    ax.set_ylabel("คำขอที่ error (คำขอ)")
    ax.set_title(f"Failover: {'ผ่าน ✓' if fo['pass'] else 'ไม่ผ่าน ✗'} · error ช่วง [40, 90) = {fo['errors_40_90']}")
    ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    save_fig(fig, path)


def build_delivery(hw: Path, charts: Path, ctx: dict) -> str:
    out_md = hw / "DELIVERY.md"
    T, S = ctx["train"], ctx["serving"]
    stories = parse_stories((hw / "docs" / "USER-STORIES.md").read_text(encoding="utf-8"))
    plan = (hw / "test" / "TEST-PLAN.md").read_text(encoding="utf-8")
    rep_txt = (hw / "test" / "TEST-REPORT.md").read_text(encoding="utf-8")
    trace = parse_trace(plan)
    rep = parse_report(rep_txt)
    res = rep["res"]
    if not stories:
        raise Missing(["docs/USER-STORIES.md (ไม่พบหัวข้อ `## US-xx · ระดับ`)"])
    if not res:
        raise Missing(["test/TEST-REPORT.md (ไม่พบตารางผลรายข้อ)"])
    if not trace:
        raise Missing(["test/TEST-PLAN.md (ไม่พบตาราง Traceability)"])
    plan_ids = list(dict.fromkeys(TC_RE.findall("\n".join(md_cells(l)[0] for l in plan.splitlines() if l.strip().startswith("| TC-")))))
    tc_pass = sum(1 for v in res.values() if v == "pass")
    tc_fail = sum(1 for v in res.values() if v == "fail")
    tc_skip = len(plan_ids) - tc_pass - tc_fail if plan_ids else sum(1 for v in res.values() if v == "skip")
    not_run = [t for t in plan_ids if t not in res]
    m18 = [md_cells(l)[0] for l in md_section(plan, r"3\.1 ").splitlines() if l.strip().startswith("| TC-")]
    m18_ok = sum(1 for t in m18 if res.get(t) == "pass")

    # ---- User Story → TC
    st_rows, must_ok, must_n, must_bad = [], 0, 0, []
    for st in stories:
        tcs = story_tcs(st, trace)
        run = [t for t in tcs if t in res]
        okn = sum(1 for t in run if res[t] == "pass")
        bad = [t for t in run if res[t] == "fail"]
        st["tcs"], st["ok"], st["bad"], st["n"] = tcs, okn, bad, len(run)
        if not tcs:
            st["status"] = "ไม่มี Test Case (วัดบน GPU)"
            st["icon"] = "➖"
        elif bad:
            st["status"] = f"ไม่ผ่าน {len(bad)} ข้อ ({okn}/{len(run)} ผ่าน)"
            st["icon"] = NO_I
        elif len(run) < len(tcs):
            st["status"] = f"ยังไม่รัน {len(tcs) - len(run)} ข้อ"
            st["icon"] = WARN_I
        else:
            st["status"] = f"ผ่านครบ {okn}/{len(run)}"
            st["icon"] = OK_I
        if st["prio"] == "Must":
            must_n += 1
            if st["icon"] == OK_I:
                must_ok += 1
            else:
                must_bad.append(st)
    gif_dir = hw / "evidence" / "gif"

    def tclink(t):
        mark = {"pass": "", "fail": " ❌", "skip": " ⚠️"}.get(res.get(t), " ❔")
        txt = f"`{t}`{mark}"
        return f"[{txt}](evidence/gif/{t}.gif)" if (gif_dir / f"{t}.gif").exists() else txt

    # ---- คุณภาพ / predictions
    manifest = [r["id"] for r in read_csv(hw / "results" / "quality" / "manifest.csv")]
    pq_t = predictions_check(hw / "results" / "quality" / "predictions.jsonl", manifest, "trained")
    pq_b = predictions_check(hw / "results" / "quality" / "baseline_predictions.jsonl", manifest, "baseline")
    hp = hw / "results" / "quality" / "hidden_score.json"
    hid = None
    if hp.exists():
        h = read_json(hp)
        try:
            hid = {"b": Fraction(str(h["baseline"]["macro_f1_category"])), "t": Fraction(str(h["trained"]["macro_f1_category"]))}
        except Exception:
            hid = None
    cost = parse_cost((hw / "results" / "cost.md").read_text(encoding="utf-8"))

    mb, mt, gain = T["mb"], T["mt"], T["gain"]
    cap, fo, slo = S["cap"], S["fo"], S["slo"]

    # ---- เกณฑ์ส่งมอบ (gates)
    ec_rep = rep["ecs"]
    ec_fail = [e for e in ec_rep if len(e) >= 5 and "ไม่ผ่าน" in e[-1]]
    gates = []

    def gate(name, ok, detail, hard=True):
        gates.append({"name": name, "ok": ok, "detail": detail, "hard": hard})

    gate("Exit Criteria ของ Test Plan ผ่านครบ (ตาม TEST-REPORT)", bool(ec_rep) and not ec_fail,
         f"{len(ec_rep) - len(ec_fail)} / {len(ec_rep)} ข้อผ่าน" + (f" · ไม่ผ่าน: {', '.join(e[0] for e in ec_fail)}" if ec_fail else ""))
    gate("User Story ระดับ Must ผ่านทุก Test Case", not must_bad,
         f"{must_ok} / {must_n} เรื่อง" + ((" · ไม่ผ่าน: " + ", ".join(f"{s['id']} ({', '.join(s['bad']) or s['status']})" for s in must_bad)) if must_bad else ""))
    gate("Test Case ขั้นต่ำของโจทย์ (หัวข้อ 9) ผ่านครบ", bool(m18) and m18_ok == len(m18), f"{m18_ok} / {len(m18)}")
    gate("โมเดลที่เทรนดีกว่า Baseline บน validation ≥ 0.050", bool(T["gain_ok"]),
         f"{rhu(mt['macro'], 3)} − {rhu(mb['macro'], 3)} = {'+' if gain >= 0 else ''}{rhu(gain, 3)}")
    gate("ไฟล์ predictions ของชุดวัดผลลับครบตาม `manifest.csv`", pq_t["ok"] and pq_b["ok"],
         f"trained {pq_t['lines']}/{len(manifest)} · baseline {pq_b['lines']}/{len(manifest)} · ขาด {pq_t['missing'] + pq_b['missing']} · ซ้ำ {pq_t['dups'] + pq_b['dups']}")
    gate("`summary.json` ตรงกับค่าที่คำนวณซ้ำจาก `loadgen_raw.jsonl` (≤ 1%)", not S["bad"], "ตรงทุกค่า" if not S["bad"] else f"ต่าง {len(S['bad'])} ค่า")
    gate("Serving ผ่าน SLO อย่างน้อย 1 ขั้นในทั้ง 3 แบบ", all(cap[c] > 0 for c in ("c1", "c2", "c3")),
         " · ".join(f"{c} = {cap[c]:,}" for c in ("c1", "c2", "c3")))
    gate("Failover: error ของช่วง [40, 90) = 0", fo["pass"], f"{fo['errors_40_90']} error จาก {fo['requests_40_90']:,} คำขอ")
    if hid:
        gate("macro_f1_category บนชุดวัดผลลับ ≥ 0.850", hid["t"] >= TARGET_F1, f"{rhu(hid['t'], 3)} (Baseline {rhu(hid['b'], 3)})")
    else:
        gate("macro_f1_category บนชุดวัดผลลับ ≥ 0.850", None, "ยังไม่ทราบ · ผู้สอนแจ้งค่าหลังตรวจ (ใส่ใน `results/quality/hidden_score.json` เมื่อทราบ)", hard=False)
    failed = [g for g in gates if g["ok"] is False]
    verdict_ok = not failed

    # ---- charts
    sub = (f"Test Case {tc_pass}/{len(res)} ผ่าน · F1 validation {rhu(mt['macro'], 3)} (Baseline {rhu(mb['macro'], 3)}) · "
           f"ความจุ c3 = {cap['c3']:,} · Failover {'ผ่าน' if fo['pass'] else 'ไม่ผ่าน'}")
    chart_summary(charts / "delivery_summary.png", {
        "tag": S["tag"], "sub": sub, "verdict_ok": verdict_ok, "tc_pass": tc_pass, "tc_fail": tc_fail, "tc_skip": max(tc_skip, 0),
        "must_ok": must_ok, "must_n": must_n, "f1_b": mb["macro"], "f1_t": mt["macro"], "gain": gain,
        "hid_b": hid["b"] if hid else None, "hid_t": hid["t"] if hid else None, "cap": cap, "r21": S["ratio_c2_c1"], "r32": S["ratio_c3_c2"], "fo": fo})
    link = lambda p: rel(out_md, p)
    # ---- เขียนเอกสาร
    L = [f"# DELIVERY · รายงานส่งมอบ SupportTriage · {S['tag']}\n"]
    L.append(f"> สร้างอัตโนมัติโดย `hw/tools/report/make_report.py` จากไฟล์ผลดิบ · {datetime.now(TZ_TH):%Y-%m-%d} (เวลาไทย) · ไม่มีตัวเลขที่พิมพ์ด้วยมือ\n")
    if verdict_ok:
        L.append("## ข้อสรุป: ✅ ส่งมอบได้\n")
        L.append("ผ่านทุกเกณฑ์ส่งมอบในหัวข้อ 2" + (" · ผลชุดวัดผลลับยังรอผู้สอนแจ้ง" if not hid else "") + "\n")
    else:
        L.append("## ข้อสรุป: ❌ ส่งมอบไม่ได้ในสภาพปัจจุบัน\n")
        L.append("**เหตุผล:**\n")
        L.append("\n".join(f"- {g['name']} → {g['detail']}" for g in failed) + "\n")
        if ec_rep and not ec_fail:
            L.append("> หมายเหตุ: Exit Criteria ของ Test Plan (เกณฑ์ว่าการทดสอบ \"จบงาน\" แล้ว) ผ่านครบ · แต่ข้อสรุปส่งมอบใช้เกณฑ์ที่เข้มกว่า คือ User Story ระดับ Must ต้องผ่านทุก Test Case และผลโมเดล/Serving ต้องผ่าน (หัวข้อ 2)\n")
    cards = [("🧪 ทดสอบเว็บ", f"**{tc_pass} / {len(res)}**", f"ผ่าน · ไม่ผ่าน {tc_fail}<br>Must ผ่านครบ {must_ok}/{must_n} เรื่อง"),
             ("🎯 คุณภาพโมเดล", f"**{rhu(mt['macro'], 3)}**", f"macro F1 บน validation<br>Baseline {rhu(mb['macro'], 3)} · ผลต่าง {'+' if gain >= 0 else ''}{rhu(gain, 3)}"),
             ("🚀 ความจุ (แบบที่ 3)", f"**{cap['c3']:,}** คน", f"c1 {cap['c1']:,} · c2 {cap['c2']:,}<br>c2÷c1 {S['ratio_c2_c1']} · c3÷c2 {S['ratio_c3_c2']}"),
             ("🛟 Failover", f"**{'ผ่าน' if fo['pass'] else 'ไม่ผ่าน'}**", f"error ช่วง [40, 90) = {fo['errors_40_90']}<br>[30, 40) = {fo['errors_30_40']}"),
             ("💵 ต้นทุน", f"**{'$' + rhu(cost['total'], 2) if cost['total'] is not None else '—'}**", f"ค่าเช่า GPU จริง ({cost['rows']} เครื่อง)" if cost["rows"] else "จาก `results/cost.md`")]
    L.append(mdtable([c[0] for c in cards], [[c[1] for c in cards], [c[2] for c in cards]], ["---:"] * len(cards)) + "\n")
    L.append(f"![ภาพสรุปส่งมอบ 4 ช่อง: ผลทดสอบเว็บ คุณภาพโมเดล ความจุ 3 แบบ และ Failover]({link(charts / 'delivery_summary.png')})\n")

    L.append("## 2. เกณฑ์ตัดสินส่งมอบ\n")
    L.append("ส่งมอบได้ = ทุกข้อด้านล่างที่ไม่ใช่ \"ยังไม่ทราบ\" ผ่าน\n")
    L.append(mdtable(["#", "เกณฑ์", "ผล", "ค่าจริง"],
                     [[i, g["name"], (OK_I + " ผ่าน") if g["ok"] else ((NO_I + " ไม่ผ่าน") if g["ok"] is False else "⏳ ยังไม่ทราบ"), esc(g["detail"])]
                      for i, g in enumerate(gates, 1)], ["--:", "---", "---", "---"]) + "\n")

    L.append("## 3. User Story → Requirement → Test Case → ผล\n")
    L.append("Test Case ของแต่ละเรื่องมาจากตาราง Traceability ใน [TEST-PLAN.md](test/TEST-PLAN.md) §4 · เรื่องที่อ้างกติกาเฉพาะ (G/R) ใช้ Test Case ของกติกานั้น · "
             "เรื่องที่อ้างเฉพาะ FR/NFR ใช้ Test Case ของ FR/NFR · ผลจาก [TEST-REPORT.md](test/TEST-REPORT.md) · ลิงก์ของ Test Case ชี้ GIF หลักฐาน · ❌ = ไม่ผ่าน\n")
    rows = []
    for st in stories:
        rows.append([f"**{st['id']}**", st["prio"], esc(f"{st['who']}: {st['want']}"), " · ".join(f"`{c}`" for c in st["codes"]),
                     " ".join(tclink(t) for t in st["tcs"]) or "—", f"{st['icon']} {st['status']}"])
    L.append(mdtable(["User Story", "ระดับ", "ต้องการ", "Requirement", "Test Case", "ผล"], rows) + "\n")
    L.append(f"สรุป: Must {must_ok}/{must_n} เรื่องผ่านทุก Test Case · Test Case ทั้งหมด {tc_pass} ผ่าน · {tc_fail} ไม่ผ่าน"
             + (f" · ยังไม่มีผล {len(not_run)} ข้อ ({', '.join(not_run)})" if not_run else "") + "\n")

    L.append("## 4. ผล Serving (GPU จริง)\n")
    L.append(mdtable(["แบบ", "ความจุ (คน)", "TTFT p95 ที่ความจุ (ms)", "speed p5 ที่ความจุ (tps)", "throughput ที่ความจุ (คำขอ/วินาที)", "error ที่ความจุ (%)"],
                     [[f"**{CFG_NAME[c]}**", f"**{cap[c]:,}**"] + (lambda l: [f"{l['ttft_p95_ms']:,.0f}", f"{l['speed_p5_tps']:.2f}", f"{l['throughput_rps']:.2f}", f"{l['error_rate_pct']:.2f}"]
                                                                      if l else ["—"] * 4)(next((l for l in S["rec"][c]["levels"] if l["run"] == 1 and l["n"] == cap[c]), None))
                      for c in ("c1", "c2", "c3")], ["---", "--:", "--:", "--:", "--:", "--:"]) + "\n")
    L.append(f"SLO: TTFT p95 ≤ {slo['ttft_p95_ms']:,.0f} ms · speed p5 ≥ {slo['speed_p5_tps']:g} tps · error < {slo.get('error_rate_pct_lt', 1.0):g}% · "
             f"Failover: error [0, 30) = {fo['errors_0_30']} · [30, 40) = {fo['errors_30_40']} · [40, 90) = {fo['errors_40_90']} "
             f"({OK_I + ' ผ่าน' if fo['pass'] else NO_I + ' ไม่ผ่าน'}) · รายละเอียดและคอขวด: [SERVING.md]({link(hw / 'results/serving/SERVING.md')})\n")
    L.append("## 5. ผลโมเดล\n")
    L.append(mdtable(["ชุดที่วัด", "Baseline", "โมเดลที่เทรน", "ผลต่าง", "เกณฑ์"],
                     [[f"validation ({mt['M']} ข้อความ)", rhu(mb["macro"], 3), f"**{rhu(mt['macro'], 3)}**", f"{'+' if gain >= 0 else ''}{rhu(gain, 3)}", "≥ +0.050 " + (OK_I if T["gain_ok"] else NO_I)],
                      ["ชุดวัดผลลับ", rhu(hid["b"], 3) if hid else "ผู้สอนแจ้งภายหลัง", f"**{rhu(hid['t'], 3)}**" if hid else "ผู้สอนแจ้งภายหลัง",
                       (("+" if hid["t"] >= hid["b"] else "") + rhu(hid["t"] - hid["b"], 3)) if hid else "—", "เป้า ≥ 0.850" + ((" " + (OK_I if hid["t"] >= TARGET_F1 else NO_I)) if hid else "")]],
                     ["---", "--:", "--:", "--:", "---"]) + "\n")
    L.append(f"ชุดวัดผลลับตอบครบตาม manifest: trained {pq_t['lines']}/{len(manifest)} (error {pq_t['errors']} · `answer` เป็น null {pq_t['null_answer']}) · "
             f"baseline {pq_b['lines']}/{len(manifest)} (error {pq_b['errors']} · null {pq_b['null_answer']}) · รายละเอียด: [COMPARE.md]({link(hw / 'results/train/COMPARE.md')})\n")

    L.append("## 6. สิ่งที่ยังไม่ผ่านตามจริง\n")
    items = []
    for c in rep["fails"]:
        tid = c[0]
        cause = c[1] if len(c) > 1 else ""
        impact = c[3] if len(c) > 3 else ""
        items.append([f"{tclink(tid)}", esc(rep["titles"].get(tid, "")), esc(cause), esc(impact)])
    if items:
        L.append("**Test Case ที่ไม่ผ่าน** (คัดจาก [TEST-REPORT.md](test/TEST-REPORT.md) §3 · สาเหตุและผลกระทบตามผู้ทดสอบ)\n")
        L.append(mdtable(["Test Case", "เรื่อง", "สาเหตุ", "ผลกระทบ / สิ่งที่ควรทำ"], items) + "\n")
    elif tc_fail == 0:
        L.append("Test Case ของเว็บ: ไม่มีข้อที่ไม่ผ่าน\n")
    others = [f"- {g['name']} → {g['detail']}" for g in failed if not g["name"].startswith(("Exit Criteria", "User Story", "Test Case ขั้นต่ำ"))]
    if others:
        L.append("**เกณฑ์ด้านโมเดลและ Serving ที่ไม่ผ่าน**\n")
        L.append("\n".join(others) + "\n")
    if S["bad"]:
        L.append("**`summary.json` ต่างจากข้อมูลดิบ** · ดู [SERVING.md](results/serving/SERVING.md) หัวข้อ 6\n")
    if T["problems"]:
        L.append("**ความผิดปกติของไฟล์ validation:** " + " · ".join(T["problems"]) + "\n")
    w = T["wrong"]
    if not w["ok"]:
        L.append(f"- {WARN_I} รายการชุดวัดผลลับที่ตอบผิด ({WRONG_MIN}–{WRONG_MAX} id) ใน COMPARE.md: " + ("ยังไม่มีไฟล์ `hidden_wrong_ids.json`" if not w["n"] else f"ไฟล์มีปัญหา ({w['n']} id)") + " · ต้องให้คนตรวจด้วยตา\n")
    if not items and not others and not S["bad"] and w["ok"] and not T["problems"]:
        L.append("ไม่มีข้อค้างอื่น\n")
    if not_run:
        L.append(f"**ยังไม่มีผล:** {', '.join(f'`{t}`' for t in not_run)}\n")

    L.append("## 7. ต้นทุน\n")
    L.append(f"ยอดรวมจาก [`results/cost.md`](results/cost.md): **{'$' + rhu(cost['total'], 2) if cost['total'] is not None else 'อ่านยอดรวมไม่ได้'}**\n")
    if cost["table"]:
        L.append(cost["table"] + "\n")

    L.append("## 8. ลิงก์หลักฐาน\n")
    ev = [("เอกสารออกแบบ", [("User Stories", "docs/USER-STORIES.md"), ("Requirements", "docs/REQUIREMENTS.md"), ("Design", "docs/DESIGN.md"), ("Test Data", "docs/TEST-DATA.md")]),
          ("การทดสอบ", [("Test Plan", "test/TEST-PLAN.md"), ("Plan Review", "test/PLAN-REVIEW.md"), ("Test Report", "test/TEST-REPORT.md"), ("GIF ทุก Test Case", "evidence/gif"),
                        ("Charters", "test/CHARTERS.md"), ("Exploration", "test/EXPLORATION.md")]),
          ("โมเดล", [("COMPARE.md", "results/train/COMPARE.md"), ("val_predictions.jsonl", "results/train/val_predictions.jsonl"), ("train-log.csv", "results/train/train-log.csv"),
                     ("val-log.csv", "results/train/val-log.csv"), ("train-config.json", "results/train/train-config.json"), ("model-card.json", "results/train/model-card.json"),
                     ("predictions.jsonl (ชุดลับ)", "results/quality/predictions.jsonl"), ("baseline_predictions.jsonl", "results/quality/baseline_predictions.jsonl")]),
          ("Serving", [("SERVING.md", "results/serving/SERVING.md"), ("summary.json", "results/serving/summary.json"), ("loadgen_raw.jsonl", "results/serving/loadgen_raw.jsonl"),
                       ("failover_timeline.json", "results/serving/failover_timeline.json"), ("nginx_access.log", "results/serving/nginx_access.log"), ("nginx_error.log", "results/serving/nginx_error.log"),
                       ("nginx.conf", "results/serving/nginx.conf")]),
          ("กราฟ (สร้างจากไฟล์ดิบ)", [("สรุปส่งมอบ", "evidence/charts/delivery_summary.png"), ("loss และ metric", "evidence/charts/train_curves.png"), ("ความจุ", "evidence/charts/serving_capacity.png"),
                                      ("ผลรายขั้น", "evidence/charts/serving_levels.png"), ("Failover", "evidence/charts/failover.png")]),
          ("อื่น ๆ", [("ต้นทุน", "results/cost.md"), ("แผนงานและ Gantt", "plan/PLAN.md"), ("รายงานแผนเทียบของจริง", "plan/REPORT.md")])]
    for grp, lst in ev:
        L.append(f"- **{grp}:** " + " · ".join((f"[{n}]({p})" if (hw / p).exists() else f"{n} (ยังไม่มีไฟล์ `{p}`)") for n, p in lst))
    L.append("")

    L.append("## 9. เทียบ Exit Criteria: TEST-PLAN กับ TEST-REPORT\n")
    L.append("ซ้าย = เงื่อนไขในแผน ([TEST-PLAN.md](test/TEST-PLAN.md) §5) · ขวา = ผลจริงที่ผู้ทดสอบรายงาน ([TEST-REPORT.md](test/TEST-REPORT.md) §4) · คอลัมน์ \"ตรวจซ้ำ\" คือค่าที่สคริปต์นับเองจากตารางผลรายข้อและไฟล์ GIF\n")
    pec = {e[0]: e for e in parse_plan_ec(plan)}
    rec_ec = {e[0]: e for e in ec_rep}
    gifs = sorted(p.stem for p in gif_dir.glob("*.gif")) if gif_dir.exists() else []
    fails_with_cause = sum(1 for t in rep["fails"])

    def recheck(cond: str):
        if "ที่รันแล้ว" in cond:
            return f"{len(res)} / {len(plan_ids)} รหัสในแผนมีผล"
        if "ขั้นต่ำของโจทย์" in cond:
            return f"{m18_ok} / {len(m18)} ผ่าน"
        if "ไม่นับ TC-TRN-1" in cond:
            others_ = [t for t in res if t != "TC-TRN-1"]
            return f"{sum(1 for t in others_ if res[t] == 'pass')} / {len(others_)} ผ่าน"
        if "จัดสาเหตุ" in cond:
            return f"{fails_with_cause} / {tc_fail} ข้อที่ไม่ผ่านมีสาเหตุ"
        if "GIF" in cond:
            miss = [t for t in plan_ids if t not in gifs]
            return f"GIF {len(gifs)} ไฟล์ · ขาด {len(miss)}"
        return "—"

    rows = []
    for eid in sorted(set(pec) | set(rec_ec), key=lambda x: int(re.sub(r"\D", "", x) or 0)):
        pe, re_ = pec.get(eid), rec_ec.get(eid)
        cond = (pe[1] if pe and len(pe) > 1 else (re_[1] if re_ and len(re_) > 1 else ""))
        need_ = pe[2] if pe and len(pe) > 2 else "—"
        act = re_[3] if re_ and len(re_) > 3 else "ไม่มีในรายงาน"
        verdict_ = re_[-1] if re_ and len(re_) >= 5 else "—"
        icon = OK_I if verdict_.strip() == "ผ่าน" else (NO_I if "ไม่ผ่าน" in verdict_ else "❔")
        rows.append([eid, esc(cond), esc(need_), esc(act), f"{icon} {esc(verdict_)}", esc(recheck(cond))])
    L.append(mdtable(["EC", "เงื่อนไข", "ค่าที่ต้องได้ (แผน)", "ผลจริง (รายงาน)", "ผล", "ตรวจซ้ำ"], rows) + "\n")
    L.append("**เทียบกับ `summary.json` (Serving)**\n")
    L.append(mdtable(["เกณฑ์", "ค่าในไฟล์", "ผล"],
                     [["ความจุ c1 · c2 · c3", f"{cap['c1']:,} · {cap['c2']:,} · {cap['c3']:,}", f"{OK_I if all(cap[c] > 0 for c in cap) else NO_I} ทุกแบบต้อง > 0"],
                      ["ค่าใน `summary.json` ตรงกับข้อมูลดิบ (≤ 1%)", f"{S['n_rows']:,} แถวดิบ", (OK_I + " ตรง") if not S["bad"] else f"{NO_I} ต่าง {len(S['bad'])} ค่า"],
                      ["จำนวนผู้ใช้ Failover = max(1, ⌊ความจุ c3 × 0.5⌋)", f"{fo['n_users']} (คาด {S['exp_nf']})", OK_I if fo["n_users"] == S["exp_nf"] else NO_I],
                      ["error ช่วง [40, 90) = 0", str(fo["errors_40_90"]), OK_I if fo["pass"] else NO_I]],
                     ["---", "---", "---"]) + "\n")
    out_md.write_text("\n".join(L), encoding="utf-8")
    ctx["delivery"] = {"verdict_ok": verdict_ok, "failed": [g["name"] for g in failed], "must": (must_ok, must_n), "tc": (tc_pass, tc_fail, len(res))}
    return str(out_md)


# ============================================================================= main
def candidates(hw: Path, n: int):
    p = hw / "results" / "quality" / "predictions.jsonl"
    if not p.exists():
        print("ไม่พบ results/quality/predictions.jsonl", file=sys.stderr)
        return 2
    rows = read_jsonl(p)

    def key(r):
        a = r.get("answer")
        if not isinstance(a, dict) or a.get("category") not in CATEGORIES:
            return (-1, 0)
        return (0, a.get("conf_pct", 100))
    rows.sort(key=key)
    print(f"id ของชุดวัดผลลับที่โมเดลไม่มั่นใจที่สุด {n} รายการ (conf_pct ต่ำสุด · answer ผิดรูป/หมวดนอกรายการมาก่อน)")
    print("ใช้ช่วยเลือกรายการที่จะเปิดดูด้วยตาเท่านั้น · ยังไม่ได้บอกว่าตอบผิด")
    for r in rows[:n]:
        a = r.get("answer") or {}
        print(f"{r['id']}\t{a.get('category')}\t{a.get('intent')}\tconf_pct={a.get('conf_pct')}\t{r.get('error') or ''}")
    return 0


def main() -> int:
    here = Path(__file__).resolve()
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hw", default=str(here.parents[2]), help="โฟลเดอร์ hw (ค่าเริ่มต้น: ของ repo นี้)")
    ap.add_argument("--only", choices=["all", "train", "serving", "delivery"], default="all")
    ap.add_argument("--charts", default=None, help="โฟลเดอร์กราฟ (ค่าเริ่มต้น <hw>/evidence/charts)")
    ap.add_argument("--candidates", type=int, default=None, metavar="N")
    a = ap.parse_args()
    hw = Path(a.hw).resolve()
    if a.candidates:
        return candidates(hw, a.candidates)
    charts = Path(a.charts).resolve() if a.charts else hw / "evidence" / "charts"
    do_t = a.only in ("all", "train", "delivery")
    do_s = a.only in ("all", "serving", "delivery")
    do_d = a.only in ("all", "delivery")
    req: list[Path] = []
    if do_t:
        req += train_inputs(hw)
    if do_s:
        req += serving_inputs(hw)
    if do_d:
        req += delivery_inputs(hw)
    miss = need(list(dict.fromkeys(req)), hw)
    if miss:
        print("หยุด: ยังไม่มีไฟล์ผลที่ต้องใช้ (ไม่ได้เขียนเอกสารหรือกราฟใด ๆ):", file=sys.stderr)
        for m in miss:
            print(f"  - {m}", file=sys.stderr)
        return 2
    plt_setup()
    ctx: dict = {}
    outs = []
    try:
        if do_t:
            outs.append(build_compare(hw, charts, ctx))
        if do_s:
            outs.append(build_serving(hw, charts, ctx))
        if do_d:
            outs.append(build_delivery(hw, charts, ctx))
    except Missing as e:
        print("หยุด: ข้อมูลในไฟล์ผลไม่ครบ:", file=sys.stderr)
        for m in e.files:
            print(f"  - {m}", file=sys.stderr)
        return 2
    for o in outs:
        print("เขียน", o)
    print("กราฟ →", charts)
    if "delivery" in ctx:
        d = ctx["delivery"]
        print("ข้อสรุป:", "ส่งมอบได้" if d["verdict_ok"] else "ส่งมอบไม่ได้ · " + " | ".join(d["failed"]))
    if "train" in ctx and not ctx["train"]["wrong"]["ok"]:
        print("คำเตือน: ยังไม่มี/ไม่ครบ results/train/hidden_wrong_ids.json (ต้องให้คนตรวจด้วยตา)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
