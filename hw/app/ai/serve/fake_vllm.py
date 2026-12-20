#!/usr/bin/env python3
"""fake_vllm.py · เซิร์ฟเวอร์จำลอง vLLM (OpenAI API) สำหรับทดสอบ cluster.sh และ NGINX โดยไม่ใช้ GPU

ตอบตาม contract ใน DESIGN.md ข้อ 5 ทุกอย่างที่ Dispatcher / eval / loadgen ใช้:
  GET  /health · GET /v1/models (มี base และ triage)
  POST /v1/chat/completions · stream true/false · stream_options.include_usage
       logprobs + top_logprobs ต่อ token · max_tokens (ตัดแล้ว finish_reason = length)
       ชื่อโมเดลที่ไม่รู้จัก → 404 แบบ vLLM · JSON เสีย → 400
คำตอบ (raw.text) = {"category": "...", "intent": "...", "reply": "..."}
  - ข้อความขึ้นต้น [[CAT:conf:len]] → ใช้ค่านั้น (conf_pct คิดจาก logprob ได้ค่านั้นพอดี)
  - ไม่มีส่วนนำ → เดาหมวดจากคำสำคัญ (triage มั่นใจกว่า base)
  - FAKE_VLLM_BASE_MISS=DELIVERY,SHIPPING (ซ้อมเท่านั้น · ค่าเริ่มว่าง) → base ไม่รู้จักคำสำคัญของหมวดเหล่านี้
    เพื่อจำลองว่า trained ดีกว่า baseline (ทางผ่านของ K9 · ไม่มีผลกับ triage)
จำลอง --max-num-seqs ด้วย semaphore (คำขอเกินจำนวนจะรอคิวแบบ vLLM)
ใช้แค่ไลบรารีมาตรฐาน: python3 fake_vllm.py --port 8001 --gpu 0 --max-num-seqs 256
"""
import argparse
import json
import math
import os
import re
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CATEGORIES = {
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
# (คำสำคัญ, หมวด, เจตนา) เรียงจากเฉพาะเจาะจงไปกว้าง
KEYWORDS = [
    ("cancellation fee", "CANCEL", "check_cancellation_fee"), ("early termination", "CANCEL", "check_cancellation_fee"),
    ("newsletter", "SUBSCRIPTION", "newsletter_subscription"), ("subscri", "SUBSCRIPTION", "newsletter_subscription"),
    ("refund policy", "REFUND", "check_refund_policy"), ("track", "ORDER", "track_order"),
    ("refund", "REFUND", "get_refund"), ("money back", "REFUND", "get_refund"), ("reimburse", "REFUND", "get_refund"),
    ("invoice", "INVOICE", "get_invoice"), ("bill", "INVOICE", "check_invoice"),
    ("payment method", "PAYMENT", "check_payment_methods"), ("pay", "PAYMENT", "payment_issue"),
    ("card", "PAYMENT", "payment_issue"),
    ("shipping address", "SHIPPING", "change_shipping_address"), ("address", "SHIPPING", "set_up_shipping_address"),
    ("deliver", "DELIVERY", "delivery_period"), ("shipping", "DELIVERY", "delivery_options"),
    ("password", "ACCOUNT", "recover_password"), ("account", "ACCOUNT", "edit_account"),
    ("sign up", "ACCOUNT", "create_account"), ("register", "ACCOUNT", "registration_problems"),
    ("human", "CONTACT", "contact_human_agent"), ("agent", "CONTACT", "contact_human_agent"),
    ("someone", "CONTACT", "contact_human_agent"), ("customer service", "CONTACT", "contact_customer_service"),
    ("contact", "CONTACT", "contact_customer_service"),
    ("complain", "FEEDBACK", "complaint"), ("review", "FEEDBACK", "review"), ("feedback", "FEEDBACK", "review"),
    ("cancel", "ORDER", "cancel_order"), ("change", "ORDER", "change_order"), ("buy", "ORDER", "place_order"),
    ("purchase", "ORDER", "place_order"), ("order", "ORDER", "track_order"),
]
REPLY_BODY = {
    "ACCOUNT": "I can help with your account. Please open Settings, choose Account, and follow the steps shown; "
               "if anything fails, reply here and I will check it for you.",
    "ORDER": "Thanks for reaching out about order {{Order Number}}. I have checked it and can help you update or "
             "track it right away; you will get a confirmation email shortly.",
    "REFUND": "I understand you would like a refund. I have opened a request for order {{Order Number}} and the "
              "amount will return to your original payment method within 5-7 business days.",
    "CONTACT": "Of course, I can connect you with our customer service team. Our agents are available "
               "{{Customer Support Hours}} at {{Customer Support Phone Number}}.",
    "INVOICE": "You can view and download invoice {{Invoice Number}} from the Billing section of your account. "
               "Let me know if you need a copy sent by email.",
    "PAYMENT": "I'm sorry the payment did not go through. Please check the card details and limit, or try another "
               "accepted method; I can also review the attempt for you.",
    "FEEDBACK": "Thank you for sharing this with us. Your feedback has been recorded and forwarded to the team so "
                "we can improve your experience.",
    "DELIVERY": "Standard delivery usually takes 3-5 business days and express options are available at checkout. "
                "I can check the estimate for your area.",
    "SHIPPING": "I can help update the shipping address. Go to Account > Addresses, edit or add the new address, "
                "and it will apply to future orders.",
    "SUBSCRIPTION": "You can manage the newsletter subscription from the Preferences page, or I can update it for "
                    "you right now if you confirm your email.",
    "CANCEL": "The cancellation fee depends on your plan and how early you cancel. I can look up the exact amount "
              "for your account before you decide.",
}
BASE_MISS = {c.strip().upper() for c in os.environ.get("FAKE_VLLM_BASE_MISS", "").split(",") if c.strip()}
PREFIX_RE = re.compile(r"^\s*\[\[([A-Za-z_]+):(\d{1,3}):(\d{1,4})\]\]\s?")
TOKEN_RE = re.compile(r" ?[A-Za-z]{1,5}| ?\d{1,3}|\\.|\s+|[^A-Za-z\d\s\\]{1,2}|.", re.S)


def tokenize(s):
    """แบ่งข้อความเป็น token แบบหยาบ ๆ (ใกล้ BPE) · ต่อกลับได้ข้อความเดิมเสมอ"""
    toks = TOKEN_RE.findall(s)
    assert "".join(toks) == s
    return toks


def classify(text, model):
    """คืน (category, intent, conf_pct, reply_len หรือ None)"""
    m = PREFIX_RE.match(text)
    if m:
        cat = m.group(1).upper()
        conf = max(0, min(100, int(m.group(2))))
        intent = CATEGORIES[cat][0] if cat in CATEGORIES else "unknown"
        return cat, intent, conf, int(m.group(3))
    low = text.lower()
    for kw, cat, intent in KEYWORDS:
        if model != "triage" and cat in BASE_MISS:
            continue
        if kw in low:
            return cat, intent, (93 if model == "triage" else 71), None
    return "ORDER", "track_order", (64 if model == "triage" else 48), None


def build_tokens(user_text, model):
    """คืน list ของ (token, logprob) ของคำตอบ JSON ทั้งก้อน"""
    cat, intent, conf, reply_len = classify(user_text, model)
    reply = REPLY_BODY.get(cat, REPLY_BODY["ORDER"])
    if reply_len is not None:
        reply = (reply + " ") * (reply_len // max(1, len(reply)) + 1)
        reply = reply[:reply_len]
        if reply_len > 0 and reply[-1] == " ":
            reply = reply[:-1] + "."
    head = '{"category": "'
    tail = '", "intent": ' + json.dumps(intent) + ', "reply": ' + json.dumps(reply, ensure_ascii=False) + "}"
    cat_toks = tokenize(cat) if cat else []
    # ผลรวม logprob ของ token ในค่า category = ln((conf + 0.5) / 100) → floor(exp × 100) = conf พอดี
    total = 0.0 if conf >= 100 else math.log(max(conf, 0) + 0.5) - math.log(100)
    out = [(t, -0.0001) for t in tokenize(head)]
    out += [(t, total / len(cat_toks)) for t in cat_toks]
    out += [(t, -0.0001 if i % 7 else -0.05) for i, t in enumerate(tokenize(tail))]
    return out


def lp_entry(tok, lp):
    b = list(tok.encode("utf-8"))
    return {"token": tok, "logprob": lp, "bytes": b, "top_logprobs": [{"token": tok, "logprob": lp, "bytes": b}]}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "fake-vllm/1.0"

    def log_message(self, fmt, *args):  # ไม่บันทึกข้อความลูกค้า บันทึกแค่ method/path/status
        if os.environ.get("FAKE_QUIET") != "1":
            sys.stderr.write("%s port=%s %s\n" % (time.strftime("%H:%M:%S"), self.server.server_port, fmt % args))

    # ---------- helpers ----------
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _err(self, code, msg, typ):
        self._json(code, {"object": "error", "message": msg, "type": typ, "param": None, "code": code})

    def _chunk(self, data: bytes):
        self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
        self.wfile.flush()

    # ---------- routes ----------
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif self.path == "/v1/models":
            now = int(time.time())
            self._json(200, {"object": "list", "data": [
                {"id": "base", "object": "model", "created": now, "owned_by": "vllm", "root": self.server.base_model,
                 "parent": None, "max_model_len": 2048},
                {"id": "triage", "object": "model", "created": now, "owned_by": "vllm", "root": "/adapter/triage",
                 "parent": "base", "max_model_len": 2048},
            ]})
        else:
            self._err(404, "Not Found", "NotFoundError")

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self._err(404, "Not Found", "NotFoundError")
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(n) or b"null")
            assert isinstance(req, dict) and isinstance(req.get("messages"), list) and req["messages"]
        except Exception:
            self._err(400, "invalid JSON body or missing messages", "BadRequestError")
            return
        model = req.get("model")
        if model not in ("base", "triage"):
            self._err(404, "The model `%s` does not exist." % model, "NotFoundError")
            return
        user = next((m.get("content") for m in reversed(req["messages"]) if m.get("role") == "user"), "") or ""
        if isinstance(user, list):  # รูปแบบ content แบบ parts
            user = "".join(p.get("text", "") for p in user if isinstance(p, dict))
        max_tokens = int(req.get("max_tokens") or 256)
        want_lp = bool(req.get("logprobs"))
        toks = build_tokens(str(user), model)
        finish = "stop"
        if len(toks) > max_tokens:
            toks, finish = toks[:max_tokens], "length"
        prompt_tokens = sum(len(tokenize(str(m.get("content", "")))) for m in req["messages"])
        usage = {"prompt_tokens": prompt_tokens, "total_tokens": prompt_tokens + len(toks),
                 "completion_tokens": len(toks), "prompt_tokens_details": None}
        rid = "chatcmpl-" + uuid.uuid4().hex
        created = int(time.time())
        with self.server.slots:  # จำลอง --max-num-seqs
            if req.get("stream"):
                self._stream(req, model, toks, want_lp, finish, usage, rid, created)
            else:
                time.sleep(self.server.ttft + self.server.tok_delay * len(toks))
                msg = {"role": "assistant", "content": "".join(t for t, _ in toks), "tool_calls": []}
                choice = {"index": 0, "message": msg, "finish_reason": finish, "stop_reason": None,
                          "logprobs": {"content": [lp_entry(t, lp) for t, lp in toks]} if want_lp else None}
                self._json(200, {"id": rid, "object": "chat.completion", "created": created, "model": model,
                                 "choices": [choice], "usage": usage})

    def _stream(self, req, model, toks, want_lp, finish, usage, rid, created):
        include_usage = bool((req.get("stream_options") or {}).get("include_usage"))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        base = {"id": rid, "object": "chat.completion.chunk", "created": created, "model": model}

        def send(obj):
            self._chunk(b"data: " + json.dumps(obj, ensure_ascii=False).encode() + b"\n\n")

        try:
            time.sleep(self.server.ttft)
            send(dict(base, choices=[{"index": 0, "delta": {"role": "assistant", "content": ""},
                                      "logprobs": None, "finish_reason": None}]))
            for i, (t, lp) in enumerate(toks):
                if i:
                    time.sleep(self.server.tok_delay)
                last = i == len(toks) - 1
                send(dict(base, choices=[{"index": 0, "delta": {"content": t},
                                          "logprobs": {"content": [lp_entry(t, lp)]} if want_lp else None,
                                          "finish_reason": finish if last else None}]))
            if include_usage:
                send(dict(base, choices=[], usage=usage))
            self._chunk(b"data: [DONE]\n\n")
            self._chunk(b"")
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8001)
    ap.add_argument("--gpu", default=os.environ.get("CUDA_VISIBLE_DEVICES", "?"))
    ap.add_argument("--max-num-seqs", type=int, default=256)
    ap.add_argument("--base-model", default="Qwen/Qwen3-4B-Instruct-2507")
    ap.add_argument("--ttft-ms", type=float, default=float(os.environ.get("FAKE_TTFT_MS", 80)))
    ap.add_argument("--token-delay-ms", type=float, default=float(os.environ.get("FAKE_TOKEN_DELAY_MS", 15)))
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    srv.daemon_threads = True
    srv.slots = threading.BoundedSemaphore(max(1, a.max_num_seqs))
    srv.ttft, srv.tok_delay, srv.base_model = a.ttft_ms / 1000, a.token_delay_ms / 1000, a.base_model
    sys.stderr.write("fake-vllm ready port=%d gpu=%s max_num_seqs=%d models=base,triage\n"
                     % (a.port, a.gpu, a.max_num_seqs))
    sys.stderr.flush()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
