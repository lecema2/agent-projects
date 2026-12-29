#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker info >/dev/null
id="$(openssl rand -hex 6)"
project="knowledge-verify-$id"
envfile=".env.verify-$id"
umask 077
for k in DB_PASSWORD MYSQL_ROOT_PASSWORD REDIS_PASSWORD ALICE_TOKEN BOB_TOKEN; do
  # Export too, so an existing shell variable cannot override our isolated test credentials.
  secret="$(openssl rand -hex 24)"
  printf '%s=%s\n' "$k" "$secret" >> "$envfile"
  export "$k=$secret"
done
compose=(docker compose --project-name "$project" --env-file "$envfile" --profile verify)
cleanup() {
  if "${compose[@]}" down --volumes --remove-orphans; then rm -f "$envfile"; else
    printf 'Cleanup failed for isolated project %s. Keep %s for retry.\n' "$project" "$envfile" >&2
  fi
}
trap cleanup EXIT
"${compose[@]}" config --quiet
"${compose[@]}" up -d --wait --wait-timeout 180 mysql redis
"${compose[@]}" run --build --rm verifier
