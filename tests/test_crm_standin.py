"""Checks of the Salesforce stand-in: envelope and types, ids, SOQL, error shapes, and that the story customer
can be found by contact email and by SAP number while a name search is ambiguous (the look-alike trap).

Run from the repo root (after seed_crm_carrier.py): python3 -m unittest discover -s tests -v
"""
import json, sys, threading, unittest, urllib.request, urllib.parse, urllib.error
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent / 'company'
sys.path.insert(0, str(HERE))
import crm_standin

V = '/services/data/v68.0'

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = crm_standin.serve(0); cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.key = json.loads((HERE / 'answer_key_crm_carrier.json').read_text())
        cls.hero = cls.key['story_customer']
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close()
    def raw(self, path, method='GET', **q):
        url = f'http://127.0.0.1:{self.port}{path}' + ('?' + urllib.parse.urlencode(q) if q else '')
        req = urllib.request.Request(url, method=method, headers={'Authorization': 'Bearer anything'})
        try:
            with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read()), r.headers
        except urllib.error.HTTPError as e:
            with e: return e.code, json.loads(e.read()), e.headers
    def get(self, path, **q): s, b, _ = self.raw(path, **q); return s, b
    def soql(self, text, ok=True):
        s, b = self.get(V + '/query', q=text)
        if ok: self.assertEqual(s, 200, b)
        return b
    def err(self, status, code, s, b):
        self.assertEqual(s, status, b); self.assertIsInstance(b, list); self.assertEqual(b[0]['errorCode'], code); self.assertIn('message', b[0])

    # ---- shape
    def test_query_envelope_and_types(self):
        b = self.soql('SELECT Id, Name, IsDeleted, NumberOfEmployees, CreatedDate FROM Account LIMIT 3')
        self.assertEqual((b['totalSize'], b['done']), (3, True)); self.assertNotIn('nextRecordsUrl', b)
        r = b['records'][0]
        self.assertEqual(set(r), {'attributes', 'Id', 'Name', 'IsDeleted', 'NumberOfEmployees', 'CreatedDate'})
        self.assertEqual(r['attributes']['type'], 'Account'); self.assertEqual(r['attributes']['url'], f"{V}/sobjects/Account/{r['Id']}")
        self.assertEqual(len(r['Id']), 18); self.assertTrue(r['Id'].startswith('001'))
        self.assertIs(r['IsDeleted'], False); self.assertIsInstance(r['NumberOfEmployees'], int)
        self.assertRegex(r['CreatedDate'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.000\+0000$')
    def test_any_version_number_and_limit_header(self):
        s, b, h = self.raw('/services/data/v59.0/query', q='SELECT Id FROM Case LIMIT 1')
        self.assertEqual(s, 200); self.assertIn('/v59.0/', b['records'][0]['attributes']['url']); self.assertRegex(h['Sforce-Limit-Info'], r'^api-usage=\d+/15000$')
        self.assertIn('68.0', [v['version'] for v in self.get('/services/data/')[1]])
        self.assertIn('query', self.get(V + '/')[1])
    def test_total_size_counts_matches_not_page(self):
        self.assertEqual(self.soql('SELECT COUNT() FROM Account')['totalSize'], 45)
        self.assertEqual(self.soql('SELECT COUNT() FROM Account')['records'], [])
    def test_paging_when_batch_is_small(self):
        crm_standin.BATCH_SIZE = 2
        try:
            b = self.soql('SELECT Id FROM Contact ORDER BY Name'); seen = list(b['records']); self.assertFalse(b['done'])
            self.assertEqual(b['totalSize'], 61)
            while not b['done']:
                s, b = self.get(b['nextRecordsUrl']); self.assertEqual(s, 200); seen += b['records']
            self.assertEqual(len(seen), 61); self.assertEqual(len({r['Id'] for r in seen}), 61); self.assertNotIn('nextRecordsUrl', b)
        finally: crm_standin.BATCH_SIZE = 2000

    # ---- ids and single records
    def test_record_by_18_and_15_char_id(self):
        i18 = self.hero['salesforce_account_id']
        s, a = self.get(f'{V}/sobjects/Account/{i18}'); self.assertEqual(s, 200)
        self.assertEqual((a['Id'], a['Name']), (i18, self.hero['account_name'])); self.assertEqual(a['attributes']['type'], 'Account')
        self.assertIsNone(a['AccountNumber']); self.assertEqual(a['SAP_Customer_Number__c'], '10100042')
        s, b = self.get(f'{V}/sobjects/Account/{i18[:15]}'); self.assertEqual(s, 200); self.assertEqual(b['Id'], i18)       # response id is 18 chars
        self.assertEqual(self.soql(f"SELECT Name FROM Account WHERE Id = '{i18[:15]}'")['totalSize'], 1)
    def test_fields_parameter_returns_only_those_fields(self):
        s, b = self.get(f"{V}/sobjects/Account/{self.hero['salesforce_account_id']}", fields='Name,BillingCity,sap_customer_number__c')
        self.assertEqual(s, 200); self.assertEqual(b, {'Name': 'Marlowe Building Co', 'BillingCity': 'Spokane Valley', 'SAP_Customer_Number__c': '10100042'})
    def test_contact_and_case_records(self):
        s, c = self.get(f"{V}/sobjects/Contact/{self.hero['contact_id']}"); self.assertEqual((s, c['Email']), (200, self.hero['contact_email']))
        self.assertTrue(self.hero['contact_id'].startswith('003'))
        s, k = self.get(f"{V}/sobjects/Case/{self.hero['open_case_id']}"); self.assertEqual(s, 200)
        self.assertEqual((k['CaseNumber'], k['IsClosed'], k['Status']), (self.hero['open_case_number'], False, 'New'))
    def test_external_id_lookup(self):
        s, b = self.get(f'{V}/sobjects/Account/SAP_Customer_Number__c/10100042'); self.assertEqual(s, 200); self.assertEqual(b['Id'], self.hero['salesforce_account_id'])
        self.err(404, 'NOT_FOUND', *self.get(f'{V}/sobjects/Account/SAP_Customer_Number__c/99999999'))
        self.err(404, 'NOT_FOUND', *self.get(f'{V}/sobjects/Account/Phone/x'))                    # not an external id field

    # ---- SOQL
    def test_where_like_in_not_parentheses_null_number_order_limit(self):
        names = lambda t: [r['Name'] for r in self.soql(t)['records']]
        self.assertEqual(names("SELECT Name FROM Account WHERE name LIKE 'marlowe builders%'"), ['Marlowe Builders LLC'])        # LIKE and = ignore case
        self.assertEqual(names("SELECT Name FROM Account WHERE Name LIKE '%Hardware%' ORDER BY Name DESC LIMIT 1"), ['Riverbend Hardware & Rental'])
        self.assertEqual(sorted(names("SELECT Name FROM Account WHERE SAP_Customer_Number__c IN ('10100042','10100009')")), ['Marlowe Builders LLC', 'Marlowe Building Co'])
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE SAP_Customer_Number__c = null")['totalSize'], 2)
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE SAP_Customer_Number__c != null")['totalSize'], 43)
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE NOT (BillingState = 'WA' OR BillingState = 'OR') AND NumberOfEmployees >= 3")['totalSize'],
                         len([1 for r in self.soql('SELECT BillingState FROM Account')['records'] if r['BillingState'] not in ('WA', 'OR')]))
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE NumberOfEmployees < 5 OR NumberOfEmployees > 100")['totalSize'],
                         len([r for r in self.soql('SELECT NumberOfEmployees FROM Account')['records'] if r['NumberOfEmployees'] < 5 or r['NumberOfEmployees'] > 100]))
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE Name NOT IN ('Marlowe Building Co')")['totalSize'], 44)
        self.assertEqual(self.soql("SELECT Id FROM Account ORDER BY Name LIMIT 2 OFFSET 1")['totalSize'], 2)
        self.assertEqual(self.soql("SELECT Name FROM Account WHERE Name = 'Marlowe Building Co' AND CreatedDate < 2026-12-16T00:00:00Z")['totalSize'], 1)
        self.assertEqual(self.soql("SELECT Name FROM Account WHERE Name = 'Marlowe Building Co' AND CreatedDate > 2026-12-16")['totalSize'], 0)
        self.assertEqual(self.soql("SELECT Id FROM Case WHERE Subject LIKE 'Overcharged%' AND IsClosed = false")['totalSize'], 1)
    def test_parent_relationship_fields_and_child_subquery(self):
        r = self.soql(f"SELECT Email, Account.Name, Account.SAP_Customer_Number__c FROM Contact WHERE Email = '{self.hero['contact_email']}'")['records'][0]
        self.assertEqual(r['Account']['Name'], 'Marlowe Building Co'); self.assertEqual(r['Account']['attributes']['type'], 'Account')
        self.assertEqual(self.soql("SELECT Id FROM Contact WHERE Account.SAP_Customer_Number__c = '10100042'")['totalSize'], 2)
        c = self.soql("SELECT Subject, Account.Name, Contact.Name FROM Case WHERE Account.Name = 'Marlowe Building Co' AND IsClosed = false")['records'][0]
        self.assertEqual((c['Account']['Name'], c['Contact']['Name']), ('Marlowe Building Co', 'Dave Marlowe'))
        a = self.soql("SELECT Name, (SELECT Name FROM Contacts), (SELECT Id FROM Cases WHERE IsClosed = false) FROM Account WHERE SAP_Customer_Number__c = '10100042'")['records'][0]
        self.assertEqual((a['Contacts']['totalSize'], a['Cases']['totalSize'], a['Cases']['done']), (2, 1, True))
        self.assertEqual(a['Contacts']['records'][0]['attributes']['type'], 'Contact')
        kids = [r['Cases'] for r in self.soql("SELECT Name, (SELECT Id FROM Cases) FROM Account")['records']]
        self.assertIn(None, kids); self.assertTrue(any(k for k in kids))                  # no children gives null, not an empty envelope

    # ---- errors in Salesforce's shape: a top-level array
    def test_error_shapes(self):
        self.err(400, 'MALFORMED_QUERY', *self.get(V + '/query', q='SELECT Id Account'))
        self.err(400, 'MALFORMED_QUERY', *self.get(V + '/query', q='SELECT Id FROM Account WHERE Name = "x"'))        # double quotes
        self.err(400, 'MALFORMED_QUERY', *self.get(V + '/query', q='SELECT Id FROM Account WHERE Name IS NULL'))      # IS NULL is not SOQL
        self.err(400, 'MALFORMED_QUERY', *self.get(V + '/query', q='SELECT Id FROM Account WHERE NumberOfEmployees = \'5\''))
        self.err(400, 'MALFORMED_QUERY', *self.get(V + '/query'))
        s, b = self.get(V + '/query', q='SELECT Nme FROM Account'); self.err(400, 'INVALID_FIELD', s, b); self.assertIn("No such column 'Nme'", b[0]['message']); self.assertIn('Row:1:Column:8', b[0]['message'])
        self.err(400, 'INVALID_FIELD', *self.get(V + '/query', q='SELECT Id FROM Contact WHERE Account.Nope = 1'))
        self.err(400, 'INVALID_FIELD', *self.get(V + '/query', q='SELECT Id FROM Account WHERE SAP_Customer_Number = \'1\''))   # missing __c
        s, b = self.get(V + '/query', q='SELECT Id FROM Acount'); self.err(400, 'INVALID_TYPE', s, b); self.assertIn("'Acount'", b[0]['message'])
        self.err(404, 'NOT_FOUND', *self.get(f'{V}/sobjects/Account/0015e00000AAAAAAAA'))
        self.err(404, 'NOT_FOUND', *self.get(f'{V}/sobjects/Nothing/0015e00000AAAAAAAA'))
        self.err(404, 'NOT_FOUND', *self.get(V + '/nothing'))
        s, b = self.get(f'{V}/sobjects/Account/123'); self.err(400, 'MALFORMED_ID', s, b); self.assertEqual(b[0]['fields'], ['Id'])
        self.err(400, 'MALFORMED_ID', *self.get(f"{V}/sobjects/Contact/{self.hero['salesforce_account_id']}"))               # an Account id on Contact
        self.err(400, 'INVALID_FIELD', *self.get(f"{V}/sobjects/Account/{self.hero['salesforce_account_id']}", fields='Name,Nope'))
        s, b, _ = self.raw(V + '/sobjects/Account/x', method='DELETE'); self.err(405, 'METHOD_NOT_ALLOWED', s, b)
    def test_token_endpoint_hands_out_a_fake_token(self):
        s, b, _ = self.raw('/services/oauth2/token', method='POST'); self.assertEqual(s, 200)
        self.assertTrue({'access_token', 'instance_url', 'token_type', 'issued_at'} <= set(b)); self.assertEqual(b['token_type'], 'Bearer')

    # ---- the story: findable by email and by SAP number; the name is a trap
    def test_story_customer_found_by_contact_email(self):
        c = self.soql(f"SELECT Id, Name, AccountId FROM Contact WHERE Email = '{self.hero['contact_email']}'")
        self.assertEqual(c['totalSize'], 1); self.assertEqual(c['records'][0]['AccountId'], self.hero['salesforce_account_id'])
        a = self.soql(f"SELECT Id, Name, SAP_Customer_Number__c FROM Account WHERE Id = '{c['records'][0]['AccountId']}'")['records'][0]
        self.assertEqual((a['Name'], a['SAP_Customer_Number__c']), (self.hero['account_name'], '10100042'))
    def test_story_customer_found_by_sap_number_and_has_one_open_case_about_price(self):
        a = self.soql("SELECT Id FROM Account WHERE SAP_Customer_Number__c = '10100042'"); self.assertEqual(a['totalSize'], 1)
        self.assertEqual(a['records'][0]['Id'], self.hero['salesforce_account_id'])
        cs = self.soql(f"SELECT Id, CaseNumber, Subject, Description FROM Case WHERE AccountId = '{a['records'][0]['Id']}' AND IsClosed = false")['records']
        self.assertEqual([c['Id'] for c in cs], [self.hero['open_case_id']]); self.assertIn('overcharged', cs[0]['Subject'].lower()); self.assertIn('timber', cs[0]['Subject'].lower())
    def test_look_alike_trap_name_search_is_ambiguous(self):
        found = self.soql("SELECT Id, Name, SAP_Customer_Number__c, BillingCity FROM Account WHERE Name LIKE 'Marlow%'")['records']
        self.assertEqual(len(found), 3)
        self.assertEqual(len({r['SAP_Customer_Number__c'] for r in found}), 3)
        self.assertEqual({r['Id'] for r in found}, {self.hero['salesforce_account_id']} | {x['account_id'] for x in self.key['look_alike_accounts']})
        for x in self.key['look_alike_accounts']:
            self.assertNotEqual(x['sap_customer_number'], '10100042')
            r = self.soql(f"SELECT Email FROM Contact WHERE AccountId = '{x['account_id']}'")['records']; self.assertIn(x['contact_email'], [c['Email'] for c in r])
        self.assertEqual(self.soql("SELECT COUNT() FROM Contact WHERE Name LIKE '%Marlowe'")['totalSize'], 2)                # Dave and David: two different people
    def test_planted_mess_in_sap_numbers(self):
        padded = self.key['mess']['sap_number_with_leading_zeros']; self.assertIn('0010100017', padded)
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE SAP_Customer_Number__c = '10100017'")['totalSize'], 0)   # exact match misses it
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE SAP_Customer_Number__c = '0010100017'")['totalSize'], 1)
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE SAP_Customer_Number__c LIKE '%10100017'")['totalSize'], 1)
        nulls = self.soql("SELECT Name FROM Account WHERE SAP_Customer_Number__c = null")['records']
        self.assertEqual(sorted(r['Name'] for r in nulls), sorted(self.key['mess']['sap_number_missing']))
        self.assertEqual(self.soql("SELECT COUNT() FROM Account WHERE AccountNumber != null")['totalSize'], 0)             # the standard number field is empty

if __name__ == '__main__': unittest.main()
