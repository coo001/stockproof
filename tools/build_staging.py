"""Copy only publishable files into public-staging/ and scrub local paths. Never touches anything outside this folder."""
import re
import shutil
from pathlib import Path
root = Path(__file__).resolve().parents[1]; dst = root / 'public-staging'
if dst.exists(): shutil.rmtree(dst)
FILES = ['README.md', 'LICENSE', 'stockproof.py', 'requirements-sdk.txt', '.gitignore']
DIRS = ['src', 'tests', 'tools', 'data', 'docs']
EVIDENCE = ['control-matrix.json', 'controls.json', 'demo.json', 'demo-session.json', 'sdk-smoke.json', 'runner-smoke.json', 'runner-smoke.txt', 'tests.txt', 'alk-doctor.json', 'llm-summary.md', 'llm-qwen3-4b.json', 'llm-qwen3-1.7b.json', 'llm-hints-qwen3-1.7b.json', 'llm-hints-qwen3-4b.json', 'sdk-freeze.txt', 'install-full-failed.log']
SKIP_DIR = {'__pycache__', 'ref', '.venv', '.venv314', '.cache'}
def scrub(text):
    text = re.sub(r'<local-path>"\']+', '<local-path>', text)
    return text
def put(src, rel):
    out = dst / rel; out.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix in {'.png', '.mp4'}: shutil.copy2(src, out)
    else: out.write_text(scrub(src.read_text()))
for f in FILES:
    if (root / f).exists(): put(root / f, f)
for d in DIRS:
    for p in (root / d).rglob('*'):
        if p.is_file() and not (set(p.parts) & SKIP_DIR) and p.suffix != '.pyc': put(p, str(p.relative_to(root)))
for e in EVIDENCE:
    if (root / 'evidence' / e).exists(): put(root / 'evidence' / e, 'evidence/' + e)
print(sum(1 for p in dst.rglob('*') if p.is_file()), 'files in', dst.name)
