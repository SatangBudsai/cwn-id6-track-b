#!/usr/bin/env python3
"""common.py · ค่าคงที่และฟังก์ชันที่ prepare_data.py · train.py · eval_val.py ใช้ร่วมกัน (B09)

ใช้แค่ไลบรารีมาตรฐาน · import ได้โดยไม่ต้องมี torch
  python3 ai/train/common.py --print-system-prompt   พิมพ์ system prompt (ชุดเดียวที่ทุกส่วนใช้)
  python3 ai/train/common.py --seed <NONCE>          พิมพ์ SEED ที่คิดจาก NONCE
"""
from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

TRAIN_DIR = Path(__file__).resolve().parent          # <hw>/app/ai/train
APP_DIR = TRAIN_DIR.parents[1]                        # <hw>/app
HW_ROOT = Path(os.environ.get("HW_ROOT") or APP_DIR.parent)  # <hw> (บนเครื่องเช่า = ~/hw)

DEFAULT_TAG = "hw-6b-lraogo"
BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
DATASET_NAME = "bitext/Bitext-customer-support-llm-chatbot-training-dataset"
DATASET_ROWS = 26872
N_TRAIN = 8000
N_VAL = 800
REPLY_MAX_CHARS = 300
MAX_TOKENS = 256          # max_tokens ของ Baseline · โมเดลที่เทรน · loadgen (PROBLEM.md ข้อ 3)

# 11 หมวด · 27 เจตนา (PROBLEM.md ข้อ 2) เรียงตามตารางในโจทย์
CATEGORIES: dict[str, list[str]] = {
    "ACCOUNT": ["create_account", "delete_account", "edit_account", "recover_password",
                "registration_problems", "switch_account"],
    "ORDER": ["cancel_order", "change_order", "place_order", "track_order"],
    "REFUND": ["check_refund_policy", "get_refund", "track_refund"],
    "CONTACT": ["contact_customer_service", "contact_human_agent"],
    "INVOICE": ["check_invoice", "get_invoice"],
    "PAYMENT": ["check_payment_methods", "payment_issue"],
    "FEEDBACK": ["complaint", "review"],
    "DELIVERY": ["delivery_options", "delivery_period"],
    "SHIPPING": ["change_shipping_address", "set_up_shipping_address"],
    "SUBSCRIPTION": ["newsletter_subscription"],
    "CANCEL": ["check_cancellation_fee"],
}
INTENTS: list[str] = [i for v in CATEGORIES.values() for i in v]
INTENT_TO_CATEGORY = {i: c for c, v in CATEGORIES.items() for i in v}
assert len(CATEGORIES) == 11 and len(INTENTS) == 27 and len(set(INTENTS)) == 27

SYSTEM_PROMPT_FILE = TRAIN_DIR / "system_prompt.txt"

TRAIN_LOG_COLS = ["tag", "ts_utc", "step", "epoch", "train_loss", "lr", "gpu_mem_mb"]
VAL_LOG_COLS = ["tag", "ts_utc", "epoch", "step", "val_loss", "val_metric"]

NONCE_RE = re.compile(r"^[a-z0-9]{12}$")
TAG_RE = re.compile(r"^hw-\d+[ab]-[a-z0-9]{6}$")


# ---------------------------------------------------------------- nonce · seed · tag
def seed_from_nonce(nonce: str) -> int:
    """SEED = int(sha256(NONCE)[:8], 16) ตาม README_hw.md 'ค่าที่ได้จาก nonce'"""
    return int(hashlib.sha256(nonce.encode()).hexdigest()[:8], 16)


def resolve_nonce(cli_value: str | None, smoke: bool) -> str:
    """ลำดับ: --nonce → env NONCE → ไฟล์ <hw>/NONCE · โหมด smoke ใช้ค่าทดสอบได้"""
    nonce = cli_value or os.environ.get("NONCE")
    if not nonce:
        f = HW_ROOT / "NONCE"
        if f.is_file():
            nonce = f.read_text().strip()
    if not nonce:
        if smoke:
            nonce = "lraogosmoke1"   # ค่าทดสอบ ไม่ใช่ nonce จริง
        else:
            sys.exit("ต้องระบุ NONCE (--nonce, env NONCE หรือไฟล์ <hw>/NONCE)")
    nonce = nonce.strip()
    if not NONCE_RE.match(nonce):
        sys.exit(f"NONCE ต้องเป็น a-z0-9 ยาว 12 ตัว: {nonce!r}")
    return nonce


def resolve_tag(cli_value: str | None) -> str:
    tag = (cli_value or os.environ.get("STUDENT_TAG") or DEFAULT_TAG).strip()
    if not TAG_RE.match(tag):
        sys.exit(f"tag ต้องอยู่ในรูป hw-<เลข><a|b>-<nonce6>: {tag!r}")
    return tag


