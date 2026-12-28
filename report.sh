#!/bin/bash
# Measures the guard with the real AI model. Ollama must be running.
cd "$(dirname "$0")"
if [ -f .env ]; then
  set -a
  source .env
  set +a
fi
.venv/bin/python -m evaluation.run_report
