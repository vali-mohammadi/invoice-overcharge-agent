"""Stand-in for the UPS Tracking API (read only), on data made by seed_crm_carrier.py.

This is NOT UPS. It answers in the shape of UPS's published OpenAPI file (Tracking.yaml):
  GET /api/track/v1/details/{inquiryNumber}              by UPS tracking number (7 to 34 characters)
  GET /api/track/v1/reference/details/{referenceNumber}  by our reference number = the SAP delivery number
  GET /api/track/v1/shipment/details/{inquiryNumber}     the packages of one shipment, with offset and count
  POST /security/v1/oauth/token                          hands out a fake token (nothing is checked)
Required headers: transId and transactionSrc (the real API also wants Authorization: Bearer, which is accepted and ignored here).
Query parameters: locale, returnSignature, returnMilestones, returnPOD (as strings 'true'/'false'); on the reference path also
fromPickUpDate (default: today minus 14 days), toPickUpDate, destCountry, destZip, shipperNum, refNumType.
Answer: trackResponse -> shipment[] -> package[] -> activity[] (newest first) and currentStatus. Dates are YYYYMMDD strings,
times HHMMSS strings. Errors: {"response": {"errors": [{"code", "message"}]}}.

"Today" is fixed at 2026-12-16 because the data is fixed. UPS keeps data for 120 days; this stand-in does not drop old
shipments (the SAP data goes back seven months). Status codes are classified as the notes say: type letter I covers both
in transit and out for delivery, so read statusCode (005 on the way, 021 out for delivery, 011 delivered, 013 or 029 exception).

Built from UPS's published OpenAPI file: https://raw.githubusercontent.com/UPS-API/api-documentation/main/Tracking.yaml
GUESS marks a guess.

Usage: python3 carrier_standin.py [port, default 8703]     (Python standard library only)
"""
import base64, json, re, sqlite3, sys
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, unquote

DB = Path(__file__).parent / 'crm_carrier.db'
TODAY = date(2026, 12, 16)
REFERENCE_WINDOW_DAYS = 14        # Tracking.yaml: fromPickUpDate defaults to the current date minus 14
SHIPPER_NUMBER = 'R4T7K2'

class UPSError(Exception):
    def __init__(self, status, code, msg): self.status, self.code, self.msg = status, code, msg

# GUESS: the numeric codes below are placeholders. The real code table was behind a 403 (notes, section 0). Only TW0001
# and 151018 are from memory.
NOT_FOUND = lambda: UPSError(404, 'TW0001', 'Tracking Information Not Found')
BAD_NUMBER = lambda: UPSError(400, '151018', 'Invalid inquiry number')

def load():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    ships = {r['reference_number']: dict(r) for r in con.execute('SELECT * FROM ups_shipment')}
    pkgs, acts, index = {}, {}, {}
    for r in con.execute('SELECT * FROM ups_package ORDER BY reference_number, seq'):
        pkgs.setdefault(r['reference_number'], []).append(dict(r)); index[r['tracking_number']] = r['reference_number']
    for r in con.execute('SELECT * FROM ups_activity ORDER BY tracking_number, seq'):
        acts.setdefault(r['tracking_number'], []).append(dict(r))
    con.close()
    return dict(ships=ships, pkgs=pkgs, acts=acts, index=index)

# ------------------------------------------------------------------ building the answer
def status(a):
    return dict(type=a['status_type'], code=a['status_code'], description=a['status_description'],
                simplifiedTextDescription=a['status_simplified'], statusCode=a['status_number'])

def activity(a):
    return dict(status=status(a), date=a['local_date'], time=a['local_time'], gmtDate=a['gmt_date'], gmtTime=a['gmt_time'],
                gmtOffset=a['gmt_offset'], location=dict(address=dict(city=a['city'], stateProvince=a['state'], countryCode=a['country'], country=a['country'])),
                logicalScan=False)

MILESTONES = [('Order Processed', 'label'), ('Shipped', 'pickup'), ('Out For Delivery', 'ofd'), ('Delivered', 'delivered')]
KIND_BY_NUMBER = dict(label='003', pickup='038', ofd='021', delivered='011')

def package(data, ship, pkg, total, q):
    acts = list(reversed(data['acts'][pkg['tracking_number']]))          # newest first, as UPS sends it
    cur = acts[0]; delivered = cur['status_number'] == '011'
    out = dict(trackingNumber=pkg['tracking_number'], packageCount=total, currentStatus=status(cur), statusCode=cur['status_number'],
               statusDescription=cur['status_description'], activity=[activity(a) for a in acts])
    out['deliveryDate'] = [dict(type='DEL', date=cur['local_date'])] if delivered else [dict(type='SDD', date=ship['scheduled_date'])]
    if delivered: out['deliveryTime'] = dict(type='DEL', endTime=cur['local_time'])
    elif cur['status_type'] != 'X': out['deliveryTime'] = dict(type='EOD', endTime='210000')
    if delivered:                                                          # "populated only when the package is delivered"
        info = dict(location=pkg['delivered_to'], receivedBy=pkg['received_by'])
        if q.get('returnSignature') == 'true': info['signature'] = dict(image=base64.b64encode(b'stand-in signature image').decode())
        if q.get('returnPOD') == 'true': info['pod'] = dict(content=base64.b64encode(b'stand-in proof of delivery').decode())
        out['deliveryInformation'] = info
    out['service'] = dict(code=ship['service_code'], levelCode='011', description=ship['service_description'])
    out['packageAddress'] = [
        dict(type='ORIGIN', name=ship['origin_name'], address=dict(addressLine1=ship['origin_street'], city=ship['origin_city'],
             stateProvince=ship['origin_state'], postalCode=ship['origin_zip'], countryCode='US', country='US')),
        dict(type='DESTINATION', name=ship['dest_name'], attentionName=ship['dest_attention'], address=dict(addressLine1=ship['dest_street'],
             city=ship['dest_city'], stateProvince=ship['dest_state'], postalCode=ship['dest_zip'], countryCode='US', country='US'))]
    out['weight'] = dict(unitOfMeasurement='LBS', weight=pkg['weight_lbs'])
    out['dimension'] = dict(length=pkg['length'], width=pkg['width'], height=pkg['height'], unitOfDimension='IN')
    out['referenceNumber'] = [dict(type='SHIPMENT', number=ship['reference_number'])]
    if q.get('returnMilestones') == 'true':        # GUESS: only the field names are from the schema; values and states are invented
        seen = {a['status_number'] for a in acts}; reached = [k for _, k in MILESTONES if KIND_BY_NUMBER[k] in seen]
        out['milestones'] = [dict(category=c, code=f'MS{i:03d}', current=(k == reached[-1]), description=c, linkedActivity='',
                                  state='Completed' if k in reached else 'Pending', subMilestone=dict(category=c))
                             for i, (c, k) in enumerate(MILESTONES, 1)]
    return out

