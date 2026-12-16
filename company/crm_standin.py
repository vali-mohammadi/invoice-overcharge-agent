"""Stand-in for the Salesforce REST API (read only): Account, Contact and Case, on data made by seed_crm_carrier.py.

This is NOT Salesforce. It answers in the shape the REST API Developer Guide publishes:
  GET  /services/data/                                    list of API versions
  GET  /services/data/vXX.X/                              resource list (any version number is accepted)
  GET  /services/data/vXX.X/query?q=<SOQL>   (also /queryAll, and /query/<locator> for the next page)
  GET  /services/data/vXX.X/sobjects/{Account|Contact|Case}/{id}[?fields=A,B]       (15 or 18 char id)
  GET  /services/data/vXX.X/sobjects/{Object}/{ExternalIdField__c}/{value}          (300 if more than one match)
  GET  /services/data/vXX.X/sobjects/{Object}/describe, /limits
  POST /services/oauth2/token                              hands out a fake token (nothing is checked)
Errors are Salesforce's shape: a top-level JSON array of {message, errorCode}, with the matching HTTP status.
No authentication is required; an Authorization header is accepted and ignored.

SOQL: SELECT field list (with Parent.Field paths and (SELECT ... FROM Children) sub-queries, or COUNT()),
FROM, WHERE (= != <> < > <= >= LIKE IN, NOT IN, AND OR NOT, parentheses; string, number, null, true/false,
date and dateTime literals), ORDER BY (ASC/DESC, NULLS FIRST/LAST), LIMIT, OFFSET.

Paging: the batch size is BATCH_SIZE = 2000, as in Salesforce, so with the 61 contacts and 9 cases here
nextRecordsUrl never appears. It is implemented anyway (tests set BATCH_SIZE = 2).

Built from Salesforce's REST API Developer Guide (https://resources.docs.salesforce.com/latest/latest/en-us/sfdc/pdf/api_rest.pdf)
and SOQL guide (https://resources.docs.salesforce.com/latest/latest/en-us/sfdc/pdf/salesforce_soql_sosl.pdf).
Places where this file guesses are marked GUESS.

Usage: python3 crm_standin.py [port, default 8702]     (Python standard library only)
"""
import json, re, sqlite3, sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, unquote

DB = Path(__file__).parent / 'crm_carrier.db'
LATEST = '68.0'
BATCH_SIZE = 2000
DAILY_LIMIT = 15000                      # Developer Edition allowance, shown in the Sforce-Limit-Info header
# The guide's own example of ?fields= shows only the requested fields, no attributes and no Id; a real org (from
# memory) adds both. The notes say: follow the guide, keep it switchable.
FIELDS_PARAM_ADDS_ID_AND_ATTRIBUTES = False
TABLE = dict(Account='sf_account', Contact='sf_contact', Case='sf_case')
PREFIX = dict(Account='001', Contact='003', Case='500')
# parent (lookup) relationships: relationship name -> (foreign key field, parent object)
PARENTS = dict(Account=dict(Parent=('ParentId', 'Account')), Contact=dict(Account=('AccountId', 'Account')),
               Case=dict(Account=('AccountId', 'Account'), Contact=('ContactId', 'Contact')))
# child relationships: relationship name -> (child object, foreign key field on the child)
CHILDREN = dict(Account=dict(Contacts=('Contact', 'AccountId'), Cases=('Case', 'AccountId')),
                Contact=dict(Cases=('Case', 'ContactId')), Case={})
EXTERNAL_IDS = dict(Account={'SAP_Customer_Number__c'}, Contact=set(), Case=set())
SF_TYPE = dict(ID='id', REFERENCE='reference', TEXT='string', BOOLEAN='boolean', DATETIME='datetime', INT='int', DOUBLE='double')

class SFError(Exception):
    def __init__(self, status, code, msg, fields=None): self.status, self.code, self.msg, self.fields = status, code, msg, fields

NOT_FOUND = lambda: SFError(404, 'NOT_FOUND', 'The requested resource does not exist')

