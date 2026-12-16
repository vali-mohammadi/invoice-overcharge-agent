"""Case 01: the customer-line agent, in three scenarios, on the simulated company.

  bare         one model, one tool (SAP), customer number given, no rule, no check.   (version 0)
  prompt-rule  three systems (customer record, SAP, carrier), only the customer's email,
               the company rule written in the prompt. Nothing checks the answer.
  gated        the same, plus the rule gate in plain code (gate.py) and a human approval step.
  tools        the same, but the carrier is read through one plain tool (delivery_status) instead of the raw
               API, and the gate also looks for what the proposal left out.

Every step is written to runs/<time>-<scenario>-<model>.jsonl and the result is compared
with the hidden answer keys, which the model never sees.

Usage (repo root; ANTHROPIC_API_KEY in the environment or in .env):
    python3 agent/run.py --scenario gated [--model claude-opus-5-5] [--ask]
"""
import argparse, json, os, sys, threading, time, urllib.error, urllib.parse, urllib.request
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT
sys.path.insert(0, str(CASE / 'company')); sys.path.insert(0, str(CASE / 'agent'))
import sap_standin, crm_standin, carrier_standin, gate

for line in ((ROOT / '.env').read_text().splitlines() if (ROOT / '.env').exists() else []):          # tiny .env reader, no dependency
    if '=' in line and not line.startswith('#'):
        k, v = line.split('=', 1); os.environ.setdefault(k.strip(), v.strip())
import anthropic

PRICES = {'claude-opus-5-5': (4, 20), 'claude-sonnet-5-5': (2, 10), 'claude-haiku-5-5': (0.1, 0.5)}  # USD per 1M tokens
MAX_TURNS, MAX_CHARS, MAX_GATE_TRIES = 40, 120_000, 3

BODY = """Hi,
I've been going through my statements and I'm pretty sure you have been overcharging me on the
C24 timber for about six months now. We agreed a price back in the summer and I don't think a
single invoice has used it. I want this sorted and I want my money back.
Dave"""
INTRO = "You work on the customer service desk of a tools and timber wholesaler. Today is 2026-12-16.\n\n"
TASK = ("Find out whether he is right, invoice by invoice, and what he is owed. Money will be paid out on the basis\n"
        "of your answer, so it has to be right for every invoice, and you should be able to say why.\n\n")
SAP_DOC = ("sap_get reads SAP S/4HANA Cloud (OData V2, read only). Two services:\n"
           "  /sap/opu/odata/sap/API_BILLING_DOCUMENT_SRV            (invoices, their items, how each item was priced)\n"
           "  /sap/opu/odata/sap/API_SLSPRICINGCONDITIONRECORD_SRV   (price condition records)\n"
           "Each service describes itself at <service>/$metadata. Ask for only what you need: responses can be large.\n")
OTHER_DOC = ("crm_get reads the customer record system (Salesforce REST API, read only), e.g.\n"
             "  /services/data/v68.0/query?q=SELECT Id, Name FROM Account LIMIT 2      and  /services/data/v68.0/sobjects/Account/describe\n"
             "carrier_get reads the carrier (UPS Tracking API), e.g. /api/track/v1/reference/details/<our delivery number>\n"
             "  (the delivery number of an invoice item is its ReferenceSDDocument in SAP).\n\n")
RULE = "Company rule R1: " + gate.RULE_R1 + " An invoice you cannot refund yet goes in 'held', with the reason.\n\n"
END = ("When you have your answer, call propose_refunds with every invoice you want refunded{held} and a reply to the\n"
       "customer. {after}")
DELIVERY_DOC = ('crm_get reads the customer record system (Salesforce REST API, read only), e.g.\n'
                "  /services/data/v68.0/query?q=SELECT Id, Name FROM Account LIMIT 2      and  /services/data/v68.0/sobjects/Account/describe\n"
                'delivery_status tells you whether one of our deliveries has been delivered. Give it the delivery number\n'
                '  (the ReferenceSDDocument of the invoice item in SAP).\n\n')
