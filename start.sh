#!/bin/bash
# Starts the gateway (port 8000) and the approval page (port 3000).
# Press Ctrl+C to stop both.
set -e
cd "$(dirname "$0")"

set -a # share the keys in .env with the programs started below
source .env
set +a

.venv/bin/uvicorn gateway.main:app --host 127.0.0.1 --port 8000 &
gateway=$!
trap 'kill $gateway' EXIT

echo "Approval page: http://localhost:3000"
echo "Reviewer key:  $REVIEWER_KEY"
cd web
npm run dev