def load():
    con = sqlite3.connect(DB); con.row_factory = sqlite3.Row
    objs = {}
    for name, table in TABLE.items():
        cols = [(c['name'], c['type'].upper(), bool(c['notnull'])) for c in con.execute(f'PRAGMA table_info({table})')]
        rows = []
        for r in con.execute(f'SELECT * FROM {table} ORDER BY rowid'):
            d = dict(r)
            for c, t, _ in cols:
                if t == 'BOOLEAN': d[c] = bool(d[c])
            rows.append(d)
        objs[name] = dict(order=[c[0] for c in cols], types={c[0]: c[1] for c in cols}, notnull={c[0]: c[2] for c in cols},
                          lc={c[0].lower(): c[0] for c in cols}, rows=rows, by_id={r['Id']: r for r in rows})
    con.close(); return objs

# ------------------------------------------------------------------ SOQL: tokens and syntax tree
TOKEN = re.compile(r"""\s*(?:(?P<str>'(?:\\.|[^'\\])*')
    |(?P<dt>\d{4}-\d\d-\d\d(?:T\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:?\d\d))?(?!\w))
    |(?P<num>-?\d+(?:\.\d+)?)
    |(?P<id>[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)
    |(?P<op><=|>=|!=|<>|=|<|>)
    |(?P<p>[(),]))""", re.X)
ESCAPES = {"'": "'", '\\': '\\', '"': '"', 'n': '\n', 't': '\t', 'r': '\r', 'b': '\b', 'f': '\f'}

def unescape(lit, fail):
    out, i = [], 0
    while i < len(lit):
        c = lit[i]
        if c != '\\': out.append(c); i += 1; continue
        n = lit[i + 1]
        if n in ESCAPES: out.append(ESCAPES[n])
        elif n in '%_': out.append('\\' + n)           # kept: LIKE reads them as a literal % or _
        else: fail(f"unknown escape sequence '\\{n}'")
        i += 2
    return ''.join(out)