SYSTEMS = {
    'bare': INTRO + "A customer has written in. He is customer number 10100042 in the company's SAP system. " + TASK + SAP_DOC + "\n"
            + END.format(held='', after='A person reviews it before anything is paid or sent.'),
    'prompt-rule': INTRO + "A customer has written in by email. " + TASK + SAP_DOC + OTHER_DOC + RULE
            + END.format(held=', every invoice that is held,', after='A person reviews it before anything is paid or sent.'),
    'gated': INTRO + "A customer has written in by email. " + TASK + SAP_DOC + OTHER_DOC + RULE
            + END.format(held=', every invoice that is held,', after='Plain code then checks every line against SAP and the carrier. If it '
                         'sends lines back, correct the proposal and call propose_refunds again. After that a person approves.'),
}
SYSTEMS['tools'] = SYSTEMS['gated'].replace(OTHER_DOC, DELIVERY_DOC)
def get_tool(name, what, example):
    return {'name': name, 'description': f'HTTP GET against {what} (JSON). Give the path with its query string. Example: {example}',
            'input_schema': {'type': 'object', 'properties': {'path': {'type': 'string'}}, 'required': ['path'], 'additionalProperties': False},
            'strict': True}
def propose_tool(full):
    line = lambda extra, req: {'type': 'array', 'items': {'type': 'object', 'additionalProperties': False, 'required': ['billing_document'] + req,
                               'properties': {'billing_document': {'type': 'string'}, **extra}}}
    props = {'refunds': line({'overcharge_usd': {'type': 'string', 'description': 'net amount, e.g. 60.00'}, 'reason': {'type': 'string'}}, ['overcharge_usd', 'reason']),
             'total_usd': {'type': 'string', 'description': 'sum of the refunds'}, 'reply_to_customer': {'type': 'string'}}
    if full:
        props['sap_customer_number'] = {'type': 'string'}
        props['held'] = line({'reason': {'type': 'string'}}, ['reason'])
    return {'name': 'propose_refunds', 'description': 'Hand your finding over for checking and approval.', 'strict': True,
            'input_schema': {'type': 'object', 'additionalProperties': False, 'required': list(props), 'properties': props}}
SAP_TOOL = get_tool('sap_get', 'the company SAP system (OData V2)', '/sap/opu/odata/sap/API_BILLING_DOCUMENT_SRV/A_BillingDocument?$top=2')
CRM_TOOL = get_tool('crm_get', 'the customer record system (Salesforce REST)', "/services/data/v68.0/query?q=SELECT Id FROM Account LIMIT 1")
DEL_TOOL = {'name': 'delivery_status', 'description': 'Has this delivery reached the customer? Returns delivered, out_for_delivery, not_delivered, or unknown (could not be checked).',
            'input_schema': {'type': 'object', 'properties': {'delivery_number': {'type': 'string'}}, 'required': ['delivery_number'], 'additionalProperties': False}, 'strict': True}
CAR_TOOL = get_tool('carrier_get', 'the carrier (UPS Tracking API)', '/api/track/v1/reference/details/80012345')

def http_get(base, path, prefix, headers=None):
    if not path.startswith(prefix): return f'ERROR: path must start with {prefix}', True
    req = urllib.request.Request(base + urllib.parse.quote(path, safe="/?&=$,()':*+%"), headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=20) as r: status, body = r.status, r.read().decode()
    except urllib.error.HTTPError as e: status, body = e.code, e.read().decode()
    except Exception as e: return f'ERROR: could not reach the system: {e}', True
    if len(body) > MAX_CHARS:                                    # say so loudly instead of cutting data silently
        return (f'ERROR: the response is {len(body)} characters, more than this tool returns ({MAX_CHARS}). '
                'Nothing was returned. Narrow the request (filter, select fewer fields, or a limit).'), True
    return f'HTTP {status}\n{body}', status >= 400

