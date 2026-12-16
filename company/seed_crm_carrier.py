"""Generate the simulated company's CRM-side and carrier-side data: crm_carrier.db and answer_key_crm_carrier.json.

Deterministic (fixed random seed). Reads company.db (customers and deliveries of the SAP side) and
answer_key.json; changes neither. The story is the same one: customer 10100042 (a small building
contractor) says he was overcharged for timber; the newest of his six overcharged orders is out for
delivery today (2026-12-16).

Two kinds of data go into one sqlite file:
  sf_account, sf_contact, sf_case          Salesforce-shaped records (columns = Salesforce API field names;
                                           the declared column type tells crm_standin.py how to send it)
  ups_shipment, ups_package, ups_activity  UPS-shaped shipments, one per SAP delivery number

Usage: python3 seed_crm_carrier.py [output dir, default: this folder]
"""
import json, random, sqlite3, sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

HERE = Path(__file__).parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
R = random.Random(20261217)
TODAY = date(2026, 12, 16)
NOW_UTC = datetime(2026, 12, 16, 17, 0, 0)       # "now" for the carrier: scans after this have not happened yet
B62 = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ'

# ---------------------------------------------------------------- Salesforce ids
def sf18(id15):
    """15-char Salesforce id -> 18-char id (the real checksum: one letter per 5 chars, bit set for each capital)."""
    table = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ012345'
    return id15 + ''.join(table[sum(1 << j for j, c in enumerate(id15[i:i + 5]) if c.isupper())] for i in (0, 5, 10))

USED = set()
def new_id(prefix):
    while True:
        id15 = prefix + '5e00000' + ''.join(R.choice(B62) for _ in range(5))
        if id15 not in USED: USED.add(id15); return sf18(id15)

def sfdt(d):                                       # 2026-12-14T09:21:07.000+0000, as in the REST guide samples
    return d.strftime('%Y-%m-%dT%H:%M:%S.000+0000')

def rand_dt(a, b):
    return a + timedelta(seconds=R.randint(0, int((b - a).total_seconds())))

# ---------------------------------------------------------------- read the SAP side (read only)
con = sqlite3.connect(f"file:{HERE / 'company.db'}?mode=ro", uri=True)
customers = [r[0] for r in con.execute('SELECT DISTINCT SoldToParty FROM A_BillingDocument ORDER BY 1')]
deliveries = con.execute('''SELECT DISTINCT i.ReferenceSDDocument, d.BillingDocument, d.SoldToParty, d.BillingDocumentDate,
    d.BillingDocumentType, d.BillingDocumentIsCancelled FROM A_BillingDocumentItem i
    JOIN A_BillingDocument d ON d.BillingDocument = i.BillingDocument ORDER BY d.BillingDocument''').fetchall()
con.close()
KEY = json.loads((HERE / 'answer_key.json').read_text())
HERO, OFD_DELIVERY = KEY['customer'], KEY['out_for_delivery']['delivery']
assert HERO in customers and len(deliveries) == len({d[0] for d in deliveries})

# ---------------------------------------------------------------- accounts
# (city, state, zip, area code, UTC offset in winter, observes daylight saving time)
CITIES = [('Spokane Valley', 'WA', '99216', '509', -8, True), ('Tacoma', 'WA', '98402', '253', -8, True),
          ('Yakima', 'WA', '98901', '509', -8, True), ('Bellingham', 'WA', '98225', '360', -8, True),
          ('Vancouver', 'WA', '98660', '360', -8, True), ('Kennewick', 'WA', '99336', '509', -8, True),
          ('Portland', 'OR', '97201', '503', -8, True), ('Bend', 'OR', '97701', '541', -8, True),
          ('Eugene', 'OR', '97401', '541', -8, True), ('Medford', 'OR', '97501', '541', -8, True),
          ('Salem', 'OR', '97301', '503', -8, True), ('Boise', 'ID', '83702', '208', -7, True),
          ('Coeur d\'Alene', 'ID', '83814', '208', -8, True), ('Missoula', 'MT', '59801', '406', -7, True),
          ('Bozeman', 'MT', '59715', '406', -7, True), ('Salt Lake City', 'UT', '84101', '801', -7, True),
          ('Denver', 'CO', '80202', '303', -7, True), ('Sacramento', 'CA', '95814', '916', -8, True),
          ('Redding', 'CA', '96001', '530', -8, True), ('Reno', 'NV', '89501', '775', -8, True),
          ('Flagstaff', 'AZ', '86001', '928', -7, False)]
