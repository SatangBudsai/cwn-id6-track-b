#!/usr/bin/env python3
"""train.py · ขั้น M2 (ช่วง train): เทรน QLoRA/LoRA ของ Qwen3-4B-Instruct-2507 และวัด validation ทุก epoch

ไฟล์ผล (<out> = <hw>/results/train):
  train-config.json   tag · base_model · method · seed · epochs · batch_size · learning_rate · lora_rank · gpus
                      · selected_checkpoint (+ ค่าที่ตั้งอื่น ๆ)
  train-log.csv       tag,ts_utc,step,epoch,train_loss,lr,gpu_mem_mb       1 บรรทัดต่อ 1 optimizer step
  val-log.csv         tag,ts_utc,epoch,step,val_loss,val_metric            1 บรรทัดต่อ 1 epoch
                      (val_metric = macro_f1_category บน validation 800 แถว)
  model-card.json     tag · base_model · train_seconds · best_epoch · files [{name, sha256, bytes}]
  curves.png          train_loss · val_loss · val_metric · lr
  weights/adapter/    adapter ที่เลือกจาก validation (vLLM โหลดเป็นโมเดลชื่อ triage)
  weights/adapter.tar.gz   asset ของ Release (sha256 อยู่ใน model-card.json)
  adapter -> weights/adapter   (symlink ให้ตรงค่าเริ่มต้น ADAPTER_DIR ของ ai/serve)
  split.json · DATA-CARD.md · prompt.md   (สร้างโดย prepare_data.py ถ้ายังไม่มีข้อมูลของ SEED นี้)

กติกาที่โค้ดบังคับ:
  · SEED = int(sha256(NONCE)[:8], 16) ใช้กับ random · numpy · torch · ลำดับข้อมูล
  · ใช้ warmup_steps (ไม่ใช้ warmup_ratio) · scheduler cosine
  · หยุดเองก่อนครบ --time-limit-min (ค่าเริ่มต้น 55 นาที นับจากเริ่มสคริปต์) โดยเผื่อเวลาวัด validation
    และบันทึกไฟล์ · หยุดกลาง epoch จะวัด validation ณ จุดนั้นแล้วเลือก checkpoint จากที่วัดแล้ว
  · SIGTERM/SIGINT = หยุดอย่างเรียบร้อยแบบเดียวกัน
  · checkpoint เลือกจาก val_metric (เสมอกันดู val_loss) เท่านั้น

ใช้:
  python3 ai/train/train.py --nonce <NONCE>                       # เทรนจริงบน GPU 0 (QLoRA)
  python3 ai/train/train.py --nonce <NONCE> --method lora         # LoRA bf16 (เร็วกว่า ใช้ VRAM มากกว่า)
  python3 ai/train/train.py --smoke                               # CPU · โมเดลจิ๋ว · ข้อมูลสังเคราะห์
  python3 ai/train/check_outputs.py --smoke                       # ตรวจ schema และ tag ของไฟล์ผล
"""
from __future__ import annotations

import argparse
import gzip
import json
import random
import re
import shutil
import signal
import sys
import tarfile
import time
from pathlib import Path

T_START_WALL = time.time()
T_START = time.monotonic()

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import prepare_data  # noqa: E402

SMOKE_MODEL = "trl-internal-testing/tiny-Qwen3ForCausalLM"
TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]

_STOP = {"signal": None}


def _on_signal(signum, _frame):
    _STOP["signal"] = signal.Signals(signum).name
    print(f"[train] ได้ {_STOP['signal']} · จะหยุดหลัง step นี้แล้วบันทึกผล", flush=True)


