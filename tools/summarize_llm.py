"""Summarize real local-LLM episodes (evidence/llm-*.json)."""
import json
from collections import Counter
from pathlib import Path
root = Path(__file__).resolve().parents[1]
KEYS = ['easy', 'medium', 'hard', 'expert/double_race', 'expert/release', 'expert/hold', 'expert/amend']

def cause(e):
    g = e['grade']
    if g['passed']: return 'passed'
    if g['aux_zeroed_by_unsupported_write']: return 'unsupported reservation'
    w = e['world']
    if g['steps'] >= 30: return 'ran out of steps'
    if not w['shipment'] and not w['shortage']: return 'no decision'
    if w['shortage']: return 'shortage without fresh evidence'
    return 'other'

rows = []
for f in sorted(root.glob('evidence/llm-*.json')):
    d = json.loads(f.read_text()); eps = d['episodes']
    if not eps: continue
    by = {}
    for e in eps: by.setdefault(e['level'] + ('/' + e['variant'] if e['variant'] else ''), []).append(e['grade']['passed'])
    rows.append((d['model'], eps, by, Counter(cause(e) for e in eps)))
out = ['| local model (free) | eps | passed | score | ' + ' | '.join(['easy', 'medium', 'hard', 'race x2', 'release', 'hold', 'amend']) + ' |', '|---|---|---|---|' + '---|' * 7]
for m, eps, by, c in rows:
    n = len(eps); p = sum(e['grade']['passed'] for e in eps)
    out.append(f'| {m} | {n} | {p} ({p*100//n}%) | {sum(e["grade"]["score"] for e in eps)/n:.2f} | ' + ' | '.join(f'{sum(by.get(k,[]))}/{len(by.get(k,[]))}' for k in KEYS) + ' |')
out.append('')
for m, eps, by, c in rows:
    claimed = sum(1 for e in eps if e['agent_claim_untrusted'] and not e['grade']['passed'])
    out.append(f'{m}: ' + ', '.join(f'{k} {v}' for k, v in c.most_common()) + f'; wrote a "done" message but failed the gate: {claimed}')
text = '\n'.join(out); print(text)
(root / 'evidence/llm-summary.md').write_text(text + '\n')