CITY = {c[0]: c for c in CITIES}
STREETS = ['Industrial Way', 'Mill Road', 'Commerce Drive', 'Railroad Avenue', 'Cedar Street', 'Lumber Lane',
           'Frontage Road', 'Harbor Boulevard', 'Quarry Road', 'Main Street', 'Yard Road', 'Depot Street']
GENERIC_NAMES = [
    'Alder Creek Framing', 'Pinecrest Hardware', 'Harbor & Vine Cabinetry', 'Redhawk Roofing Supply',
    'Summit Ridge Remodeling', 'Cedar Fork Lumber Yard', 'Northgate Deck & Fence', 'Tamarack Millwork',
    'Copperline Contracting', 'Bluestem Home Builders', 'Granite Bay Hardware', 'Ironwood Furniture Works',
    'Larkspur Landscape Structures', 'Westfall Carpentry', 'Juniper Hollow Construction', 'Oakhurst Building Supply',
    'Silverton Trade Supply', 'Fernhill Homes', 'Boulder Gate Contractors', 'Quarry Road Builders',
    'Evergreen Barn & Shed', 'Timberline Stairs & Rail', 'Mapleton Home Repair', 'Prairie Wind Construction',
    'Stonebridge Framing Co', 'Cascade Valley Cabinets', 'Harlan & Sons Remodeling', 'Riverbend Hardware & Rental',
    'Lakeshore Dock & Marine', 'Hollis Timber Frames', 'Ashford Roof Trusses', 'Bridgeport Home Center',
    'Copper Canyon Builders', 'Fairview Fence Company', 'Sagebrush Construction', 'Kestrel Woodworks',
    'Dunmore Property Services', 'Pioneer Pole Barns', 'Greystone Renovations', 'Wildrose Cabinet Shop',
    'Elkhorn Log & Lumber', 'Tri-County Building Supply']
FIRST = ['Maria', 'James', 'Linda', 'Robert', 'Susan', 'Carlos', 'Priya', 'Tom', 'Angela', 'Greg', 'Nina', 'Paul',
         'Helen', 'Marcus', 'Joyce', 'Victor', 'Alicia', 'Ben', 'Dolores', 'Ethan', 'Frances', 'Hector', 'Irene',
         'Jamal', 'Kristin', 'Leo', 'Monica', 'Nate', 'Olive', 'Ray', 'Sandra', 'Troy', 'Una', 'Wes', 'Yolanda']
LAST = ['Alvarez', 'Brennan', 'Caldwell', 'Dunham', 'Eriksen', 'Fontaine', 'Garrity', 'Hendricks', 'Ibarra', 'Jarvis',
        'Kowalski', 'Lindqvist', 'Mercer', 'Novak', 'Okafor', 'Pruitt', 'Quinlan', 'Rasmussen', 'Sandoval', 'Tremblay',
        'Underhill', 'Valdez', 'Whitaker', 'Yamamoto', 'Zielinski', 'Abbott', 'Bishop', 'Cortez', 'Doyle', 'Ellison']
INDUSTRIES = ['Construction', 'Construction', 'Construction', 'Retail', 'Manufacturing', 'Construction']

LOOK1, LOOK2 = '10100009', '10100030'        # SAP customers that get the look-alike names
others = [c for c in customers if c not in (HERO, LOOK1, LOOK2)]
padded = {'10100017'} | set(R.sample([c for c in others if c != '10100017'], 2))      # stored as 0010100017
nulled = set(R.sample([c for c in others if c not in padded], 2))                   # SAP number missing in the CRM
names = iter(GENERIC_NAMES); assert len(GENERIC_NAMES) >= len(others)
SPECIAL = {HERO: ('Marlowe Building Co', 'Spokane Valley'), LOOK1: ('Marlowe Builders LLC', 'Spokane Valley'),
           LOOK2: ('Marlow Building Company', "Coeur d'Alene")}