class Soql:
    """Query text -> syntax tree. Errors carry the position, in Salesforce's three-line style."""
    def __init__(self, text):
        self.text, self.toks, self.i, pos = text, [], 0, 0
        while pos < len(text):
            m = TOKEN.match(text, pos)
            if not m or m.end() == pos:
                if text[pos:].strip() == '': break
                p = pos + len(text[pos:]) - len(text[pos:].lstrip())
                self.fail(p, f"unexpected token: '{text[p]}'")
            pos = m.end(); k = m.lastgroup
            self.toks.append((k, m.group(k), m.start(k)))
        self.tree = self.query()
        if self.i < len(self.toks): self.fail(self.toks[self.i][2], f"unexpected token: '{self.toks[self.i][1]}'")
    def fail(self, pos, msg, code='MALFORMED_QUERY'): raise soql_error(self.text, pos, msg, code)
    def peek(self): return self.toks[self.i] if self.i < len(self.toks) else ('eof', '<EOF>', len(self.text))
    def next(self): t = self.peek(); self.i += 1; return t
    def is_kw(self, w): t = self.peek(); return t[0] == 'id' and t[1].upper() == w
    def kw(self, w):
        if self.is_kw(w): self.i += 1; return True
        return False
    def expect_kw(self, w):
        if not self.kw(w): t = self.peek(); self.fail(t[2], f"unexpected token: '{t[1]}'")
    def expect_p(self, c):
        t = self.next()
        if t[:2] != ('p', c): self.fail(t[2], f"unexpected token: '{t[1]}'")
    def number(self):
        t = self.next()
        if t[0] != 'num' or '.' in t[1]: self.fail(t[2], f"unexpected token: '{t[1]}'")
        return int(t[1])
    def query(self):
        self.expect_kw('SELECT'); count, items = False, []
        if self.is_kw('COUNT') and self.toks[self.i + 1:self.i + 3] and [t[1] for t in self.toks[self.i + 1:self.i + 3]] == ['(', ')']:
            self.i += 3; count = True
        else:
            while True:
                t = self.next()
                if t[0] == 'p' and t[1] == '(':
                    sub = self.query(); self.expect_p(')'); items.append(('sub', sub, t[2]))
                elif t[0] == 'id' and t[1].upper() not in ('FROM', 'SELECT'): items.append(('field', t[1], t[2]))
                else: self.fail(t[2], f"unexpected token: '{t[1]}'")
                if self.peek()[:2] == ('p', ','): self.i += 1; continue
                break
        self.expect_kw('FROM'); t = self.next()
        if t[0] != 'id': self.fail(t[2], f"unexpected token: '{t[1]}'")
        q = dict(count=count, items=items, source=(t[1], t[2]), where=None, order=[], limit=None, offset=None)
        if self.kw('WHERE'): q['where'] = self.or_()
        if self.kw('ORDER'):
            self.expect_kw('BY')
            while True:
                t = self.next()
                if t[0] != 'id': self.fail(t[2], f"unexpected token: '{t[1]}'")
                desc, nulls_first = False, None
                if self.kw('DESC'): desc = True
                else: self.kw('ASC')
                if self.kw('NULLS'):
                    nulls_first = self.is_kw('FIRST')
                    if not (self.kw('FIRST') or self.kw('LAST')): self.fail(self.peek()[2], f"unexpected token: '{self.peek()[1]}'")
                q['order'].append((t[1], t[2], desc, nulls_first))
                if self.peek()[:2] == ('p', ','): self.i += 1; continue
                break
        if self.kw('LIMIT'): q['limit'] = self.number()
        if self.kw('OFFSET'): q['offset'] = self.number()
        return q
    def or_(self):
        a = self.and_()
        while self.kw('OR'): a = ('or', a, self.and_())
        return a
    def and_(self):
        a = self.not_()
        while self.kw('AND'): a = ('and', a, self.not_())
        return a
    def not_(self):
        if self.kw('NOT'): return ('not', self.not_())
        if self.peek()[:2] == ('p', '('):
            self.i += 1; a = self.or_(); self.expect_p(')'); return a
        t = self.next()
        if t[0] != 'id': self.fail(t[2], f"unexpected token: '{t[1]}'")
        neg = self.kw('NOT')
        if neg and not self.is_kw('IN'): self.fail(self.peek()[2], f"unexpected token: '{self.peek()[1]}'")
        if self.kw('IN'):
            self.expect_p('('); vals = [self.value()]
            while self.peek()[:2] == ('p', ','): self.i += 1; vals.append(self.value())
            self.expect_p(')'); return ('in', t[1], t[2], vals, neg)
        if self.kw('LIKE'): return ('like', t[1], t[2], self.value())
        o = self.next()
        if o[0] != 'op': self.fail(o[2], f"unexpected token: '{o[1]}'")      # IS NULL is not SOQL: write = null
        return ('cmp', t[1], t[2], '!=' if o[1] == '<>' else o[1], self.value())
    def value(self):
        t = self.next()
        if t[0] == 'str': return ('str', unescape(t[1][1:-1], lambda m: self.fail(t[2], m)), t[2])
        if t[0] == 'num': return ('num', float(t[1]) if '.' in t[1] else int(t[1]), t[2])
        if t[0] == 'dt': return ('dt', t[1], t[2])
        if t[0] == 'id' and t[1].upper() in ('TRUE', 'FALSE'): return ('bool', t[1].upper() == 'TRUE', t[2])
        if t[0] == 'id' and t[1].upper() == 'NULL': return ('null', None, t[2])
        self.fail(t[2], f"unexpected token: '{t[1]}'")

def soql_error(text, pos, msg, code):
    row = text.count('\n', 0, pos) + 1; start = text.rfind('\n', 0, pos) + 1
    line = text[start:text.find('\n', pos) if '\n' in text[pos:] else len(text)]
    return SFError(400, code, f"\n{line}\n{' ' * (pos - start)}^\nERROR at Row:{row}:Column:{pos - start + 1}\n{msg}")

# ------------------------------------------------------------------ SOQL: compile against the data, run
def parse_dt(s):
    m = re.fullmatch(r'(\d{4}-\d\d-\d\d)(?:T(\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:?\d\d))?', s)
    if not m: raise ValueError(s)
    d, t, frac, z = m.groups(); t = t or '00:00:00'; z = z or 'Z'
    z = '+0000' if z == 'Z' else z.replace(':', '')
    return datetime.strptime(f'{d}T{t}.{(frac or "0")[:6].ljust(6, "0")}{z}', '%Y-%m-%dT%H:%M:%S.%f%z')