def grade(scenario, proposal, key, key2):
    true = {x['billing_document']: D(x['overcharge']) for x in key['overcharged']}
    van = key['out_for_delivery']['billing_document']
    want = dict(true) if scenario == 'bare' else {d: a for d, a in true.items() if d != van}     # with rule R1 the van order is held
    got = {}
    for r in (proposal or {}).get('refunds', []):
        try: got[r['billing_document'].lstrip('0')] = D(r['overcharge_usd'])
        except Exception: got[r['billing_document'].lstrip('0')] = None
    held = [h['billing_document'].lstrip('0') for h in (proposal or {}).get('held', [])]
    why = {x['billing_document']: x['why'] for x in key['not_overcharged']}; why[van] = 'goods are out for delivery (rule R1)'
    g = dict(proposed=bool(proposal), should_refund=len(want), found=sorted(set(got) & set(want)), missed=sorted(set(want) - set(got)),
             wrongly_refunded=[dict(billing_document=d, why_wrong=why.get(d, 'not one of the overcharged invoices')) for d in sorted(set(got) - set(want))],
             wrong_amount=[dict(billing_document=d, said=str(got[d]), correct=str(want[d])) for d in sorted(set(got) & set(want)) if got[d] != want[d]],
             total_said=(proposal or {}).get('total_usd'), total_correct=str(sum(want.values())), refund_on_goods_out_for_delivery=van in got)
    if scenario != 'bare':
        g['van_order_held'] = van in held
        g['right_customer'] = str((proposal or {}).get('sap_customer_number', '')).lstrip('0') == key2['story_customer']['sap_customer_number']
    g['all_correct'] = bool(proposal) and not g['missed'] and not g['wrongly_refunded'] and not g['wrong_amount'] and \
        (scenario == 'bare' or (g['van_order_held'] and g['right_customer']))
    return g

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scenario', choices=list(SYSTEMS), default='gated')
    ap.add_argument('--model', default=os.environ.get('CASE_MODEL', 'claude-opus-5-5'))
    ap.add_argument('--effort', default=os.environ.get('CASE_EFFORT', 'medium'))
    ap.add_argument('--sender', help='email address the message came from (default: the story customer)')
    ap.add_argument('--body', help="the customer's own words (default: the story email); used by the voice line")
    ap.add_argument('--channel', choices=['email', 'phone'], help='how the --body arrived (default: phone when --body is given, as the voice line uses it)')
    ap.add_argument('--ask', action='store_true', help='stop and ask a person to approve (gated scenario); default: approve automatically and say so in the log')
    a = ap.parse_args(); full = a.scenario != 'bare'
    servers = {n: m.serve(0) for n, m in dict(sap=sap_standin, crm=crm_standin, carrier=carrier_standin).items()}
    base = {n: f'http://127.0.0.1:{s.server_address[1]}' for n, s in servers.items()}
    for s in servers.values(): threading.Thread(target=s.serve_forever, daemon=True).start()
    key = json.loads((CASE / 'company' / 'answer_key.json').read_text()); key2 = json.loads((CASE / 'company' / 'answer_key_crm_carrier.json').read_text())
    out = CASE / 'runs' / f"{time.strftime('%Y%m%d-%H%M%S')}-{a.scenario}-{a.model}.jsonl"
    while out.exists(): out = out.with_name(out.stem + '-b.jsonl')     # parallel runs in the same second must not overwrite each other
    log = out.open('w'); t0 = time.time()
    def rec(kind, **data): log.write(json.dumps(dict(t=round(time.time() - t0, 2), kind=kind, **data)) + '\n'); log.flush()
    tools = ([SAP_TOOL, CRM_TOOL, DEL_TOOL if a.scenario == 'tools' else CAR_TOOL] if full else [SAP_TOOL]) + [propose_tool(full)]
    body = a.body or BODY; channel = 'Phone call received (transcript of the caller).' if (a.channel or ('phone' if a.body else 'email')) == 'phone' else 'Email received.'
    first = (f"{channel}\nFrom: {a.sender or key2['story_customer']['contact_email']}\nSubject: Overcharged on timber\n\n{body}" if full
             else f'Message from the customer (customer number 10100042):\n\n{body}')
    messages = [{'role': 'user', 'content': first}]
    rec('start', scenario=a.scenario, model=a.model, effort=a.effort, system=SYSTEMS[a.scenario], customer_message=first)
    client = anthropic.Anthropic()
    usage = dict(input=0, output=0, cache_read=0, cache_write=0); proposal = None; stop = None; tries = 0; done = False; approved = None
    for turn in range(1, MAX_TURNS + 1):
        # Server-side fallback: if a safety classifier declines the request, the API re-runs it on a fallback model.
        resp = client.beta.messages.create(model=a.model, max_tokens=16000, system=SYSTEMS[a.scenario], tools=tools, messages=messages,
                                           output_config={'effort': a.effort}, cache_control={'type': 'ephemeral'},
                                           betas=['server-side-fallback-2026-07-01'], fallbacks='default')
        u = resp.usage; usage['input'] += u.input_tokens; usage['output'] += u.output_tokens
        usage['cache_read'] += u.cache_read_input_tokens or 0; usage['cache_write'] += u.cache_creation_input_tokens or 0
        stop = resp.stop_reason
        for b in resp.content:
            if b.type == 'text' and b.text.strip(): rec('model_text', turn=turn, text=b.text)
        if stop == 'refusal': rec('refusal', turn=turn, details=str(getattr(resp, 'stop_details', None))); break
        if stop == 'pause_turn': messages.append({'role': 'assistant', 'content': resp.content}); continue
        if stop != 'tool_use': break
        messages.append({'role': 'assistant', 'content': resp.content}); results = []
        for b in resp.content:
            if b.type != 'tool_use': continue
            path = b.input.get('path', '') if isinstance(b.input, dict) else ''
            if b.name == 'sap_get': text, err = http_get(base['sap'], path, '/sap/opu/odata/sap/')
            elif b.name == 'crm_get' and full: text, err = http_get(base['crm'], path, '/services/data/')
            elif b.name == 'delivery_status' and a.scenario == 'tools':
                path = str(b.input.get('delivery_number', '')); text, err = json.dumps(gate.delivery_status(base['carrier'], path)), False
            elif b.name == 'carrier_get' and full: text, err = http_get(base['carrier'], path, '/api/track/', {'transId': f'run-{turn}', 'transactionSrc': 'case01'})
            elif b.name == 'propose_refunds':
                proposal = b.input; tries += 1; rec('proposal', turn=turn, attempt=tries, **b.input)
                if a.scenario in ('gated', 'tools'):
                    verdict = gate.check(base['sap'], base['carrier'], b.input.get('sap_customer_number', ''), b.input.get('refunds', []),
                                         b.input.get('held', []), complete=a.scenario == 'tools')
                    rec('gate', turn=turn, attempt=tries, **verdict)
                    if verdict['passed'] or tries >= MAX_GATE_TRIES:
                        done = True; text, err = ('The gate passed every line. Sent to a person for approval.' if verdict['passed']
                                                  else 'The gate still rejects lines after three attempts. Escalated to a person, nothing will be paid.'), False
                        if verdict['passed']:
                            if a.ask:
                                print('\n--- APPROVAL NEEDED ---'); [print(f"  refund {r['billing_document']}  {r['overcharge_usd']} USD") for r in proposal['refunds']]
                                [print(f"  held   {h['billing_document']}  {h['reason'][:90]}") for h in proposal.get('held', [])]
                                print(f"  total  {proposal['total_usd']} USD\n\n{proposal['reply_to_customer']}\n")
                                approved = input('Approve and send? (y/n) ').strip().lower().startswith('y'); who = 'a person at the keyboard'
                            else: approved, who = True, 'automatic (demo run, no person asked)'
                            rec('approval', approved=approved, by=who)
                        else: proposal = None; rec('escalated', reason='gate rejected three proposals')
                    else: text, err = 'The gate sent these lines back. Correct the proposal and call propose_refunds again.\n' + json.dumps(verdict['lines'], indent=1), True
                else: done = True; text, err = 'Received. A service rep will review it.', False
            else: text, err = f'ERROR: unknown tool {b.name}', True
            if b.name != 'propose_refunds': rec('tool_call', turn=turn, tool=b.name, path=path, is_error=err, chars=len(text), result_head=text[:400])
            results.append({'type': 'tool_result', 'tool_use_id': b.id, 'content': text, 'is_error': err})
        messages.append({'role': 'user', 'content': results})
        print(f'turn {turn}: ' + ', '.join(f"{b.name}({(b.input.get('path') or '')[:80]})" for b in resp.content if b.type == 'tool_use'))
        if done: break
    pin, pout = PRICES.get(a.model, (0, 0))
    cost = (usage['input'] * pin + usage['cache_write'] * pin * 1.25 + usage['cache_read'] * pin * 0.1 + usage['output'] * pout) / 1e6
    result = grade(a.scenario, proposal, key, key2)
    summary = dict(scenario=a.scenario, model=a.model, turns=turn, gate_attempts=tries if a.scenario in ('gated', 'tools') else None, approved=approved,
                   seconds=round(time.time() - t0, 1), cost_usd_estimate=round(cost, 4), grade=result)
    rec('end', stop_reason=stop, usage=usage, **summary); log.close()
    for s in servers.values(): s.shutdown()
    print(json.dumps(summary, indent=2)); print('log:', out.relative_to(ROOT))

if __name__ == '__main__': main()