# ---------------------------------------------------------------- args
def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    prepare_data.add_args(ap)
    ap.add_argument("--base-model", default=None,
                    help=f"ค่าเริ่มต้น {C.BASE_MODEL} (smoke: {SMOKE_MODEL})")
    ap.add_argument("--method", choices=["qlora", "lora"], default="qlora")
    ap.add_argument("--epochs", type=int, default=None, help="ค่าเริ่มต้น 2")
    ap.add_argument("--batch-size", type=int, default=None, help="batch ต่อ optimizer step (ค่าเริ่มต้น 16)")
    ap.add_argument("--micro-batch-size", type=int, default=None, help="ต่อ forward (ค่าเริ่มต้น 8)")
    ap.add_argument("--learning-rate", type=float, default=None, help="ค่าเริ่มต้น 2e-4")
    ap.add_argument("--warmup-steps", type=int, default=None, help="ค่าเริ่มต้น 20")
    ap.add_argument("--lora-rank", type=int, default=16)
    ap.add_argument("--lora-alpha", type=int, default=32)
    ap.add_argument("--lora-dropout", type=float, default=0.05)
    ap.add_argument("--weight-decay", type=float, default=0.0)
    ap.add_argument("--max-grad-norm", type=float, default=1.0)
    ap.add_argument("--max-seq-len", type=int, default=768)
    ap.add_argument("--no-grad-ckpt", action="store_true", help="ปิด gradient checkpointing")
    ap.add_argument("--time-limit-min", type=float, default=55.0,
                    help="หยุดเองให้จบทั้งสคริปต์ก่อนเวลานี้ (นาที นับจากเริ่มสคริปต์)")
    ap.add_argument("--val-reserve-s", type=float, default=None,
                    help="เวลาที่เผื่อวัด validation ก่อนวัดจริงครั้งแรก (ค่าเริ่มต้น 300 · smoke 20)")
    ap.add_argument("--final-reserve-s", type=float, default=90.0, help="เวลาที่เผื่อบันทึกไฟล์ตอนจบ")
    ap.add_argument("--val-batch-size", type=int, default=32)
    ap.add_argument("--val-gen-tokens", type=int, default=24,
                    help="จำนวน token ที่ generate ตอนวัด val_metric (พอสำหรับ category และ intent)")
    ap.add_argument("--max-steps", type=int, default=0, help="จำกัดจำนวน step (ดีบัก)")
    ap.add_argument("--reprepare", action="store_true", help="สร้างข้อมูลใหม่แม้มีของ SEED นี้แล้ว")
    a = ap.parse_args(argv)
    sm = a.smoke
    a.base_model = a.base_model or (SMOKE_MODEL if sm else C.BASE_MODEL)
    a.epochs = a.epochs or 2
    a.batch_size = a.batch_size or (8 if sm else 16)
    a.micro_batch_size = a.micro_batch_size or (4 if sm else 8)
    a.learning_rate = a.learning_rate or (1e-3 if sm else 2e-4)
    a.warmup_steps = a.warmup_steps if a.warmup_steps is not None else (2 if sm else 20)
    a.val_reserve_s = a.val_reserve_s if a.val_reserve_s is not None else (20.0 if sm else 300.0)
    if a.batch_size % a.micro_batch_size:
        ap.error("--batch-size ต้องหารด้วย --micro-batch-size ลงตัว")
    if not sm and (a.n_train or a.n_val):
        ap.error("--n-train/--n-val ใช้ได้เฉพาะ --smoke")
    return a


# ---------------------------------------------------------------- เวลา
class Clock:
    def __init__(self, limit_min: float):
        self.deadline = T_START + limit_min * 60.0

    @staticmethod
    def elapsed() -> float:
        return time.monotonic() - T_START

    def left(self) -> float:
        return self.deadline - time.monotonic()