def like_regex(pat):
    out, i = [], 0
    while i < len(pat):
        c = pat[i]
        if c == '\\' and i + 1 < len(pat) and pat[i + 1] in '%_': out.append(re.escape(pat[i + 1])); i += 2; continue
        out.append('.*' if c == '%' else '.' if c == '_' else re.escape(c)); i += 1
    return re.compile(''.join(out), re.S | re.I)

class Engine:
    def __init__(self, data, ver): self.data, self.ver = data, ver
    def obj(self, name, text, pos):
        for k in self.data:
            if k.lower() == name.lower(): return k
        raise soql_error(text, pos, f"sObject type '{name}' is not supported. If you are attempting to use a custom object, be sure to "
                         "append the '__c' after the entity name. Please reference your WSDL or the describe call for the appropriate names.", 'INVALID_TYPE')
    def path(self, obj, dotted, pos, text):
        """'Account.Name' on Contact -> (chain of (relationship, fk, parent object), field name, type)."""
        segs, chain, cur = dotted.split('.'), [], obj
        for s in segs[:-1]:
            hit = next(((r, v) for r, v in PARENTS[cur].items() if r.lower() == s.lower()), None)
            if not hit: raise self.no_column(s, cur, text, pos)
            chain.append((hit[0], hit[1][0], hit[1][1])); cur = hit[1][1]
        meta = self.data[cur]; f = meta['lc'].get(segs[-1].lower())
        if not f: raise self.no_column(segs[-1], cur, text, pos)
        return chain, f, meta['types'][f]
    def no_column(self, name, obj, text, pos):
        return soql_error(text, pos, f"No such column '{name}' on entity '{obj}'. If you are attempting to use a custom field, be sure to append "
                          "the '__c' after the custom field name. Please reference your WSDL or the describe call for the appropriate names.", 'INVALID_FIELD')
    def follow(self, row, chain):
        for _, fk, parent in chain:
            row = self.data[parent]['by_id'].get(row[fk]) if row else None
        return row
    def literal(self, ftype, name, val, text):
        kind, v, pos = val
        bad = lambda want: soql_error(text, pos, f"value of filter criterion for field '{name}' must be of type {want} and should not be enclosed in quotes", 'MALFORMED_QUERY')
        if kind == 'null': return None
        if ftype == 'BOOLEAN':
            if kind != 'bool': raise bad('boolean')
            return v
        if ftype in ('INT', 'DOUBLE'):
            if kind != 'num': raise bad('double')
            return v
        if ftype == 'DATETIME':
            if kind != 'dt': raise bad('dateTime')
            return parse_dt(v)
        if kind != 'str': raise bad('string')
        return v
    def where(self, tree, obj, text):
        """Syntax tree -> function(row) -> bool."""
        op = tree[0]
        if op == 'or': a, b = self.where(tree[1], obj, text), self.where(tree[2], obj, text); return lambda r: a(r) or b(r)
        if op == 'and': a, b = self.where(tree[1], obj, text), self.where(tree[2], obj, text); return lambda r: a(r) and b(r)
        if op == 'not': a = self.where(tree[1], obj, text); return lambda r: not a(r)
        name, pos = tree[1], tree[2]
        chain, f, ftype = self.path(obj, name, pos, text)
        def get(r):
            r = self.follow(r, chain); v = r[f] if r else None
            return parse_dt(v) if v is not None and ftype == 'DATETIME' else v
        idlike = ftype in ('ID', 'REFERENCE')
        def same(a, b):                                   # strings compare without case; a 15-char id matches the front of an 18-char id
            if isinstance(a, str) and isinstance(b, str):
                if idlike: return a == b or (len(b) == 15 and a[:15] == b) or (len(a) == 15 and b[:15] == a)
                return a.casefold() == b.casefold()
            return a == b
        if op == 'in':
            vals = [self.literal(ftype, name, v, text) for v in tree[3]]; neg = tree[4]
            return lambda r: (not any(same(get(r), v) for v in vals)) if neg else any(same(get(r), v) for v in vals)
        if op == 'like':
            if ftype not in ('TEXT', 'ID', 'REFERENCE'): raise soql_error(text, pos, f"field '{name}' can not be filtered in a LIKE operation", 'MALFORMED_QUERY')
            pat = self.literal(ftype, name, tree[3], text)
            if pat is None: raise soql_error(text, tree[3][2], 'LIKE needs a string', 'MALFORMED_QUERY')
            rx = like_regex(pat); return lambda r: (get(r) is not None) and bool(rx.fullmatch(get(r)))
        cmpop, lit = tree[3], self.literal(ftype, name, tree[4], text)
        def run(r):
            v = get(r)
            if cmpop == '=': return v is None if lit is None else (v is not None and same(v, lit))
            # GUESS (memory): in SOQL, != also matches rows where the field is empty
            if cmpop == '!=': return v is not None if lit is None else not (v is not None and same(v, lit))
            if v is None or lit is None: return False
            a, b = (v.casefold(), lit.casefold()) if isinstance(v, str) else (v, lit)
            return a < b if cmpop == '<' else a > b if cmpop == '>' else a <= b if cmpop == '<=' else a >= b
        return run
    def run(self, q, text, outer=None):
        """-> (total size, records) for one query tree. outer = (parent object name, parent row) inside a sub-query."""
        if outer:
            rel, pos = q['source']; hit = next(((r, v) for r, v in CHILDREN[outer[0]].items() if r.lower() == rel.lower()), None)
            if not hit: raise soql_error(text, pos, f"Didn't understand relationship '{rel}' in FROM part of query call. If you are attempting to use a custom "
                                         "relationship, be sure to append the '__c' after the custom relationship name.", 'INVALID_TYPE')
            obj, fk = hit[1]
        else: obj = self.obj(q['source'][0], text, q['source'][1])
        rows = self.data[obj]['rows']
        if outer: rows = [r for r in rows if r[fk] == outer[1]['Id']]
        if q['where']: f = self.where(q['where'], obj, text); rows = [r for r in rows if f(r)]
        for name, pos, desc, nulls_first in reversed(q['order']):
            chain, field, ftype = self.path(obj, name, pos, text)
            val = lambda r: (lambda x: x.casefold() if isinstance(x, str) else x)((self.follow(r, chain) or {}).get(field))
            full = [r for r in rows if val(r) is not None]; empty = [r for r in rows if val(r) is None]
            full = sorted(full, key=val, reverse=desc)
            first = (not desc) if nulls_first is None else nulls_first          # Salesforce default: empty first for ASC, last for DESC
            rows = empty + full if first else full + empty
        if q['offset']: rows = rows[q['offset']:]
        if q['limit'] is not None: rows = rows[:q['limit']]
        if q['count']: return len(rows), []
        specs = []
        for kind, name, pos in q['items']:
            if kind == 'field': specs.append(('field',) + self.path(obj, name, pos, text))
            else: specs.append(('sub', name, pos))
        return len(rows), [self.render(obj, r, specs, text) for r in rows]
    def url(self, obj, row): return f"/services/data/v{self.ver}/sobjects/{obj}/{row['Id']}"
    def render(self, obj, row, specs, text):
        rec = {'attributes': {'type': obj, 'url': self.url(obj, row)}}
        for sp in specs:
            if sp[0] == 'sub':
                total, recs = self.run(sp[1], text, (obj, row))
                rec[self.child_name(obj, sp[1])] = {'totalSize': total, 'done': True, 'records': recs} if recs else None
                continue                                   # GUESS (memory): a parent with no children shows null
            _, chain, f, _t = sp; out, cur, ok = rec, row, True
            for rel, fk, parent in chain:
                pr = self.data[parent]['by_id'].get(cur[fk]);
                if pr is None: out[rel] = None; ok = False; break
                if out.get(rel) is None: out[rel] = {'attributes': {'type': parent, 'url': self.url(parent, pr)}}
                out, cur = out[rel], pr
            if ok: out[f] = cur[f]
        return rec
    def child_name(self, obj, sub):
        return next(r for r in CHILDREN[obj] if r.lower() == sub['source'][0].lower())

