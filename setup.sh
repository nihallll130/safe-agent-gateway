#!/bin/bash
# Run once: installs everything and creates your two secret keys.
set -e
cd "$(dirname "$0")"

python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
(cd web && npm install)

if [ ! -f .env ]; then
  (
    umask 077 # only you can read the file
    echo "AGENT_KEY=$(openssl rand -hex 16)" > .env
    echo "REVIEWER_KEY=$(openssl rand -hex 16)" >> .env
  )
fi
echo "Ready. Now run ./start.sh"
