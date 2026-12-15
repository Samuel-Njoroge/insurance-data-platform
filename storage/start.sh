#!/usr/bin/env bash
# Start RustFS and load the source files from it instead of the local folder.
# The first run creates keys in the repository's .env file, creates the bucket and
# uploads the CSV files from ingestion/data/raw.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
env_file="$root/.env"

# Add each setting the .env file doesn't have yet, so existing values are kept.
add_setting() {
  grep -q "^$1=" "$env_file" 2>/dev/null || echo "$1=$2" >> "$env_file"
}
touch "$env_file" && chmod 600 "$env_file"
grep -q "^AWS_ACCESS_KEY_ID=" "$env_file" || printf '\n# S3-compatible storage for the source files, from storage/start.sh.\n# Remove SOURCE_FILES_URL to load from ingestion/data/raw again.\n' >> "$env_file"
add_setting SOURCE_FILES_URL "s3://coverhouse/raw"
add_setting AWS_ENDPOINT_URL "http://127.0.0.1:9000"
add_setting AWS_REGION "us-east-1"
add_setting AWS_ACCESS_KEY_ID "coverhouse-$(openssl rand -hex 6)"
add_setting AWS_SECRET_ACCESS_KEY "$(openssl rand -hex 24)"

docker compose --env-file "$env_file" -f "$root/storage/compose.yaml" up -d --wait
"$root/venv/bin/python" "$root/storage/upload.py" --only-new

echo "RustFS is running. S3 API: http://127.0.0.1:9000, console: http://127.0.0.1:9001/rustfs/console/"
echo "Sign in to the console with AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY from .env."
