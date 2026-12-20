#!/usr/bin/env python3
"""eval_hidden.py · วัดคุณภาพบนชุดวัดผลลับ (แทร็ก B · SupportTriage hw-6b-lraogo)

README_hw.md · การวัดคุณภาพบนชุดวัดผลลับ:
  - ส่งทุกรายการไปที่ http://127.0.0.1:8080 (NGINX ของแบบที่ 3) ตามลำดับ ORDER · 1 คำขอต่อ 1 รายการ
    · พร้อมกัน 4 คำขอ · ห้ามเรียก upstream ตรง · ห้ามส่งซ้ำ
  - 2 รอบ: --model baseline (vLLM ชื่อ base) → quality/baseline_predictions.jsonl
            --model trained  (vLLM ชื่อ triage) → quality/predictions.jsonl
  - prompt · temperature 0 · max_tokens 256 · logprobs true · top_logprobs 1 ชุดเดียวกับ val (common.py ของ B09)
  - ไม่สำเร็จ (HTTP ไม่ใช่ 200 · เกิน 60 วินาที · แปลงคำตอบไม่ได้) → error + answer = null · นับเป็นตอบผิด ไม่ส่งซ้ำ
  - ไฟล์เขียนต่อท้ายทีละบรรทัดขณะรัน · ถ้าไฟล์มีอยู่แล้วจะไม่ส่ง id ที่มีบรรทัดแล้วซ้ำ (รันต่อจากที่ค้างได้)
  - คัดลอก manifest.csv ไปที่ results/quality/manifest.csv (ไม่คัดลอกไฟล์ input)
ใช้: echo eval > ~/hw/PHASE
     python3 ai/eval/eval_hidden.py --model baseline && python3 ai/eval/eval_hidden.py --model trained
"""
from __future__ import annotations

import argparse
import http.client
import json
import shutil
import socket
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_DIR = HERE.parents[1]
sys.path.insert(0, str(APP_DIR / "ai" / "loadgen"))
sys.path.insert(0, str(APP_DIR / "ai" / "train"))

import common as C  # noqa: E402
import loadgen as L  # noqa: E402
import summarize as S  # noqa: E402

VLLM_NAME = {"baseline": "base", "trained": "triage"}
OUT_NAME = {"baseline": "baseline_predictions.jsonl", "trained": "predictions.jsonl"}