# ---------------------------------------------------------------- ข้อมูล
def ensure_data(args) -> dict:
    """ใช้ข้อมูลใน <work> ถ้าเป็นของ SEED/tag เดียวกัน · ไม่งั้นเรียก prepare_data.run"""
    tag = C.resolve_tag(args.tag)
    nonce = C.resolve_nonce(args.nonce, args.smoke)
    seed = C.seed_from_nonce(nonce)
    out = Path(args.out) if args.out else C.default_out_dir(args.smoke)
    work = Path(args.work) if args.work else C.default_work_dir(args.smoke)
    meta_p = work / "data-meta.json"
    ok = (not args.reprepare and meta_p.is_file() and (work / "train.jsonl").is_file()
          and (work / "val.jsonl").is_file() and (out / "split.json").is_file())
    if ok:
        m = json.loads(meta_p.read_text())
        ok = m.get("seed") == seed and m.get("tag") == tag and bool(m.get("smoke")) == bool(args.smoke)
    if not ok:
        prepare_data.run(args)
    else:
        print(f"[train] ใช้ข้อมูลเดิมใน {work} (seed {seed})")
    C.check_tag_nonce(tag, nonce)
    return {"tag": tag, "nonce": nonce, "seed": seed, "out": out, "work": work}


def check_split(out: Path, train: list[dict], val: list[dict]) -> None:
    """ข้อมูลที่จะเทรนต้องตรงกับ split.json ทุกแถว"""
    sp = json.loads((out / "split.json").read_text())
    for name, rows in (("train", train), ("val", val)):
        want = [(e["id"], e["sha256"]) for e in sp[name]]
        got = [(r["id"], C.sha256_text(r["text"])) for r in rows]
        if want != got:
            sys.exit(f"ข้อมูล {name} ไม่ตรงกับ split.json · รันใหม่ด้วย --reprepare")
        if any(int(r["id"]) % 10 == 9 for r in rows):
            sys.exit("พบแถว i mod 10 = 9")


# ---------------------------------------------------------------- โมเดล
def _transformers_new() -> bool:
    import transformers
    m = re.match(r"(\d+)\.(\d+)", transformers.__version__)
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= (4, 56)


def load_model(args, device: str):
    import torch
    from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(args.base_model)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    if device == "cuda":
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    else:
        dtype = torch.float32
    kw = {"dtype" if _transformers_new() else "torch_dtype": dtype}
    quant = None
    if args.method == "qlora":
        from transformers import BitsAndBytesConfig
        quant = "nf4 double-quant"
        kw["quantization_config"] = BitsAndBytesConfig(
            load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=dtype)
        kw["device_map"] = {"": 0}
    model = AutoModelForCausalLM.from_pretrained(args.base_model, **kw)
    if args.method != "qlora":
        model.to(device)
    model.config.use_cache = False
    gc = not args.no_grad_ckpt
    if args.method == "qlora":
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=gc,
                                                gradient_checkpointing_kwargs={"use_reentrant": False})
    elif gc:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
        model.enable_input_require_grads()
    targets = [t for t in TARGET_MODULES if any(n.endswith(t) for n, _ in model.named_modules())]
    lcfg = LoraConfig(r=args.lora_rank, lora_alpha=args.lora_alpha, lora_dropout=args.lora_dropout,
                      bias="none", task_type="CAUSAL_LM", target_modules=targets)
    model = get_peft_model(model, lcfg)
    n_tr = sum(p.numel() for p in model.parameters() if p.requires_grad)
    n_all = sum(p.numel() for p in model.parameters())
    print(f"[train] {args.base_model} · {args.method} · device {device} · dtype {dtype} · "
          f"trainable {n_tr:,} / {n_all:,}", flush=True)
    return model, tok, {"dtype": str(dtype).replace("torch.", ""), "quantization": quant,
                        "target_modules": targets, "trainable_params": n_tr, "grad_ckpt": gc}


