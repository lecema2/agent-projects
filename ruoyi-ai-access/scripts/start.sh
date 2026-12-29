#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker info >/dev/null
docker compose version
if [[ ! -f .env ]]; then
  umask 077
  for k in DB_PASSWORD MYSQL_ROOT_PASSWORD REDIS_PASSWORD ALICE_TOKEN BOB_TOKEN; do
    printf '%s=%s\n' "$k" "$(openssl rand -hex 24)"
  done > .env
fi
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 300 mysql redis app
echo "Knowledge service is ready; local secrets are in .env"
