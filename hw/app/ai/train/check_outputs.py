#!/usr/bin/env python3
"""check_outputs.py · ตรวจไฟล์ผลของ B09 ว่าครบและตรง schema ทุกช่อง · ทุกบรรทัดมี tag ที่ถูก

  python3 ai/train/check_outputs.py --smoke                 # ตรวจ ai/train/.smoke/results/train
  python3 ai/train/check_outputs.py --nonce <NONCE>         # ตรวจ <hw>/results/train (ชุดจริง 8000/800)
ตรวจเพิ่ม: split.json คำนวณซ้ำจาก SEED ได้ตรง · sha256 ใน model-card ตรงไฟล์ · answer คำนวณซ้ำจาก raw
· สูตร macro F1 ผ่านตัวอย่างคำนวณด้วยมือในโจทย์ (0.656)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import prepare_data  # noqa: E402

TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX32 = re.compile(r"^[0-9a-f]{32}$")

errors: list[str] = []
passed: list[str] = []


def check(cond: bool, msg: str) -> bool:
    (passed if cond else errors).append(msg)
    return cond


def is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def read_csv(path: Path) -> tuple[list[str], list[dict]]:
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.reader(f)
        header = next(r)
        return header, [dict(zip(header, row)) | {"_n": len(row)} for row in r]


def check_metric_formula() -> None:
    truth = ["ORDER", "ORDER", "REFUND", "REFUND", "PAYMENT", "PAYMENT"]
    pred = ["ORDER", "REFUND", "REFUND", "REFUND", "PAYMENT", "ORDER"]
    check(round(C.macro_f1_category(truth, pred), 3) == 0.656, "สูตร macro F1 = 0.656 ตามตัวอย่างในโจทย์")
    check(round(C.macro_f1_category(["ORDER", "REFUND"], [None, "BILLING"]), 3) == 0.0,
          "answer null / หมวดนอกรายการ นับเป็น FN ไม่เป็น FP")
    lp = [{"token": '{"', "logprob": -0.1}, {"token": "category", "logprob": 0}, {"token": '":', "logprob": 0},
          {"token": ' "', "logprob": 0}, {"token": "REF", "logprob": -0.05}, {"token": "UND", "logprob": -0.04},
          {"token": '",', "logprob": -0.3}]
    text = '{"category": "REFUND", "intent": "get_refund", "reply": " ok "}'
    ans, err = C.parse_answer(text, lp)
    check(err is None and ans == {"category": "REFUND", "intent": "get_refund",
                                  "conf_pct": math.floor(math.exp(-0.09) * 100), "reply_len": 2},
          "parse_answer: conf_pct จาก token ของค่า category เท่านั้น · reply_len ตัดช่องว่าง")
    check(C.parse_answer("not json", lp)[0] is None, "parse_answer: JSON เสีย → answer null")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--nonce")
    ap.add_argument("--tag")
    ap.add_argument("--out")
    ap.add_argument("--work")
    ap.add_argument("--require-val-predictions", action="store_true")
    a = ap.parse_args(argv)
    tag = C.resolve_tag(a.tag)
    nonce = C.resolve_nonce(a.nonce, a.smoke)
    seed = C.seed_from_nonce(nonce)
    out = Path(a.out) if a.out else C.default_out_dir(a.smoke)
    work = Path(a.work) if a.work else C.default_work_dir(a.smoke)
    print(f"check_outputs: {out} · tag {tag} · seed {seed}")
    check_metric_formula()

    req = ["split.json", "train-config.json", "train-log.csv", "val-log.csv", "model-card.json",
           "curves.png", "DATA-CARD.md", "prompt.md"]
    for name in req:
        check((out / name).is_file() and (out / name).stat().st_size > 0, f"มีไฟล์ {name}")
    if errors:
        return report()

    # ---- train-config.json
    cfg = json.loads((out / "train-config.json").read_text())
    n_train = cfg.get("train_rows") if a.smoke else C.N_TRAIN
    n_val = cfg.get("val_rows") if a.smoke else C.N_VAL
    for k, typ in (("tag", str), ("base_model", str), ("method", str), ("seed", int), ("epochs", int),
                   ("batch_size", int), ("learning_rate", float), ("lora_rank", int), ("gpus", int),
                   ("selected_checkpoint", str)):
        v = cfg.get(k)
        check(isinstance(v, typ) and not isinstance(v, bool) or (typ is float and is_num(v)),
              f"train-config.{k} เป็น {typ.__name__}")
    check(cfg.get("tag") == tag, "train-config.tag ถูก")
    check(cfg.get("seed") == seed, "train-config.seed = int(sha256(NONCE)[:8], 16)")
    check(cfg.get("method") in ("finetune", "lora", "qlora"), "train-config.method อยู่ในชุดที่กำหนด")
    check(cfg.get("gpus") in (1, 2), "train-config.gpus เป็น 1 หรือ 2")
    check("warmup_steps" in cfg and "warmup_ratio" not in cfg, "ใช้ warmup_steps ไม่ใช้ warmup_ratio")
    if not a.smoke:
        check(cfg.get("base_model") == C.BASE_MODEL, f"base_model = {C.BASE_MODEL}")

    # ---- split.json
    sp = json.loads((out / "split.json").read_text())
    check(set(sp) >= {"train", "val"}, "split.json มี train และ val")
    for name, n in (("train", n_train), ("val", n_val)):
        items = sp.get(name, [])
        check(len(items) == n, f"split.{name} มี {n} รายการ")
        check(all(isinstance(e.get("id"), str) and e["id"].isdigit() and isinstance(e.get("sha256"), str)
                  and HEX64.match(e["sha256"]) and set(e) == {"id", "sha256"} for e in items),
              f"split.{name} ทุกรายการมี id (string) และ sha256 (64 hex)")
        check(all(int(e["id"]) % 10 != 9 for e in items), f"split.{name} ไม่มีแถว i mod 10 = 9")
    meta_p = work / "data-meta.json"
    if meta_p.is_file():
        meta = json.loads(meta_p.read_text())
        tr, va = prepare_data.select_split(meta["n_rows"], seed, n_train, n_val)
        check([int(e["id"]) for e in sp["train"]] == tr and [int(e["id"]) for e in sp["val"]] == va,
              "split.json คำนวณซ้ำจาก SEED ได้ตรง (sorted(random.Random(SEED).sample(...)))")
        rows = {r["id"]: r for r in C.read_jsonl(work / "train.jsonl") + C.read_jsonl(work / "val.jsonl")}
        check(all(C.sha256_text(rows[e["id"]]["text"]) == e["sha256"] for e in sp["train"] + sp["val"]),
              "sha256 ใน split.json ตรงกับข้อความ")

    # ---- train-log.csv
    h, rows = read_csv(out / "train-log.csv")
    check(h == C.TRAIN_LOG_COLS, "train-log.csv header = tag,ts_utc,step,epoch,train_loss,lr,gpu_mem_mb")
    check(len(rows) > 0, "train-log.csv มีอย่างน้อย 1 บรรทัด")
    check(all(r["_n"] == len(h) for r in rows), "train-log.csv ทุกบรรทัดมี 7 ช่อง")
    check(all(r["tag"] == tag for r in rows), "train-log.csv ทุกบรรทัด tag ถูก")
    check(all(TS_RE.match(r["ts_utc"]) for r in rows), "train-log.csv ts_utc เป็น ISO 8601 UTC มิลลิวินาที")
    check([int(r["step"]) for r in rows] == list(range(1, len(rows) + 1)),
          "train-log.csv 1 บรรทัดต่อ 1 optimizer step (step 1..N ต่อเนื่อง)")
    ep = [float(r["epoch"]) for r in rows]
    check(all(x > 0 for x in ep) and ep == sorted(ep), "train-log.csv epoch เพิ่มขึ้น")
    check(all(math.isfinite(float(r["train_loss"])) and float(r["train_loss"]) >= 0 for r in rows),
          "train-log.csv train_loss เป็นตัวเลข")
    check(all(float(r["lr"]) >= 0 for r in rows), "train-log.csv lr เป็นตัวเลข")
    check(all(r["gpu_mem_mb"].isdigit() for r in rows), "train-log.csv gpu_mem_mb เป็นจำนวนเต็ม ≥ 0")
    check([r["ts_utc"] for r in rows] == sorted(r["ts_utc"] for r in rows), "train-log.csv เวลาเรียง")
    steps_seen = {int(r["step"]) for r in rows}

    # ---- val-log.csv
    h, vrows = read_csv(out / "val-log.csv")
    check(h == C.VAL_LOG_COLS, "val-log.csv header = tag,ts_utc,epoch,step,val_loss,val_metric")
    check(len(vrows) > 0, "val-log.csv มีอย่างน้อย 1 บรรทัด")
    check(all(r["_n"] == len(h) for r in vrows), "val-log.csv ทุกบรรทัดมี 6 ช่อง")
    check(all(r["tag"] == tag for r in vrows), "val-log.csv ทุกบรรทัด tag ถูก")
    check(all(TS_RE.match(r["ts_utc"]) for r in vrows), "val-log.csv ts_utc เป็น ISO 8601 UTC มิลลิวินาที")
    check(all(int(r["step"]) in steps_seen for r in vrows), "val-log.csv step อยู่ใน train-log.csv")
    whole = [float(r["epoch"]) for r in vrows if float(r["epoch"]).is_integer()]
    check(whole == list(range(1, len(whole) + 1)), "val-log.csv 1 บรรทัดต่อ 1 epoch ที่ครบ (1..E)")
    check(all(0 <= float(r["val_metric"]) <= 1 and math.isfinite(float(r["val_loss"])) for r in vrows),
          "val-log.csv val_loss เป็นตัวเลข · val_metric อยู่ใน 0–1")

    # ---- model-card.json
    card = json.loads((out / "model-card.json").read_text())
    check(card.get("tag") == tag, "model-card.tag ถูก")
    check(card.get("base_model") == cfg.get("base_model"), "model-card.base_model ตรงกับ train-config")
    check(isinstance(card.get("train_seconds"), int) and card["train_seconds"] > 0, "model-card.train_seconds")
    check(is_num(card.get("best_epoch")) and any(float(r["epoch"]) == card["best_epoch"] for r in vrows),
          "model-card.best_epoch อยู่ใน val-log.csv")
    files = card.get("files")
    check(isinstance(files, list) and len(files) >= 1, "model-card.files มีอย่างน้อย 1 asset")
    for f in files or []:
        p = out / "weights" / str(f.get("name"))
        ok = (set(f) == {"name", "sha256", "bytes"} and p.is_file() and f["bytes"] == p.stat().st_size
              and f["sha256"] == C.sha256_file(p))
        check(ok, f"model-card.files {f.get('name')}: name · sha256 · bytes ตรงไฟล์จริง")
    check(card.get("train_seconds", 0) <= 55 * 60 or a.smoke, "train_seconds ไม่เกิน 55 นาที")
    sel = cfg.get("selected_checkpoint", "")
    check((out / "weights" / "adapter" / "adapter_config.json").is_file(), "มี weights/adapter/adapter_config.json")
    check(sel.startswith(("epoch-", "step-")), "selected_checkpoint เป็น epoch-N หรือ step-N")

    # ---- curves.png · prompt.md · DATA-CARD.md
    check((out / "curves.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "curves.png เป็น PNG")
    pm = (out / "prompt.md").read_text(encoding="utf-8")
    check(all(c in pm for c in C.CATEGORIES) and all(i in pm for i in C.INTENTS),
          "prompt.md มีครบ 11 หมวดและ 27 เจตนา")
    check(C.load_system_prompt() in pm, "prompt.md มี system prompt ฉบับเดียวกับ system_prompt.txt")
    dc = (out / "DATA-CARD.md").read_text(encoding="utf-8")
    check(f"**{n_train:,}**" in dc and f"**{n_val:,}**" in dc and str(seed) in dc,
          "DATA-CARD.md มีจำนวนรวม train/validation และ SEED")

    # ---- val_predictions.jsonl (ถ้ามี)
    vp = out / "val_predictions.jsonl"
    if vp.is_file() or a.require_val_predictions:
        check(vp.is_file(), "มี val_predictions.jsonl")
        import eval_val
        lines = C.read_jsonl(vp) if vp.is_file() else []
        keys = {"tag", "id", "model", "request_id", "x_upstream", "t_send", "t_recv", "status", "raw",
                "answer", "truth", "error"}
        check(all(set(ln) == keys for ln in lines), "val_predictions ทุกบรรทัดมีช่องครบตาม schema")
        check(all(ln["tag"] == tag for ln in lines), "val_predictions ทุกบรรทัด tag ถูก")
        check(all(ln["model"] in ("baseline", "trained") for ln in lines), "val_predictions model ถูก")
        check(all(TS_RE.match(ln["t_send"]) and TS_RE.match(ln["t_recv"]) for ln in lines),
              "val_predictions t_send/t_recv เป็น ISO 8601 มิลลิวินาที")
        check(all(isinstance(ln["status"], int) for ln in lines), "val_predictions status เป็นจำนวนเต็ม")
        check(all(ln["request_id"] is None or HEX32.match(ln["request_id"]) for ln in lines),
              "val_predictions request_id เป็น 32 hex (หรือ null เมื่อไม่ผ่าน NGINX)")
        check(all(isinstance(ln["raw"], dict) and set(ln["raw"]) == {"text", "logprobs", "completion_tokens"}
                  for ln in lines), "val_predictions raw มี text · logprobs · completion_tokens")
        check(all(ln["error"] or ln["raw"]["logprobs"] for ln in lines if ln["answer"] is not None),
              "val_predictions มี logprobs ทุกบรรทัดที่ไม่ใช่ error")
        check(all(ln["answer"] is None or set(ln["answer"]) == {"category", "intent", "conf_pct", "reply_len"}
                  for ln in lines), "val_predictions answer ตรง schema หรือ null")
        check(all(ln["answer"] == eval_val.answer_from_raw(ln["raw"]) for ln in lines),
              "val_predictions answer คำนวณซ้ำจาก raw ได้ตรง")
        val_ids = [e["id"] for e in sp["val"]]
        for model in ("baseline", "trained"):
            ids = [ln["id"] for ln in lines if ln["model"] == model]
            if ids:
                want = val_ids if not a.smoke else val_ids[:len(ids)]
                check(sorted(ids, key=int) == sorted(want, key=int) and len(set(ids)) == len(ids),
                      f"val_predictions {model}: 1 บรรทัดต่อ 1 id ไม่ซ้ำ")
    return report()


def report() -> int:
    for m in passed:
        print(f"  PASS  {m}")
    for m in errors:
        print(f"  FAIL  {m}")
    print(f"สรุป: PASS {len(passed)} · FAIL {len(errors)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
