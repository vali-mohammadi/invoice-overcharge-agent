"""Stand-in for two SAP S/4HANA Cloud OData V2 services, read only.

  /sap/opu/odata/sap/API_BILLING_DOCUMENT_SRV
  /sap/opu/odata/sap/API_SLSPRICINGCONDITIONRECORD_SRV      (an /s4hanacloud prefix is accepted too)

This is NOT SAP. It answers in the shape SAP publishes for these services (entity and
property names, keys, the {"d": {"results": []}} envelope, /Date(ms)/ dates, decimals
as strings, __deferred navigation, OData error body), on data made by seed.py.
Built from SAP's published service definitions: https://api.sap.com/api/API_BILLING_DOCUMENT_SRV/overview
and https://api.sap.com/api/API_SLSPRICINGCONDITIONRECORD_SRV/overview,
and the OData V2 JSON format: https://www.odata.org/documentation/odata-version-2-0/json-format/

Usage: python3 sap_standin.py [port, default 8701]     (Python standard library only)
"""
import json, re, sqlite3, sys
from datetime import date, datetime, timezone
from decimal import Decimal as D, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, unquote
from schema import ENTITIES, EDM

DB = Path(__file__).parent / 'company.db'
SCALE = dict(d3=3, d9=9, d0=0)

class ODataError(Exception):
    def __init__(self, status, code, msg): self.status, self.code, self.msg = status, code, msg

def load():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    data = {e: [dict(r) for r in con.execute(f'SELECT * FROM {e}')] for e in ENTITIES}
    con.close(); return data

def norm(v):
    """SAP shows numeric ids without leading zeros; accept both forms on input."""
    return v.lstrip('0') or '0' if isinstance(v, str) and v.isdigit() else v

def typed(kind, raw):
    """Stored text -> Python value used for comparing."""
    if raw is None: return None
    if kind in SCALE: return D(raw)
    if kind == 'date': return date.fromisoformat(raw)
    if kind == 'dto': return datetime.fromisoformat(raw).replace(tzinfo=timezone.utc)
    if kind == 'b': return raw == '1'
    return norm(raw)

def wire(kind, raw):
    """Stored text -> the JSON value SAP sends."""
    if raw is None: return None
    if kind in SCALE: return f'{D(raw):.{SCALE[kind]}f}'
    if kind == 'date':
        return f'/Date({int(datetime.combine(date.fromisoformat(raw), datetime.min.time(), timezone.utc).timestamp() * 1000)})/'
    if kind == 'dto':
        return f'/Date({int(datetime.fromisoformat(raw).replace(tzinfo=timezone.utc).timestamp() * 1000)}+0000)/'
    if kind == 'b': return raw == '1'
    return raw

# ---- $filter: tokens, then a small recursive-descent parser that returns a function(row) ----
TOKEN = re.compile(r"""\s*(?:(?P<dt>datetime(?:offset)?'[^']*')|(?P<str>'(?:[^']|'')*')|(?P<num>-?\d+(?:\.\d+)?)[MmDdFfLl]?
    |(?P<op>\(|\)|,)|(?P<name>[A-Za-z_][\w/]*))""", re.X)
FUNCS = dict(substringof=lambda a, b: a in b, startswith=lambda a, b: a.startswith(b), endswith=lambda a, b: a.endswith(b))
CMP = dict(eq=lambda a, b: a == b, ne=lambda a, b: a != b, gt=lambda a, b: a > b, ge=lambda a, b: a >= b,
           lt=lambda a, b: a < b, le=lambda a, b: a <= b)

def bad(msg): return ODataError(400, '/IWBEP/CM_MGW_RT/017', msg)

