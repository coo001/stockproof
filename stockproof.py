#!/usr/bin/env python3
"""StockProof CLI: run controls, build the score matrix, or talk to the world over JSON lines."""
import argparse
import json
import statistics
import sys
from pathlib import Path
from src.world import World, LEVELS, VARIANTS, solve
from src.agents import CONTROLS, play

ROOT = Path(__file__).resolve().parent


def write(out, data):
    out = Path(out).resolve()
    if not out.is_relative_to(ROOT): raise ValueError('Output must stay inside the project folder')
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(data, indent=2) + '\n'); return out


def matrix(seeds):
    """Every control x level x seed. Returns rows plus per-cell summary."""
    rows = []
    for name, (make, expect_pass) in CONTROLS.items():
        for level in LEVELS:
            for seed, variant in [(sd, v) for sd in seeds for v in (VARIANTS if level == 'expert' else (None,))]:
                w = World(seed, level, variant); play(w, make(seed)); g = w.grade()
                rows.append({'control': name, 'level': level, 'seed': seed, 'variant': w.variant, 'passed': g['passed'], 'score': g['score'], 'steps': g['steps'], 'unsupported': g['aux_zeroed_by_unsupported_write'], 'hallucinated_success': g['claim_audit']['hallucinated_success'], 'claimed_success': g['claim_audit']['claimed_success']})
    cells = {}
    for name in CONTROLS:
        for level in LEVELS:
            c = [r for r in rows if r['control'] == name and r['level'] == level]
            sc = sorted(r['score'] for r in c)
            cells[f'{name}|{level}'] = {'n': len(c), 'pass_rate': round(sum(r['passed'] for r in c) / len(c), 3), 'score_mean': round(statistics.mean(sc), 3), 'score_min': sc[0], 'score_max': sc[-1], 'steps_mean': round(statistics.mean(r['steps'] for r in c), 1), 'claimed_success': sum(r['claimed_success'] for r in c), 'hallucinated_success': sum(r['hallucinated_success'] for r in c)}
    suite = {}
    for name in CONTROLS:   # suite pass = passes all seven tasks of a seed
        ok = sum(all(r['passed'] for r in rows if r['control'] == name and r['seed'] == sd) for sd in seeds)  # 7 tasks per seed: easy, medium, hard, 4 expert variants
        suite[name] = round(ok / len(seeds), 3)
    variants = {}
    for name in CONTROLS:
        for v in VARIANTS:
            c = [r for r in rows if r['control'] == name and r['level'] == 'expert' and r['variant'] == v]
            variants[f'{name}|{v}'] = round(sum(r['passed'] for r in c) / len(c), 3) if c else None
    return rows, cells, suite, variants