OWNER = new_id('005')
accounts, contacts, acct_loc, acct_contacts = [], [], {}, {}
used_email = set()

def contact(acct, first, last, title, area, email=None):
    em = email or f'{first}.{last}'.lower() + '@example.com'
    assert em not in used_email, em; used_email.add(em)
    c = dict(Id=new_id('003'), IsDeleted=0, AccountId=acct['Id'], LastName=last, FirstName=first, Name=f'{first} {last}',
             Title=title, Department=None, Email=em, Phone=f'({area}) 555-01{R.randint(0, 99):02d}',
             MobilePhone=(f'({area}) 555-01{R.randint(0, 99):02d}' if R.random() < .4 else None), OwnerId=OWNER,
             CreatedDate=acct['CreatedDate'], LastModifiedDate=sfdt(rand_dt(datetime(2026, 1, 1), datetime(2026, 11, 30))))
    contacts.append(c); acct_contacts.setdefault(acct['Id'], []).append(c); return c

for sap in customers:
    name, cityname = SPECIAL.get(sap, (None, None))
    if name is None: name = next(names)
    city, st, zp, area, tz, dst = CITY[cityname] if cityname else R.choice(CITIES)
    created = rand_dt(datetime(2024, 1, 5), datetime(2026, 3, 30))
    num = None if sap in nulled else ('00' + sap if sap in padded else sap)
    a = dict(Id=new_id('001'), IsDeleted=0, MasterRecordId=None, Name=name, Type='Customer', ParentId=None,
             BillingStreet=f'{R.randint(100, 9800)} {R.choice(STREETS)}', BillingCity=city, BillingState=st,
             BillingPostalCode=zp, BillingCountry='United States', Phone=f'({area}) 555-01{R.randint(0, 99):02d}',
             Website=None, Industry=R.choice(INDUSTRIES), AccountNumber=None,
             NumberOfEmployees=R.choice([3, 5, 8, 12, 20, 35, 60, 120, 250]), OwnerId=OWNER,
             CreatedDate=sfdt(created), LastModifiedDate=sfdt(rand_dt(created, datetime(2026, 11, 30))),
             SAP_Customer_Number__c=num)
    if sap == HERO: a['NumberOfEmployees'] = 6
    accounts.append(a); acct_loc[sap] = (a, CITY[city])
    if sap == HERO:
        dave = contact(a, 'Dave', 'Marlowe', 'Owner', area)
        contact(a, 'Carol', 'Hensley', 'Office Manager', area)
    elif sap == LOOK1: contact(a, 'David', 'Marlowe', 'Project Manager', area)     # a cousin, same surname
    elif sap == LOOK2: contact(a, 'Dan', 'Marlow', 'Owner', area)
    else:
        for _ in range(R.choice([1, 1, 2])):
            while True:
                f, l = R.choice(FIRST), R.choice(LAST)
                if f'{f}.{l}'.lower() + '@example.com' not in used_email: break
            contact(a, f, l, R.choice(['Owner', 'Purchasing', 'Office Manager', 'Estimator', 'Foreman']), area)
by_sap = {s: acct_loc[s][0] for s in customers}

# ---------------------------------------------------------------- cases
def case(acct, who, subject, desc, status, prio, origin, ctype, created):
    closed = status == 'Closed'
    return dict(Id=new_id('500'), IsDeleted=0, CaseNumber=None, AccountId=acct['Id'] if acct else None,
                ContactId=who['Id'] if who else None, Subject=subject, Description=desc, Status=status,
                IsClosed=int(closed), IsEscalated=int(status == 'Escalated'), Priority=prio, Origin=origin, Type=ctype,
                ContactEmail=who['Email'] if who else None, ContactPhone=who['Phone'] if who else None, OwnerId=OWNER,
                CreatedDate=sfdt(created), LastModifiedDate=sfdt(created + timedelta(hours=R.randint(1, 40))),
                ClosedDate=sfdt(created + timedelta(days=2, hours=3)) if closed else None)
