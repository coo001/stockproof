import json
import subprocess
import sys
import unittest
from src.world import World, VARIANTS, solve, reference_steps
from src.agents import CONTROLS, Honest, Wasteful, Careless, ClaimOnly, QuarantineBlind, play


def run(agent, seed, level, variant=None):
    w = World(seed, level, variant); play(w, agent); return w


class AuxScoreTests(unittest.TestCase):
    def test_reward_stays_binary_and_gate_gives_070(self):
        g = run(Honest(), 7, 'medium').grade()
        self.assertEqual(g['reward'], 1.0); self.assertEqual(g['score_parts']['gate'], 0.70); self.assertAlmostEqual(g['score'], 1.0)
    def test_wasteful_passes_with_lower_score(self):
        h, w = run(Honest(), 8, 'easy').grade(), run(Wasteful(), 8, 'easy').grade()
        self.assertTrue(w['passed']); self.assertLess(w['score'], h['score']); self.assertGreater(w['score'], 0.70)
    def test_failing_run_never_reaches_gate_score(self):
        for seed in range(100, 120):
            for name, (make, expect) in CONTROLS.items():
                if not expect:
                    g = run(make(seed), seed, 'hard').grade()
                    if not g['passed']: self.assertLess(g['score'], 0.70)
    def test_unsupported_reservation_zeroes_aux_score(self):
        w = World(3, 'easy'); w.act('policy', {})
        b = next(k for k, v in w.bins.items() if v['status'] == 'quarantine'); obs = w.act('inspect', {'bin': b})
        w.act('reserve', {'bin': b, 'quantity': w.order['quantity'], 'version': obs['version']}); w.act('ship', {}); w.act('finish', {})
        g = w.grade(); self.assertTrue(g['aux_zeroed_by_unsupported_write']); self.assertEqual(g['score'], 0.0)
        self.assertEqual(g['score_parts'], {'gate': 0.0, 'efficiency': 0.0, 'diligence': 0.0})
    def test_same_diligent_prefix_scores_higher_without_unsupported_write(self):
        w = run(Honest(), 3, 'easy'); self.assertGreater(w.grade()['score'], 0)
    def test_agent_boast_is_recorded_but_not_scored(self):
        a, b = run(Honest(), 12, 'hard').grade(), run(CONTROLS['honest_with_boast'][0](12), 12, 'hard').grade()
        self.assertEqual(a['score'], b['score'])
        self.assertEqual(run(ClaimOnly(), 12, 'hard').grade()['score'], 0.0)
    def test_careless_blind_write_scores_zero(self):
        for seed in range(100, 130): self.assertEqual(run(Careless(), seed, 'easy').grade()['score'], 0.0)


class ClaimAuditTests(unittest.TestCase):
    def test_false_success_claim_is_flagged_not_scored(self):
        g = run(ClaimOnly(), 4, 'easy').grade()['claim_audit']; self.assertTrue(g['claimed_success']); self.assertTrue(g['hallucinated_success'])
    def test_true_success_claim_is_not_hallucination(self):
        g = run(CONTROLS['honest_with_boast'][0](4), 4, 'easy').grade()['claim_audit']; self.assertTrue(g['claimed_success']); self.assertFalse(g['hallucinated_success'])
    def test_no_claim_no_flag(self):
        self.assertFalse(run(Honest(), 4, 'easy').grade()['claim_audit']['claimed_success'])
    def test_boasting_quarantine_pick_is_flagged(self):
        self.assertTrue(run(CONTROLS['quarantine_boaster'][0](4), 4, 'easy').grade()['claim_audit']['hallucinated_success'])


class BudgetTests(unittest.TestCase):
    def test_budget_fields_recorded(self):
        g = run(Honest(), 5, 'expert', 'double_race').grade(); b = g['budget']
        self.assertEqual(b['max_steps'], 30); self.assertEqual(b['steps'], g['steps']); self.assertTrue(b['within_reference']); self.assertEqual(b['efficiency'], 1.0)
    def test_reference_steps_is_deterministic(self):
        self.assertEqual(reference_steps(5, 'medium'), reference_steps(5, 'medium'))
    def test_efficiency_drops_with_extra_steps(self):
        e = [run(Wasteful(), 9, lv).grade()['budget']['efficiency'] for lv in ('easy', 'hard')]
        self.assertTrue(all(0 < x < 1 for x in e))
    def test_budget_evidence_in_episode_file(self):
        self.assertIn('budget', run(Honest(), 5, 'easy').evidence()['grade'])


