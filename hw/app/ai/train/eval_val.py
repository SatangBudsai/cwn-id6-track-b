#!/usr/bin/env python3
"""eval_val.py · ขั้น M3 (ช่วง eval): วัด validation 800 แถว ทั้ง Baseline (base) และโมเดลที่เทรน (triage)

ส่งผ่าน NGINX (ค่าเริ่มต้น http://127.0.0.1:8080) ด้วย system prompt ชุดเดียวกับตอนเทรน
· temperature 0 · max_tokens 256 · logprobs true · top_logprobs 1 · 1 คำขอต่อ 1 แถว · ไม่ส่งซ้ำ
· ส่งพร้อมกัน 4 คำขอ · บันทึก X-Request-Id / X-Upstream ตามที่ได้รับ

ไฟล์ผล (<out> = <hw>/results/train):
  val_predictions.jsonl   schema ของ predictions.jsonl + ช่อง truth · model = baseline | trained
  val_metrics.json        macro_f1_category · acc_intent · json_valid_pct ของแต่ละโมเดล (ใช้เขียน COMPARE.md)

ใช้แค่ไลบรารีมาตรฐาน:
  python3 ai/train/eval_val.py --nonce <NONCE>                         # ทั้ง 2 โมเดล
  python3 ai/train/eval_val.py --recompute                             # คำนวณซ้ำจากไฟล์ (ตรวจ M4a)
  python3 ai/train/eval_val.py --smoke --base-url http://127.0.0.1:PORT # ทดสอบกับ fake_vllm
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

MODELS = {"base": "baseline", "triage": "trained"}   # ชื่อใน vLLM → ค่าในช่อง model


def api_key(cli: str | None) -> str | None:
    if cli:
        return cli
    if os.environ.get("AI_API_KEY"):
        return os.environ["AI_API_KEY"]
    f = C.APP_DIR / "ai" / "serve" / ".secrets" / "api_key"
    return f.read_text().strip() if f.is_file() else None


def call(base_url: str, key: str | None, model: str, system_prompt: str, text: str, timeout: float) -> dict:
    body = {"model": model, "stream": False, "temperature": 0, "max_tokens": C.MAX_TOKENS,
            "logprobs": True, "top_logprobs": 1, "messages": C.build_messages(system_prompt, text)}
    req = urllib.request.Request(base_url.rstrip("/") + "/v1/chat/completions",
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Attempt": "1"})
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    r = {"t_send": C.utc_now_iso(), "status": 0, "request_id": None, "x_upstream": None,
         "body": None, "error": None}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            r["status"] = resp.status
            r["request_id"] = resp.headers.get("X-Request-Id")
            r["x_upstream"] = resp.headers.get("X-Upstream")
            r["body"] = resp.read()
    except urllib.error.HTTPError as e:
        r["status"] = e.code
        r["request_id"] = e.headers.get("X-Request-Id")
        r["x_upstream"] = e.headers.get("X-Upstream")
        r["error"] = f"http {e.code}"
    except (TimeoutError, OSError) as e:   # รวม socket.timeout และเชื่อมต่อไม่ได้
        r["error"] = "timeout" if "timed out" in str(e).lower() or isinstance(e, TimeoutError) \
            else f"connect: {e}"
    r["t_recv"] = C.utc_now_iso()
    return r


def to_line(tag: str, row: dict, model: str, r: dict) -> dict:
    raw = {"text": "", "logprobs": [], "completion_tokens": 0}
    answer, error = None, r["error"]
    if r["status"] == 200 and r["body"] is not None:
        try:
            resp = json.loads(r["body"])
            ch = resp["choices"][0]
            raw["text"] = ch["message"]["content"] or ""
            full_lp = [{"token": x["token"], "logprob": x["logprob"]}
                       for x in ((ch.get("logprobs") or {}).get("content") or [])]
            raw["logprobs"] = C.category_logprobs(raw["text"], full_lp)
            raw["completion_tokens"] = int((resp.get("usage") or {}).get("completion_tokens") or 0)
            answer, error = C.parse_answer(raw["text"], full_lp)
        except (ValueError, KeyError, IndexError, TypeError) as e:
            error = f"bad_response: {e}"
    elif error is None:
        error = f"http {r['status']}"
    return {"tag": tag, "id": row["id"], "model": MODELS[model], "request_id": r["request_id"],
            "x_upstream": r["x_upstream"], "t_send": r["t_send"], "t_recv": r["t_recv"],
            "status": r["status"], "raw": raw, "answer": answer, "truth": row["truth"], "error": error}


def answer_from_raw(raw: dict) -> dict | None:
    """คำนวณ answer ซ้ำจาก raw (conf_pct จาก raw.logprobs ซึ่งเป็น token ของค่า category)"""
    ans, _ = C.parse_answer(raw.get("text") or "", None)
    if ans is not None:
        lp = raw.get("logprobs") or []
        ans["conf_pct"] = (max(0, min(100, math.floor(math.exp(sum(x["logprob"] for x in lp)) * 100)))
                           if lp else 0)
    return ans


def summarize(lines: list[dict]) -> dict:
    res = {}
    for model in ("baseline", "trained"):
        rows = [(ln["truth"], ln["answer"]) for ln in lines if ln["model"] == model]
        if rows:
            m = C.metrics(rows)
            m["errors"] = sum(1 for ln in lines if ln["model"] == model and ln["error"])
            res[model] = m
    if "baseline" in res and "trained" in res:
        res["delta_macro_f1"] = round(res["trained"]["macro_f1_category_raw"]
                                      - res["baseline"]["macro_f1_category_raw"], 3)
    return res


def print_table(res: dict) -> None:
    print("| model | M | macro_f1_category | acc_intent | json_valid_pct | errors |")
    print("|---|---:|---:|---:|---:|---:|")
    for model in ("baseline", "trained"):
        if model in res:
            m = res[model]
            print(f"| {model} | {m['M']} | {m['macro_f1_category']:.3f} | {m['acc_intent']:.1f} | "
                  f"{m['json_valid_pct']:.1f} | {m['errors']} |")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nonce")
    ap.add_argument("--tag")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--work")
    ap.add_argument("--base-url", default=os.environ.get("EVAL_BASE_URL", "http://127.0.0.1:8080"))
    ap.add_argument("--api-key")
    ap.add_argument("--models", default="base,triage")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--limit", type=int, default=0, help="วัดแค่ N แถวแรก (ทดสอบเท่านั้น)")
    ap.add_argument("--recompute", action="store_true", help="ไม่ยิง · คำนวณซ้ำจาก val_predictions.jsonl")
    a = ap.parse_args(argv)
    tag = C.resolve_tag(a.tag)
    out = Path(a.out) if a.out else C.default_out_dir(a.smoke)
    work = Path(a.work) if a.work else C.default_work_dir(a.smoke)
    pred_path = out / "val_predictions.jsonl"

    if a.recompute:
        lines = C.read_jsonl(pred_path)
        bad = [ln["id"] for ln in lines if answer_from_raw(ln["raw"]) != ln["answer"]]
        bad_tag = [ln["id"] for ln in lines if ln["tag"] != tag]
        res = summarize(lines)
        print_table(res)
        print(f"answer ไม่ตรงกับ raw: {len(bad)} · tag ผิด: {len(bad_tag)}")
        return 1 if bad or bad_tag else 0

    nonce = C.resolve_nonce(a.nonce, a.smoke)
    split = json.loads((out / "split.json").read_text())
    rows = C.read_jsonl(work / "val.jsonl")
    if [(r["id"], C.sha256_text(r["text"])) for r in rows] != [(e["id"], e["sha256"]) for e in split["val"]]:
        sys.exit("val.jsonl ไม่ตรงกับ split.json · รัน prepare_data.py ใหม่")
    if a.limit:
        if not a.smoke:
            sys.exit("--limit ใช้ได้เฉพาะ --smoke (ต้องวัดครบ 800 แถว)")
        rows = rows[:a.limit]
    sp = C.load_system_prompt()
    key = api_key(a.api_key)
    print(f"eval_val: tag={tag} seed={C.seed_from_nonce(nonce)} rows={len(rows)} url={a.base_url} "
          f"key={'set' if key else 'none'}", flush=True)

    lines: list[dict] = []
    lock = threading.Lock()
    for model in [m.strip() for m in a.models.split(",") if m.strip()]:
        if model not in MODELS:
            sys.exit(f"ไม่รู้จักโมเดล {model} (ใช้ base หรือ triage)")
        t0 = time.monotonic()
        done = [0]

        def job(row, model=model):
            ln = to_line(tag, row, model, call(a.base_url, key, model, sp, row["text"], a.timeout))
            with lock:
                done[0] += 1
                if done[0] % 100 == 0:
                    print(f"  {model}: {done[0]}/{len(rows)}", flush=True)
            return ln

        with ThreadPoolExecutor(max_workers=a.concurrency) as ex:
            res_m = list(ex.map(job, rows))
        lines += res_m
        errs = sum(1 for ln in res_m if ln["error"])
        print(f"  {model}: เสร็จ {len(res_m)} แถว · error {errs} · {time.monotonic() - t0:.0f}s", flush=True)

    out.mkdir(parents=True, exist_ok=True)
    with open(pred_path, "w", encoding="utf-8") as f:
        for ln in lines:
            f.write(json.dumps(ln, ensure_ascii=False) + "\n")
    res = summarize(lines)
    C.write_json(out / "val_metrics.json", {"tag": tag, "n_val": len(rows), "base_url": a.base_url,
                                            "finished_utc": C.utc_now_iso(), **res})
    print_table(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