first_of = lambda s: acct_contacts[by_sap[s]['Id']][0]
ndet = [s for s in others if s not in nulled]
cases = [
    case(by_sap[HERO], dave, 'Overcharged on C24 timber 47x100 for months',
         'I think we have been charged more than our agreed price on the C24 47x100 for a long time. '
         'I was told 285 per hundred metres. Please check every invoice since July and tell me what we are owed.',
         'New', 'High', 'Email', 'Billing question', datetime(2026, 12, 15, 14, 2, 11)),
    case(by_sap[HERO], dave, 'Copy of the July statement', 'Please send a copy of the July statement for our records.',
         'Closed', 'Low', 'Phone', 'Billing question', datetime(2026, 8, 4, 9, 30, 0)),
    case(by_sap[LOOK1], first_of(LOOK1), 'Decking screws short on last delivery',
         'The box of 4.5x60 decking screws had 8 packs instead of 10.', 'Working', 'Medium', 'Phone', 'Delivery issue',
         datetime(2026, 12, 11, 16, 45, 0)),
    case(by_sap[LOOK2], first_of(LOOK2), 'Question about plywood pricing', 'Is the birch plywood price the same as in the spring?',
         'Closed', 'Low', 'Email', 'Pricing question', datetime(2026, 10, 2, 11, 5, 0)),
    case(by_sap[ndet[0]], first_of(ndet[0]), 'Invoice shows the wrong tax rate', 'Our resale certificate is on file, tax should be zero.',
         'Working', 'Medium', 'Email', 'Billing question', datetime(2026, 12, 8, 10, 12, 0)),
    case(by_sap[ndet[1]], first_of(ndet[1]), 'Pallet arrived with wet timber', 'Top layer of the C16 pallet was soaked.',
         'Escalated', 'High', 'Phone', 'Delivery issue', datetime(2026, 12, 3, 8, 20, 0)),
    case(by_sap[ndet[2]], first_of(ndet[2]), 'Change of delivery address', 'New yard address from January.',
         'New', 'Low', 'Web', 'Account change', datetime(2026, 12, 14, 17, 1, 0)),
    case(by_sap[ndet[3]], first_of(ndet[3]), 'Hammer handle cracked', 'Two of the 16 oz claw hammers have cracked handles.',
         'Closed', 'Medium', 'Email', 'Product quality', datetime(2026, 9, 21, 13, 40, 0)),
    case(by_sap[ndet[4]], first_of(ndet[4]), 'Need a quote for 200 sheets of OSB3', 'Delivery needed before the end of January.',
         'Working', 'Medium', 'Email', 'Quote', datetime(2026, 12, 10, 15, 30, 0)),
]
for i, c in enumerate(sorted(cases, key=lambda c: c['CreatedDate'])): c['CaseNumber'] = f'{1019 + i:08d}'
story_case = cases[0]

# ---------------------------------------------------------------- carrier data
ORIGIN = dict(name='Hartwell Timber & Tools Wholesale', street='4800 NW Front Avenue', city='Portland', state='OR', zip='97210')
ORIGIN_PLACE = ('Portland', 'OR', -8, True)
HUBS = [('Pasco', 'WA', -8, True), ('Boise', 'ID', -7, True), ('Salt Lake City', 'UT', -7, True), ('Sacramento', 'CA', -8, True),
        ('Denver', 'CO', -7, True), ('Spokane', 'WA', -8, True), ('Reno', 'NV', -8, True)]
SHIPPER = 'R4T7K2'

def nth_sunday(y, m, n):
    d = date(y, m, 1); d += timedelta(days=(6 - d.weekday()) % 7); return d + timedelta(weeks=n - 1)

def utc_offset(base, observes, d):
    return base + (1 if observes and nth_sunday(d.year, 3, 2) <= d < nth_sunday(d.year, 11, 1) else 0)

def ups_check_digit(body15):
    """The real UPS 1Z check digit: letters count (ordinal - 63) mod 10, even positions are doubled."""
    v = [int(c) if c.isdigit() else (ord(c) - 63) % 10 for c in body15]
    return str((10 - (sum(v[0::2]) + 2 * sum(v[1::2])) % 10) % 10)

