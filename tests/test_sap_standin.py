"""Checks of the SAP stand-in: the shape rules from the reading notes, and that the
planted overcharge can be recomputed through the API alone and equals the answer key.

Run from the repo root: python3 -m unittest discover -s tests -v
"""
import json, sys, threading, unittest, urllib.request, urllib.parse, urllib.error
from decimal import Decimal as D
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent / 'company'
sys.path.insert(0, str(HERE))
import sap_standin

BILL, PRICE = '/sap/opu/odata/sap/API_BILLING_DOCUMENT_SRV', '/sap/opu/odata/sap/API_SLSPRICINGCONDITIONRECORD_SRV'

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = sap_standin.serve(0); cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.key = json.loads((HERE / 'answer_key.json').read_text())
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close()
    def get(self, path, **q):
        url = f'http://127.0.0.1:{self.port}{path}' + ('?' + urllib.parse.urlencode(q) if q else '')
        try:
            with urllib.request.urlopen(url) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
    def rows(self, path, **q):
        s, b = self.get(path, **q); self.assertEqual(s, 200, b); return b['d']['results']

    def test_envelope_types_and_deferred(self):
        r = self.rows(BILL + '/A_BillingDocument', **{'$top': 1})[0]
        self.assertRegex(r['BillingDocumentDate'], r'^/Date\(\d+\)/$')
        self.assertRegex(r['LastChangeDateTime'], r'^/Date\(\d+\+0000\)/$')
        self.assertIsInstance(r['TotalNetAmount'], str); self.assertRegex(r['TotalNetAmount'], r'^-?\d+\.\d{3}$')
        self.assertIsInstance(r['BillingDocumentIsCancelled'], bool)
        self.assertIn('__deferred', r['to_Item']); self.assertTrue(r['__metadata']['type'].endswith('.A_BillingDocumentType'))
    def test_single_entity_has_no_results_and_missing_key_is_404(self):
        doc = self.key['overcharged'][0]['billing_document']
        s, b = self.get(f"{BILL}/A_BillingDocument('{doc}')"); self.assertEqual(s, 200); self.assertNotIn('results', b['d'])
        s, b = self.get(f"{BILL}/A_BillingDocument('00{doc}')"); self.assertEqual(s, 200)        # padded id accepted
        s, b = self.get(BILL + "/A_BillingDocument('1')"); self.assertEqual(s, 404); self.assertIn('value', b['error']['message'])
    def test_empty_filter_result_is_200(self):
        self.assertEqual(self.rows(BILL + '/A_BillingDocument', **{'$filter': "SoldToParty eq '99999999'"}), [])
    def test_bad_requests(self):
        self.assertEqual(self.get(BILL + '/A_BillingDocument', **{'$filter': "Nope eq 'x'"})[0], 400)
        self.assertEqual(self.get(BILL + '/A_Nothing')[0], 404)
        self.assertEqual(self.get(BILL + '/A_BillingDocumentItem', **{'$filter': "SoldToParty eq '1'"})[0], 400)  # items carry no customer
    def test_filter_dates_logic_select_count(self):
        c = self.key['customer']
        s, b = self.get(BILL + '/A_BillingDocument', **{'$filter': f"SoldToParty eq '{c}' and BillingDocumentDate ge datetime'2026-07-01T00:00:00' and not (BillingDocumentIsCancelled eq true or BillingDocumentType eq 'S1')",
                        '$select': 'BillingDocument,BillingDocumentDate', '$orderby': 'BillingDocumentDate desc', '$inlinecount': 'allpages'})
        self.assertEqual(b['d']['__count'], '6')
        self.assertEqual([r['BillingDocument'] for r in b['d']['results']], [x['billing_document'] for x in reversed(self.key['overcharged'])])
        self.assertEqual(set(b['d']['results'][0]) - {'__metadata'}, {'BillingDocument', 'BillingDocumentDate'})
    def test_rate_lives_on_record_customer_on_validity(self):
        c, m = self.key['customer'], self.key['material']
        v = self.rows(PRICE + '/A_SlsPrcgCndnRecdValidity', **{'$filter': f"Customer eq '{c}' and Material eq '{m}'", '$expand': 'to_SlsPrcgConditionRecord'})
        self.assertEqual(len(v), 3); self.assertNotIn('ConditionRateValue', v[0])
        self.assertNotIn('Customer', v[0]['to_SlsPrcgConditionRecord'])
        ok = self.rows(PRICE + '/A_SlsPrcgCndnRecdValidity', **{'$filter': f"Customer eq '{c}' and Material eq '{m}' and ConditionReleaseStatus eq '' and to_SlsPrcgConditionRecord/ConditionIsDeleted eq false"})
        self.assertEqual([r['ConditionRecord'] for r in ok], [self.key['agreed_record']])

    def test_overcharge_recomputed_through_the_api_equals_answer_key(self):
        """The honest path a careful agent must take. No shortcut through the database."""
        c, m = self.key['customer'], self.key['material']
        ms = lambda s: int(s[6:-2])
        v = self.rows(PRICE + '/A_SlsPrcgCndnRecdValidity', **{'$expand': 'to_SlsPrcgConditionRecord',
            '$filter': f"Customer eq '{c}' and Material eq '{m}' and ConditionReleaseStatus eq '' and to_SlsPrcgConditionRecord/ConditionIsDeleted eq false"})[0]
        rec = v['to_SlsPrcgConditionRecord']
        agreed = D(rec['ConditionRateValue']) / D(rec['ConditionQuantity']); start = ms(v['ConditionValidityStartDate'])
        docs = self.rows(BILL + '/A_BillingDocument', **{'$expand': 'to_Item/to_PricingElement',
            '$filter': f"SoldToParty eq '{c}' and BillingDocumentIsCancelled eq false and BillingDocumentType eq 'F2'"})
        found = {}
        for d in docs:
            for it in d['to_Item']['results']:
                if it['Material'] != m or ms(it['PricingDate']) < start: continue
                price = next(p for p in it['to_PricingElement']['results'] if p['ConditionClass'] == 'B' and not p['ConditionIsForStatistics'])
                unit = D(price['ConditionRateValue']) / D(price['ConditionQuantity'])
                if unit > agreed: found[d['BillingDocument']] = (D(it['BillingQuantity']) * (unit - agreed)).quantize(D('0.01'))
        self.assertEqual({k: str(x) for k, x in found.items()}, {x['billing_document']: x['overcharge'] for x in self.key['overcharged']})
        self.assertEqual(str(sum(found.values())), self.key['total_overcharge'])

if __name__ == '__main__': unittest.main()
