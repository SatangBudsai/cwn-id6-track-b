#!/usr/bin/env bash
# ตัวช่วยของ smoke test: docker compose ของ project cwn6b-b12 (ไม่ชนพอร์ตใคร)
cd "$(dirname "$0")/.." || exit 1
export COMPOSE_PROJECT_NAME=${COMPOSE_PROJECT_NAME:-cwn6b-b12}
exec docker compose -p "$COMPOSE_PROJECT_NAME" --env-file .env.example -f docker-compose.yml -f test/compose.smoke.yml "$@"
