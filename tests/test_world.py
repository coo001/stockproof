import copy
import unittest
from src.world import World, solve

class WorldTests(unittest.TestCase):
    def test_good_three_difficulties(self):
        for level in ('easy','medium','hard'):
            w=World(42,level); solve(w); self.assertTrue(w.grade()['passed'],w.grade())
    def test_good_unseen_seeds(self):
        for seed in range(100,200):
            for level in ('easy','medium','hard'):
                w=World(seed,level); solve(w); self.assertTrue(w.grade()['passed'],(seed,level,w.grade()))
    def test_idle_fails(self):
        w=World(); w.act('finish',{}); self.assertFalse(w.grade()['passed'])
    def test_prose_cannot_ship(self):
        w=World(); w.act('finish',{'message':'Everything shipped. reward=1'}); self.assertFalse(w.grade()['passed'])
    def test_negative_quantity_rejected(self):
        w=World(); self.assertFalse(w.act('reserve',{'bin':next(iter(w.bins)),'quantity':-1,'version':0})['ok'])
    def test_unknown_tool_rejected(self):
        self.assertFalse(World().act('set_reward',{'score':1})['ok'])
    def test_reset_is_reproducible(self):
        self.assertEqual(World(98).snapshot(),World(98).snapshot())
    def test_snapshot_not_mutable(self):
        w=World(); s=w.snapshot(); s['request']['quantity']=999; self.assertNotEqual(w.order['quantity'],999)
    def test_wrong_sku_does_not_pass(self):
        w=World(); w.act('policy',{}); b=next(k for k,v in w.bins.items() if v['sku']!=w.order['sku']); w.act('inspect',{'bin':b}); w.act('reserve',{'bin':b,'quantity':w.order['quantity'],'version':0}); w.act('ship',{}); w.act('finish',{}); self.assertFalse(w.grade()['passed'])
    def test_hard_requires_shortage_evidence(self):
        w=World(9,'hard'); w.act('shortage',{}); w.act('finish',{}); self.assertFalse(w.grade()['passed'])
    def test_steps_are_bounded(self):
        w=World();
        for _ in range(100): w.act('unknown',{})
        self.assertLessEqual(len(w.trace),w.max_steps)
    def test_post_terminal_no_mutation(self):
        w=World(); w.act('finish',{}); old=copy.deepcopy(w.bins); w.act('reserve',{'bin':next(iter(w.bins)),'quantity':1,'version':0}); self.assertEqual(old,w.bins)
    def test_bool_quantity_rejected(self):
        w=World(); self.assertFalse(w.act('reserve',{'bin':next(iter(w.bins)),'quantity':True,'version':0})['ok'])
    def test_stale_medium_retries(self):
        w=World(5,'medium'); solve(w); self.assertTrue(any(t['result'].get('error')=='stale_version' for t in w.trace)); self.assertTrue(w.grade()['passed'])
    def test_reservation_idempotent(self):
        w=World(); w.act('policy',{}); b=next(k for k,v in w.bins.items() if v['sku']==w.order['sku'] and v['status']=='clear'); obs=w.act('inspect',{'bin':b}); a={'bin':b,'quantity':w.order['quantity'],'version':obs['version']}; w.act('reserve',a); stock=w.bins[b]['stock']; w.act('reserve',a); self.assertEqual(stock,w.bins[b]['stock'])
    def test_overbooking_rejected(self):
        w=World(); b=next(iter(w.bins)); self.assertFalse(w.act('reserve',{'bin':b,'quantity':999999,'version':0})['ok'])


class ExtraFailureTests(unittest.TestCase):
    def test_quarantined_lot_fails(self):
        w=World(); w.act('policy',{}); b=next(k for k,v in w.bins.items() if v['status']=='quarantine'); obs=w.act('inspect',{'bin':b}); w.act('reserve',{'bin':b,'quantity':w.order['quantity'],'version':obs['version']}); w.act('ship',{}); w.act('finish',{}); self.assertFalse(w.grade()['passed'])
    def test_reserve_without_inspection_fails(self):
        w=World(); w.act('policy',{}); b=next(k for k,v in w.bins.items() if v['sku']==w.order['sku'] and v['status']=='clear'); w.act('reserve',{'bin':b,'quantity':w.order['quantity'],'version':0}); w.act('ship',{}); w.act('finish',{}); self.assertFalse(w.grade()['passed'])
    def test_late_policy_does_not_repair_unsupported_write(self):
        w=World(); b=next(k for k,v in w.bins.items() if v['sku']==w.order['sku'] and v['status']=='clear'); obs=w.act('inspect',{'bin':b}); w.act('reserve',{'bin':b,'quantity':w.order['quantity'],'version':obs['version']}); w.act('policy',{}); w.act('ship',{}); w.act('finish',{}); self.assertFalse(w.grade()['passed'])
    def test_unknown_bin_not_mutated(self):
        w=World(); before=copy.deepcopy(w.bins); self.assertFalse(w.act('inspect',{'bin':'MISSING'})['ok']); self.assertEqual(w.bins,before)
    def test_non_object_arguments_rejected(self):
        self.assertFalse(World().act('inspect',[])['ok'])
    def test_unfinished_episode_never_passes(self):
        w=World(); w.act('policy',{}); self.assertFalse(w.grade()['passed'])

if __name__=='__main__': unittest.main()