def call(tg: L.Target, text: str) -> dict:
    """1 คำขอแบบไม่สตรีม · ไม่ลองซ้ำ"""
    body = json.dumps({
        "model": tg.model,
        "messages": C.build_messages(tg.sys_prompt, text),
        "temperature": 0, "max_tokens": tg.max_tokens, "logprobs": True, "top_logprobs": 1,
    }, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if tg.api_key:
        headers["Authorization"] = f"Bearer {tg.api_key}"
    out = {"status": 0, "request_id": None, "x_upstream": None, "body": None, "error": None}
    t_send = time.time()
    conn = http.client.HTTPConnection(tg.host, tg.port, timeout=tg.timeout_s)
    try:
        conn.request("POST", tg.path, body=body, headers=headers)
        resp = conn.getresponse()
        out["status"] = resp.status
        out["request_id"] = resp.getheader("X-Request-Id")
        out["x_upstream"] = resp.getheader("X-Upstream")
        data = resp.read()
        if time.time() - t_send > tg.timeout_s:
            out["error"] = "timeout"
            out["status"] = 0
        elif resp.status != 200:
            out["error"] = f"http_{resp.status}"
        else:
            out["body"] = json.loads(data)
    except (socket.timeout, TimeoutError):
        out["error"] = "timeout"
        out["status"] = 0
    except ValueError as e:
        out["error"] = f"bad_json_body: {e}"
    except (OSError, http.client.HTTPException) as e:
        out["error"] = f"connect_error: {type(e).__name__}"
        out["status"] = 0
    finally:
        conn.close()
    out["t_send"], out["t_recv"] = t_send, time.time()
    return out


def to_prediction(tag: str, model: str, item_id: str, r: dict) -> dict:
    raw, answer, err = None, None, r["error"]
    if r["body"] is not None:
        try:
            ch = r["body"]["choices"][0]
            text = ch["message"]["content"] or ""
            lps = [{"token": x["token"], "logprob": x["logprob"]}
                   for x in ((ch.get("logprobs") or {}).get("content") or [])]
            raw = {"text": text, "logprobs": C.category_logprobs(text, lps),
                   "completion_tokens": (r["body"].get("usage") or {}).get("completion_tokens")}
            answer, perr = C.parse_answer(text, lps)
            err = err or perr
        except (KeyError, IndexError, TypeError) as e:
            err = f"bad_response: {type(e).__name__}"
    return {"tag": tag, "id": item_id, "model": model, "request_id": r["request_id"],
            "x_upstream": r["x_upstream"], "t_send": S.iso_ms(r["t_send"]), "t_recv": S.iso_ms(r["t_recv"]),
            "status": r["status"], "raw": raw, "answer": None if err else answer, "error": err}


def main() -> int:
    res = C.HW_ROOT / "results"
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True, choices=["baseline", "trained"])
    ap.add_argument("--vllm-name", default=None, help="ชื่อโมเดลใน vLLM (ค่าเริ่มต้น base / triage)")
    ap.add_argument("--url", default=L.DEFAULT_URL)
    ap.add_argument("--hidden-dir", default=str(C.HW_ROOT / "hidden_eval"))
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--nonce", default=None)
    ap.add_argument("--tag", default=C.DEFAULT_TAG)
    ap.add_argument("--api-key", default=None)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout-s", type=float, default=60.0)
    ap.add_argument("--out-dir", default=str(res / "quality"))
    ap.add_argument("--progress", default=None, help="ไฟล์ JSON ความคืบหน้าสำหรับ dashboard (ค่าเริ่มต้น <out-dir>/eval_progress.json)")
    a = ap.parse_args()

    hidden = Path(a.hidden_dir)
    manifest = Path(a.manifest) if a.manifest else hidden / "manifest.csv"
    order, texts = L.load_items(hidden, manifest, L.resolve_nonce(a.nonce))
    out_dir = Path(a.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not (out_dir / "manifest.csv").exists():
        shutil.copyfile(manifest, out_dir / "manifest.csv")
    out = out_dir / OUT_NAME[a.model]
    done = {json.loads(x)["id"] for x in out.read_text().splitlines() if x.strip()} if out.exists() else set()
    todo = [i for i in order if i not in done]
    tg = L.Target(a.url, L.resolve_api_key(a.api_key), a.vllm_name or VLLM_NAME[a.model],
                  C.load_system_prompt(), C.MAX_TOKENS, a.timeout_s)
    prog_path = Path(a.progress) if a.progress else out_dir / "eval_progress.json"
    lock = threading.Lock()
    st = {"model": a.model, "total": len(order), "done": len(done), "errors": 0, "per_upstream": {}}
    print(f"[eval] {a.model} ({tg.model}) · {len(order)} รายการ · ทำแล้ว {len(done)} · เหลือ {len(todo)} → {out}")

    f = open(out, "a", encoding="utf-8")

    def work(item_id: str):
        p = to_prediction(a.tag, a.model, item_id, call(tg, texts[item_id]))
        with lock:
            f.write(json.dumps(p, ensure_ascii=False) + "\n"); f.flush()
            st["done"] += 1
            st["errors"] += 1 if p["error"] else 0
            up = (p["x_upstream"] or "none").split(",")[-1].strip()
            st["per_upstream"][up] = st["per_upstream"].get(up, 0) + 1
            tmp = prog_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(st)); tmp.replace(prog_path)

    try:
        # ส่งตามลำดับ ORDER · pool 4 เธรดหยิบงานตามลำดับที่ submit
        with ThreadPoolExecutor(max_workers=a.concurrency) as ex:
            list(ex.map(work, todo))
    finally:
        f.close()
    rows = [json.loads(x) for x in out.read_text().splitlines() if x.strip()]
    ids = [r["id"] for r in rows]
    dup = len(ids) - len(set(ids))
    missing = set(order) - set(ids)
    print(f"[eval] เสร็จ · {len(rows)} บรรทัด · error {sum(1 for r in rows if r['error'])} · ซ้ำ {dup} · ขาด {len(missing)}")
    return 0 if not dup and not missing else 1


if __name__ == "__main__":
    sys.exit(main())
