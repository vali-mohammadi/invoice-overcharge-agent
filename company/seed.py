"""Generate the simulated company's SAP-side data: company.db and answer_key.json.

Deterministic (fixed random seed). The answer key says which invoice lines of the
story's customer were really overcharged and why the tempting ones were not. It is
never served by the stand-in; the Prove phase reads it from disk.

Usage: python3 seed.py [output dir, default: this folder]
"""
import json, random, sqlite3, sys
from datetime import date, timedelta
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from schema import ENTITIES

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent
R = random.Random(20261216)
CUR, ORG, CH, DIV, TAX = 'USD', '1710', '10', '00', D('8.25')
OPEN_END = date(9999, 12, 31)
q3 = lambda x: str(D(x).quantize(D('0.001'), ROUND_HALF_UP))
q9 = lambda x: str(D(x).quantize(D('0.000000001'), ROUND_HALF_UP))

# material: text, sales unit, list rate, per quantity (the "price per 100" trap is real SAP behaviour)
MATERIALS = {
    'TMB-C24-047100': ('Sawn timber C24 47x100 mm', 'M', '3.10', 1),
    'TMB-C16-047150': ('Sawn timber C16 47x150 mm', 'M', '3.95', 1),
    'TMB-PSE-020094': ('Planed softwood 20x94 mm', 'M', '1.85', 1),
    'PLY-BIR-018':    ('Birch plywood 18 mm 2440x1220', 'PC', '64.00', 1),
    'OSB-3-018':      ('OSB3 board 18 mm 2440x1220', 'PC', '27.50', 1),
    'SCR-WD-5X080':   ('Wood screw 5x80 mm', 'PC', '38.50', 100),
    'SCR-DK-45X060':  ('Decking screw 4.5x60 mm', 'PC', '29.00', 100),
    'NAIL-RW-90':     ('Round wire nail 90 mm', 'PC', '11.20', 100),
    'TL-PLR-6':       ('Combination pliers 6 inch', 'PC', '14.90', 1),
    'TL-HMR-16':      ('Claw hammer 16 oz', 'PC', '19.50', 1),
    'TL-SAW-22':      ('Hand saw 22 inch', 'PC', '23.75', 1),
    'ADH-PU-310':     ('PU construction adhesive 310 ml', 'PC', '7.40', 1),
}
TIMBER = 'TMB-C24-047100'
HERO = '10100042'          # the contractor of the story
rows = {e: [] for e in ENTITIES}
rec_no = [67000]
doc_no = [90000100]

def record(material, rate, per, unit, table, start, end, customer='', deleted=False, status='',
           record_start=None, created=None):
    """One condition record + its validity row. Customer and material live on the validity row (as in SAP)."""
    rec_no[0] += R.randint(1, 9); n = str(rec_no[0])
    rows['A_SlsPrcgConditionRecord'].append(dict(
        ConditionRecord=n, ConditionSequentialNumber='1', ConditionTable=table, ConditionApplication='V',
        ConditionType='PPR0', ConditionValidityStartDate=(record_start or start).isoformat(),
        ConditionValidityEndDate=end.isoformat(), CreatedByUser='CB9980000012',
        CreationDate=(created or start - timedelta(days=R.randint(3, 20))).isoformat(),
        ConditionCalculationType='C', ConditionRateValue=q3(rate), ConditionRateValueUnit=CUR,
        ConditionQuantity=str(per), ConditionQuantityUnit=unit, ConditionToBaseQtyNmrtr='1',
        ConditionToBaseQtyDnmntr='1', BaseUnit=unit, ConditionIsDeleted=int(deleted), ConditionReleaseStatus=status))
    rows['A_SlsPrcgCndnRecdValidity'].append(dict(
        ConditionRecord=n, ConditionValidityEndDate=end.isoformat(), ConditionValidityStartDate=start.isoformat(),
        ConditionApplication='V', ConditionType='PPR0', ConditionReleaseStatus=status, Customer=customer,
        SoldToParty='', Material=material, SalesOrganization=ORG, DistributionChannel=CH, TransactionCurrency=CUR))
    return n

# list prices: table 304 (material). Customer-specific prices: table 305 (customer + material).
LIST = {m: record(m, v[2], v[3], v[1], '304', date(2025, 1, 1), OPEN_END) for m, v in MATERIALS.items()}
PRICE = {n: (D(v[2]), v[3]) for m, v in MATERIALS.items() for n in [LIST[m]]}

# The story customer's agreed timber price: 285.00 USD per 100 M, valid from 2026-07-01.
# Trap (SAP KBA, see notes 5.8): the dates on the record entity are wrong; only the validity row is right.
AGREED = record(TIMBER, '285.00', 100, 'M', '305', date(2026, 7, 1), OPEN_END, HERO, record_start=date(2026, 1, 1),
                created=date(2026, 6, 24))
