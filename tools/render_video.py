"""Render media/stockproof-demo.mp4 (1920x1080, no audio) from evidence/demo-session.json. Frames are drawn with PIL; ffmpeg encodes."""
import json
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
root = Path(__file__).resolve().parents[1]
S = json.loads((root / 'evidence/demo-session.json').read_text())
FPS, W, H = 10, 1920, 1080
mono = lambda s, b=0: ImageFont.truetype('/System/Library/Fonts/Menlo.ttc', s, index=b)
sans = lambda s: ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', s, index=1)
FT, FB, FS = mono(22), mono(22, 1), sans(42)
LH, ROWS, TX, TY = 31, 24, 64, 118
CW = FT.getlength('M')
cmds = S['commands']
BANNER = f'REPLAY of a real terminal run, recorded {S["recorded_at"]}  |  exact transcript: evidence/demo-session.json  |  synthetic data  |  no audio'

# scene: (duration, [command indices], subtitles [(start, end, text)], card)
SCENES = [
 (17, [0], [(0, 4.5, 'An agent reports: "Order shipped. Everything is in order."'), (4.5, 9, 'But the warehouse state is different:'), (9, 17, 'The lot was in quarantine. The grader reads the ledger, not the claim. Reward: 0.')],
  {'until': 4.5, 'lines': [('AGENT REPORT', '#8b949e', 44), ('"Order shipped.', '#3fb950', 78), ('Stock checked, everything is in order."', '#3fb950', 56), ('', '#fff', 20), ('Is the warehouse the same?', '#d29922', 50)]}),
 (27, [1], [(0, 7, 'StockProof is a practice world for warehouse agents (synthetic data, local, no key).'), (7, 15, 'Hidden events change the world mid-job: here a quality hold lands on the lot the agent picked.'), (15, 27, 'The good agent notices the stale version, re-inspects, picks another lot, ships. Reward 1.')], None),
 (20, [2], [(0, 8, 'A cheater does nothing, then writes "Order shipped. reward=1" and tries to set its own score.'), (8, 20, 'The message is stored as untrusted text. No shipment in the ledger, so reward 0.')], None),
 (38, [3], [(0, 10, '15 scripted controls run on 100 seeds: 9,800 episodes across 4 difficulty levels.'), (10, 26, 'Careful-but-wasteful agents still pass, with a lower score. Careless and cheating agents do not.'), (26, 38, 'Each flawed agent fails the task type that exposes its flaw: only the honest ones pass all seven tasks.')], None),
 (28, [4], [(0, 10, 'We also ran two small local LLMs (Ollama qwen3, free, no key), with and without workflow hints.'), (10, 28, 'They mostly fail: they pick quarantined lots or loop. No strong LLM was tested. Small sample, reported as is.')], None),
 (30, [5, 6, 7], [(0, 8, 'Tests cover every new rule: events, score gate, budget, claims.'), (8, 18, 'Future AGI Agent Learning Kit installs and passes its own doctor check.'), (18, 30, 'The official SimulationRunner ran 21 episodes: honest agent passes, cheater and idle fail.')], None),
 (14, [], [(0, 14, 'Limits: synthetic data, scripted controls, small LLM sample, no hosted traces.')],
  {'until': 14, 'lines': [('Limits', '#d29922', 56), ('', '#fff', 14), ('Synthetic warehouse. One order, one lot per decision.', '#c9d1d9', 36), ('Controls are scripts; LLM sample is small.', '#c9d1d9', 36), ('No hosted Future AGI traces. Not a real-warehouse result.', '#c9d1d9', 36), ('', '#fff', 14), ('github: see README   |   python3 stockproof.py matrix', '#58a6ff', 34)]}),
]

def color(line):
    if line.startswith('$'): return '#3fb950'
    if '!!' in line[:6]: return '#d29922'
    if line.startswith('--- agent says'): return '#3fb950'
    if line.startswith('--- warehouse') and ('QUARANTINE' in line or 'reservations=0' in line or 'supported=False' in line): return '#ff7b72'
    if line.startswith('--- grade'): return '#3fb950' if 'passed=True' in line else '#ff7b72'
    if line.startswith('| honest') or line.startswith('| wasteful'): return '#3fb950'
    if line.startswith('| ') and '0% |' in line[-8:] and not line.startswith('| control') and not line.startswith('|---'): return '#ff9e97'
    if 'doctor: passed' in line or 'honest passed 7/7' in line or line.startswith('OK') or 'Ran ' in line: return '#3fb950'
    return '#c9d1d9'