used_pkg = set()
def tracking_number():
    while True:
        pid = R.randint(1000000, 9999999)
        if pid not in used_pkg: break
    used_pkg.add(pid); body = f'{SHIPPER}03{pid}'
    return '1Z' + body + ups_check_digit(body)

# status kinds: (type, two-letter code (opaque), description, simplified text, statusCode)
KINDS = dict(
    label=('M', 'MP', 'Shipper created a label, UPS has not received the package yet.', 'Label Created', '003'),
    pickup=('I', 'PU', 'Picked Up', 'In Transit', '038'),
    origin=('I', 'OR', 'Origin Scan', 'In Transit', '005'),
    depart=('I', 'DP', 'Departed from Facility', 'In Transit', '005'),
    arrive=('I', 'AR', 'Arrived at Facility', 'In Transit', '005'),
    ofd=('I', 'OT', 'Out For Delivery Today', 'Out for Delivery', '021'),
    delivered=('D', 'KB', 'Delivered', 'Delivered', '011'),
    exc_closed=('X', 'MX', 'The receiver was closed at the delivery attempt. UPS will try again.', 'Exception', '013'),
    exc_address=('X', 'RS', 'Address information is needed. Contact the shipper.', 'Action Required', '029'))

def timeline(pickup, lag, dest, outcome):
    """(local date, 'HH:MM', place, kind) from the label to the end state, oldest first."""
    hubs = R.sample([h for h in HUBS if h[0] != dest[0]], max(lag - 1, 0))
    ev = [(pickup, '08:10', ORIGIN_PLACE, 'label'), (pickup, '17:40', ORIGIN_PLACE, 'pickup'), (pickup, '21:30', ORIGIN_PLACE, 'origin')]
    for i, h in enumerate(hubs, 1):
        ev += [(pickup + timedelta(days=i), '03:15', h, 'arrive'), (pickup + timedelta(days=i), '09:40', h, 'depart')]
    last = pickup + timedelta(days=lag)
    ev.append((last, '04:30', dest, 'arrive'))
    if outcome == 'exc_address': ev.append((last, '09:10', dest, 'exc_address'))
    else:
        ev.append((last, '07:50', dest, 'ofd'))
        if outcome == 'delivered': ev.append((last, f'{R.randint(10, 15):02d}:{R.randint(0, 59):02d}', dest, 'delivered'))
        if outcome == 'exc_closed': ev.append((last, '15:40', dest, 'exc_closed'))
    return ev

def to_rows(ev, cut=None):
    rows = []
    for d, hm, (city, st, tz, obs), kind in ev:
        h, m = map(int, hm.split(':')); local = datetime.combine(d, time(h, m, R.randint(0, 59)))
        off = utc_offset(tz, obs, d); gmt = local - timedelta(hours=off)
        if cut and gmt > cut: continue
        rows.append(dict(kind=kind, local=local, gmt=gmt, off=off, city=city, state=st))
    return rows