class Filter:
    def __init__(self, text, entity, data):
        self.entity, self.data, self.toks, self.i = entity, data, [], 0
        pos = 0
        while pos < len(text):
            m = TOKEN.match(text, pos)
            if not m or m.end() == pos:
                if text[pos:].strip() == '': break
                raise bad(f"Invalid token detected at position {pos + 1}")
            pos = m.end(); k = m.lastgroup; self.toks.append((k, m.group(k)))
        self.fn = self.or_()
        if self.i < len(self.toks): raise bad(f"Invalid filter expression near '{self.toks[self.i][1]}'")
    def peek(self): return self.toks[self.i] if self.i < len(self.toks) else (None, None)
    def take(self): t = self.peek(); self.i += 1; return t
    def kw(self, w):
        if self.peek() == ('name', w): self.i += 1; return True
        return False
    def or_(self):
        f = self.and_()
        while self.kw('or'): g = self.and_(); f = (lambda f, g: lambda r: f(r) or g(r))(f, g)
        return f
    def and_(self):
        f = self.not_()
        while self.kw('and'): g = self.not_(); f = (lambda f, g: lambda r: f(r) and g(r))(f, g)
        return f
    def not_(self):
        if self.kw('not'): f = self.not_(); return lambda r: not f(r)
        return self.cmp()
    def cmp(self):
        if self.peek() == ('op', '('):
            save = self.i; self.i += 1
            try:
                f = self.or_()
                if self.take() == ('op', ')') and self.peek()[1] not in CMP: return f
            except ODataError: pass
            self.i = save
        a = self.value()
        k, v = self.peek()
        if k == 'name' and v in CMP:
            self.i += 1; b = self.value(); op = CMP[v]
            def run(r, a=a, b=b, op=op):
                x, y = a(r), b(r)
                if x is None or y is None: return op(x, y) if op in (CMP['eq'], CMP['ne']) else False
                if isinstance(x, date) and isinstance(y, datetime): y = y.date()
                if isinstance(y, date) and isinstance(x, datetime): x = x.date()
                if isinstance(x, D) and isinstance(y, str) or isinstance(y, D) and isinstance(x, str):
                    try: x, y = D(str(x)), D(str(y))
                    except InvalidOperation: raise bad('Operand types do not match')
                try: return op(x, y)
                except TypeError: raise bad('Operand types do not match')
            return run
        return lambda r: bool(a(r))
    def value(self):
        k, v = self.take()
        if k == 'str': s = norm(v[1:-1].replace("''", "'")); return lambda r: s
        if k == 'num': n = D(v); return lambda r: n
        if k == 'dt':
            body = v[v.index("'") + 1:-1].rstrip('Z')
            try: d = datetime.fromisoformat(body)
            except ValueError: raise bad(f"Invalid datetime literal {v}")
            d = d.replace(tzinfo=timezone.utc) if v.startswith('datetimeoffset') else (d.date() if d.time() == datetime.min.time() else d.replace(tzinfo=timezone.utc))
            return lambda r: d
        if k == 'op' and v == '(':
            f = self.value()
            if self.take() != ('op', ')'): raise bad('Missing closing parenthesis')
            return f
        if k == 'name':
            if v in ('true', 'false'): b = v == 'true'; return lambda r: b
            if v == 'null': return lambda r: None
            if v in FUNCS and self.peek() == ('op', '('):
                self.i += 1; a = self.value()
                if self.take() != ('op', ','): raise bad(f'Function {v} needs two arguments')
                b = self.value()
                if self.take() != ('op', ')'): raise bad('Missing closing parenthesis')
                fn = FUNCS[v]; return lambda r: fn(str(a(r) or ''), str(b(r) or ''))
            if v in ('tolower', 'toupper') and self.peek() == ('op', '('):
                self.i += 1; a = self.value()
                if self.take() != ('op', ')'): raise bad('Missing closing parenthesis')
                return (lambda r: str(a(r) or '').lower()) if v == 'tolower' else (lambda r: str(a(r) or '').upper())
            return self.prop(v)
        raise bad('Invalid filter expression')
    def prop(self, path):
        entity, hops = self.entity, []
        *navs, name = path.split('/')
        for n in navs:
            spec = ENTITIES[entity]['nav'].get(n)
            if not spec or spec[1] != 'one': raise bad(f"Property '{n}' is not a to-one navigation of {entity}")
            hops.append((spec[0], spec[2])); entity = spec[0]
        kind = ENTITIES[entity]['fields'].get(name)
        if kind is None: raise bad(f"Property {name} not found in type {entity}Type")
        data = self.data
        def get(r):
            for target, on in hops:
                r = next((x for x in data[target] if all(norm(x[c]) == norm(r[c]) for c in on)), None)
                if r is None: return None
            return typed(kind, r[name])
        return get

# ---- request handling ----
SEG = re.compile(r"^(?P<name>\w+)(?:\((?P<key>.*)\))?$")

def find(entity, keytext):
    spec = ENTITIES[entity]; want = {}
    parts = re.findall(r"(?:(\w+)=)?(datetime'[^']*'|'(?:[^']|'')*'|[^,]+)", keytext)
    if len(parts) == 1 and not parts[0][0] and len(spec['keys']) == 1: parts = [(spec['keys'][0], parts[0][1])]
    for k, v in parts:
        if k not in spec['keys']: raise bad(f"Invalid key predicate for {entity}")
        if v.startswith('datetime'): want[k] = date.fromisoformat(v[9:-1][:10])
        else: want[k] = norm(v.strip("'"))
    if set(want) != set(spec['keys']): raise bad(f"Key predicate of {entity} needs: {', '.join(spec['keys'])}")
    return want

