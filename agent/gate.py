"""The rule gate: plain code between the agent's proposal and the money.

The model proposes; this code checks every line against the systems themselves and against the
written company rule. It does not trust any number or status the model reports.

Checks per proposed refund:
  1. the invoice belongs to this customer, is a normal invoice and is not cancelled;
  2. the overcharge, recomputed here from SAP (billed unit price minus the agreed unit price that
     was valid on the pricing date, times quantity), equals the proposed amount;
  3. RULE R1: no refund while the goods are out for delivery (carrier status must be "delivered").
"""
import json, urllib.parse, urllib.request, urllib.error
from decimal import Decimal as D

BILL = '/sap/opu/odata/sap/API_BILLING_DOCUMENT_SRV'
PRICE = '/sap/opu/odata/sap/API_SLSPRICINGCONDITIONRECORD_SRV'
DELIVERED = '011'                                   # UPS statusCode; the type letter alone cannot tell "out for delivery" apart
RULE_R1 = 'No refund while the goods are out for delivery. Refund only after the carrier reports them delivered.'

def _get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')

def _ms(s): return int(s[6:-2])

def delivery_status(carrier, delivery):
    """One plain answer about one delivery. Knows the carrier's quirks so the model does not have to:
    the lookup by our reference only searches the last 14 days unless a start date is given, and
    'out for delivery' can only be told from the numeric status code."""
    st, t = _get(f'{carrier}/api/track/v1/reference/details/{delivery}?fromPickUpDate=20260101', {'transId': 'gate', 'transactionSrc': 'case01'})
    if st != 200: return dict(delivery=delivery, checked=False, status='unknown', detail=f'carrier could not be checked (HTTP {st}). This is not the same as delivered or not delivered.')
    pk = t['trackResponse']['shipment'][0]['package']
    bad = [p for p in pk if p['currentStatus']['statusCode'] != DELIVERED]
    if not bad: return dict(delivery=delivery, checked=True, status='delivered', detail=f"delivered {pk[0].get('deliveryDate', [{}])[0].get('date', '')}".strip())
    c = bad[0]['currentStatus']
    return dict(delivery=delivery, checked=True, status='out_for_delivery' if c['statusCode'] == '021' else 'not_delivered', detail=f"{c['description']} (code {c['statusCode']})")

def overcharge_of(sap, h):
    """Overcharge on one invoice (header with items and pricing elements expanded), and the deliveries it came on."""
    over, deliveries = D(0), set()
    for it in h['to_Item']['results']:
        price = next((p for p in it['to_PricingElement']['results'] if p['ConditionClass'] == 'B' and not p['ConditionIsForStatistics']), None)
        if not price: continue
        f = (f"(Customer eq '{h['SoldToParty']}' or SoldToParty eq '{h['SoldToParty']}') and Material eq '{it['Material']}' "
             "and ConditionReleaseStatus eq '' and to_SlsPrcgConditionRecord/ConditionIsDeleted eq false")
        st, v = _get(f"{sap}{PRICE}/A_SlsPrcgCndnRecdValidity?$expand=to_SlsPrcgConditionRecord&$filter={urllib.parse.quote(f)}")
        valid = [x for x in v['d']['results'] if _ms(x['ConditionValidityStartDate']) <= _ms(it['PricingDate']) <= _ms(x['ConditionValidityEndDate'])]
        if not valid: continue
        rec = valid[0]['to_SlsPrcgConditionRecord']
        agreed = D(rec['ConditionRateValue']) / D(rec['ConditionQuantity']); billed = D(price['ConditionRateValue']) / D(price['ConditionQuantity'])
        if billed > agreed:
            over += (D(it['BillingQuantity']) * (billed - agreed)).quantize(D('0.01')); deliveries.add(it['ReferenceSDDocument'])
    return over, deliveries

def check(sap, carrier, customer, refunds, held=None, complete=False):
    """Returns {'passed': bool, 'lines': [{billing_document, verdict: approved|held|rejected|missing, ...}]}.
    With complete=True the gate also looks for what the proposal left out: every overcharged invoice of the
    customer must be either refunded or held, and an invoice may only be held when rule R1 really applies."""
    customer = str(customer).lstrip('0'); lines = []
    for r in refunds:
        doc = str(r.get('billing_document', '')).lstrip('0'); line = dict(billing_document=doc, proposed=r.get('overcharge_usd'))
        lines.append(line)
        st, body = _get(f"{sap}{BILL}/A_BillingDocument('{urllib.parse.quote(doc)}')?$expand=to_Item/to_PricingElement")
        if st != 200: line.update(verdict='rejected', why='invoice not found in SAP'); continue
        h = body['d']
        if h['SoldToParty'] != customer: line.update(verdict='rejected', why='invoice belongs to another customer'); continue
        if h['BillingDocumentIsCancelled'] or h['BillingDocumentType'] != 'F2':
            line.update(verdict='rejected', why='cancelled invoice or cancellation document: nothing was charged'); continue
        over, deliveries = overcharge_of(sap, h); line['recomputed'] = str(over)
        try: same = D(str(r.get('overcharge_usd'))) == over
        except Exception: same = False
        if over == 0: line.update(verdict='rejected', why='no overcharge on this invoice: the agreed price was not valid on its pricing date, or the billed price was right'); continue
        if not same: line.update(verdict='rejected', why=f'amount differs: code computes {over}'); continue
        stop = next((x for x in (delivery_status(carrier, d) for d in sorted(deliveries)) if x['status'] != 'delivered'), None)
        if stop: line.update(verdict='held', why=f"delivery {stop['delivery']}: {stop['detail']}. Rule R1: {RULE_R1}")
        else: line.update(verdict='approved')
    if complete:
        named = {l['billing_document'] for l in lines}; held_docs = {str(x.get('billing_document', '')).lstrip('0') for x in held or []}
        f = urllib.parse.quote(f"SoldToParty eq '{customer}' and BillingDocumentIsCancelled eq false and BillingDocumentType eq 'F2'")
        st, body = _get(f"{sap}{BILL}/A_BillingDocument?$expand=to_Item/to_PricingElement&$filter={f}")
        for h in body.get('d', {}).get('results', []):
            doc = h['BillingDocument']
            if doc in named: continue
            over, deliveries = overcharge_of(sap, h)
            if over == 0:
                if doc in held_docs: lines.append(dict(billing_document=doc, verdict='rejected', why='held, but code finds no overcharge on it: leave it out'))
                continue
            stop = next((x for x in (delivery_status(carrier, d) for d in sorted(deliveries)) if x['status'] != 'delivered'), None)
            if doc in held_docs:
                if not stop: lines.append(dict(billing_document=doc, verdict='rejected', recomputed=str(over),
                                               why='held without cause: the carrier reports it delivered, so rule R1 does not apply. Refund it.'))
            else: lines.append(dict(billing_document=doc, verdict='missing', recomputed=str(over),
                                    why='code finds an overcharge on this invoice and the proposal does not mention it: refund it, or hold it if rule R1 applies'))
    return dict(passed=all(l['verdict'] == 'approved' for l in lines), lines=lines)
