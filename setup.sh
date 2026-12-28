#!/bin/bash
# Run once: installs everything and creates your two secret keys.
set -e
cd "$(dirname "$0")"

python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
(cd web && npm install)

# Adds each secret key that is not in .env yet. It never changes an old one.
umask 077 # only you can read the file
touch .env
for name in SUPPORT_AGENT_KEY FINANCE_AGENT_KEY REVIEWER_KEY; do
  if ! grep -q "^$name=" .env; then
    echo "$name=$(openssl rand -hex 16)" >> .env
  fi
done

echo "Ready. The prompt injection check needs Ollama, from https://ollama.com"
echo "Then run: ollama pull gemma3:4b"
echo "After that, run ./start.sh"