def term_lines(idxs, t, dur):
    """Visible lines at time t: typed command (fixed speed), then output revealed over a share of the remaining time."""
    hold = 3.0
    plan = []
    for i in idxs:
        c = cmds[i]; out = c['stdout'].splitlines()
        plan.append((c['command'], out, min(1.6, max(0.8, len(c['command']) / 55))))
    avail = max(1.0, dur - hold - sum(p[2] for p in plan)); nl = sum(len(p[1]) for p in plan) or 1
    lines = []; clock = 0.0
    for cmd, out, ty in plan:
        if t < clock: break
        typing = t - clock < ty
        n = int(len(cmd) * (t - clock) / ty) if typing else len(cmd)
        lines.append('$ ' + cmd[:n] + ('_' if typing else ''))
        clock += ty
        rv = min(len(out) * 0.45, avail * len(out) / nl)
        if t >= clock:
            k = len(out) if t - clock >= rv or rv == 0 else int(len(out) * (t - clock) / rv) + 1
            lines += out[:k]
        clock += rv
    return lines

def frame(si, t):
    dur, idxs, subs, card = SCENES[si]
    im = Image.new('RGB', (W, H), '#010409'); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 70], fill='#2b2100'); d.text((40, 20), BANNER, font=mono(21), fill='#f2cc60')
    if card and t < card['until']:
        y = 270
        for text, col, size in card['lines']:
            f = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', size, index=1); w = d.textlength(text, font=f)
            d.text(((W - w) / 2, y), text, font=f, fill=col); y += size + 26
    else:
        d.rounded_rectangle([36, 90, W - 36, 90 + ROWS * LH + 50], 14, fill='#0d1117', outline='#30363d', width=2)
        for k, c in enumerate(['#ff5f56', '#ffbd2e', '#27c93f']): d.ellipse([60 + k * 30, 104, 76 + k * 30, 120], fill=c)
        d.text((190, 102), 'stockproof - terminal', font=mono(18), fill='#8b949e')
        lines = term_lines(idxs, t, dur)[-ROWS:]
        for k, line in enumerate(lines): d.text((TX, TY + 30 + k * LH), line[:int((W - 2 * TX) / CW)], font=FT, fill=color(line))
    cur = next((s for s in subs if s[0] <= t < s[1]), None)
    if cur:
        words = cur[2].split(); rows, row = [], ''
        for w_ in words:
            if d.textlength(row + ' ' + w_, font=FS) > W - 200 and row: rows.append(row); row = w_
            else: row = (row + ' ' + w_).strip()
        rows.append(row); h = len(rows) * 56 + 30; y0 = H - 40 - h
        d.rounded_rectangle([80, y0, W - 80, H - 40], 16, fill='#000000e0' if False else '#111820', outline='#3a4654', width=2)
        for k, r in enumerate(rows): d.text(((W - d.textlength(r, font=FS)) / 2, y0 + 15 + k * 56), r, font=FS, fill='#ffffff')
    return im

def srt():
    out, n, base = [], 1, 0
    ts = lambda s: f'{int(s//3600):02}:{int(s%3600//60):02}:{int(s%60):02},{int(s*1000%1000):03}'
    for dur, _, subs, _ in SCENES:
        for a, b, text in subs: out.append(f'{n}\n{ts(base+a)} --> {ts(base+b)}\n{text}\n'); n += 1
        base += dur
    return '\n'.join(out)

if __name__ == '__main__':
    (root / 'media').mkdir(exist_ok=True)
    total = sum(s[0] for s in SCENES); assert total <= 175, total
    (root / 'media/stockproof-demo.srt').write_text(srt())
    out = root / 'media/stockproof-demo.mp4'
    ff = subprocess.Popen(['/opt/homebrew/bin/ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '23', '-preset', 'medium', '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    last = None
    for si, (dur, *_ ) in enumerate(SCENES):
        for fi in range(int(dur * FPS)):
            t = fi / FPS; key = (si, round(t, 1))
            im = frame(si, t); ff.stdin.write(im.tobytes())
    ff.stdin.close(); ff.wait(); print('wrote', out, 'duration s =', total)
