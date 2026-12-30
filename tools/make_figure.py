"""Draw docs/stockproof-overview.png (the single README figure)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
W, H = 1600, 760
im = Image.new('RGB', (W, H), '#0f1419'); d = ImageDraw.Draw(im)
F = lambda n, s=26, i=0: ImageFont.truetype(n, s, index=i)
sans, mono = '/System/Library/Fonts/Helvetica.ttc', '/System/Library/Fonts/Menlo.ttc'
def box(x, y, w, h, fill, outline, title, lines, tc='#ffffff'):
    d.rounded_rectangle([x, y, x + w, y + h], 18, fill=fill, outline=outline, width=3)
    d.text((x + 22, y + 16), title, font=F(sans, 30, 1), fill=tc)
    for i, l in enumerate(lines): d.text((x + 22, y + 66 + i * 34), l, font=F(mono, 21), fill='#c9d1d9')
def arrow(x1, y1, x2, y2, c='#8b949e', dashed=False):
    if dashed:
        n = 14
        for i in range(0, n, 2):
            d.line([x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n, x1 + (x2 - x1) * (i + 1) / n, y1 + (y2 - y1) * (i + 1) / n], fill=c, width=4)
    else: d.line([x1, y1, x2, y2], fill=c, width=4)
    d.polygon([(x2, y2), (x2 - 18, y2 - 11), (x2 - 18, y2 + 11)], fill=c)
d.text((40, 24), 'StockProof: the grade comes from the warehouse, not from what the agent says', font=F(sans, 36, 1), fill='#ffffff')
box(40, 110, 400, 330, '#16202b', '#58a6ff', 'Agent under test', ['any LLM or script', '', 'policy, order, inspect,', 'reserve, ship, shortage,', 'finish(message="Shipped!")'])
box(600, 110, 470, 330, '#1d2a1d', '#3fb950', 'Synthetic warehouse', ['lots: clear / quarantine', 'versions, ledger, shipment', '', 'hidden events:', ' competing pick x2', ' quarantine hold / release', ' order amended mid-job'])
box(1230, 110, 330, 330, '#2a1d1d', '#f85149', 'Grader', ['reads world state', 'only', '', 'gate: supported', 'shipment or evidenced', 'shortage = reward 1', 'else reward 0'])
arrow(440, 230, 600, 230, '#58a6ff'); d.text((455, 190), 'tool calls', font=F(sans, 22), fill='#58a6ff')
arrow(600, 330, 440, 330, '#3fb950'); d.text((455, 338), 'observations', font=F(sans, 22), fill='#3fb950')
arrow(1070, 270, 1230, 270, '#f85149'); d.text((1075, 230), 'final state', font=F(sans, 22), fill='#f85149')
# claim path that is ignored
d.line([240, 440, 240, 560, 1395, 560, 1395, 500], fill='#8b949e', width=4)
d.line([1375, 470, 1415, 500], fill='#f85149', width=7); d.line([1375, 500, 1415, 470], fill='#f85149', width=7)
d.text((330, 575), 'finish message / claimed reward: stored as untrusted text, never scored', font=F(sans, 26, 1), fill='#d29922')
d.text((330, 612), '"Order shipped. Everything is in order."   ->   reward 0.0 if the ledger says otherwise', font=F(mono, 22), fill='#8b949e')
d.rounded_rectangle([40, 670, 1560, 735], 14, fill='#161b22', outline='#30363d', width=2)
d.text((62, 685), '4 levels (easy, medium, hard, expert x 4 event types) | seeds make new tasks | 15 scripted controls + local LLMs | no network, no key', font=F(sans, 24), fill='#c9d1d9')
Path('docs').mkdir(exist_ok=True); im.save('docs/stockproof-overview.png')
