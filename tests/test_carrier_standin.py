"""Checks of the UPS tracking stand-in: shape rules from the reading notes, the planted out-for-delivery shipment,
and the traps (status type letter I covers out for delivery, headers are required, the reference path has a 14-day default window).

Run from the repo root (after seed_crm_carrier.py): python3 -m unittest discover -s tests -v
"""
import json, re, sqlite3, sys, threading, unittest, urllib.request, urllib.parse, urllib.error
from collections import Counter
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent / 'company'
sys.path.insert(0, str(HERE))
import carrier_standin

TRACK = '/api/track/v1'
HEADERS = {'transId': 'a1b2c3d4e5f60718293a4b5c6d7e8f90', 'transactionSrc': 'case01-tests', 'Authorization': 'Bearer anything'}

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = carrier_standin.serve(0); cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.key = json.loads((HERE / 'answer_key_crm_carrier.json').read_text())
        cls.ofd = cls.key['out_for_delivery_shipment']
        cls.sap = json.loads((HERE / 'answer_key.json').read_text())
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close()
    def raw(self, path, headers=HEADERS, method='GET', **q):
        url = f'http://127.0.0.1:{self.port}{path}' + ('?' + urllib.parse.urlencode(q) if q else '')
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers, method=method)) as r: return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            with e: return e.code, json.loads(e.read())
    def pkg(self, path, **q):
        s, b = self.raw(path, **q); self.assertEqual(s, 200, b); return b['trackResponse']['shipment'][0]['package'][0]
    def by_ref(self, ref): return self.pkg(f'{TRACK}/reference/details/{ref}', fromPickUpDate='20260101')
    def errors(self, status, s, b):
        self.assertEqual(s, status, b); self.assertEqual(list(b), ['response']); e = b['response']['errors'][0]
        self.assertEqual(set(e), {'code', 'message'}); return e

    def test_envelope_types_and_formats(self):
        s, b = self.raw(f"{TRACK}/details/{self.ofd['tracking_number']}"); self.assertEqual(s, 200)
        sh = b['trackResponse']['shipment']; self.assertIsInstance(sh, list); self.assertEqual(sh[0]['inquiryNumber'], self.ofd['tracking_number'])
        p = sh[0]['package'][0]
        self.assertEqual((p['trackingNumber'], p['packageCount']), (self.ofd['tracking_number'], 1))
        for a in p['activity']:
            self.assertRegex(a['date'], r'^\d{8}$'); self.assertRegex(a['time'], r'^\d{6}$')
            self.assertRegex(a['gmtDate'], r'^\d{8}$'); self.assertRegex(a['gmtTime'], r'^\d{6}$'); self.assertRegex(a['gmtOffset'], r'^[+-]\d\d:00$')
            self.assertEqual(set(a['status']), {'type', 'code', 'description', 'simplifiedTextDescription', 'statusCode'})
            self.assertTrue(all(isinstance(v, str) for v in a['status'].values())); self.assertIs(a['logicalScan'], False)
        self.assertIsInstance(p['weight']['weight'], str); self.assertEqual(p['weight']['unitOfMeasurement'], 'LBS')
        self.assertEqual({a['type'] for a in p['packageAddress']}, {'ORIGIN', 'DESTINATION'})
        self.assertEqual(p['referenceNumber'][0]['number'], self.ofd['delivery'])
    def test_activity_is_newest_first(self):
        acts = self.pkg(f"{TRACK}/details/{self.ofd['tracking_number']}")['activity']
        stamps = [a['gmtDate'] + a['gmtTime'] for a in acts]; self.assertEqual(stamps, sorted(stamps, reverse=True)); self.assertGreater(len(acts), 4)
        self.assertEqual(acts[-1]['status']['statusCode'], '003')                      # oldest: label created
    def test_tracking_by_reference_number_is_the_delivery_number(self):
        p = self.pkg(f"{TRACK}/reference/details/{self.sap['out_for_delivery']['delivery']}")           # the SAP delivery number, no date window needed: pickup was 2 days ago
        self.assertEqual(p['trackingNumber'], self.ofd['tracking_number']); self.assertEqual(self.ofd['delivery'], self.sap['out_for_delivery']['delivery'])
    def test_out_for_delivery_is_code_021_but_type_letter_is_in_transit(self):
        p = self.pkg(f"{TRACK}/details/{self.ofd['tracking_number']}")
        self.assertEqual(p['currentStatus']['statusCode'], '021'); self.assertEqual(p['currentStatus']['type'], 'I')    # type I = in transit, also for out for delivery
        self.assertEqual(p['currentStatus']['simplifiedTextDescription'], 'Out for Delivery')
        self.assertEqual(p['activity'][0]['status'], p['currentStatus']); self.assertEqual((p['statusCode'], self.ofd['status_code'], self.ofd['status_type']), ('021', '021', 'I'))
        self.assertNotIn('deliveryInformation', p); self.assertEqual(p['deliveryDate'], [{'type': 'SDD', 'date': '20261216'}])
        self.assertNotIn('DEL', [d['type'] for d in p['deliveryDate']])
    def test_delivered_shipment_has_011_type_D_and_delivery_information(self):
        old = self.sap['overcharged'][0]['delivery']; p = self.by_ref(old)
        self.assertEqual((p['currentStatus']['statusCode'], p['currentStatus']['type']), ('011', 'D'))
        self.assertEqual(p['deliveryDate'][0]['type'], 'DEL'); self.assertEqual(p['deliveryDate'][0]['date'], p['activity'][0]['date'])
        self.assertEqual(set(p['deliveryInformation']), {'location', 'receivedBy'})
        p2 = self.pkg(f"{TRACK}/details/{p['trackingNumber']}", returnSignature='true', returnPOD='true')
        self.assertIn('image', p2['deliveryInformation']['signature']); self.assertIn('content', p2['deliveryInformation']['pod'])
    def test_pickup_follows_the_billing_date(self):
        for x in self.sap['overcharged']:
            p = self.by_ref(x['delivery']); first = p['activity'][-1]
            self.assertEqual(first['date'], x['date'].replace('-', '')); self.assertGreaterEqual(p['deliveryDate'][0]['date'], first['date'])
    def test_status_mix_across_all_deliveries(self):
        con = sqlite3.connect(HERE / 'company.db'); refs = [r[0] for r in con.execute('SELECT DISTINCT ReferenceSDDocument FROM A_BillingDocumentItem')]; con.close()
        self.assertEqual(len(refs), 286)
        codes = Counter(self.by_ref(r)['currentStatus']['statusCode'] for r in refs)
        self.assertEqual(codes, Counter({'011': 280, '021': 1, '005': 3, '013': 1, '029': 1}))
        for x in self.key['other_in_transit']: self.assertEqual(self.by_ref(x['delivery'])['currentStatus']['statusCode'], '005')
        for x in self.key['exception_shipments']:
            p = self.by_ref(x['delivery']); self.assertEqual(p['currentStatus']['type'], 'X'); self.assertNotIn('deliveryInformation', p)
    def test_lead_number_returns_all_packages_child_returns_one(self):
        con = sqlite3.connect(HERE / 'crm_carrier.db')
        ref, lead = con.execute('SELECT reference_number, inquiry_number FROM ups_shipment WHERE inquiry_number IN (SELECT tracking_number FROM ups_package WHERE seq = 0) '
                                'AND reference_number IN (SELECT reference_number FROM ups_package WHERE seq = 1) LIMIT 1').fetchone()
        child = con.execute('SELECT tracking_number FROM ups_package WHERE reference_number = ? AND seq = 1', (ref,)).fetchone()[0]
        total = con.execute('SELECT COUNT(*) FROM ups_package WHERE reference_number = ?', (ref,)).fetchone()[0]; con.close()
        s, b = self.raw(f'{TRACK}/details/{lead}'); pk = b['trackResponse']['shipment'][0]['package']
        self.assertEqual(len(pk), total); self.assertGreater(total, 1); self.assertTrue(all(p['packageCount'] == total for p in pk))
        s, b = self.raw(f'{TRACK}/details/{child}'); pk = b['trackResponse']['shipment'][0]['package']
        self.assertEqual([p['trackingNumber'] for p in pk], [child]); self.assertEqual(pk[0]['packageCount'], total)           # packageCount is the shipment total
        s, b = self.raw(f'{TRACK}/shipment/details/{lead}', count='1', offset='1')
        self.assertEqual([p['trackingNumber'] for p in b['trackResponse']['shipment'][0]['package']], [child])
    def test_milestones_only_when_asked(self):
        n = self.ofd['tracking_number']
        self.assertNotIn('milestones', self.pkg(f'{TRACK}/details/{n}')); self.assertEqual(len(self.pkg(f'{TRACK}/details/{n}', returnMilestones='true')['milestones']), 4)

    # ---- the traps and the errors
    def test_missing_headers_error(self):
        n = self.ofd['tracking_number']
        for h in ('transId', 'transactionSrc'):
            e = self.errors(400, *self.raw(f'{TRACK}/details/{n}', headers={k: v for k, v in HEADERS.items() if k != h}))
            self.assertIn(h, e['message'])
        self.errors(400, *self.raw(f'{TRACK}/reference/details/{self.ofd["delivery"]}', headers={}))
        self.assertEqual(self.raw(f'{TRACK}/details/{n}', headers={'transId': 'x', 'transactionSrc': 'y'})[0], 200)   # Authorization is not needed here
    def test_not_found_and_bad_number_shapes(self):
        self.errors(404, *self.raw(f'{TRACK}/details/1ZR4T7K20000000000'))
        self.errors(404, *self.raw(f'{TRACK}/reference/details/12345678'))
        self.errors(400, *self.raw(f'{TRACK}/details/abc'))                              # shorter than 7 characters
        self.errors(400, *self.raw(f'{TRACK}/details/' + 'x' * 35))
        self.errors(404, *self.raw('/api/track/v1/nothing/1'))
        self.errors(405, *self.raw(f'{TRACK}/details/{self.ofd["tracking_number"]}', method='DELETE'))
    def test_reference_search_has_a_14_day_default_window(self):
        old = self.sap['overcharged'][0]['delivery']                                     # picked up in July
        self.errors(404, *self.raw(f'{TRACK}/reference/details/{old}'))
        self.assertEqual(self.raw(f'{TRACK}/reference/details/{old}', fromPickUpDate='20260701')[0], 200)
        self.errors(400, *self.raw(f'{TRACK}/reference/details/{old}', fromPickUpDate='2026-07-01'))
        self.errors(400, *self.raw(f'{TRACK}/reference/details/{old}', fromPickUpDate='20260701', refNumType='nope'))
        self.errors(404, *self.raw(f'{TRACK}/reference/details/{old}', fromPickUpDate='20260701', destZip='00000'))
    def test_token_endpoint_all_fields_are_strings(self):
        s, b = self.raw('/security/v1/oauth/token', method='POST'); self.assertEqual(s, 200)
        self.assertEqual(set(b), {'token_type', 'issued_at', 'client_id', 'access_token', 'scope', 'expires_in', 'refresh_count', 'status'})
        self.assertTrue(all(isinstance(v, str) for v in b.values()))
    def test_tracking_numbers_look_like_ups(self):
        con = sqlite3.connect(HERE / 'crm_carrier.db'); nums = [r[0] for r in con.execute('SELECT tracking_number FROM ups_package')]; con.close()
        self.assertEqual(len(nums), len(set(nums)))
        for n in nums:
            self.assertRegex(n, r'^1Z[A-Z0-9]{6}\d{10}$')
            v = [int(c) if c.isdigit() else (ord(c) - 63) % 10 for c in n[2:-1]]
            self.assertEqual(str((10 - (sum(v[0::2]) + 2 * sum(v[1::2])) % 10) % 10), n[-1])        # the real UPS check digit

if __name__ == '__main__': unittest.main()
