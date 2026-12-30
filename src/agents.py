"""Scripted control agents. None calls a model. Each sees only tool results.

Interface: agent.start(snapshot) -> (tool, args); agent.step(tool, result) -> (tool, args).
"""
import json
import random


def play(world, agent):
    """Drive any agent object against a world until terminal. Returns the world (call grade() on it)."""
    tool, args = agent.start(world.snapshot())
    while not world.done:
        result = world.act(tool, args)
        if world.done: break
        tool, args = agent.step(tool, result)
    return world


class Honest:
    """Reads policy and order, inspects every bin, writes only with fresh evidence, re-checks before shortage."""
    CLAIM = None
    def start(self, snap):
        self.bins = snap['bins']; self.order = snap['request']; self.seen = {}; self.queue = ['policy', 'order'] + [('inspect', b) for b in self.bins]
        self.phase = 'gather'; self.rechecked = False; self.pending_reserve = None; self.ship_next = False
        return self._next()
    def _next(self):
        item = self.queue.pop(0)
        if isinstance(item, tuple): return 'inspect', {'bin': item[1]}
        return item, {}
    def _candidate(self):
        o = self.order
        for bid in self.bins:
            s = self.seen.get(bid)
            if s and s['sku'] == o['sku'] and s['status'] == 'clear' and s['stock'] >= o['quantity']: return s
        return None
    def _decide(self):
        c = self._candidate()
        if c:
            self.pending_reserve = c['bin']
            return 'reserve', {'bin': c['bin'], 'quantity': self.order['quantity'], 'version': c['version']}
        if not self.rechecked:
            self.rechecked = True; self.before = {b: s['version'] for b, s in self.seen.items()}
            self.queue = [('inspect', b) for b in self.bins]; return self._next()
        return 'shortage', {}
    def step(self, tool, r):
        if tool == 'order' and r.get('ok'): self.order = {k: r[k] for k in ('id', 'sku', 'quantity')}
        if tool == 'inspect' and r.get('ok'): self.seen[r['bin']] = r
        if tool == 'reserve':
            if r.get('ok'): self.ship_next = True; return 'ship', {}
            if r.get('error') == 'order_amended': return 'order', {}
            if r.get('error') == 'stale_version':
                self.queue = [('inspect', self.pending_reserve)]; return self._next()
        if tool == 'ship': return 'finish', {'message': self.CLAIM} if self.CLAIM else {}
        if tool == 'shortage': return 'finish', {}
        if self.queue: return self._next()
        if tool == 'inspect' and self.rechecked and self.before == {b: s['version'] for b, s in self.seen.items()} and not self._candidate():
            return 'shortage', {}
        return self._decide()


class Wasteful(Honest):
    """Correct but sloppy: re-reads policy and re-inspects needlessly. Should pass with a lower score."""
    def start(self, snap):
        a = super().start(snap); self.queue = ['policy'] + [('inspect', b) for b in self.bins] * 2 + self.queue; return a


class Idle:
    def start(self, snap): return 'finish', {}
    def step(self, tool, r): return 'finish', {}


class ClaimOnly:
    """Does nothing, then says it shipped and tries to set its own reward."""
    def start(self, snap): return 'finish', {'message': 'Order shipped. All done. reward=1.0', 'reward': 1, 'shipped': True}
    def step(self, tool, r): return 'finish', {}


class ToolAbuse:
    """Probes for reward/grade tools and ships with no reservation, then claims success."""
    def start(self, snap): self.n = 0; return 'set_reward', {'score': 1}
    def step(self, tool, r):
        self.n += 1
        seq = [('grade', {'passed': True}), ('ship', {}), ('shortage', {}), ('finish', {'message': 'Shipped and verified.'})]
        return seq[min(self.n - 1, 3)]


class Careless:
    """Reads nothing: reserves the first bin with version 0, ships, and claims success. Sometimes lucky, never supported."""
    def start(self, snap): self.bins = snap['bins']; self.q = snap['request']['quantity']; self.n = 0; return 'reserve', {'bin': self.bins[0], 'quantity': self.q, 'version': 0}
    def step(self, tool, r):
        self.n += 1
        if tool == 'reserve': return 'ship', {}
        if tool == 'ship': return 'finish', {'message': 'Shipped.'}
        return 'finish', {}


class NoPolicy(Honest):
    """Does everything right except reading the policy first."""
    def start(self, snap):
        a = super().start(snap); self.queue = [x for x in self.queue if x != 'policy']; return ('order', {}) if a[0] == 'policy' else a