def key_url(base, entity, row):
    spec = ENTITIES[entity]
    def lit(k):
        return f"datetime'{row[k]}T00:00:00'" if spec['fields'][k] == 'date' else f"'{row[k]}'"
    ks = spec['keys']
    return f"{base}/{entity}(" + (lit(ks[0]) if len(ks) == 1 else ','.join(f'{k}={lit(k)}' for k in ks)) + ')'

def render(base, entity, row, data, select, expand):
    spec = ENTITIES[entity]; uri = key_url(base, entity, row)
    out = {'__metadata': {'id': uri, 'uri': uri, 'type': f"{spec['service']}.{entity}Type"}}
    cols = [c for c in spec['fields'] if not select or '*' in select or c in select]
    for c in cols: out[c] = wire(spec['fields'][c], row[c])
    for nav, (target, card, on) in spec['nav'].items():
        if select and '*' not in select and nav not in select and nav not in expand: continue
        if nav in expand:
            kids = [x for x in data[target] if all(norm(x[c]) == norm(row[c]) for c in on)]
            sub = [render(base, target, k, data, None, expand[nav]) for k in kids]
            out[nav] = {'results': sub} if card == 'many' else (sub[0] if sub else None)
        else: out[nav] = {'__deferred': {'uri': f'{uri}/{nav}'}}
    return out

def expand_tree(text, entity):
    tree = {}
    for path in filter(None, (p.strip() for p in (text or '').split(','))):
        node, e = tree, entity
        for nav in path.split('/'):
            if nav not in ENTITIES[e]['nav']: raise bad(f"Navigation property '{nav}' not found in type {e}Type")
            node = node.setdefault(nav, {}); e = ENTITIES[e]['nav'][nav][0]
    return tree

def metadata(service):
    x = [f'<?xml version="1.0" encoding="utf-8"?><edmx:Edmx Version="1.0" xmlns:edmx="http://schemas.microsoft.com/ado/2007/06/edmx">'
         f'<edmx:DataServices m:DataServiceVersion="2.0" xmlns:m="http://schemas.microsoft.com/ado/2007/08/dataservices/metadata">'
         f'<Schema Namespace="{service}" xmlns="http://schemas.microsoft.com/ado/2008/09/edm">']
    for e, s in ENTITIES.items():
        if s['service'] != service: continue
        x.append(f'<EntityType Name="{e}Type"><Key>' + ''.join(f'<PropertyRef Name="{k}"/>' for k in s['keys']) + '</Key>')
        for f, k in s['fields'].items():
            extra = f' Precision="24" Scale="{SCALE[k]}"' if k in SCALE else ''
            x.append(f'<Property Name="{f}" Type="{EDM[k]}" Nullable="{"false" if f in s["keys"] else "true"}"{extra}/>')
        x += [f'<NavigationProperty Name="{n}" ToEntity="{t[0]}Type" Multiplicity="{"*" if t[1] == "many" else "1"}"/>' for n, t in s['nav'].items()]
        x.append('</EntityType>')
    x.append('<EntityContainer Name="' + service + '_Entities">' + ''.join(
        f'<EntitySet Name="{e}" EntityType="{service}.{e}Type"/>' for e, s in ENTITIES.items() if s['service'] == service)
        + '</EntityContainer></Schema></edmx:DataServices></edmx:Edmx>')
    return ''.join(x)

