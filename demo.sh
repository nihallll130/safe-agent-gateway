#!/bin/bash
# Runs the pretend agents. Start the gateway first with ./start.sh
# ./demo.sh flood shows the rate limit.
cd "$(dirname "$0")"
set -a
source .env
set +a
.venv/bin/python demo_agent.py "$@"
