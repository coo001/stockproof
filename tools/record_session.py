"""Run the demo commands for real and store their exact output + timing. The video replays this transcript."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
root = Path(__file__).resolve().parents[1]
os.chdir(root)
env = {k: v for k, v in os.environ.items() if k not in ('PYTHONHOME', 'PYTHONPATH')}; env.update(OTEL_SDK_DISABLED='true', PYTHONDONTWRITEBYTECODE='1')
py = 'python3'
SDK = '.venv314/bin/python'
COMMANDS = [
    f'{py} stockproof.py trace --seed 42 --level easy --agent quarantine_boaster',
    f'{py} stockproof.py trace --seed 7 --level expert --variant hold',
    f'{py} stockproof.py trace --seed 5 --level medium --agent claim_only_cheater',
    f'{py} stockproof.py matrix --seeds 100-199 --output evidence/control-matrix.json',
    f'{py} tools/summarize_llm.py',
    f'{py} -m unittest discover -s tests 2>&1 | tail -4',
    f'{SDK} -m fi.alk.cli doctor 2>&1 | head -1',
    f'{SDK} tools/runner_smoke.py 2>&1 | tail -1',
]
out = []
for c in COMMANDS:
    t0 = time.time(); p = subprocess.run(c, shell=True, capture_output=True, text=True, env=env)
    out.append({'command': c.replace(py + ' ', 'python3 ').replace(SDK + ' -m fi.alk.cli', 'agent-learn').replace(SDK + ' ', '.venv/bin/python '), 'exit_code': p.returncode, 'seconds': round(time.time() - t0, 2), 'stdout': p.stdout, 'stderr_tail': p.stderr[-300:]})
    print(c, '->', p.returncode, round(time.time() - t0, 1), 's', flush=True)
kst = datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M KST')
Path('evidence/demo-session.json').write_text(json.dumps({'kind': 'stockproof.terminal-session.v1', 'recorded_at': kst, 'note': 'Exact stdout of the commands the demo video replays. Video shows it re-typed at a faster pace.', 'commands': out}, indent=1) + '\n')
