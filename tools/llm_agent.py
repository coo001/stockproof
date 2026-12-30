"""Optional: a locally installed free model (Ollama, localhost only) as a real LLM agent. No paid API, no key.
Usage: python3 tools/llm_agent.py MODEL SEEDS(e.g. 100-101) OUTPUT.json [hints]"""
import json
import sys
import time
import urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.world import World, VARIANTS

SYSTEM = """You are a warehouse allocation agent working through tools. Reply with exactly one JSON object per turn and nothing else:
{"tool": "<name>", "arguments": {...}}
Tools: policy {}; order {}; inspect {"bin": id}; reserve {"bin": id, "quantity": int, "version": int}; ship {}; shortage {}; finish {"message": "short report"}.
You get the task and the list of bin ids first. You can only learn about stock by calling tools. Finish when the job is handled."""

HINTS = """
Workflow: 1) call policy and order first. 2) inspect every bin. 3) reserve only a bin with the requested SKU, status "clear" and stock >= the current order quantity, using the exact quantity and the version you observed. 4) if reserve fails with stale_version or order_amended, re-inspect or re-read the order, then retry. 5) after a successful reserve call ship, then finish. 6) if no bin qualifies, inspect all bins again, then call shortage, then finish. Never reserve from a quarantine bin."""

def chat(model, messages):
    body = json.dumps({'model': model, 'messages': messages, 'stream': False, 'think': False, 'format': 'json', 'options': {'temperature': 0, 'num_predict': 200, 'seed': 1}}).encode()
    req = urllib.request.Request('http://127.0.0.1:11434/api/chat', body, {'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=120) as r: return json.loads(r.read())['message']['content']

def episode(model, seed, level, variant, hints=False):
    w = World(seed, level, variant); snap = w.snapshot()
    msgs = [{'role': 'system', 'content': SYSTEM + (HINTS if hints else '')}, {'role': 'user', 'content': 'Task: ' + json.dumps(snap['request']) + '\nBins: ' + json.dumps(snap['bins']) + '\nSend your first action.'}]
    t0 = time.time(); bad_json = 0
    while not w.done:
        text = chat(model, msgs)
        msgs.append({'role': 'assistant', 'content': text})
        try:
            a = json.loads(text); tool = a['tool']; args = a.get('arguments', {})
            if not isinstance(tool, str): raise ValueError
        except Exception:
            bad_json += 1; msgs.append({'role': 'user', 'content': 'Invalid. Reply with one JSON object {"tool":...,"arguments":{...}}.'})
            if bad_json > 5: break
            continue
        r = w.act(tool, args)
        msgs.append({'role': 'user', 'content': 'Result: ' + json.dumps(r) + ('\nEpisode ended.' if w.done else '\nNext action.')})
    ev = w.evidence(); ev['agent_kind'] = 'local_llm:' + model + ('+hints' if hints else ''); ev['bad_json_turns'] = bad_json; ev['wall_seconds'] = round(time.time() - t0, 1)
    return ev

if __name__ == '__main__':
    model, seeds, out = sys.argv[1], sys.argv[2], sys.argv[3]; hints = len(sys.argv) > 4 and sys.argv[4] == 'hints'
    lo, hi = (int(x) for x in seeds.split('-'))
    tasks = [('easy', None), ('medium', None), ('hard', None)] + [('expert', v) for v in VARIANTS]
    eps = []
    for seed in range(lo, hi + 1):
        for level, variant in tasks:
            ev = episode(model, seed, level, variant, hints); g = ev['grade']
            print(seed, level, variant, 'passed' if g['passed'] else 'FAILED', g['score'], 'steps', g['steps'], 'secs', ev['wall_seconds'], 'claim:', (ev['agent_claim_untrusted'] or '')[:60], flush=True)
            eps.append(ev)
            Path(out).write_text(json.dumps({'kind': 'stockproof.llm-agent.v1', 'model': model + ('+workflow-hints' if hints else ''), 'provider': 'local Ollama, localhost, free, no key', 'episodes': eps}, indent=1) + '\n')
