#!/bin/bash
# Runs the pretend agent. Start the gateway first with ./start.sh
cd "$(dirname "$0")"
set -a
source .env
set +a
.venv/bin/python demo_agent.py
