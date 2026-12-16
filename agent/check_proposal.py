"""Put your own refund proposal through the gate. No API key, no model: only the simulated company and gate.py.

Try to break it. The old gate (complete=False) only checks the lines you propose; the current gate
(complete=True) also looks for overcharged invoices you left out, and for holds without a reason.

Usage:
  python3 agent/check_proposal.py --empty                 # no refunds, nothing held: the proposal that used to pass
  python3 agent/check_proposal.py my-proposal.json        # your own proposal (shape below)
  python3 agent/check_proposal.py --example               # print a correct proposal to start from

Proposal shape (the same fields the agent hands to propose_refunds):
  {"sap_customer_number": "10100042",
   "refunds": [{"billing_document": "90000351", "overcharge_usd": "60.00"}],
   "held":    [{"billing_document": "90000788", "reason": "out for delivery"}]}
"""
import json, sys, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'company')); sys.path.insert(0, str(ROOT / 'agent'))
import sap_standin, carrier_standin, gate

EXAMPLE = {'sap_customer_number': '10100042',
           'refunds': [{'billing_document': d, 'overcharge_usd': a} for d, a in
                       [('90000351', '60.00'), ('90000440', '148.50'), ('90000538', '60.00'), ('90000609', '144.00'), ('90000721', '51.00')]],
           'held': [{'billing_document': '90000788', 'reason': 'out for delivery (rule R1)'}]}

def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else '--help'
    if arg == '--example': print(json.dumps(EXAMPLE, indent=1)); return
    if arg == '--empty': p = {'sap_customer_number': '10100042', 'refunds': [], 'held': []}
    elif arg in ('-h', '--help'): print(__doc__); return
    else: p = json.loads(Path(arg).read_text())
    servers = [m.serve(0) for m in (sap_standin, carrier_standin)]
    for s in servers: threading.Thread(target=s.serve_forever, daemon=True).start()
    sap, car = (f'http://127.0.0.1:{s.server_address[1]}' for s in servers)
    print(f"Proposal: customer {p.get('sap_customer_number')}, {len(p.get('refunds', []))} refunds, {len(p.get('held', []))} held\n")
    for name, complete in (('old gate (checks only what is proposed)', False), ('current gate (also asks what is missing)', True)):
        v = gate.check(sap, car, p.get('sap_customer_number', ''), p.get('refunds', []), p.get('held', []), complete=complete)
        print(f"{name}: {'PASSED' if v['passed'] else 'FAILED'}")
        for l in v['lines']:
            print(f"   {l['billing_document']:>10}  {l['verdict']:<9} {l.get('why', '')}")
        print()
    for s in servers: s.shutdown(); s.server_close()

if __name__ == '__main__': main()