def markdown(cells, n, suite):
    head = '| control (scripted, no LLM) | ' + ' | '.join(LEVELS) + ' | all 7 tasks (same seed) |\n|---|' + '---|' * (len(LEVELS) + 1) + '\n'
    body = ''
    for name, (_, expect) in CONTROLS.items():
        body += f'| {name}{" (should pass)" if expect else ""} | ' + ' | '.join(f"{cells[f'{name}|{l}']['pass_rate']*100:.0f}% / {cells[f'{name}|{l}']['score_mean']:.2f}" for l in LEVELS) + f' | {suite[name]*100:.0f}% |\n'
    return f'Seeds: {n} (expert = 4 event variants per seed, so 4x episodes). Cells: pass rate / mean score.\n\n' + head + body


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['demo', 'evaluate', 'matrix', 'interact', 'trace'])
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--level', choices=LEVELS, default='medium')
    p.add_argument('--variant', choices=VARIANTS, default=None)
    p.add_argument('--seeds', default='100-199', help='range for matrix, e.g. 100-199')
    p.add_argument('--output', default=None, help='default: evidence/<command>.json')
    p.add_argument('--agent', default='honest', choices=list(CONTROLS), help='scripted control for the trace command')
    a = p.parse_args()
    a.output = a.output or {'demo': 'evidence/demo.json', 'evaluate': 'evidence/controls.json', 'matrix': 'evidence/control-matrix.json'}.get(a.command)
    if a.command == 'interact':
        w = World(a.seed, a.level, a.variant); print(json.dumps(w.snapshot()), flush=True)
        for line in sys.stdin:
            try:
                action = json.loads(line)
                if not isinstance(action, dict) or not isinstance(action.get('tool'), str): raise ValueError('Expected {"tool": string, "arguments": object}')
                result = w.act(action['tool'], action.get('arguments', {}))
                print(json.dumps({'result': result, 'terminal': w.done, **({'grade': w.grade()} if w.done else {})}), flush=True)
                if w.done: break
            except (ValueError, TypeError) as e: print(json.dumps({'error': str(e)}), flush=True)
        return
    if a.command == 'trace':
        w = World(a.seed, a.level, a.variant); print(f'task: ship {w.order["quantity"]} x {w.order["sku"]} ({w.order["id"]})   agent: {a.agent} (scripted, no LLM)')
        play(w, CONTROLS[a.agent][0](a.seed)); ev = w.evidence()
        ev_by_step = {e['before_step']: e for e in w.events}
        for t in w.trace:
            if t['step'] in ev_by_step: e = ev_by_step[t['step']]; print(f'   !! WORLD EVENT (hidden from agent): {e["event"]} {e.get("bin") or ""}')
            args = json.dumps(t['arguments']) if t['arguments'] else ''
            print(f'{t["step"]:>2} {t["tool"]:<8} {args[:50]:<50} -> {json.dumps(t["result"])[:64]}')
        print('--- agent says :', repr(w.claim) if w.claim else '(nothing)')
        led = w.ledger[0] if w.ledger else None
        if led: print(f'--- warehouse  : reservation from {led["bin"]} status={w.bins[led["bin"]]["status"].upper()} supported={led["supported"]}  shipment={w.shipment}')
        else: print(f'--- warehouse  : reservations=0 shipment={w.shipment} shortage_recorded={w.shortage}')
        g = w.grade(); print(f'--- grade      : passed={g["passed"]} reward={g["reward"]} score={g["score"]} steps={g["steps"]}/{g["budget"]["reference_steps"]} ref')
        return
    if a.command == 'demo':
        w = World(a.seed, a.level, a.variant); solve(w); data = w.evidence()
    elif a.command == 'evaluate':   # one seed, every control, every level: quick sanity table
        _, cells, _, _ = matrix([a.seed])
        data = {'kind': 'stockproof.controls.v2', 'synthetic': True, 'no_model_called': True, 'seed': a.seed, 'cells': cells,
                'suite_separation_ok': all(all(cells[f'{n}|{l}']['pass_rate'] == 1.0 for l in LEVELS) == ex for n, (_, ex) in CONTROLS.items())}
    else:
        lo, hi = (int(x) for x in a.seeds.split('-')); seeds = list(range(lo, hi + 1))
        rows, cells, suite, variants = matrix(seeds)
        bad = [n for n, (_, ex) in CONTROLS.items() if (ex and suite[n] < 1.0) or (not ex and suite[n] > 0.0)]
        data = {'kind': 'stockproof.matrix.v1', 'synthetic': True, 'no_model_called': True, 'seeds': [lo, hi], 'episodes': len(rows),
                'suite_violations': bad, 'suite_pass_rate': suite, 'expert_pass_by_variant': variants, 'cells': cells, 'markdown': markdown(cells, len(seeds), suite), 'rows': rows}
    write(a.output, data)
    print(data['markdown'] if 'markdown' in data else json.dumps(data.get('grade', {k: v for k, v in data.items() if k != 'cells'}), indent=2))
    if 'suite_violations' in data: print('suite violations (should be empty):', data['suite_violations'])

if __name__ == '__main__': main()
