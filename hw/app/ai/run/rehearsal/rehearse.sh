#!/usr/bin/env bash
# rehearse.sh · ซ้อม session.sh ทุกขั้นด้วย FAKE_MODEL=1 ใน container แยก · HOME จำลองอยู่นอก repo
#   RECORDER_PY=/path/to/recorder.py bash hw/app/ai/run/rehearsal/rehearse.sh   # build + รัน (~15 นาที) · ผลที่ $REH/out
#     RECORDER_PY = recorder.py ตัวจริงของผู้สอน (t0_kit) · ตรวจ sha256 แล้วคัดลอกเข้า HOME จำลอง ($REH/home/recorder.py)
#     ไม่ commit สำเนา recorder.py · evidence-live push ไป bare repo ใน HOME จำลอง (~/remote.git) แทน GitHub
#   bash hw/app/ai/run/rehearsal/rehearse.sh clean    # ลบ container · image · โฟลเดอร์ชั่วคราวทั้งหมด
# ต้องมี site-packages ของ Python 3.12 ที่มี torch(CPU) transformers peft accelerate datasets matplotlib huggingface_hub
# (ค่าเริ่ม /tmp/b09venv/… · mount อ่านอย่างเดียว) เพื่อรัน train.py จริงบน CPU ด้วยโมเดลจิ๋ว
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP="$(cd "$HERE/../../.." && pwd)"
REPO="$(cd "$APP/../.." && pwd)"
REH="${REH:-/tmp/cwn6b-gpurun-reh}"
NAME="${NAME:-cwn6b-gpurun-reh}"
IMG="${IMG:-cwn6b-gpurun-reh:latest}"
VENV_SP="${VENV_SP:-/tmp/b09venv/lib/python3.12/site-packages}"
RECORDER_PY="${RECORDER_PY:-}"
RECORDER_SHA256=954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a   # recorder 1.0-rc1 (README_hw)

if [[ "${1:-}" == clean ]]; then
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  docker rmi "$IMG" >/dev/null 2>&1 || true
  rm -rf "$REH"
  echo "ลบ container $NAME · image $IMG · $REH แล้ว"
  exit 0
fi
case "$REH" in "$REPO"*) echo "REH ต้องอยู่นอก repo ($REPO)" >&2; exit 2 ;; esac
[[ -f "$RECORDER_PY" ]] || { echo "ตั้ง RECORDER_PY=<พาธ recorder.py ของผู้สอน>" >&2; exit 2; }
[[ "$(sha256sum "$RECORDER_PY" | cut -d' ' -f1)" == "$RECORDER_SHA256" ]] || { echo "$RECORDER_PY sha256 ไม่ตรงของผู้สอน" >&2; exit 2; }
[[ -d "$VENV_SP/transformers" && -d "$VENV_SP/torch" && -d "$VENV_SP/peft" ]] || { echo "ไม่พบ torch/transformers/peft ใน $VENV_SP" >&2; exit 2; }
docker rm -f "$NAME" >/dev/null 2>&1 || true
rm -rf "$REH"
mkdir -p "$REH/home/hw/app" "$REH/kit" "$REH/out"
cp -a "$APP/ai" "$APP/.env.example" "$REH/home/hw/app/"
find "$REH/home/hw/app" \( -name __pycache__ -o -name .run -o -name .smoke -o -name .secrets \) -prune -exec rm -rf {} +
cp -a "$HERE/." "$REH/kit/"
install -m 0444 "$RECORDER_PY" "$REH/home/recorder.py"
chmod +x "$REH/kit/nvidia-smi"
docker build -q -t "$IMG" "$REH/kit" >/dev/null
echo "เริ่มซ้อม $(date -u +%H:%M:%SZ) · container $NAME · HOME จำลอง $REH/home"
docker run -d --name "$NAME" --memory 4g --cpus 4 -e HOME=/root \
  -v "$REH/home:/root" -v "$REH/kit:/reh:ro" -v "$REH/out:/out" \
  -v "$VENV_SP:/venv-sp:ro" -v "$REH/kit/nvidia-smi:/usr/bin/nvidia-smi:ro" \
  "$IMG" bash /reh/inner.sh >/dev/null
rc="$(docker wait "$NAME")"
docker logs "$NAME" > "$REH/out/container.log" 2>&1
echo "จบ $(date -u +%H:%M:%SZ) · container exit $rc · ผล: $REH/out (steps.txt · check_evidence*.txt · container.log)"
cat "$REH/out/steps.txt"
