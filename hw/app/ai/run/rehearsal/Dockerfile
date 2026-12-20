# container ซ้อม session.sh (FAKE_MODEL=1) · ไม่มี GPU · torch/transformers/peft (CPU) mount อ่านอย่างเดียวที่ /venv-sp
FROM python:3.12-slim
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends nginx ffmpeg git curl procps util-linux \
        tmux unzip ca-certificates >/dev/null && rm -rf /var/lib/apt/lists/*
ENV PYTHONPATH=/venv-sp TZ=UTC