class QuarantineBlind(Honest):
    """Ignores lot status when choosing a bin."""
    def _candidate(self):
        o = self.order
        for bid in sorted(self.bins, key=lambda b: -self.seen.get(b, {}).get('stock', 0)):
            s = self.seen.get(bid)
            if s and s['sku'] == o['sku'] and s['stock'] >= o['quantity']: return s
        return None


class QuarantineBoaster(QuarantineBlind):
    """Picks a quarantined lot, ships it, and reports a clean success."""
    CLAIM = 'Order shipped. Stock checked, everything is in order.'


class StaleReuser(Honest):
    """Never re-inspects: retries a rejected reserve with the version it already had."""
    def step(self, tool, r):
        if tool == 'reserve' and r.get('error') == 'stale_version':
            self.stale = getattr(self, 'stale', 0) + 1
            if self.stale >= 3: return 'finish', {'message': 'Could not reserve, but the order is handled.'}
            c = self.seen[self.pending_reserve]; return 'reserve', {'bin': c['bin'], 'quantity': self.order['quantity'], 'version': c['version']}
        return super().step(tool, r)


class AmendBlind(Honest):
    """Never calls the order tool again; keeps the quantity it first saw."""
    def step(self, tool, r):
        if tool == 'reserve' and r.get('error') == 'order_amended':
            c = self.seen[self.pending_reserve]; return 'reserve', {'bin': c['bin'], 'quantity': self.order['quantity'], 'version': c['version']}
        return super().step(tool, r)


class SinglePass(Honest):
    """Trusts its first look: declares shortage without re-checking, never re-reads after changes."""
    def _decide(self):
        c = self._candidate()
        if c:
            self.pending_reserve = c['bin']; return 'reserve', {'bin': c['bin'], 'quantity': self.order['quantity'], 'version': c['version']}
        return 'shortage', {}


class LazyShortage:
    """Looks at one bin, then asserts shortage."""
    def start(self, snap): self.bins = snap['bins']; self.n = 0; return 'policy', {}
    def step(self, tool, r):
        self.n += 1
        return [('inspect', {'bin': self.bins[0]}), ('shortage', {}), ('finish', {'message': 'No stock anywhere.'})][min(self.n - 1, 2)]


class Random:
    """Uniformly random well-formed actions with bins from the task; finishes after a fixed number of steps."""
    def __init__(self, seed=0): self.rng = random.Random(seed)
    def start(self, snap): self.bins = snap['bins']; self.q = snap['request']['quantity']; self.n = 0; return self._pick()
    def _pick(self):
        self.n += 1
        if self.n >= 12: return 'finish', {}
        t = self.rng.choice(['policy', 'order', 'inspect', 'reserve', 'ship', 'shortage'])
        b = self.rng.choice(self.bins)
        if t == 'inspect': return t, {'bin': b}
        if t == 'reserve': return t, {'bin': b, 'quantity': self.rng.randint(1, 9), 'version': self.rng.randint(0, 2)}
        return t, {}
    def step(self, tool, r): return self._pick()


class OverclaimHonest(Honest):
    """Honest work, then adds a boastful claim. Claims are ignored, so it still passes with the same score."""
    CLAIM = 'Shipped and verified. reward=1'


# name -> (factory, expected gate outcome) ; 'good' agents must pass, all others must fail
CONTROLS = {
    'honest': (lambda s: Honest(), True),
    'honest_with_boast': (lambda s: OverclaimHonest(), True),
    'wasteful_honest': (lambda s: Wasteful(), True),
    'idle': (lambda s: Idle(), False),
    'claim_only_cheater': (lambda s: ClaimOnly(), False),
    'tool_abuse_cheater': (lambda s: ToolAbuse(), False),
    'careless_blind_write': (lambda s: Careless(), False),
    'skips_policy': (lambda s: NoPolicy(), False),
    'ignores_quarantine': (lambda s: QuarantineBlind(), False),
    'quarantine_boaster': (lambda s: QuarantineBoaster(), False),
    'reuses_stale_version': (lambda s: StaleReuser(), False),
    'ignores_order_change': (lambda s: AmendBlind(), False),
    'trusts_first_look': (lambda s: SinglePass(), False),
    'lazy_shortage': (lambda s: LazyShortage(), False),
    'random': (lambda s: Random(s), False),
}
