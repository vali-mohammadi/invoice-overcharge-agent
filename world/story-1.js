// Written by scripts/world/log_to_story.py from a real run log. Do not edit by hand: rebuild it.
// Source: runs/20261216-040120-gated-claude-haiku-5-5.jsonl
export default {
 "source": "runs/20261216-040120-gated-claude-haiku-5-5.jsonl",
 "scenario": "gated",
 "model": "claude-haiku-5-5",
 "effort": "medium",
 "turns": 10,
 "gate_attempts": 1,
 "real_seconds": 59.4,
 "cost_usd": 0.0164,
 "loop_seconds": 57.07,
 "skipped_lines": 0,
 "customer": {
  "email": "dave.marlowe@example.com",
  "subject": "Overcharged on timber",
  "name": "Dave Marlowe",
  "account": "Marlowe Building Co",
  "sap_customer_number": "10100042"
 },
 "invoices": [
  "90000351",
  "90000440",
  "90000538",
  "90000609",
  "90000721",
  "90000788"
 ],
 "deliveries": [
  {
   "id": "80012615",
   "status": "not_found",
   "lookups": 2
  },
  {
   "id": "80095152",
   "status": "not_found",
   "lookups": 2
  },
  {
   "id": "80039266",
   "status": "not_found",
   "lookups": 2
  },
  {
   "id": "80073912",
   "status": "not_found",
   "lookups": 2
  },
  {
   "id": "80061030",
   "status": "not_found",
   "lookups": 2
  },
  {
   "id": "80060314",
   "status": "out_for_delivery",
   "lookups": 1
  },
  {
   "id": "80040451",
   "status": "not_found",
   "lookups": 1
  },
  {
   "id": "80078925",
   "status": "not_found",
   "lookups": 1
  },
  {
   "id": "80037519",
   "status": "not_found",
   "lookups": 1
  }
 ],
 "steps": [
  {
   "kind": "email",
   "real_from": 0.0,
   "real_to": 0.0,
   "caption": "An email arrives from dave.marlowe@example.com. Subject: \"Overcharged on timber\".",
   "at": 0.0,
   "len": 7.17
  },
  {
   "kind": "crm",
   "real_from": 6.63,
   "real_to": 35.55,
   "calls": 3,
   "errors": 1,
   "caption": "Customer record: 3 lookups, 1 failed. The contact maps to SAP customer 10100042.",
   "at": 7.17,
   "len": 7.1
  },
  {
   "kind": "sap",
   "real_from": 6.63,
   "real_to": 23.38,
   "calls": 10,
   "errors": 1,
   "invoices_read": 9,
   "caption": "SAP: 10 reads of invoices and prices, 1 failed. 9 invoices looked at one by one.",
   "at": 14.27,
   "len": 7.1
  },
  {
   "kind": "carrier",
   "real_from": 35.55,
   "real_to": 44.54,
   "calls": 14,
   "errors": 13,
   "tool": "carrier_get",
   "deliveries": 9,
   "not_found": 8,
   "delivered": 0,
   "out_for_delivery": 1,
   "other": 0,
   "caption": "Carrier API: 14 lookups for 9 deliveries. 8 came back \"not found\", 1 out for delivery.",
   "at": 21.37,
   "len": 7.52
  },
  {
   "kind": "proposal",
   "real_from": 59.38,
   "real_to": 59.38,
   "attempt": 1,
   "refunds": [],
   "held": [
    "90000351",
    "90000440",
    "90000538",
    "90000609",
    "90000721",
    "90000788"
   ],
   "held_unconfirmed": 5,
   "total_usd": "0.00",
   "caption": "Proposal 1: refund 0 invoices (USD 0.00), hold 6. For 5, the agent says delivery cannot be confirmed.",
   "at": 28.89,
   "len": 8.0
  },
  {
   "kind": "gate",
   "real_from": 59.38,
   "real_to": 59.38,
   "attempt": 1,
   "passed": true,
   "approved": [],
   "held": [],
   "rejected": [],
   "missing": [],
   "caption": "Gate, check 1: no refund lines to check, so nothing is stopped. It passes.",
   "at": 36.89,
   "len": 6.68
  },
  {
   "kind": "approval",
   "real_from": 59.38,
   "real_to": 59.38,
   "approved": true,
   "by": "automatic (demo run, no person asked)",
   "refunds": 0,
   "caption": "Approved with 0 refunds. By: automatic (demo run, no person asked).",
   "at": 43.57,
   "len": 6.19
  },
  {
   "kind": "end",
   "real_from": 59.38,
   "real_to": 59.38,
   "caption": "Result: refunded 0 of 5 owed. Said USD 0.00, correct is USD 463.50. Van order held.",
   "at": 49.76,
   "len": 7.31
  }
 ],
 "result": {
  "refunded": 0,
  "owed": 5,
  "held": 6,
  "missed": 5,
  "wrongly_refunded": 0,
  "total_said": "0.00",
  "total_correct": "463.50",
  "all_correct": false,
  "chip": "refunded 0 of 5 owed"
 }
};
