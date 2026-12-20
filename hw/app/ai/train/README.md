# ai/train · เตรียมข้อมูล เทรน และวัด validation (B09)

| ขั้น | ช่วง (`phase`) | คำสั่ง | ไฟล์ผลใน `<hw>/results/train/` |
|---|---|---|---|
| M1 | `setup` | `python3 app/ai/train/prepare_data.py --nonce $NONCE` | `split.json` · `DATA-CARD.md` · `prompt.md` |
| M2 | `train` | `python3 app/ai/train/train.py --nonce $NONCE` | `train-config.json` · `train-log.csv` · `val-log.csv` · `model-card.json` · `curves.png` · `weights/adapter/` · `weights/adapter.tar.gz` |
| M3 | `eval` | `python3 app/ai/train/eval_val.py --nonce $NONCE` (NGINX แบบที่ 3 ที่ `:8080`) | `val_predictions.jsonl` · `val_metrics.json` |
| ตรวจ | — | `python3 app/ai/train/check_outputs.py --nonce $NONCE --require-val-predictions` | — |

- `tag` มาจาก `--tag` หรือ env `STUDENT_TAG` (ค่าเริ่มต้น `hw-6b-lraogo`) · `SEED = int(sha256(NONCE)[:8], 16)`
- `train.py` หยุดเองให้จบทั้งสคริปต์ก่อน 55 นาที (`--time-limit-min`) โดยเผื่อเวลาวัด validation และบันทึกไฟล์ · หยุดกลาง epoch จะวัด validation ณ จุดนั้น (`val-log.csv` มี epoch เป็นทศนิยม) · SIGTERM = หยุดแบบเดียวกัน
- ค่าเริ่มต้น: QLoRA nf4 · rank 16 · alpha 32 · 2 epoch · batch 16 (micro 8) · lr 2e-4 cosine · `warmup_steps` 20 · max_seq_len 768 · GPU 0 ใบเดียว · ถ้า GPU มี VRAM ≥ 40 GB ใช้ `--method lora --no-grad-ckpt` จะเร็วกว่า
- adapter ที่เลือกอยู่ที่ `results/train/weights/adapter` และมี symlink `results/train/adapter` ให้ตรงค่าเริ่มต้น `ADAPTER_DIR` ของ `ai/serve` · `weights/` ไม่ commit (แนบ `adapter.tar.gz` ใน Release)
- system prompt ต้นฉบับ: `system_prompt.txt` (`python3 common.py --print-system-prompt`) · ใช้ชุดเดียวกันทุกส่วน
- ทดสอบโดยไม่มี GPU: `python3 train.py --smoke` (โมเดลจิ๋ว `trl-internal-testing/tiny-Qwen3ForCausalLM` · ข้อมูลสังเคราะห์ · เขียนลง `.smoke/`) แล้ว `python3 check_outputs.py --smoke`
