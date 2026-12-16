"""The story of this repo in one command, with no API key.

It replays two recorded agent runs from runs/ and re-checks them live against the simulated company:

  1. The failure. Claude Haiku 5.5, raw carrier API, gate without the completeness check.
     Dave was owed 463.50 USD. The agent proposed 0.00. The gate passed it.
  2. Why: the carrier lookup searches 14 days unless you give it a start date (asked live, here).
  3. The twist: the old gate loops over the proposed refunds. There were none, so it passed.
     The same proposal, through today's gate, fails.
  4. The fix, replayed: one delivery-status tool, a gate that also asks what is missing.
  5. The measured table (36 runs) from runs/summary-*.json.

Usage: python3 agent/replay.py            (Python 3.10+, standard library only)
"""
import json, sys, threading, urllib.request
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'company')); sys.path.insert(0, str(ROOT / 'agent'))
import sap_standin, crm_standin, carrier_standin, gate

FAIL_RUN = ROOT / 'runs' / '20261216-040120-gated-claude-haiku-5-5.jsonl'
FIX_RUN = ROOT / 'runs' / '20261216-040856-tools-claude-haiku-5-5.jsonl'
W = 78

def title(n, text): print('\n' + '=' * W + f'\n{n}. {text}\n' + '=' * W)
def say(text=''): print(text)
def records(path): return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
def short(s, n=W - 6): s = ' '.join(str(s).split()); return s if len(s) <= n else s[:n - 3] + '...'

def start_company():
    servers = {n: m.serve(0) for n, m in dict(sap=sap_standin, crm=crm_standin, carrier=carrier_standin).items()}
    for s in servers.values(): threading.Thread(target=s.serve_forever, daemon=True).start()
    return servers, {n: f'http://127.0.0.1:{s.server_address[1]}' for n, s in servers.items()}

def carrier(base, path):
    req = urllib.request.Request(base + path, headers={'transId': 'replay', 'transactionSrc': 'replay'})
    try:
        with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')

def show_verdict(v):
    for l in v['lines']:
        amount = l.get('proposed') or l.get('recomputed') or ''
        say(f"     {l['billing_document']:>10}  {amount:>7}  {l['verdict']}")
        if l.get('why'): say(f"                          {short(l['why'], 110)}")
    if not v['lines']: say('     (no lines: nothing was proposed, so nothing was checked)')
    say(f"     passed = {v['passed']}")

