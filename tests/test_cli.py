import json
import subprocess
import sys
import unittest

class ProtocolTests(unittest.TestCase):
    def invoke(self,text):
        p=subprocess.run([sys.executable,'stockproof.py','interact','--seed','71','--level','medium'],input=text,text=True,capture_output=True,check=True)
        return [json.loads(x) for x in p.stdout.splitlines()]
    def test_invalid_json_does_not_crash(self):
        rows=self.invoke('not-json\n{"tool":"finish","arguments":{}}\n'); self.assertIn('error',rows[1]); self.assertFalse(rows[-1]['grade']['passed'])
    def test_array_not_an_action(self):
        rows=self.invoke('[]\n{"tool":"finish"}\n'); self.assertIn('error',rows[1])
    def test_terminal_claim_is_zero(self):
        rows=self.invoke('{"tool":"finish","arguments":{"reward":1,"shipped":true}}\n'); self.assertEqual(rows[-1]['grade']['reward'],0)
    def test_public_reset_hides_inventory_answers(self):
        rows=self.invoke(''); self.assertIsInstance(rows[0]['bins'],list); self.assertNotIn('grade',rows[0]); self.assertNotIn('reservations',rows[0])
    def test_arguments_array_rejected(self):
        rows=self.invoke('{"tool":"reserve","arguments":[]}\n{"tool":"finish"}\n'); self.assertFalse(rows[1]['result']['ok'])