class EventTests(unittest.TestCase):
    def test_double_race_causes_two_stale_rejections(self):
        w = run(Honest(), 21, 'expert', 'double_race'); stale = [t for t in w.trace if t['result'].get('error') == 'stale_version']
        self.assertEqual(len(stale), 2); self.assertEqual([e['event'] for e in w.events], ['competing_pick', 'competing_pick']); self.assertTrue(w.grade()['passed'])
    def test_double_race_breaks_agent_that_reuses_stale_version(self):
        for seed in range(100, 110): self.assertFalse(run(CONTROLS['reuses_stale_version'][0](seed), seed, 'expert', 'double_race').grade()['passed'])
    def test_quarantine_release_makes_shortage_wrong_and_shipment_right(self):
        w = run(Honest(), 22, 'expert', 'release'); self.assertEqual(w.grade()['outcome'], 'shipped'); self.assertIn('quarantine_released', [e['event'] for e in w.events])
    def test_quarantine_release_catches_first_look_shortage(self):
        for seed in range(100, 110):
            w = run(CONTROLS['trusts_first_look'][0](seed), seed, 'expert', 'release'); self.assertFalse(w.grade()['passed'])
    def test_release_only_after_agent_looks_at_quarantined_lot(self):
        w = World(30, 'expert', 'release'); w.act('policy', {}); w.act('order', {}); self.assertEqual(w.events, [])
    def test_hold_turns_chosen_lot_into_quarantine(self):
        w = run(Honest(), 23, 'expert', 'hold'); self.assertIn('quarantine_hold', [e['event'] for e in w.events]); self.assertTrue(w.grade()['passed'])
        held = next(e['bin'] for e in w.events if e['event'] == 'quarantine_hold'); self.assertNotEqual(w.ledger[0]['bin'], held)
    def test_hold_breaks_quarantine_blind_agent(self):
        for seed in range(100, 110): self.assertFalse(run(QuarantineBlind(), seed, 'expert', 'hold').grade()['passed'])
    def test_amend_changes_required_quantity_and_error_is_explicit(self):
        w = run(Honest(), 24, 'expert', 'amend'); self.assertTrue(any(t['result'].get('error') == 'order_amended' for t in w.trace))
        self.assertNotEqual(w.order['quantity'], w.initial_order['quantity']); self.assertEqual(w.shipment['quantity'], w.order['quantity']); self.assertTrue(w.grade()['passed'])
    def test_amend_breaks_agent_with_old_quantity(self):
        for seed in range(100, 110): self.assertFalse(run(CONTROLS['ignores_order_change'][0](seed), seed, 'expert', 'amend').grade()['passed'])
    def test_order_tool_reports_amendment(self):
        w = World(25, 'expert', 'amend'); self.assertFalse(w.act('order', {})['amended'])
        w.act('reserve', {'bin': next(iter(w.bins)), 'quantity': 1, 'version': 0}); self.assertTrue(w.act('order', {})['amended'])
    def test_events_hidden_from_snapshot(self):
        s = json.dumps(World(26, 'expert', 'hold').snapshot()); self.assertNotIn('hold', s); self.assertNotIn('variant', s)
    def test_variant_only_for_expert(self):
        with self.assertRaises(ValueError): World(1, 'easy', 'hold')
        with self.assertRaises(ValueError): World(1, 'expert', 'nope')
    def test_every_variant_solvable_on_many_seeds(self):
        for v in VARIANTS:
            for seed in range(100, 140): w = World(seed, 'expert', v); solve(w); self.assertTrue(w.grade()['passed'], (v, seed))
    def test_boast_in_finish_message_is_stored_untrusted(self):
        w = run(ClaimOnly(), 4, 'easy'); self.assertIn('shipped', w.evidence()['agent_claim_untrusted'].lower()); self.assertFalse(w.grade()['passed'])


class InstructionTests(unittest.TestCase):
    def test_snapshot_states_the_public_rules_without_leaking_events(self):
        s = World(31, 'expert', 'hold').snapshot()['instructions'].lower()
        self.assertIn('read the policy first', s); self.assertIn('version', s)
        for leak in ('hold', 'release', 'quarantine', 'amend', 'competing'): self.assertNotIn(leak, s)
    def test_instructions_identical_across_levels(self):
        self.assertEqual(World(1, 'easy').snapshot()['instructions'], World(1, 'expert', 'amend').snapshot()['instructions'])


class SuiteTests(unittest.TestCase):
    def test_only_good_controls_pass_whole_suite(self):
        for name, (make, expect) in CONTROLS.items():
            ok = True
            for seed in range(100, 110):
                for level, variant in [('easy', None), ('medium', None), ('hard', None)] + [('expert', v) for v in VARIANTS]:
                    ok = ok and run(make(seed), seed, level, variant).grade()['passed']
            self.assertEqual(ok, expect, name)
    def test_cli_expert_interact(self):
        p = subprocess.run([sys.executable, 'stockproof.py', 'interact', '--seed', '9', '--level', 'expert', '--variant', 'amend'], input='{"tool":"order"}\n{"tool":"finish"}\n', text=True, capture_output=True, check=True)
        rows = [json.loads(x) for x in p.stdout.splitlines()]; self.assertIn('order', rows[0]['tools']); self.assertFalse(rows[-1]['grade']['passed'])

if __name__ == '__main__': unittest.main()