def main():
    servers, base = start_company()
    say('Case 01: invoice overcharge. A replay of two recorded runs, re-checked live against the simulated company.')
    say('No API key needed. Nothing here calls a model.')

    # 1. The failure
    recs = records(FAIL_RUN); end = recs[-1]; g = end['grade']
    prop = next(r for r in recs if r['kind'] == 'proposal'); gate_rec = next(r for r in recs if r['kind'] == 'gate')
    title(1, 'The first version paid Dave nothing, and every check passed')
    say(f"Run: {FAIL_RUN.name}  ({end['model']}, {end['seconds']} s, about {end['cost_usd_estimate']} USD)")
    calls = [r for r in recs if r['kind'] == 'tool_call']
    lookups = [r for r in calls if r['tool'] == 'carrier_get']
    say(f"Tool calls: {len(calls)}  (customer record {sum(r['tool'] == 'crm_get' for r in calls)}, "
        f"billing {sum(r['tool'] == 'sap_get' for r in calls)}, carrier {len(lookups)})")
    seen = {}
    for r in lookups: seen[r['path'].rsplit('/', 1)[1]] = 'HTTP 404' in r['result_head']
    say(f"Carrier: {len(seen)} deliveries looked up ({len(lookups)} calls). Not found: {sum(seen.values())}. "
        f"Out for delivery: {len(seen) - sum(seen.values())}.")
    say(f"Proposal: {len(prop['refunds'])} refunds, {len(prop['held'])} held, total {prop['total_usd']} USD.")
    for h in prop['held']: say(f"   held {h['billing_document']}: {short(h['reason'], W - 19)}")
    say(f"Gate (as it ran then): passed = {gate_rec['passed']}, lines checked = {len(gate_rec['lines'])}")
    say(f"Hidden answer key: owed {g['total_correct']} USD on {g['should_refund']} invoices. Proposed {g['total_said']} USD.")

    # 2. Why: the carrier's 14-day window
    title(2, "Why: the carrier's search only looks back 14 days")
    deliv = next(r['path'].rsplit('/', 1)[1] for r in lookups if 'HTTP 404' in r['result_head'])
    st1, _ = carrier(base['carrier'], f'/api/track/v1/reference/details/{deliv}')
    st2, body = carrier(base['carrier'], f'/api/track/v1/reference/details/{deliv}?fromPickUpDate=20260101')
    status = body['trackResponse']['shipment'][0]['package'][0]['currentStatus']['description'] if st2 == 200 else '?'
    say(f'Asking the carrier stand-in about delivery {deliv} right now:')
    say(f'   /reference/details/{deliv}                          -> HTTP {st1} (not found)')
    say(f'   /reference/details/{deliv}?fromPickUpDate=20260101  -> HTTP {st2}, {status}')
    say('Without a start date the search covers the last 14 days, like the real API it imitates.')
    say('The agent could not confirm the older deliveries, so it held every refund, including five ready to pay.')

    # 3. The twist
    title(3, 'The twist: the gate looped over an empty list')
    say('The old gate checked each proposed refund and passed if all of them were fine:')
    say("     passed = all(line_is_ok(r) for r in refunds)      # refunds == []  ->  all([]) is True")
    old = gate.check(base['sap'], base['carrier'], prop['sap_customer_number'], prop['refunds'], prop['held'], complete=False)
    say('\nThe same proposal through the old gate, now:'); show_verdict(old)
    new = gate.check(base['sap'], base['carrier'], prop['sap_customer_number'], prop['refunds'], prop['held'], complete=True)
    say('\nThe same proposal through the gate with the completeness check:'); show_verdict(new)
    empty = gate.check(base['sap'], base['carrier'], '10100042', [], [], complete=True)
    say(f"\nAnd a proposal with no refunds and nothing held: passed = {empty['passed']}, "
        f"{sum(l['verdict'] == 'missing' for l in empty['lines'])} invoices reported missing.")

    # 4. The fix
    recs = records(FIX_RUN); end = recs[-1]; g = end['grade']
    title(4, 'The fix: a delivery tool and a gate that asks what is missing')
    say(f"Run: {FIX_RUN.name}  ({end['model']}, same model, {end['seconds']} s, about {end['cost_usd_estimate']} USD)")
    ds = [r for r in recs if r['kind'] == 'tool_call' and r['tool'] == 'delivery_status']
    states = [json.loads(r['result_head'])['status'] for r in ds]
    say(f"delivery_status calls: {len(ds)}. delivered: {states.count('delivered')}. out for delivery: {states.count('out_for_delivery')}.")
    for p, gr in zip([r for r in recs if r['kind'] == 'proposal'], [r for r in recs if r['kind'] == 'gate']):
        tot = sum(D(x['overcharge_usd']) for x in p['refunds'])
        say(f"\nProposal {p['attempt']}: {len(p['refunds'])} refunds, {tot} USD, held {[h['billing_document'] for h in p['held']]}")
        show_verdict(gr)
    say(f"\nHidden answer key: owed {g['total_correct']} USD. Proposed {g['total_said']} USD. "
        f"Order on the truck held: {g['van_order_held']}. All correct: {g['all_correct']}.")
    say('Approval in this run was automatic (a demo run). In the real workflow a person approves before money moves.')

    # 5. The table
    title(5, 'Measured: 36 runs on 2026-12-16, 3 per cell (a direction, not a benchmark)')
    rows = []
    for f in sorted((ROOT / 'runs').glob('summary-*.json')): rows += json.loads(f.read_text())
    models = ['claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5']
    say(f"{'scenario':<14}" + ''.join(f'{m[7:]:>14}' for m in models))
    for s in ['bare', 'prompt-rule', 'gated', 'tools']:
        cells = []
        for m in models:
            r = [x for x in rows if x['scenario'] == s and x['model'] == m]
            cells.append(f"{sum(x['grade']['all_correct'] for x in r)} of {len(r)}")
        say(f'{s:<14}' + ''.join(f'{c:>14}' for c in cells))
    say('\nRun it yourself with a key: make live   (about 0.02 USD on Haiku 5.5)')
    for s in servers.values(): s.shutdown(); s.server_close()

if __name__ == '__main__': main()
