#!/usr/bin/env python3
"""make_hidden.py · ชุดวัดผลลับ "สังเคราะห์" สำหรับซ้อมเท่านั้น (ไม่ใช่ข้อมูลของผู้สอน)

เขียน <out>/<id>.txt (ข้อความอังกฤษ 1 บรรทัด) + <out>/manifest.csv (id,sha256) และเฉลยสังเคราะห์ --truth (id,category,intent)
บางข้อความไม่มีคำสำคัญ (fake_vllm จะเดาเป็น ORDER) เพื่อให้คะแนนไม่เต็ม
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import random
from pathlib import Path

PHRASES = [
    ("REFUND", "get_refund", "I want my money back for order {n}"),
    ("REFUND", "check_refund_policy", "what is your refund policy for damaged items"),
    ("CANCEL", "check_cancellation_fee", "is there a cancellation fee if I cancel today"),
    ("PAYMENT", "payment_issue", "my card was declined when I tried to pay"),
    ("PAYMENT", "check_payment_methods", "which payment methods do you accept"),
    ("ACCOUNT", "recover_password", "I forgot the password of my account"),
    ("ACCOUNT", "create_account", "how do I sign up for a new profile"),
    ("ORDER", "track_order", "where is order {n} right now"),
    ("ORDER", "cancel_order", "please cancel order {n}"),
    ("INVOICE", "get_invoice", "can I get the invoice for my last purchase"),
    ("CONTACT", "contact_human_agent", "I need to talk with a human agent"),
    ("FEEDBACK", "complaint", "I want to file a complaint about the service"),
    ("DELIVERY", "delivery_period", "how long does delivery take to Japan"),
    ("SHIPPING", "change_shipping_address", "I need to change my shipping address"),
    ("SUBSCRIPTION", "newsletter_subscription", "unsubscribe me from the newsletter"),
    ("CONTACT", "contact_customer_service", "what are your opening hours"),            # ไม่มีคำสำคัญ → เดาผิด
    ("FEEDBACK", "review", "I'd like to leave a few words about my experience"),        # ไม่มีคำสำคัญ → เดาผิด
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--truth", required=True)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man, tru = [], []
    for k in range(a.n):
        cat, intent, txt = PHRASES[k % len(PHRASES)]
        text = txt.format(n=rnd.randint(10000, 99999)) + (" please" if k % 3 == 0 else "")
        iid = f"{rnd.getrandbits(32):08x}"
        b = text.encode("utf-8")
        (out / f"{iid}.txt").write_bytes(b)
        man.append((iid, hashlib.sha256(b).hexdigest()))
        tru.append((iid, cat, intent))
    with open(out / "manifest.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "sha256"])
        w.writerows(man)
    with open(a.truth, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "category", "intent"])
        w.writerows(tru)
    print(f"{a.n} ข้อความสังเคราะห์ → {out} · เฉลย → {a.truth}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