def encode(tok, system_prompt: str, ex: dict, max_len: int) -> dict:
    """prompt = chat template + generation prompt (แบบเดียวกับ vLLM) · completion = target + <|im_end|>
    loss คิดเฉพาะ completion"""
    msgs = C.build_messages(system_prompt, ex["text"])
    prompt = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
    full = tok.apply_chat_template(msgs + [{"role": "assistant", "content": ex["target"]}], tokenize=False)
    if full.startswith(prompt) and ex["target"] in full[len(prompt):]:
        comp = full[len(prompt):].rstrip("\n")
    else:
        comp = ex["target"] + (tok.eos_token or "")
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    c_ids = tok(comp, add_special_tokens=False)["input_ids"]
    truncated = len(p_ids) + len(c_ids) > max_len
    if truncated:
        c_ids = c_ids[:max(1, max_len - len(p_ids))]
    return {"prompt_ids": p_ids, "input_ids": p_ids + c_ids,
            "labels": [-100] * len(p_ids) + c_ids, "n_label": len(c_ids), "truncated": truncated}


def plan_epoch(lengths: list[int], micro: int, accum: int, seed: int, epoch: int) -> list[list[list[int]]]:
    """สุ่มลำดับด้วย SEED+epoch · จัดกลุ่มความยาวใกล้กันใน mega-batch · คืน [step][micro][index]"""
    rnd = random.Random(seed * 1000 + epoch)
    idx = list(range(len(lengths)))
    rnd.shuffle(idx)
    mega = micro * 32
    micro_batches = []
    for s in range(0, len(idx), mega):
        chunk = sorted(idx[s:s + mega], key=lambda i: lengths[i])
        micro_batches += [chunk[j:j + micro] for j in range(0, len(chunk), micro)]
    rnd.shuffle(micro_batches)
    return [micro_batches[j:j + accum] for j in range(0, len(micro_batches), accum)]


def collate(encs: list[dict], pad_id: int, device: str, left: bool = False, key: str = "input_ids"):
    import torch
    L = max(len(e[key]) for e in encs)
    ids, att, lab = [], [], []
    for e in encs:
        x = e[key]
        pad = L - len(x)
        if left:
            ids.append([pad_id] * pad + x)
            att.append([0] * pad + [1] * len(x))
        else:
            ids.append(x + [pad_id] * pad)
            att.append([1] * len(x) + [0] * pad)
            lab.append(e["labels"] + [-100] * pad)
    t = {"input_ids": torch.tensor(ids, device=device), "attention_mask": torch.tensor(att, device=device)}
    if not left:
        t["labels"] = torch.tensor(lab, device=device)
    return t