def check_tag_nonce(tag: str, nonce: str) -> None:
    if not nonce.startswith(tag.rsplit("-", 1)[1]):
        print(f"[warn] nonce {nonce[:6]}… ไม่ขึ้นต้นด้วยส่วนท้ายของ tag {tag} (K2 ตรวจว่า nonce อยู่ใน label)",
              file=sys.stderr)


# ---------------------------------------------------------------- paths
def default_out_dir(smoke: bool) -> Path:
    """ไฟล์ผลจริงอยู่ที่ <hw>/results/train · smoke เขียนใน ai/train/.smoke/ (ไม่ commit)"""
    if smoke:
        return TRAIN_DIR / ".smoke" / "results" / "train"
    return HW_ROOT / "results" / "train"


def default_work_dir(smoke: bool) -> Path:
    """ไฟล์ระหว่างทาง (ข้อมูลที่แปลงแล้ว · checkpoint) ไม่ใช่ไฟล์ส่ง"""
    if smoke:
        return TRAIN_DIR / ".smoke" / "work"
    return HW_ROOT / "work" / "train"


# ---------------------------------------------------------------- time · hash
def utc_now_iso(ts: float | None = None) -> str:
    """เวลา UTC ISO 8601 ละเอียดถึงมิลลิวินาที เช่น 2026-12-20T08:15:30.123Z"""
    d = _dt.datetime.fromtimestamp(ts if ts is not None else _dt.datetime.now().timestamp(),
                                   tz=_dt.timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%S.") + f"{d.microsecond // 1000:03d}Z"


def sha256_text(text: str) -> str:
    """sha256 ของข้อความ UTF-8 หลังตัดช่องว่างหัวท้าย (split.json)"""
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_text(text: str) -> str:
    """normalize แบบหลวม (ตัวพิมพ์เล็ก · ยุบช่องว่าง) ใช้ตรวจข้อความซ้ำกับแถวที่ห้ามใช้"""
    return " ".join(text.strip().lower().split())


# ---------------------------------------------------------------- prompt · target
def load_system_prompt() -> str:
    return SYSTEM_PROMPT_FILE.read_text(encoding="utf-8").strip()


def user_content(text: str) -> str:
    """ข้อความของลูกค้าที่ส่งเป็น role user = ข้อความหลังตัดช่องว่างหัวท้าย ไม่แทนค่า {{...}}"""
    return text.strip()


def build_messages(system_prompt: str, text: str) -> list[dict]:
    return [{"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content(text)}]


def build_target(category: str, intent: str, response: str) -> str:
    """คำตอบเป้าหมาย = JSON 1 บรรทัด ช่องเรียง category · intent · reply (response 300 ตัวอักษรแรก)"""
    return json.dumps({"category": category, "intent": intent,
                       "reply": response[:REPLY_MAX_CHARS]}, ensure_ascii=False)


def truth_answer(category: str, intent: str, response: str) -> dict:
    """เฉลยในรูปแบบเดียวกับ answer (ใช้ใน val_predictions.jsonl ช่อง truth)"""
    return {"category": category, "intent": intent, "conf_pct": 100,
            "reply_len": min(len(response[:REPLY_MAX_CHARS].strip()), 2000)}


# ---------------------------------------------------------------- answer จาก raw
_CAT_KEY_RE = re.compile(r'"category"\s*:\s*"')


def category_value_span(text: str) -> tuple[int, int] | None:
    """ตำแหน่งตัวอักษร [start, end) ของค่า category ใน raw.text (ไม่รวมเครื่องหมายคำพูด)"""
    m = _CAT_KEY_RE.search(text)
    if not m:
        return None
    i = m.end()
    j = i
    while j < len(text):
        if text[j] == "\\":
            j += 2
            continue
        if text[j] == '"':
            return (i, j)
        j += 1
    return None


def category_logprobs(text: str, logprobs: list[dict] | None) -> list[dict]:
    """token (top 1) ที่ประกอบเป็นค่าของ category ตามลำดับ · หาโดยเทียบตำแหน่งตัวอักษร"""
    if not logprobs:
        return []
    span = category_value_span(text)
    if span is None:
        return []
    s, e = span
    out, pos = [], 0
    for item in logprobs:
        tok = item.get("token") or ""
        a, b = pos, pos + len(tok)
        pos = b
        if b > s and a < e:
            out.append({"token": tok, "logprob": float(item.get("logprob", 0.0))})
        if a >= e:
            break
    return out


def conf_pct_from(cat_lps: list[dict]) -> int:
    """⌊exp(ผลรวม logprob ของ token ในค่า category) × 100⌋ จำกัด 0–100"""
    if not cat_lps:
        return 0
    v = math.floor(math.exp(sum(x["logprob"] for x in cat_lps)) * 100)
    return max(0, min(100, int(v)))


def parse_answer(text: str, logprobs: list[dict] | None = None) -> tuple[dict | None, str | None]:
    """แปลง raw.text → answer ตาม schema ของ PROBLEM.md ข้อ 4

    กติกา (ใช้ซ้ำได้ตรงจาก raw): json.loads(text.strip()) ต้องได้ object ที่ category เป็น string
    · category = ตัดช่องว่าง + ตัวพิมพ์ใหญ่ (นอก 11 หมวดเก็บตามจริง) · intent = ตัดช่องว่าง + ตัวพิมพ์เล็ก
    · conf_pct = conf_pct_from(category_logprobs(text, logprobs)) · reply_len = len(reply.strip()) ≤ 2000
    คืน (answer, error) · แปลงไม่ได้ → (None, ข้อความสาเหตุ)
    """
    try:
        obj = json.loads(text.strip())
    except (json.JSONDecodeError, ValueError) as e:
        return None, f"json_parse_error: {e.msg if hasattr(e, 'msg') else e}"
    if not isinstance(obj, dict) or not isinstance(obj.get("category"), str):
        return None, "json_schema_error: category missing"
    intent = obj.get("intent")
    reply = obj.get("reply")
    answer = {
        "category": obj["category"].strip().upper(),
        "intent": intent.strip().lower() if isinstance(intent, str) else "",
        "conf_pct": conf_pct_from(category_logprobs(text, logprobs)),
        "reply_len": min(len(reply.strip()), 2000) if isinstance(reply, str) else 0,
    }
    return answer, None


# ---------------------------------------------------------------- ตัวชี้วัด (PROBLEM.md ข้อ 6)
def macro_f1_category(truth: list[str], pred: list[str | None]) -> float:
    """macro F1 ของหมวดในเฉลย · pred ที่เป็น None หรือนอก 11 หมวด = FN ของเฉลย ไม่เป็น FP ของหมวดใด
    คืนค่าที่ยังไม่ปัด (ปัด 3 ตำแหน่งตอนรายงาน)"""
    classes = sorted(set(truth))
    if not classes:
        return 0.0
    f1s = []
    for c in classes:
        tp = sum(1 for t, p in zip(truth, pred) if t == c and p == c)
        fp = sum(1 for t, p in zip(truth, pred) if p == c and t != c)
        fn = sum(1 for t, p in zip(truth, pred) if t == c and p != c)
        d = 2 * tp + fp + fn
        f1s.append(2 * tp / d if d else 0.0)
    return sum(f1s) / len(f1s)


def valid_category(c: str | None) -> str | None:
    return c if c in CATEGORIES else None


def metrics(rows: list[tuple[dict, dict | None]]) -> dict:
    """rows = [(truth, answer|None)] → ตัวชี้วัด 3 ค่า (ปัดตามโจทย์) + ค่าดิบ"""
    m = len(rows)
    truth_c = [t["category"] for t, _ in rows]
    pred_c = [valid_category(a["category"]) if a else None for _, a in rows]
    f1 = macro_f1_category(truth_c, pred_c)
    acc = sum(1 for t, a in rows if a and a.get("intent") == t["intent"]) / m * 100 if m else 0.0
    jv = sum(1 for _, a in rows if a is not None) / m * 100 if m else 0.0
    return {"M": m, "macro_f1_category": round(f1, 3), "acc_intent": round(acc, 1),
            "json_valid_pct": round(jv, 1), "macro_f1_category_raw": f1}


# ---------------------------------------------------------------- csv ที่เขียนทีละบรรทัด
class CsvLog:
    """เขียน CSV ทีละบรรทัดแล้ว flush ทันที (recorder/dashboard อ่านได้ระหว่างเทรน)"""

    def __init__(self, path: Path, cols: list[str]):
        self.path, self.cols = path, cols
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(path, "w", newline="", encoding="utf-8")
        self.w = csv.writer(self.f, lineterminator="\n")
        self.w.writerow(cols)
        self.f.flush()

    def write(self, row: dict) -> None:
        self.w.writerow([row[c] for c in self.cols])
        self.f.flush()
        os.fsync(self.f.fileno())

    def close(self) -> None:
        self.f.close()


def write_json(path: Path, obj, indent: int | None = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8")
    tmp.replace(path)


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--print-system-prompt", action="store_true")
    ap.add_argument("--seed", metavar="NONCE")
    a = ap.parse_args()
    if a.print_system_prompt:
        print(load_system_prompt())
    if a.seed:
        print(seed_from_nonce(a.seed))
