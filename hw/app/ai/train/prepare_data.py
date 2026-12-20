#!/usr/bin/env python3
"""prepare_data.py · ขั้น M1 (ช่วง setup): โหลด Dataset · แบ่ง train/validation ตาม SEED · เขียนไฟล์ผล

ไฟล์ผล (<out> = <hw>/results/train):
  split.json      {"train": [{"id", "sha256"}] × 8000, "val": [{"id", "sha256"}] × 800}
                  id = เลขแถว i (string) ของ split train · sha256 = ของ instruction UTF-8 หลังตัดช่องว่างหัวท้าย
  DATA-CARD.md    ที่มา · สัญญาอนุญาต · สูตรการแบ่ง · จำนวนแยกหมวด/เจตนา · ผลตรวจแถวที่ห้ามใช้
  prompt.md       system prompt และรูปแบบข้อความที่ส่งให้โมเดล
ไฟล์ระหว่างทาง (<work> = <hw>/work/train): train.jsonl · val.jsonl (ข้อความ · เฉลย · target)

สูตร (PROBLEM.md ข้อ 2):
  กองเทรน = [i | i mod 10 ∈ 0..7] · กอง validation = [i | i mod 10 = 8] · i mod 10 = 9 ห้ามใช้
  train = sorted(random.Random(SEED).sample(กองเทรน, 8000))
  val   = sorted(random.Random(SEED).sample(กอง validation, 800))

ใช้:
  python3 ai/train/prepare_data.py --nonce <NONCE>                 # โหลดจาก Hugging Face
  python3 ai/train/prepare_data.py --nonce <NONCE> --data rows.parquet
  python3 ai/train/prepare_data.py --smoke                         # ข้อมูลสังเคราะห์ชุดเล็ก ไม่ใช้เน็ต
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

SMOKE_N_TRAIN = 64
SMOKE_N_VAL = 16


# ---------------------------------------------------------------- โหลดข้อมูล
def _load_local(path: Path) -> list[dict]:
    suf = path.suffix.lower()
    if suf in (".jsonl", ".ndjson"):
        return C.read_jsonl(path)
    if suf == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        return data["rows"] if isinstance(data, dict) else data
    if suf == ".csv":
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    if suf == ".parquet":
        import datasets  # ต้องมี pyarrow
        return list(datasets.Dataset.from_parquet(str(path)))
    sys.exit(f"ไม่รู้จักชนิดไฟล์ {path}")


def _load_hf(revision: str | None) -> tuple[list[dict], dict]:
    import datasets
    ds = datasets.load_dataset(C.DATASET_NAME, split="train", revision=revision)
    meta = {"source": f"https://huggingface.co/datasets/{C.DATASET_NAME}", "revision": revision,
            "license": None}
    try:
        from huggingface_hub import HfApi
        info = HfApi().dataset_info(C.DATASET_NAME, revision=revision)
        meta["revision"] = info.sha
        card = info.card_data.to_dict() if info.card_data else {}
        meta["license"] = card.get("license")
    except Exception as e:  # ไม่มีเน็ตหรือ API เปลี่ยน · ไม่ทำให้การแบ่งข้อมูลพัง
        print(f"[warn] อ่าน metadata ของ Dataset ไม่ได้: {e}", file=sys.stderr)
    return [dict(r) for r in ds], meta


def make_smoke_rows(per_intent: int = 12) -> list[dict]:
    """ข้อมูลสังเคราะห์ชุดเล็ก เรียงตาม intent แบบไฟล์จริง (ไม่ใช่ข้อมูลจริง ใช้ทดสอบโค้ดเท่านั้น)"""
    rnd = random.Random(12345)
    openers = ["i need help to", "how can i", "can you help me", "i want to", "where do i",
               "help me", "i'd like to", "is it possible to", "what is the way to", "need assistance to",
               "could you tell me how to", "i try to"]
    rows = []
    for intent in sorted(C.INTENTS):
        cat = C.INTENT_TO_CATEGORY[intent]
        words = intent.replace("_", " ")
        for k in range(per_intent):
            op = openers[k % len(openers)]
            ins = f"{op} {words} for order {{{{Order Number}}}}" if k % 3 == 0 else f"{op} {words}"
            if k % 4 == 3:
                ins += "?"
            resp = (f"I'm here to help with your request about {words}. " * (1 + rnd.randint(0, 9))
                    + "Please let me know if there is anything else I can do.")
            rows.append({"flags": "B", "instruction": ins, "category": cat, "intent": intent,
                         "response": resp})
    return rows


def load_rows(args) -> tuple[list[dict], dict]:
    if args.data:
        p = Path(args.data)
        return _load_local(p), {"source": str(p), "revision": None, "license": args.license}
    if args.smoke:
        return make_smoke_rows(), {"source": "synthetic (prepare_data.make_smoke_rows)",
                                   "revision": None, "license": "n/a (synthetic smoke data)"}
    return _load_hf(args.revision)


# ---------------------------------------------------------------- แบ่งข้อมูล
def select_split(n_rows: int, seed: int, n_train: int, n_val: int) -> tuple[list[int], list[int]]:
    train_pool = [i for i in range(n_rows) if i % 10 <= 7]
    val_pool = [i for i in range(n_rows) if i % 10 == 8]
    if n_train > len(train_pool) or n_val > len(val_pool):
        sys.exit(f"ข้อมูลไม่พอ: กองเทรน {len(train_pool)} กอง validation {len(val_pool)}")
    train_ids = sorted(random.Random(seed).sample(train_pool, n_train))
    val_ids = sorted(random.Random(seed).sample(val_pool, n_val))
    assert all(i % 10 != 9 for i in train_ids + val_ids), "มีแถว i mod 10 = 9"
    assert all(i % 10 <= 7 for i in train_ids) and all(i % 10 == 8 for i in val_ids)
    assert not set(train_ids) & set(val_ids)
    return train_ids, val_ids


def _check_row(i: int, r: dict) -> None:
    for k in ("instruction", "category", "intent", "response"):
        if not isinstance(r.get(k), str):
            sys.exit(f"แถว {i} ไม่มีคอลัมน์ {k}")
    if r["intent"] not in C.INTENT_TO_CATEGORY or C.INTENT_TO_CATEGORY[r["intent"]] != r["category"]:
        sys.exit(f"แถว {i}: หมวด/เจตนาไม่อยู่ในรายการ ({r['category']}/{r['intent']})")


def _example(i: int, r: dict) -> dict:
    return {"id": str(i), "row": i, "text": C.user_content(r["instruction"]),
            "category": r["category"], "intent": r["intent"],
            "target": C.build_target(r["category"], r["intent"], r["response"]),
            "truth": C.truth_answer(r["category"], r["intent"], r["response"]),
            "response_len": len(r["response"])}


# ---------------------------------------------------------------- เอกสาร
def _count_table(train_rows: list[dict], val_rows: list[dict], all_rows: list[dict]) -> list[str]:
    ct = collections.Counter((r["category"], r["intent"]) for r in train_rows)
    cv = collections.Counter((r["category"], r["intent"]) for r in val_rows)
    ca = collections.Counter((r["category"], r["intent"]) for r in all_rows)
    lines = ["### จำนวนแยกตามหมวด", "",
             "| category | ทั้ง Dataset | train | validation |", "|---|---:|---:|---:|"]
    for c in C.CATEGORIES:
        lines.append(f"| `{c}` | {sum(v for (cc, _), v in ca.items() if cc == c):,} | "
                     f"{sum(v for (cc, _), v in ct.items() if cc == c):,} | "
                     f"{sum(v for (cc, _), v in cv.items() if cc == c):,} |")
    lines.append(f"| **รวม** | **{len(all_rows):,}** | **{len(train_rows):,}** | **{len(val_rows):,}** |")
    lines += ["", "### จำนวนแยกตามเจตนา", "",
              "| category | intent | train | validation |", "|---|---|---:|---:|"]
    for c, intents in C.CATEGORIES.items():
        for it in intents:
            lines.append(f"| `{c}` | `{it}` | {ct[(c, it)]:,} | {cv[(c, it)]:,} |")
    lines.append(f"| | **รวม** | **{len(train_rows):,}** | **{len(val_rows):,}** |")
    return lines


def write_data_card(path: Path, *, tag, seed, meta, n_rows, train_ids, val_ids, rows,
                    collisions, smoke) -> None:
    tr = [rows[i] for i in train_ids]
    va = [rows[i] for i in val_ids]
    rlen = [len(r["response"]) for r in tr]
    ilen = [len(r["instruction"].strip()) for r in tr]
    trunc = sum(1 for x in rlen if x > C.REPLY_MAX_CHARS)
    lic = meta.get("license") or "ตรวจในหน้า Dataset (อ่าน metadata ไม่ได้ตอนรัน)"
    L = [f"# DATA-CARD · SupportTriage · {tag}", ""]
    if smoke:
        L += ["> **โหมด smoke** · ข้อมูลสังเคราะห์ชุดเล็ก ใช้ทดสอบโค้ดเท่านั้น ไม่ใช่ผลจริง", ""]
    L += ["## ที่มา", "",
          "| เรื่อง | ค่า |", "|---|---|",
          f"| Dataset | [`{C.DATASET_NAME}`](https://huggingface.co/datasets/{C.DATASET_NAME}) split `train` |",
          f"| ที่โหลดจริง | `{meta.get('source')}` |",
          f"| revision (commit) | `{meta.get('revision') or '-'}` |",
          f"| สัญญาอนุญาต | `{lic}` (ตามหน้า Dataset บน Hugging Face) |",
          f"| จำนวนแถวทั้งหมด | {n_rows:,} (โจทย์กำหนด {C.DATASET_ROWS:,}) |",
          "| คอลัมน์ที่ใช้ | `instruction` (input) · `category` · `intent` · `response` (300 ตัวอักษรแรกเป็น `reply`) |",
          "| ตัวแทนค่า | ใช้ตามที่เป็น เช่น `{{Order Number}}` ไม่แทนค่า |", "",
          "## การแบ่งข้อมูล", "",
          f"- `SEED` = `int(sha256(NONCE)[:8], 16)` = **{seed}**",
          "- กองเทรน = แถว i (เริ่ม 0) ที่ i mod 10 = 0–7 · กอง validation = i mod 10 = 8 · **i mod 10 = 9 ห้ามใช้**",
          f"- train = `sorted(random.Random(SEED).sample(กองเทรน, {len(train_ids)}))`",
          f"- validation = `sorted(random.Random(SEED).sample(กอง validation, {len(val_ids)}))`",
          "- `split.json`: `id` = เลขแถว i เป็น string · `sha256` = sha256 ของ `instruction` UTF-8 หลังตัดช่องว่างหัวท้าย",
          "- ไม่ใช้แถวนอกรายการที่เลือกในการเทรน เลือก checkpoint หรือปรับ prompt", "",
          "| ชุด | จำนวน | ช่วงเลขแถว |", "|---|---:|---|",
          f"| train | {len(train_ids):,} | {train_ids[0]}–{train_ids[-1]} |",
          f"| validation | {len(val_ids):,} | {val_ids[0]}–{val_ids[-1]} |", "",
          "## ตรวจแถวที่ห้ามใช้", "",
          "- แถวใน train/validation ที่ i mod 10 = 9: **0** (assert ในสคริปต์)",
          f"- แถวใน train ที่ข้อความ (ตัดช่องว่างหัวท้าย) ตรงกับข้อความของแถว i mod 10 = 9: "
          f"**{collisions['train_exact']}** · แบบ normalize (ตัวพิมพ์เล็ก ยุบช่องว่าง): {collisions['train_norm']}",
          f"- แถวใน validation ที่ตรงแบบเดียวกัน: **{collisions['val_exact']}** · normalize: {collisions['val_norm']}",
          "- ข้อความซ้ำเหล่านี้มาจาก Dataset ที่มีประโยคซ้ำกันในหลายแถว (ไม่ได้ใช้แถวที่ห้าม) · "
          "การแบ่งต้องตรงสูตรจึงไม่ตัดออก · ชุดวัดผลลับไม่ซ้ำกับแถวที่ใช้เทรนตามที่โจทย์ระบุ", "",
          "## สถิติของชุดเทรน", "",
          f"- ความยาว `instruction`: เฉลี่ย {statistics.mean(ilen):.1f} · ต่ำสุด {min(ilen)} · สูงสุด {max(ilen)} ตัวอักษร",
          f"- ความยาว `response`: เฉลี่ย {statistics.mean(rlen):.1f} · ต่ำสุด {min(rlen)} · สูงสุด {max(rlen)} ตัวอักษร",
          f"- `response` ที่ยาวเกิน {C.REPLY_MAX_CHARS} จึงถูกตัด: {trunc:,} จาก {len(rlen):,} "
          f"({trunc / len(rlen) * 100:.1f}%)", ""]
    L += _count_table(tr, va, rows)
    L += ["", "## คำตอบเป้าหมาย", "",
          "JSON 1 บรรทัด ช่องเรียง `category` · `intent` · `reply` "
          "(`json.dumps(..., ensure_ascii=False)` · `reply` = `response[:300]`) · "
          "system prompt และรูปแบบข้อความอยู่ใน `prompt.md`", ""]
    path.write_text("\n".join(L), encoding="utf-8")


def write_prompt_md(path: Path, tag: str) -> None:
    sp = C.load_system_prompt()
    ex = C.build_target("REFUND", "get_refund", "I'm sorry to hear that ...")
    L = [f"# prompt.md · SupportTriage · {tag}", "",
         "ชุดเดียวที่ใช้ทั้งการเทรน · Baseline (`base` ไม่ใส่ adapter) · โมเดลที่เทรน (`triage`) · "
         "eval บน validation · ชุดวัดผลลับ · Serving benchmark (`loadgen`) · Dispatcher โหมด GPU", "",
         "ต้นฉบับอยู่ที่ `app/ai/train/system_prompt.txt` (อ่านด้วย `python3 app/ai/train/common.py --print-system-prompt`)", "",
         "## system prompt", "", "````text", sp, "````", "",
         "## ข้อความที่ส่งให้โมเดล", "",
         "```json",
         '{"model": "base | triage", "temperature": 0, "max_tokens": 256, "logprobs": true, "top_logprobs": 1,',
         ' "messages": [{"role": "system", "content": "<system prompt ด้านบน>"},',
         '              {"role": "user", "content": "<ข้อความของลูกค้า ตัดช่องว่างหัวท้าย>"}]}',
         "```", "",
         "- ข้อความของลูกค้าส่งตามที่เป็น ไม่แทนค่า `{{...}}` · ไม่มีข้อความอื่นต่อท้าย",
         "- ใช้ chat template ของ `Qwen/Qwen3-4B-Instruct-2507` (vLLM ใช้ template เดียวกับตอนเทรน)", "",
         "## คำตอบที่คาดหวัง (target ตอนเทรน)", "", "```json", ex, "```", "",
         "- `reply` ตอนเทรน = `response` ของ Dataset 300 ตัวอักษรแรก",
         "- loss คิดเฉพาะ token ของคำตอบ (รวม `<|im_end|>`) ไม่คิดที่ system/user", "",
         "## แปลงคำตอบเป็น `answer`", "",
         "1. `json.loads(raw.text.strip())` ต้องได้ object ที่มี `category` เป็น string · ไม่ได้ = `answer` เป็น `null`",
         "2. `category` = ตัดช่องว่างหัวท้าย + ตัวพิมพ์ใหญ่ (นอก 11 หมวดเก็บตามจริง) · `intent` = ตัดช่องว่าง + ตัวพิมพ์เล็ก",
         "3. `conf_pct` = ⌊exp(ผลรวม logprob ของ token ที่ประกอบเป็นค่า `category`) × 100⌋ · "
         "หา token จากตำแหน่งตัวอักษรของค่าใน `raw.text` ไม่รวมเครื่องหมายคำพูด",
         "4. `reply_len` = จำนวนตัวอักษรของ `reply` หลังตัดช่องว่างหัวท้าย (ไม่เกิน 2,000)", ""]
    path.write_text("\n".join(L), encoding="utf-8")


# ---------------------------------------------------------------- main
def run(args) -> dict:
    tag = C.resolve_tag(args.tag)
    nonce = C.resolve_nonce(args.nonce, args.smoke)
    C.check_tag_nonce(tag, nonce)
    seed = C.seed_from_nonce(nonce)
    out = Path(args.out) if args.out else C.default_out_dir(args.smoke)
    work = Path(args.work) if args.work else C.default_work_dir(args.smoke)
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)

    rows, meta = load_rows(args)
    n_rows = len(rows)
    if not args.smoke and n_rows != C.DATASET_ROWS and not args.allow_any_size:
        sys.exit(f"Dataset มี {n_rows} แถว ไม่ใช่ {C.DATASET_ROWS} (ใช้ --allow-any-size ถ้าตั้งใจ)")
    n_train = args.n_train or (SMOKE_N_TRAIN if args.smoke else C.N_TRAIN)
    n_val = args.n_val or (SMOKE_N_VAL if args.smoke else C.N_VAL)
    train_ids, val_ids = select_split(n_rows, seed, n_train, n_val)
    for i in train_ids + val_ids:
        _check_row(i, rows[i])

    # ข้อความที่ตรงกับแถวที่ห้ามใช้ (รายงานเท่านั้น)
    forb_exact = {rows[i]["instruction"].strip() for i in range(9, n_rows, 10)}
    forb_norm = {C.normalize_text(rows[i]["instruction"]) for i in range(9, n_rows, 10)}
    col = {f"{name}_{kind}": sum(1 for i in ids if (rows[i]["instruction"].strip() in forb_exact
                                                     if kind == "exact"
                                                     else C.normalize_text(rows[i]["instruction"]) in forb_norm))
           for name, ids in (("train", train_ids), ("val", val_ids)) for kind in ("exact", "norm")}

    split = {"train": [{"id": str(i), "sha256": C.sha256_text(rows[i]["instruction"])} for i in train_ids],
             "val": [{"id": str(i), "sha256": C.sha256_text(rows[i]["instruction"])} for i in val_ids]}
    C.write_json(out / "split.json", split, indent=1)

    for name, ids in (("train", train_ids), ("val", val_ids)):
        with open(work / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for i in ids:
                f.write(json.dumps(_example(i, rows[i]), ensure_ascii=False) + "\n")
    C.write_json(work / "data-meta.json", {"tag": tag, "seed": seed, "n_rows": n_rows, "smoke": args.smoke,
                                           "n_train": n_train, "n_val": n_val, **meta, "collisions": col})

    write_data_card(out / "DATA-CARD.md", tag=tag, seed=seed, meta=meta, n_rows=n_rows,
                    train_ids=train_ids, val_ids=val_ids, rows=rows, collisions=col, smoke=args.smoke)
    write_prompt_md(out / "prompt.md", tag)
    print(f"prepare_data: tag={tag} seed={seed} rows={n_rows} train={len(train_ids)} val={len(val_ids)} "
          f"collisions={col} → {out}")
    return {"tag": tag, "nonce": nonce, "seed": seed, "out": out, "work": work}


def add_args(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--nonce", help="NONCE 12 ตัว (หรือ env NONCE / ไฟล์ <hw>/NONCE)")
    ap.add_argument("--tag", help=f"ป้ายเครื่อง (ค่าเริ่มต้น env STUDENT_TAG หรือ {C.DEFAULT_TAG})")
    ap.add_argument("--smoke", action="store_true", help="ข้อมูลสังเคราะห์ชุดเล็ก · เขียนลง ai/train/.smoke/")
    ap.add_argument("--data", help="ไฟล์ Dataset ในเครื่อง (.jsonl .json .csv .parquet) แทนการโหลดจาก Hugging Face")
    ap.add_argument("--revision", help="revision ของ Dataset บน Hugging Face")
    ap.add_argument("--license", default=None, help="สัญญาอนุญาต (ใช้เมื่อโหลดจากไฟล์ในเครื่อง)")
    ap.add_argument("--n-train", type=int, default=0)
    ap.add_argument("--n-val", type=int, default=0)
    ap.add_argument("--allow-any-size", action="store_true")
    ap.add_argument("--out", help="โฟลเดอร์ไฟล์ผล (ค่าเริ่มต้น <hw>/results/train)")
    ap.add_argument("--work", help="โฟลเดอร์ไฟล์ระหว่างทาง (ค่าเริ่มต้น <hw>/work/train)")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_args(p)
    a = p.parse_args()
    if not a.smoke and (a.n_train or a.n_val):
        sys.exit("--n-train/--n-val ใช้ได้เฉพาะ --smoke (โจทย์กำหนด 8000/800)")
    run(a)