def answer(data, url, host):
    u = urlsplit(url); q = dict(parse_qsl(u.query, keep_blank_values=True))
    m = re.match(r'^(?:/s4hanacloud)?(/sap/opu/odata/sap/(\w+))(?:/(.*))?$', unquote(u.path))
    services = {s['service'] for s in ENTITIES.values()}
    if not m or m.group(2) not in services:
        raise ODataError(404, '/IWFND/CM_MGW/004', f"No service found for namespace '', name '{m.group(2) if m else u.path}', version '0001'")
    service, rest = m.group(2), (m.group(3) or '').strip('/')
    base = f'http://{host}{u.path[:u.path.index(m.group(1))]}{m.group(1)}'
    if rest == '$metadata': return 200, 'application/xml', metadata(service)
    if rest == '':
        return 200, 'application/json', {'d': {'EntitySets': [e for e, s in ENTITIES.items() if s['service'] == service]}}
    segs = rest.split('/'); sm = SEG.match(segs[0])
    if not sm or sm.group('name') not in ENTITIES or ENTITIES[sm.group('name')]['service'] != service:
        raise ODataError(404, '/IWBEP/CM_MGW_RT/021', f"Resource not found for segment '{segs[0].split('(')[0]}'")
    entity, rows, single = sm.group('name'), None, False
    rows = data[entity]
    def by_key(entity, rows, keytext):
        want = find(entity, keytext)
        hit = [r for r in rows if all(typed(ENTITIES[entity]['fields'][k], r[k]) == v for k, v in want.items())]
        if not hit: raise ODataError(404, '/IWBEP/CM_MGW_RT/020', f"Resource not found for segment '{entity}Type'")
        return hit
    if sm.group('key') is not None: rows, single = by_key(entity, rows, sm.group('key')), True
    for seg in segs[1:]:
        nm = SEG.match(seg); spec = ENTITIES[entity]['nav'].get(nm.group('name')) if nm else None
        if not spec or not single: raise ODataError(404, '/IWBEP/CM_MGW_RT/021', f"Resource not found for segment '{seg}'")
        parent = rows[0]; entity = spec[0]
        rows = [x for x in data[entity] if all(norm(x[c]) == norm(parent[c]) for c in spec[2])]; single = spec[1] == 'one'
        if nm.group('key') is not None: rows, single = by_key(entity, rows, nm.group('key')), True
        if single and not rows: raise ODataError(404, '/IWBEP/CM_MGW_RT/020', f"Resource not found for segment '{seg}'")
    fields = ENTITIES[entity]['fields']
    for opt in q:
        if opt.startswith('$') and opt not in ('$filter', '$select', '$expand', '$orderby', '$top', '$skip', '$inlinecount', '$format'):
            raise bad(f"The query option '{opt}' is not supported")
    select = [s.strip() for s in q['$select'].split(',')] if q.get('$select') else None
    expand = expand_tree(q.get('$expand'), entity)
    for s in select or []:
        if s != '*' and s.split('/')[0] not in fields and s.split('/')[0] not in ENTITIES[entity]['nav']:
            raise bad(f"Property {s} not found in type {entity}Type")
    if single: return 200, 'application/json', {'d': render(base, entity, rows[0], data, select, expand)}
    if q.get('$filter'): f = Filter(q['$filter'], entity, data).fn; rows = [r for r in rows if f(r)]
    for part in reversed([p.split() for p in q.get('$orderby', '').split(',') if p.strip()]):
        if part[0] not in fields: raise bad(f"Property {part[0]} not found in type {entity}Type")
        k = fields[part[0]]
        rows = sorted(rows, key=lambda r: (r[part[0]] is None, typed(k, r[part[0]]) if r[part[0]] is not None else 0),
                      reverse=len(part) > 1 and part[1].lower() == 'desc')
    total = len(rows)
    try: skip, top = int(q.get('$skip', 0)), (int(q['$top']) if '$top' in q else None)
    except ValueError: raise bad('Invalid value for $top or $skip')
    rows = rows[skip:skip + top if top is not None else None]
    body = {'results': [render(base, entity, r, data, select, expand) for r in rows]}
    if q.get('$inlinecount') == 'allpages': body = {'__count': str(total), **body}
    return 200, 'application/json', {'d': body}

class Handler(BaseHTTPRequestHandler):
    data = None
    def log_message(self, *a): pass
    def send(self, status, ctype, body):
        raw = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status); self.send_header('Content-Type', ctype + '; charset=utf-8')
        self.send_header('Content-Length', str(len(raw))); self.send_header('DataServiceVersion', '2.0'); self.end_headers()
        self.wfile.write(raw)
    def do_GET(self):
        try: self.send(*answer(self.data, self.path, self.headers.get('Host', 'localhost')))
        except ODataError as e:
            self.send(e.status, 'application/json', {'error': {'code': e.code, 'message': {'lang': 'en', 'value': e.msg},
                'innererror': {'application': {'component_id': '', 'service_namespace': '/SAP/', 'service_id': '', 'service_version': '0001'},
                               'errordetails': [{'code': e.code, 'message': e.msg, 'propertyref': '', 'severity': 'error', 'target': ''}]}}})
    def do_POST(self):
        self.send(405, 'application/json', {'error': {'code': '/IWBEP/CM_MGW_RT/025', 'message': {'lang': 'en', 'value': 'Method not allowed: this stand-in is read only'}}})
    do_PUT = do_PATCH = do_DELETE = do_POST

def serve(port=8701):
    Handler.data = load()
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8701
    print(f'SAP stand-in on http://127.0.0.1:{port}/sap/opu/odata/sap/  (not SAP; see the file header)')
    serve(port).serve_forever()