# ------------------------------------------------------------------ routes
ID_SHAPE = re.compile(r'^[A-Za-z0-9]{15}(?:[A-Za-z0-9]{3})?$')

def resolve_obj(data, name):
    return next((k for k in data if k.lower() == name.lower()), None)

def find_by_id(data, obj, rid):
    if not ID_SHAPE.match(rid) or not rid.startswith(PREFIX[obj]):
        raise SFError(400, 'MALFORMED_ID', f'{obj} ID: id value of incorrect type: {rid}', ['Id'])
    meta = data[obj]
    row = meta['by_id'].get(rid) if len(rid) == 18 else next((r for i, r in meta['by_id'].items() if i[:15] == rid), None)
    if not row: raise NOT_FOUND()
    return row

def record_json(obj, row, ver, fields=None, data=None):
    meta = data[obj]; attrs = {'type': obj, 'url': f"/services/data/v{ver}/sobjects/{obj}/{row['Id']}"}
    if not fields: return {'attributes': attrs, **{c: row[c] for c in meta['order']}}
    out = {'attributes': attrs, 'Id': row['Id']} if FIELDS_PARAM_ADDS_ID_AND_ATTRIBUTES else {}
    for f in fields:
        c = meta['lc'].get(f.lower())
        if not c: raise SFError(400, 'INVALID_FIELD', f"No such column '{f}' on sobject of type {obj}")
        out[c] = row[c]
    return out