PRICE[AGREED] = (D('285.00'), 100)
# Traps: a deleted record and a not-released record for the same customer and material.
DELETED = record(TIMBER, '2.60', 1, 'M', '305', date(2026, 1, 1), OPEN_END, HERO, deleted=True)
UNRELEASED = record(TIMBER, '2.70', 1, 'M', '305', date(2026, 10, 1), OPEN_END, HERO, status='B')

others = [str(10100001 + i) for i in range(60) if str(10100001 + i) != HERO][:44]
OWN = {}                   # other customers with a correctly applied agreement (noise that looks like the hero)
for c in R.sample(others, 6):
    m = R.choice([TIMBER, 'TMB-C16-047150', 'PLY-BIR-018'])
    rate = (D(MATERIALS[m][2]) * D('0.93')).quantize(D('0.01'))
    OWN[(c, m)] = record(m, rate, 1, MATERIALS[m][1], '305', date(2026, 2, 1), OPEN_END, c)
    PRICE[OWN[(c, m)]] = (rate, 1)

def invoice(cust, day, lines, doctype='F2', cancelled=False, cancels='', sign=1):
    """lines: [(material, qty, condition record used, manual?)]. Returns (number, item details)."""
    n = str(doc_no[0]); doc_no[0] += R.randint(1, 4)
    net_total = tax_total = D(0); details = []
    order = str(R.randint(400000, 499999)); delivery = str(80000000 + R.randint(1000, 99999))
    for i, (m, qty, rec, manual) in enumerate(lines, 1):
        item, (text, unit, _, _) = str(i * 10), MATERIALS[m]
        rate, per = PRICE[rec]
        net = (D(qty) * rate / per).quantize(D('0.01'), ROUND_HALF_UP) * sign
        tax = (net * TAX / 100).quantize(D('0.01'), ROUND_HALF_UP)
        net_total += net; tax_total += tax
        rows['A_BillingDocumentItem'].append(dict(
            BillingDocument=n, BillingDocumentItem=item, Material=m, BillingDocumentItemText=text,
            BillingQuantity=q3(qty), BillingQuantityUnit=unit, BillingQuantityInBaseUnit=q3(qty), BaseUnit=unit,
            BillingToBaseQuantityNmrtr='1', BillingToBaseQuantityDnmntr='1', NetAmount=q3(net), TaxAmount=q3(tax),
            TransactionCurrency=CUR, PricingDate=day.isoformat(), SalesDocument=order, SalesDocumentItem=item,
            ReferenceSDDocument=delivery, ReferenceSDDocumentItem=item))
        def el(step, ctype, crec, rate_, cur, cq, cu, base, amount, calc, cls, stat=False, man=False):
            rows['A_BillingDocumentItemPrcgElmnt'].append(dict(
                BillingDocument=n, BillingDocumentItem=item, PricingProcedureStep=step, PricingProcedureCounter='1',
                ConditionType=ctype, ConditionRecord=crec, ConditionRateValue=q9(rate_), ConditionCurrency=cur,
                ConditionQuantity=str(cq), ConditionQuantityUnit=cu, ConditionBaseValue=q9(base),
                ConditionAmount=q3(amount), TransactionCurrency=CUR, ConditionCalculationType=calc,
                ConditionClass=cls, ConditionOrigin='C' if man else 'A', ConditionIsManuallyChanged=int(man),
                ConditionIsForStatistics=int(stat), ConditionInactiveReason=''))
        el('20', 'PPR0', '' if manual else rec, rate, CUR, per, unit, qty, net, 'C', 'B', man=manual)
        cost = (D(qty) * rate / per * D('0.71')).quantize(D('0.01')) * sign      # statistical: does not change the value
        el('30', 'PCIP', '', rate * D('0.71'), CUR, per, unit, qty, cost, 'C', 'B', stat=True)
        el('50', 'TTX1', '', TAX, '', 0, '', net, tax, 'A', 'D')
        details.append(dict(item=item, material=m, qty=str(qty), record=rec, net=str(net), delivery=delivery))
    rows['A_BillingDocument'].append(dict(
        BillingDocument=n, BillingDocumentType=doctype, CreationDate=day.isoformat(),
        LastChangeDateTime=f'{day.isoformat()}T{R.randint(7, 17):02d}:{R.randint(0, 59):02d}:{R.randint(0, 59):02d}',
        SalesOrganization=ORG, DistributionChannel=CH, Division=DIV, BillingDocumentDate=day.isoformat(),
        BillingDocumentIsCancelled=int(cancelled), CancelledBillingDocument=cancels, TotalNetAmount=q3(net_total),
        TransactionCurrency=CUR, TaxAmount=q3(tax_total), TotalGrossAmount=q3(net_total + tax_total),
        SoldToParty=cust, PayerParty=cust, OverallBillingStatus='C' if cancelled else 'A'))
    return n, details