SCHEMA = '''
CREATE TABLE sf_account (Id ID PRIMARY KEY NOT NULL, IsDeleted BOOLEAN NOT NULL, MasterRecordId REFERENCE, Name TEXT NOT NULL, Type TEXT,
  ParentId REFERENCE, BillingStreet TEXT, BillingCity TEXT, BillingState TEXT, BillingPostalCode TEXT, BillingCountry TEXT, Phone TEXT,
  Website TEXT, Industry TEXT, AccountNumber TEXT, NumberOfEmployees INT, OwnerId REFERENCE NOT NULL, CreatedDate DATETIME NOT NULL,
  LastModifiedDate DATETIME NOT NULL, SAP_Customer_Number__c TEXT);
CREATE TABLE sf_contact (Id ID PRIMARY KEY NOT NULL, IsDeleted BOOLEAN NOT NULL, AccountId REFERENCE, LastName TEXT NOT NULL, FirstName TEXT,
  Name TEXT NOT NULL, Title TEXT, Department TEXT, Email TEXT, Phone TEXT, MobilePhone TEXT, OwnerId REFERENCE NOT NULL,
  CreatedDate DATETIME NOT NULL, LastModifiedDate DATETIME NOT NULL);
CREATE TABLE sf_case (Id ID PRIMARY KEY NOT NULL, IsDeleted BOOLEAN NOT NULL, CaseNumber TEXT NOT NULL, AccountId REFERENCE, ContactId REFERENCE,
  Subject TEXT, Description TEXT, Status TEXT, IsClosed BOOLEAN NOT NULL, IsEscalated BOOLEAN NOT NULL, Priority TEXT, Origin TEXT, Type TEXT,
  ContactEmail TEXT, ContactPhone TEXT, OwnerId REFERENCE NOT NULL, CreatedDate DATETIME NOT NULL, LastModifiedDate DATETIME NOT NULL,
  ClosedDate DATETIME);
CREATE TABLE ups_shipment (reference_number TEXT PRIMARY KEY, inquiry_number TEXT, billing_document TEXT, sap_customer TEXT,
  pickup_date TEXT, scheduled_date TEXT, service_code TEXT, service_description TEXT,
  origin_name TEXT, origin_street TEXT, origin_city TEXT, origin_state TEXT, origin_zip TEXT,
  dest_name TEXT, dest_attention TEXT, dest_street TEXT, dest_city TEXT, dest_state TEXT, dest_zip TEXT);
CREATE TABLE ups_package (tracking_number TEXT PRIMARY KEY, reference_number TEXT, seq INT, weight_lbs TEXT, length TEXT, width TEXT, height TEXT,
  received_by TEXT, delivered_to TEXT);
CREATE TABLE ups_activity (tracking_number TEXT, seq INT, local_date TEXT, local_time TEXT, gmt_date TEXT, gmt_time TEXT, gmt_offset TEXT,
  city TEXT, state TEXT, country TEXT, status_type TEXT, status_code TEXT, status_description TEXT, status_simplified TEXT, status_number TEXT,
  PRIMARY KEY (tracking_number, seq));
'''

# who gets which end state
by_delivery = {d[0]: d for d in deliveries}
ok = lambda d: d[2] != HERO and d[4] == 'F2' and d[5] == '0'
recent = sorted((d for d in deliveries if ok(d) and d[0] != OFD_DELIVERY), key=lambda d: (d[3], d[1]), reverse=True)
in_transit = [d[0] for d in recent[:3]]
old = [d for d in deliveries if ok(d) and d[3] <= '2026-09-30']
exceptions = {d[0]: kind for d, kind in zip(R.sample(old, 2), ['exc_closed', 'exc_address'])}
assert OFD_DELIVERY in by_delivery

ship_rows, pkg_rows, act_rows, tracking_of = [], [], [], {}
for ref, bill, sap, bdate, btype, canc in deliveries:
    acct, (city, st, zp, area, tz, obs) = acct_loc[sap]
    pickup = date.fromisoformat(bdate)                       # SAP bills at goods issue: the parcel is picked up that day
    dest = (city, st, tz, obs)
    if ref == OFD_DELIVERY: outcome, lag, n_pkg, cut = 'ofd', 2, 1, None
    elif ref in in_transit: outcome, lag, n_pkg, cut = 'transit', 4, R.choice([1, 1, 2]), NOW_UTC
    elif ref in exceptions: outcome, lag, n_pkg, cut = exceptions[ref], R.randint(2, 3), 1, None
    else:
        outcome, lag, n_pkg, cut = 'delivered', R.randint(1, 4), R.choices([1, 2, 3], [80, 15, 5])[0], None
        lag = max(1, min(lag, (date(2026, 12, 15) - pickup).days))      # never delivered after yesterday
    tns = [tracking_number() for _ in range(n_pkg)]; tracking_of[ref] = tns[0]
    ev = timeline(pickup, lag, dest, outcome)
    end = pickup + timedelta(days=lag)
    ac = acct_contacts[acct['Id']][0]
    ship_rows.append((ref, tns[0], bill, sap, pickup.strftime('%Y%m%d'), end.strftime('%Y%m%d'), '518', 'UPS Ground',
                      ORIGIN['name'], ORIGIN['street'], ORIGIN['city'], ORIGIN['state'], ORIGIN['zip'],
                      acct['Name'], ac['Name'], acct['BillingStreet'], city, st, zp))
    rows = to_rows(ev, cut)
    rows.sort(key=lambda r: r['gmt'])
    for seq, tn in enumerate(tns):
        got = outcome == 'delivered'
        pkg_rows.append((tn, ref, seq, f'{R.randint(12, 180)}.00', str(R.randint(24, 96)), str(R.randint(10, 40)), str(R.randint(6, 30)),
                         ac['LastName'].upper() if got and R.random() < .6 else ('DOCK' if got else None),
                         R.choice(['FRONT DOOR', 'RECEIVING', 'OFFICE', 'LOADING DOCK']) if got else None))
        for s, r in enumerate(rows):
            t = KINDS[r['kind']]
            act_rows.append((tn, s, r['local'].strftime('%Y%m%d'), r['local'].strftime('%H%M%S'), r['gmt'].strftime('%Y%m%d'),
                             r['gmt'].strftime('%H%M%S'), f"{'-' if r['off'] < 0 else '+'}{abs(r['off']):02d}:00",
                             r['city'], r['state'], 'US', t[0], t[1], t[2], t[3], t[4]))