def gpu_mem_mb(device: str) -> int:
    if device != "cuda":
        return 0
    import torch
    return int(torch.cuda.memory_reserved() // (1024 * 1024))


# ---------------------------------------------------------------- validation
_CAT_RE = re.compile(r'"category"\s*:\s*"([^"\\]*)"')
_INT_RE = re.compile(r'"intent"\s*:\s*"([^"\\]*)"')


def evaluate(model, tok, val_rows, val_enc, args, device, dump_path: Path) -> dict:
    """val_loss (teacher forcing ทั้ง 800 แถว) + val_metric = macro_f1_category จากการ generate แบบ greedy"""
    import torch
    t0 = time.monotonic()
    model.eval()
    order = sorted(range(len(val_enc)), key=lambda i: len(val_enc[i]["input_ids"]))
    bs = args.val_batch_size
    tot, ntok = 0.0, 0
    gens: dict[int, str] = {}
    amp = (torch.autocast("cuda", dtype=torch.bfloat16) if device == "cuda" and torch.cuda.is_bf16_supported()
           else torch.autocast("cpu", enabled=False))
    with torch.no_grad(), amp:
        for s in range(0, len(order), bs):
            chunk = [val_enc[i] for i in order[s:s + bs]]
            b = collate(chunk, tok.pad_token_id, device)
            out = model(**b)
            n = int((b["labels"][:, 1:] != -100).sum())
            tot += float(out.loss) * n
            ntok += n
        for s in range(0, len(order), bs):
            ids = order[s:s + bs]
            b = collate([val_enc[i] for i in ids], tok.pad_token_id, device, left=True, key="prompt_ids")
            g = model.generate(**b, max_new_tokens=args.val_gen_tokens, do_sample=False, use_cache=True,
                               pad_token_id=tok.pad_token_id, temperature=None, top_p=None, top_k=None)
            texts = tok.batch_decode(g[:, b["input_ids"].shape[1]:], skip_special_tokens=True)
            for i, t in zip(ids, texts):
                gens[i] = t
    model.train()
    truth, pred, ok_int = [], [], 0
    with open(dump_path, "w", encoding="utf-8") as f:
        for i, r in enumerate(val_rows):
            m = _CAT_RE.search(gens[i])
            mi = _INT_RE.search(gens[i])
            pc = m.group(1).strip().upper() if m else None
            pi = mi.group(1).strip().lower() if mi else None
            truth.append(r["category"])
            pred.append(C.valid_category(pc))
            ok_int += int(pi == r["intent"])
            f.write(json.dumps({"id": r["id"], "gen": gens[i], "pred_category": pc, "pred_intent": pi,
                                "truth_category": r["category"], "truth_intent": r["intent"]},
                               ensure_ascii=False) + "\n")
    f1 = C.macro_f1_category(truth, pred)
    return {"val_loss": tot / max(ntok, 1), "val_metric_raw": f1, "val_metric": round(f1, 3),
            "acc_intent_prefix": round(ok_int / len(val_rows) * 100, 1), "seconds": time.monotonic() - t0}


# ---------------------------------------------------------------- ไฟล์ผล
def make_tar(src: Path, dst: Path) -> None:
    """tar.gz แบบ deterministic (mtime 0 · uid 0) ภายในเป็นโฟลเดอร์ adapter/"""
    tmp = dst.with_suffix(".tmp")
    with open(tmp, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz, \
            tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for p in [src] + sorted(src.rglob("*")):
            ti = tar.gettarinfo(str(p), arcname=str(Path("adapter") / p.relative_to(src)))
            ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = 0, 0, 0, "", ""
            ti.mode = 0o755 if p.is_dir() else 0o644
            if p.is_file():
                with open(p, "rb") as f:
                    tar.addfile(ti, f)
            else:
                tar.addfile(ti)
    tmp.replace(dst)


def plot_curves(path: Path, tag: str, train_log: list[dict], val_log: list[dict]) -> None:
    """3 แผงแกน x ร่วม (step): loss · val macro F1 · lr (ไม่ใช้แกน y คู่)"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    blue, orange = "#2a78d6", "#eb6834"
    ink, muted, grid, surface = "#1f1f1e", "#6b6a64", "#e4e3de", "#fcfcfb"
    fig, axes = plt.subplots(3, 1, figsize=(9, 8.5), sharex=True, facecolor=surface,
                             gridspec_kw={"height_ratios": [2.2, 1.2, 1]})
    st = [r["step"] for r in train_log]
    tl = [r["train_loss"] for r in train_log]
    ema, v = [], None
    for x in tl:
        v = x if v is None else 0.9 * v + 0.1 * x
        ema.append(v)
    ax = axes[0]
    if st:
        ax.plot(st, tl, color=blue, alpha=0.25, lw=1)
        ax.plot(st, ema, color=blue, lw=2, label="train_loss (EMA 0.9)")
    if val_log:
        ax.plot([r["step"] for r in val_log], [r["val_loss"] for r in val_log], color=orange, lw=2,
                marker="o", ms=8, markeredgecolor=surface, markeredgewidth=2, label="val_loss")
        for r in val_log:
            ax.annotate(f"{r['val_loss']:.3f}", (r["step"], r["val_loss"]), textcoords="offset points",
                        xytext=(0, 10), ha="center", fontsize=8, color=ink)
    ax.set_ylabel("loss", color=muted)
    ax.legend(frameon=False, loc="upper right", labelcolor=ink)
    ax = axes[1]
    if val_log:
        ax.plot([r["step"] for r in val_log], [r["val_metric"] for r in val_log], color=blue, lw=2,
                marker="o", ms=8, markeredgecolor=surface, markeredgewidth=2)
        for r in val_log:
            ax.annotate(f"{r['val_metric']:.3f} (ep {r['epoch']})", (r["step"], r["val_metric"]),
                        textcoords="offset points", xytext=(0, 10), ha="center", fontsize=8, color=ink)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("val macro F1\n(category)", color=muted)
    ax = axes[2]
    if st:
        ax.plot(st, [r["lr"] for r in train_log], color=blue, lw=2)
    ax.set_ylabel("learning rate", color=muted)
    ax.set_xlabel("optimizer step", color=muted)
    for ax in axes:
        ax.set_facecolor(surface)
        ax.grid(True, color=grid, lw=0.8)
        ax.tick_params(colors=muted, labelsize=8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(grid)
    fig.suptitle(f"Training curves · {tag}", color=ink, fontsize=12, x=0.06, ha="left")
    fig.tight_layout()
    tmp = path.with_name(path.stem + ".tmp.png")
    fig.savefig(tmp, dpi=120, facecolor=surface)
    plt.close(fig)
    tmp.replace(path)


def _fmt_epoch(e: float) -> float | int:
    return int(round(e)) if abs(e - round(e)) < 1e-9 else round(e, 4)


# ---------------------------------------------------------------- main
def main(argv=None) -> int:
    args = parse_args(argv)
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)
    clock = Clock(args.time_limit_min)
    ctx = ensure_data(args)
    tag, seed, out, work = ctx["tag"], ctx["seed"], ctx["out"], ctx["work"]

    import torch
    from transformers import get_cosine_schedule_with_warmup, set_seed
    set_seed(seed)
    random.seed(seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if args.method == "qlora" and device != "cuda":
        print("[train] ไม่มี CUDA · QLoRA (bitsandbytes) ใช้ไม่ได้ จึงใช้ LoRA แทน", flush=True)
        args.method = "lora"

    train_rows = C.read_jsonl(work / "train.jsonl")
    val_rows = C.read_jsonl(work / "val.jsonl")
    check_split(out, train_rows, val_rows)
    system_prompt = C.load_system_prompt()

    model, tok, minfo = load_model(args, device)
    train_enc = [encode(tok, system_prompt, r, args.max_seq_len) for r in train_rows]
    val_enc = [encode(tok, system_prompt, r, args.max_seq_len) for r in val_rows]
    n_trunc = sum(e["truncated"] for e in train_enc + val_enc)
    lens = [len(e["input_ids"]) for e in train_enc]
    print(f"[train] train {len(train_enc)} · val {len(val_enc)} · seq len เฉลี่ย {sum(lens) / len(lens):.0f} "
          f"สูงสุด {max(lens)} · ถูกตัด {n_trunc}", flush=True)

    accum = args.batch_size // args.micro_batch_size
    plans = [plan_epoch(lens, args.micro_batch_size, accum, seed, ep) for ep in range(args.epochs)]
    total_steps = sum(len(p) for p in plans)
    if args.max_steps:
        total_steps = min(total_steps, args.max_steps)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=args.learning_rate, weight_decay=args.weight_decay)
    sched = get_cosine_schedule_with_warmup(opt, num_warmup_steps=args.warmup_steps,
                                            num_training_steps=total_steps)

    cfg = {
        "tag": tag, "base_model": args.base_model, "method": args.method, "seed": seed,
        "epochs": args.epochs, "batch_size": args.batch_size, "learning_rate": args.learning_rate,
        "lora_rank": args.lora_rank, "gpus": 1, "selected_checkpoint": None,
        "lora_alpha": args.lora_alpha, "lora_dropout": args.lora_dropout,
        "target_modules": minfo["target_modules"], "micro_batch_size": args.micro_batch_size,
        "grad_accum_steps": accum, "warmup_steps": args.warmup_steps, "lr_scheduler": "cosine",
        "optimizer": "AdamW", "weight_decay": args.weight_decay, "max_grad_norm": args.max_grad_norm,
        "max_seq_len": args.max_seq_len, "gradient_checkpointing": minfo["grad_ckpt"],
        "quantization": minfo["quantization"], "compute_dtype": minfo["dtype"], "device": device,
        "train_rows": len(train_rows), "val_rows": len(val_rows), "total_steps_planned": total_steps,
        "time_limit_min": args.time_limit_min, "val_metric": "macro_f1_category",
        "selection_rule": "สูงสุดของ val_metric บน validation (เสมอกันเลือก val_loss ต่ำกว่า)",
        "max_tokens": C.MAX_TOKENS, "temperature": 0, "smoke": bool(args.smoke),
    }
    C.write_json(out / "train-config.json", cfg)

    tlog = C.CsvLog(out / "train-log.csv", C.TRAIN_LOG_COLS)
    vlog = C.CsvLog(out / "val-log.csv", C.VAL_LOG_COLS)
    ckpt_root = work / "ckpt"
    shutil.rmtree(ckpt_root, ignore_errors=True)
    (work / "val_gen").mkdir(parents=True, exist_ok=True)
    train_hist, val_hist = [], []
    est_val = args.val_reserve_s
    step_ema = None
    global_step, stop_reason = 0, None
    last_epoch_f = 0.0

    def run_val(epoch_f: float, label: str):
        nonlocal est_val
        res = evaluate(model, tok, val_rows, val_enc, args, device, work / "val_gen" / f"{label}.jsonl")
        est_val = max(est_val * 0.5, res["seconds"] * 1.3)
        row = {"tag": tag, "ts_utc": C.utc_now_iso(), "epoch": _fmt_epoch(epoch_f), "step": global_step,
               "val_loss": round(res["val_loss"], 6), "val_metric": res["val_metric"]}
        vlog.write(row)
        model.save_pretrained(str(ckpt_root / label))
        val_hist.append({**row, "label": label, "val_metric_raw": res["val_metric_raw"]})
        print(f"[val] {label} epoch {row['epoch']} step {global_step} val_loss {row['val_loss']:.4f} "
              f"macro_f1 {row['val_metric']:.3f} acc_intent~{res['acc_intent_prefix']} "
              f"({res['seconds']:.0f}s)", flush=True)
        try:
            plot_curves(out / "curves.png", tag, train_hist, val_hist)
        except Exception as e:  # กราฟพังต้องไม่ทำให้การเทรนพัง
            print(f"[warn] วาด curves.png ไม่ได้: {e}", file=sys.stderr)

    amp = (lambda: torch.autocast("cuda", dtype=torch.bfloat16)) if (
        device == "cuda" and torch.cuda.is_bf16_supported()) else (lambda: torch.autocast("cpu", enabled=False))
    model.train()
    t_train0 = time.monotonic()
    for ep, steps in enumerate(plans):
        for si, step_mbs in enumerate(steps):
            if _STOP["signal"]:
                stop_reason = f"signal {_STOP['signal']}"
            elif args.max_steps and global_step >= args.max_steps:
                stop_reason = "max_steps"
            elif clock.left() < (step_ema or 0) + est_val + args.final_reserve_s:
                stop_reason = f"time_limit ({args.time_limit_min} นาที)"
            if stop_reason:
                break
            t0 = time.monotonic()
            encs = [[train_enc[i] for i in mb] for mb in step_mbs]
            n_tok = sum(e["n_label"] for mb in encs for e in mb)
            loss_sum = 0.0
            for mb in encs:
                b = collate(mb, tok.pad_token_id, device)
                n_mb = int((b["labels"][:, 1:] != -100).sum())
                with amp():
                    out_m = model(**b)
                (out_m.loss * (n_mb / n_tok)).backward()
                loss_sum += float(out_m.loss.detach()) * n_mb
            torch.nn.utils.clip_grad_norm_(params, args.max_grad_norm)
            lr = sched.get_last_lr()[0]
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            global_step += 1
            last_epoch_f = ep + (si + 1) / len(steps)
            row = {"tag": tag, "ts_utc": C.utc_now_iso(), "step": global_step,
                   "epoch": round(last_epoch_f, 4), "train_loss": round(loss_sum / max(n_tok, 1), 6),
                   "lr": float(f"{lr:.6g}"), "gpu_mem_mb": gpu_mem_mb(device)}
            tlog.write(row)
            train_hist.append(row)
            dt = time.monotonic() - t0
            step_ema = dt if step_ema is None else 0.9 * step_ema + 0.1 * dt
            if global_step == 1 or global_step % 10 == 0 or si == len(steps) - 1:
                eta = step_ema * (total_steps - global_step)
                print(f"[train] step {global_step}/{total_steps} epoch {row['epoch']:.3f} "
                      f"loss {row['train_loss']:.4f} lr {lr:.2e} mem {row['gpu_mem_mb']}MB "
                      f"{dt:.2f}s/step · ETA {eta / 60:.1f} นาที · เหลือ {clock.left() / 60:.1f} นาที", flush=True)
        if stop_reason:
            break
        run_val(ep + 1, f"epoch-{ep + 1}")

    if stop_reason:
        print(f"[train] หยุดก่อนครบ: {stop_reason}", flush=True)
        if global_step > 0 and (not val_hist or val_hist[-1]["step"] != global_step):
            run_val(last_epoch_f, f"step-{global_step}")
    tlog.close()
    train_loop_s = time.monotonic() - t_train0
    if not val_hist:
        print("[train] ไม่มี checkpoint ที่วัดแล้ว (ไม่ได้เทรนเลย)", file=sys.stderr)
        return 2
    vlog.close()

    best = max(val_hist, key=lambda r: (r["val_metric_raw"], -r["val_loss"]))
    weights = out / "weights"
    adapter_dir = weights / "adapter"
    shutil.rmtree(adapter_dir, ignore_errors=True)
    weights.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ckpt_root / best["label"], adapter_dir)
    tar_path = weights / "adapter.tar.gz"
    make_tar(adapter_dir, tar_path)
    link = out / "adapter"
    if link.is_symlink() or not link.exists():
        if link.is_symlink():
            link.unlink()
        link.symlink_to(Path("weights") / "adapter")
    else:
        print(f"[warn] {link} มีอยู่แล้วและไม่ใช่ symlink · ไม่แตะ", file=sys.stderr)

    cfg.update({"selected_checkpoint": best["label"], "epochs_completed": _fmt_epoch(last_epoch_f),
                "steps_completed": global_step, "stopped_early": stop_reason})
    C.write_json(out / "train-config.json", cfg)
    plot_curves(out / "curves.png", tag, train_hist, val_hist)
    card = {
        "tag": tag, "base_model": args.base_model, "train_seconds": int(round(Clock.elapsed())),
        "best_epoch": best["epoch"],
        "files": [{"name": tar_path.name, "sha256": C.sha256_file(tar_path), "bytes": tar_path.stat().st_size}],
        "selected_checkpoint": best["label"], "method": args.method, "seed": seed,
        "lora_rank": args.lora_rank, "best_step": best["step"],
        "best_val_metric": best["val_metric"], "best_val_loss": best["val_loss"],
        "val_metric": "macro_f1_category", "train_loop_seconds": int(round(train_loop_s)),
        "started_utc": C.utc_now_iso(T_START_WALL), "finished_utc": C.utc_now_iso(),
        "stopped_early": stop_reason, "smoke": bool(args.smoke),
        "serve": {"adapter_dir": "results/train/weights/adapter", "vllm_lora_name": "triage"},
    }
    C.write_json(out / "model-card.json", card)
    print(f"[train] เสร็จ · เลือก {best['label']} (val macro F1 {best['val_metric']:.3f}) · "
          f"{card['train_seconds']}s · {tar_path} sha256 {card['files'][0]['sha256'][:16]}…", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