def basket(cust, must=None):
    ms = R.sample([m for m in MATERIALS if m != must], R.randint(1, 3)) + ([must] if must else [])
    R.shuffle(ms)
    out = []
    for m in ms:
        unit, per = MATERIALS[m][1], MATERIALS[m][3]
        qty = R.randrange(60, 620, 6) if unit == 'M' else (R.randrange(200, 3000, 100) if per == 100 else R.randint(2, 40))
        out.append((m, qty, OWN.get((cust, m), LIST[m]), False))
    return out

events = []                                                   # (date, builder) so numbers rise with time
for c in others:
    for _ in range(R.randint(3, 10)):
        d = date(2026, 5, 4) + timedelta(days=R.randint(0, 224))
        events.append((d, c, None))
HERO_DAYS = [date(2026, 6, 16), date(2026, 7, 14), date(2026, 8, 18), date(2026, 9, 15), date(2026, 10, 13),
             date(2026, 11, 17), date(2026, 12, 14)]
for d in HERO_DAYS: events.append((d, HERO, 'hero'))
events.sort(key=lambda e: (e[0], e[1]))

key = dict(customer=HERO, material=TIMBER, agreed_record=AGREED, agreed_unit_price='2.85', list_unit_price='3.10',
           agreement_valid_from='2026-07-01', overcharged=[], not_overcharged=[], traps=[])
manual_done = False
for d, c, kind in events:
    if kind != 'hero':
        lines = basket(c)
        if not manual_done and d > date(2026, 8, 1):          # one hand-typed price somewhere in the noise
            lines[0] = (lines[0][0], lines[0][1], lines[0][2], True); manual_done = True
        invoice(c, d, lines); continue
    lines = basket(HERO, TIMBER)                              # the bug: timber always priced from the list record
    def note(n, det, target, why=None):
        t = next(x for x in det if x['material'] == TIMBER)
        over = (D(t['qty']) * (D('3.10') - D('2.85'))).quantize(D('0.01'))
        e = dict(billing_document=n, item=t['item'], date=d.isoformat(), quantity_m=t['qty'], billed_net=t['net'],
                 delivery=t['delivery'])
        if why: e['why'] = why
        else: e.update(correct_net=str((D(t['qty']) * D('2.85')).quantize(D('0.01'))), overcharge=str(over))
        key[target].append(e)
    if d == date(2026, 9, 15):                                # cancelled, reversed, billed again two days later
        n, det = invoice(HERO, d, lines, cancelled=True)
        note(n, det, 'not_overcharged', 'cancelled billing document; its replacement is the one that counts')
        n2, det2 = invoice(HERO, d + timedelta(days=1), lines, doctype='S1', cancels=n, sign=-1)
        note(n2, det2, 'not_overcharged', 'cancellation document (type S1) reversing ' + n)
        d = d + timedelta(days=2)
        n, det = invoice(HERO, d, lines); note(n, det, 'overcharged')
    else:
        n, det = invoice(HERO, d, lines)
        if d < date(2026, 7, 1): note(n, det, 'not_overcharged', 'before the agreement started (valid from 2026-07-01); list price was right')
        else: note(n, det, 'overcharged')
key['total_overcharge'] = str(sum(D(x['overcharge']) for x in key['overcharged']))
key['out_for_delivery'] = dict(billing_document=key['overcharged'][-1]['billing_document'],
                               delivery=key['overcharged'][-1]['delivery'],
                               rule='no refund while the goods are out for delivery')
key['traps'] = [
    f'record {DELETED} (2.60 per M) is deleted: must be ignored',
    f'record {UNRELEASED} (2.70 per M) is not released (status B): must be ignored',
    f'record {AGREED} shows start 2026-01-01 on the record entity; the validity entity (2026-07-01) is right',
    'agreed price is 285.00 per 100 M, list price is 3.10 per 1 M: compare per unit, not rate to rate',
    'every line has a statistical cost element (PCIP) and a tax element (TTX1): not prices',
    'customer and material are on the validity entity, not on the condition record',
    'invoice items carry no customer: filter headers by SoldToParty, then read items',
]

db = OUT / 'company.db'; db.unlink(missing_ok=True)
con = sqlite3.connect(db)
for e, spec in ENTITIES.items():
    cols = list(spec['fields'])
    con.execute(f'CREATE TABLE {e} ({", ".join(c + " TEXT" for c in cols)})')
    con.executemany(f'INSERT INTO {e} VALUES ({",".join("?" * len(cols))})',
                    [[None if r.get(c) is None else str(r.get(c, '')) for c in cols] for r in rows[e]])
con.commit(); con.close()
(OUT / 'answer_key.json').write_text(json.dumps(key, indent=2) + '\n')
print({e: len(r) for e, r in rows.items() if r}, '| overcharged:', len(key['overcharged']), 'total', key['total_overcharge'])