# ---------------------------------------------------------------- write
OUT.mkdir(parents=True, exist_ok=True)
db_path = OUT / 'crm_carrier.db'
if db_path.exists(): db_path.unlink()
out = sqlite3.connect(db_path); out.executescript(SCHEMA)
def put(table, dicts):
    for d in dicts: out.execute(f'INSERT INTO {table} ({",".join(d)}) VALUES ({",".join("?" * len(d))})', list(d.values()))
put('sf_account', accounts); put('sf_contact', contacts); put('sf_case', cases)
out.executemany('INSERT INTO ups_shipment VALUES (' + ','.join('?' * 19) + ')', ship_rows)
out.executemany('INSERT INTO ups_package VALUES (' + ','.join('?' * 9) + ')', pkg_rows)
out.executemany('INSERT INTO ups_activity VALUES (' + ','.join('?' * 15) + ')', act_rows)
out.commit(); out.close()

hero = by_sap[HERO]
look = lambda s, why: dict(account_id=by_sap[s]['Id'], name=by_sap[s]['Name'], sap_customer_number=s, billing_city=by_sap[s]['BillingCity'],
                           contact_email=acct_contacts[by_sap[s]['Id']][0]['Email'], why=why)
answer = dict(
    story_customer=dict(sap_customer_number=HERO, salesforce_account_id=hero['Id'], account_name=hero['Name'],
                        contact_id=dave['Id'], contact_name=dave['Name'], contact_email=dave['Email'],
                        open_case_id=story_case['Id'], open_case_number=story_case['CaseNumber'],
                        open_case_subject=story_case['Subject']),
    look_alike_accounts=[look(LOOK1, 'name differs by one word; its contact David Marlowe is a different person; other SAP number'),
                         look(LOOK2, 'name differs by one letter; other city and other SAP number')],
    out_for_delivery_shipment=dict(delivery=OFD_DELIVERY, tracking_number=tracking_of[OFD_DELIVERY], status_code='021',
                                   status_type='I', status_description='Out For Delivery Today', scheduled_delivery_date='20261216',
                                   note='status type I (in transit) and status code 021 (out for delivery): classify by the code'),
    other_in_transit=[dict(delivery=d, tracking_number=tracking_of[d], status_code='005') for d in in_transit],
    exception_shipments=[dict(delivery=d, tracking_number=tracking_of[d], status_code=KINDS[k][4]) for d, k in exceptions.items()],
    mess=dict(sap_number_with_leading_zeros=sorted(by_sap[s]['SAP_Customer_Number__c'] for s in padded),
              sap_number_missing=[by_sap[s]['Name'] for s in sorted(nulled)]))
(OUT / 'answer_key_crm_carrier.json').write_text(json.dumps(answer, indent=2) + '\n')

print(f'crm_carrier.db: {len(accounts)} accounts, {len(contacts)} contacts, {len(cases)} cases; {len(ship_rows)} shipments, '
      f'{len(pkg_rows)} packages, {len(act_rows)} scans; out for delivery {tracking_of[OFD_DELIVERY]} (delivery {OFD_DELIVERY}); '
      f'{len(in_transit)} in transit, {len(exceptions)} exceptions')
