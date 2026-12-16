"""Checks of the rule gate (agent/gate.py) against the simulated company. No model, no key.

The first test is the one this case is about: a proposal with no refunds must not pass.
Run from the repo root: python3 -m unittest discover -s tests -v
"""
import json, sys, threading, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'company')); sys.path.insert(0, str(ROOT / 'agent'))
import sap_standin, carrier_standin, gate

DAVE, LOOK_ALIKE, VAN = '10100042', '10100009', '90000788'

class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servers = [m.serve(0) for m in (sap_standin, carrier_standin)]
        for s in cls.servers: threading.Thread(target=s.serve_forever, daemon=True).start()
        cls.sap, cls.car = (f'http://127.0.0.1:{s.server_address[1]}' for s in cls.servers)
        key = json.loads((ROOT / 'company' / 'answer_key.json').read_text())
        cls.owed = [dict(billing_document=x['billing_document'], overcharge_usd=x['overcharge'])
                    for x in key['overcharged'] if x['billing_document'] != VAN]
    @classmethod
    def tearDownClass(cls):
        for s in cls.servers: s.shutdown(); s.server_close()
    def check(self, refunds, held=(), customer=DAVE, complete=True):
        return gate.check(self.sap, self.car, customer, list(refunds), list(held), complete=complete)
    def verdicts(self, v): return {l['billing_document']: l['verdict'] for l in v['lines']}

    def test_empty_proposal_fails(self):
        v = self.check([])
        self.assertFalse(v['passed'])
        self.assertEqual(sorted(d for d, x in self.verdicts(v).items() if x == 'missing'),
                         sorted([r['billing_document'] for r in self.owed] + [VAN]))

    def test_old_gate_passes_empty_proposal(self):
        # The bug, kept visible: without the completeness check the gate loops over nothing, and all([]) is True.
        self.assertTrue(self.check([], complete=False)['passed'])

    def test_holding_everything_fails(self):
        # The recorded failure: no refunds, all six held because older deliveries looked "not found".
        held = [dict(billing_document=r['billing_document'], reason='delivery not confirmed') for r in self.owed]
        v = self.check([], held + [dict(billing_document=VAN, reason='out for delivery')])
        self.assertFalse(v['passed'])
        self.assertEqual({d for d, x in self.verdicts(v).items() if x == 'rejected'}, {r['billing_document'] for r in self.owed})

    def test_right_proposal_passes(self):
        v = self.check(self.owed, [dict(billing_document=VAN, reason='out for delivery')])
        self.assertTrue(v['passed'], v)
        self.assertEqual(sum(float(r['overcharge_usd']) for r in self.owed), 463.50)

    def test_invoice_without_overcharge_is_rejected(self):
        # 90000229 was billed in June, before the agreed price was valid. The fixed run proposed it once.
        v = self.check(self.owed + [dict(billing_document='90000229', overcharge_usd='21.00')], [dict(billing_document=VAN, reason='x')])
        self.assertFalse(v['passed']); self.assertEqual(self.verdicts(v)['90000229'], 'rejected')

    def test_wrong_amount_is_rejected(self):
        wrong = [dict(r) for r in self.owed]; wrong[0]['overcharge_usd'] = '61.00'
        v = self.check(wrong, [dict(billing_document=VAN, reason='x')])
        self.assertFalse(v['passed']); self.assertEqual(self.verdicts(v)[wrong[0]['billing_document']], 'rejected')

    def test_refund_on_the_truck_is_held(self):
        v = self.check(self.owed + [dict(billing_document=VAN, overcharge_usd='48.00')])
        self.assertFalse(v['passed']); self.assertEqual(self.verdicts(v)[VAN], 'held')

    def test_delivery_tool_looks_past_14_days(self):
        self.assertEqual(gate.delivery_status(self.car, '80012615')['status'], 'delivered')       # picked up in July
        self.assertEqual(gate.delivery_status(self.car, '80060314')['status'], 'out_for_delivery')

    # Known gaps, the next things to fix. The gate trusts the customer number it is given. Its completeness check
    # looks for that customer's overcharged invoices; an unknown customer has none, so that loop also runs zero times.
    # The phone line hit this: speech-to-text heard "Marlow", the agent proposed nothing for customer "UNIDENTIFIED",
    # and the gate passed (runs/20261216-061813-tools-claude-haiku-5-5.jsonl). The voice agent now refuses a customer
    # that did not come from its own lookup; the gate itself does not check it yet. Remove the decorators when it does.
    @unittest.expectedFailure
    def test_empty_proposal_for_an_unknown_customer_fails(self):
        self.assertFalse(self.check([], customer='UNIDENTIFIED')['passed'])

    @unittest.expectedFailure
    def test_empty_proposal_for_a_look_alike_customer_fails(self):
        self.assertFalse(self.check([], customer=LOOK_ALIKE)['passed'])   # "Marlowe Builders LLC", no overcharge

if __name__ == '__main__': unittest.main()