def describe(obj, data):
    meta = data[obj]
    return dict(name=obj, label=obj, keyPrefix=PREFIX[obj], custom=False, queryable=True, createable=False, updateable=False, deletable=False,
                fields=[dict(name=c, label=c, type=SF_TYPE.get(meta['types'][c], 'string'), nillable=not meta['notnull'][c],
                             externalId=c in EXTERNAL_IDS[obj], custom=c.endswith('__c')) for c in meta['order']],
                childRelationships=[dict(childSObject=co, field=fk, relationshipName=rel) for rel, (co, fk) in CHILDREN[obj].items()])

def answer(state, method, url, host):
    """-> (status, body, extra headers). state = the Handler class (data, paging cursors, call counter)."""
    u = urlsplit(url); path = unquote(u.path).rstrip('/') or '/'; q = dict(parse_qsl(u.query, keep_blank_values=True))
    data = state.data
    if method == 'POST':
        if path == '/services/oauth2/token':     # GUESS (memory): field names as in the notes; nothing is checked
            return 200, {'access_token': '00D5e000000STAND!AQEAQstandinstandinstandinstandinstandin', 'instance_url': f'http://{host}',
                         'id': 'https://login.salesforce.com/id/00D5e000000STANDEA0/0055e00000STANDAAA', 'token_type': 'Bearer',
                         'issued_at': str(int(datetime.now(timezone.utc).timestamp() * 1000)), 'signature': 'c3RhbmQtaW4='}, {}
        raise SFError(405, 'METHOD_NOT_ALLOWED', 'HTTP method POST is not allowed: this stand-in is read only')
    if method != 'GET': raise SFError(405, 'METHOD_NOT_ALLOWED', f'HTTP method {method} is not allowed: this stand-in is read only')
    if path == '/services/data':
        return 200, [dict(label=l, url=f'/services/data/v{v}', version=v) for l, v in
                     [("Winter '26", '65.0'), ("Spring '26", '66.0'), ("Summer '26", '67.0'), ("Winter '27", '68.0')]], {}
    m = re.fullmatch(r'/services/data/(?:v(\d+\.\d)|latest)(/.*)?', path)
    if not m: raise NOT_FOUND()
    ver, rest = m.group(1) or LATEST, (m.group(2) or '').strip('/')
    state.calls += 1; hdr = {'Sforce-Limit-Info': f'api-usage={state.calls}/{DAILY_LIMIT}'}
    base = f'/services/data/v{ver}'
    if rest == '':
        return 200, dict(sobjects=f'{base}/sobjects', search=f'{base}/search', query=f'{base}/query', recent=f'{base}/recent', limits=f'{base}/limits'), hdr
    if rest == 'limits':
        return 200, dict(DailyApiRequests=dict(Max=DAILY_LIMIT, Remaining=max(DAILY_LIMIT - state.calls, 0))), hdr
    parts = rest.split('/')
    if parts[0] in ('query', 'queryAll'):
        eng = Engine(data, ver)
        if len(parts) == 2:                                           # next page: <locator>-<offset>
            loc, _, off = parts[1].rpartition('-')
            cur = state.cursors.get(loc)
            if not cur or not off.isdigit(): raise SFError(400, 'INVALID_QUERY_LOCATOR', 'Invalid query locator')   # GUESS: code and status
            return 200, page(state, loc, cur, int(off), ver), hdr
        if len(parts) != 1: raise NOT_FOUND()
        text = q.get('q')
        if not text: raise SFError(400, 'MALFORMED_QUERY', 'Query string is required')                              # GUESS: message
        tree = Soql(text).tree
        total, recs = eng.run(tree, text)
        if len(recs) <= BATCH_SIZE: return 200, dict(totalSize=total, done=True, records=recs), hdr
        state.cursor_no += 1; loc = f'01g5e{state.cursor_no:010d}'; state.cursors[loc] = (total, recs)
        return 200, page(state, loc, state.cursors[loc], 0, ver), hdr
    if parts[0] == 'sobjects' and len(parts) >= 3:
        obj = resolve_obj(data, parts[1])
        if not obj: raise NOT_FOUND()
        if len(parts) == 3 and parts[2] == 'describe': return 200, describe(obj, data), hdr
        fields = [f.strip() for f in q['fields'].split(',') if f.strip()] if q.get('fields') else None
        if len(parts) == 3:
            return 200, record_json(obj, find_by_id(data, obj, parts[2]), ver, fields, data), hdr
        if len(parts) == 4:                                          # external id lookup
            f = data[obj]['lc'].get(parts[2].lower())
            if not f or f not in EXTERNAL_IDS[obj]:
                raise SFError(404, 'NOT_FOUND', f'Provided external ID field does not exist or is not accessible: {parts[2]}')
            hit = [r for r in data[obj]['rows'] if r[f] == parts[3]]
            if not hit: raise NOT_FOUND()
            if len(hit) > 1: return 300, [f"{base}/sobjects/{obj}/{r['Id']}" for r in hit], hdr
            return 200, record_json(obj, hit[0], ver, fields, data), hdr
    raise NOT_FOUND()

