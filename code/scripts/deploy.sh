#!/usr/bin/env bash
# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
# Deploy PO Partner from the Mac to the home server.
#
# In order:
#   1. mirror code/ into the server workspace with rsync: the server holds exactly
#      what runs (build artefacts excluded, the server's .env protected);
#   2. docker compose build in that workspace; the portal image's build stage runs the portal's
#      type-check, lint and unit tests, so a failing portal stops here (M15);
#   3. stop the scheduler, so no analysis runs beside the tests, then
#      docker compose run --rm test: the suite runs inside the backend image; a failure
#      restarts the scheduler that ran before and stops here, so a broken build never reaches `up`;
#   4. docker compose up -d, then docker compose ps -a so the result is visible.
#
# Connection details come from private/.env at the repository root (one level above
# code/): DEPLOY_SSH (user@host), DEPLOY_SSH_KEY, DEPLOY_PATH. This script never
# writes the server's .env:
# it is placed once by hand (plans/airtable-ingest-processing/00-server-sandbox-deploy-loop.md).
#
# Usage, from anywhere: code/scripts/deploy.sh
set -euo pipefail

code_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
env_file="$(cd "$code_root/.." && pwd)/private/.env"
[[ -f "$env_file" ]] || { echo "missing $env_file (copy code/.env.example there)" >&2; exit 1; }

# Read one key from private/.env without exporting the rest of the file.
read_env() { sed -n "s/^$1=//p" "$env_file" | head -n 1; }

deploy_ssh="$(read_env DEPLOY_SSH)"
deploy_key="$(read_env DEPLOY_SSH_KEY)"
deploy_path="$(read_env DEPLOY_PATH)"
for name in DEPLOY_SSH DEPLOY_SSH_KEY DEPLOY_PATH; do
  [[ -n "$(read_env "$name")" ]] || { echo "$name is not set in private/.env" >&2; exit 1; }
done
deploy_key="${deploy_key/#\~/$HOME}"   # allow ~ in the key path

ssh_options=(-i "$deploy_key" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10)
remote() { ssh "${ssh_options[@]}" "$deploy_ssh" "$@"; }

# Safety for rsync --delete: the workspace must exist on the server and be either
# empty or already ours (it holds our compose.yaml). Anything else is refused.
case "$deploy_path" in ""|/|/opt|/home) echo "refusing DEPLOY_PATH='$deploy_path'" >&2; exit 1 ;; esac
remote "test -d '$deploy_path' && { [ -z \"\$(ls -A '$deploy_path' | grep -v '^\.env$')\" ] || test -f '$deploy_path/compose.yaml'; }" \
  || { echo "DEPLOY_PATH '$deploy_path' is missing, or holds something that is not ours" >&2; exit 1; }

# 1. Mirror code/. Secrets live outside it; the server's .env is never deleted.
rsync -az --delete \
  --exclude '.venv' --exclude 'node_modules' --exclude 'dist' \
  --exclude '__pycache__' --exclude '.pytest_cache' --exclude '.ruff_cache' --exclude '.DS_Store' \
  --filter 'protect .env' \
  -e "ssh ${ssh_options[*]}" \
  "$code_root/" "$deploy_ssh:$deploy_path/"
echo "synced to $deploy_ssh:$deploy_path"

# 2. Build.  3. Tests gate the deploy.  4. Start and show the result.
remote "cd '$deploy_path' && docker compose build && docker compose stop scheduler \
  && { docker compose run --rm test || { docker compose start scheduler; exit 1; }; } \
  && docker compose up -d && docker compose ps -a"
