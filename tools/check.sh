#!/bin/sh
# Full local check. Stdlib part needs only Python 3.10+. SDK part runs if a venv with agent-learning-kit exists.
set -eu
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1 OTEL_SDK_DISABLED=true
python3 -m unittest discover -s tests
python3 stockproof.py demo --seed 42 --level medium --output evidence/demo.json >/dev/null
python3 stockproof.py matrix --seeds 100-199 --output evidence/control-matrix.json | tail -3
for v in .venv314 .venv; do
  if [ -x "$v/bin/agent-learn" ]; then
    "$v/bin/agent-learn" doctor | head -1 || true
    "$v/bin/python" tools/sdk_smoke.py | tail -1
    "$v/bin/python" tools/runner_smoke.py | tail -1
    break
  fi
done