def shipment(data, ref, inquiry, q, only=None, offset=0, count=None):
    ship = data['ships'][ref]; pk = data['pkgs'][ref]; total = len(pk)
    if only: pk = [p for p in pk if p['tracking_number'] == only]
    if count is not None: pk = pk[offset:offset + count]
    return dict(inquiryNumber=inquiry, package=[package(data, ship, p, total, q) for p in pk])

# ------------------------------------------------------------------ routes
def check_inquiry(n):
    if not 7 <= len(n) <= 34: raise BAD_NUMBER()
    return n

def pickup_date(q, name, default):
    v = q.get(name)
    if v is None: return default
    if not re.fullmatch(r'\d{8}', v): raise UPSError(400, '151020', f'Invalid {name}: use YYYYMMDD')    # GUESS: code and text
    return v

def answer(data, method, url, headers):
    u = urlsplit(url); path = unquote(u.path).rstrip('/'); q = dict(parse_qsl(u.query, keep_blank_values=True))
    if method == 'POST' and path == '/security/v1/oauth/token':           # GUESS: values from the notes (memory); all fields are strings
        return 200, dict(token_type='Bearer', issued_at=str(int(datetime.now(timezone.utc).timestamp() * 1000)), client_id='stand-in-client',
                         access_token='eyJ.stand-in.token', scope='', expires_in='14399', refresh_count='0', status='approved')
    if method != 'GET': raise UPSError(405, '10405', 'Method not allowed: this stand-in is read only')
    m = re.fullmatch(r'/api/track/v1/(details|reference/details|shipment/details)/([^/]+)', path)
    if not m: raise UPSError(404, '10404', 'Resource not found')
    for h in ('transId', 'transactionSrc'):                               # both are required; header names are case-insensitive on the wire
        if not (headers.get(h) or '').strip(): raise UPSError(400, '10001', f'Missing required header: {h}')   # GUESS: code and text
    kind, n = m.group(1), m.group(2)
    if kind == 'reference/details':
        ref = n
        if q.get('refNumType', 'SmallPackage') not in ('SmallPackage', 'fgv'): raise UPSError(400, '151021', 'Invalid refNumType')   # GUESS: code
        start = pickup_date(q, 'fromPickUpDate', (TODAY - timedelta(days=REFERENCE_WINDOW_DAYS)).strftime('%Y%m%d'))
        end = pickup_date(q, 'toPickUpDate', TODAY.strftime('%Y%m%d'))
        s = data['ships'].get(ref)
        if (not s or not start <= s['pickup_date'] <= end or (q.get('destZip') and not s['dest_zip'].startswith(q['destZip']))
                or (q.get('destCountry') and q['destCountry'].upper() != 'US') or (q.get('shipperNum') and q['shipperNum'] != SHIPPER_NUMBER)):
            raise NOT_FOUND()
        return 200, dict(trackResponse=dict(shipment=[shipment(data, ref, s['inquiry_number'], q)]))
    n = check_inquiry(n); ref = data['index'].get(n)
    if not ref: raise NOT_FOUND()
    lead = data['ships'][ref]['inquiry_number']
    if kind == 'shipment/details':
        try: offset, count = int(q.get('offset', 0)), int(q.get('count', 50))
        except ValueError: raise UPSError(400, '151022', 'Invalid offset or count')                    # GUESS: code
        return 200, dict(trackResponse=dict(shipment=[shipment(data, ref, n, q, None, offset, count)]))
    # tracking with the lead number returns every package; with a child number only that package (2015 UPS FAQ, legacy API)
    return 200, dict(trackResponse=dict(shipment=[shipment(data, ref, n, q, None if n == lead else n)]))

class Handler(BaseHTTPRequestHandler):
    data = None
    def log_message(self, *a): pass
    def send(self, status_, body):
        raw = json.dumps(body).encode()
        self.send_response(status_); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(raw)))
        self.end_headers(); self.wfile.write(raw)
    def handle_any(self, method):
        try: self.send(*answer(self.data, method, self.path, self.headers))
        except UPSError as e: self.send(e.status, dict(response=dict(errors=[dict(code=e.code, message=e.msg)])))
    def do_GET(self): self.handle_any('GET')
    def do_POST(self): self.handle_any('POST')
    def do_PUT(self): self.handle_any('PUT')
    do_PATCH = do_DELETE = do_PUT

def serve(port=8703):
    Handler.data = load()
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8703
    print(f'UPS tracking stand-in on http://127.0.0.1:{port}/api/track/v1/  (not UPS; see the file header)')
    serve(port).serve_forever()