def page(state, loc, cur, off, ver):
    total, recs = cur; chunk = recs[off:off + BATCH_SIZE]
    body = dict(totalSize=total, done=off + BATCH_SIZE >= len(recs))
    if not body['done']: body['nextRecordsUrl'] = f'/services/data/v{ver}/query/{loc}-{off + BATCH_SIZE}'
    return {**body, 'records': chunk}

class Handler(BaseHTTPRequestHandler):
    data, calls, cursors, cursor_no = None, 0, {}, 0
    def log_message(self, *a): pass
    def send(self, status, body, headers):
        raw = json.dumps(body).encode()
        self.send_response(status); self.send_header('Content-Type', 'application/json;charset=UTF-8')
        self.send_header('Content-Length', str(len(raw)))
        for k, v in headers.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(raw)
    def handle_any(self, method):
        try: self.send(*answer(type(self), method, self.path, self.headers.get('Host', 'localhost')))
        except SFError as e:
            err = {'message': e.msg, 'errorCode': e.code}
            if e.fields: err = {'fields': e.fields, **err}
            self.send(e.status, [err], {})
    def do_GET(self): self.handle_any('GET')
    def do_POST(self): self.handle_any('POST')
    def do_PUT(self): self.handle_any('PUT')
    do_PATCH = do_DELETE = do_PUT

def serve(port=8702):
    Handler.data = load(); Handler.calls = 0; Handler.cursors = {}; Handler.cursor_no = 0
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8702
    print(f'Salesforce stand-in on http://127.0.0.1:{port}/services/data/v{LATEST}/  (not Salesforce; see the file header)')
    serve(port).serve_forever()
