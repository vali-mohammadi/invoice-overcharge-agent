// Written by scripts/world/log_to_story.py from a real run log. Do not edit by hand: rebuild it.
// Source: runs/20261216-040856-tools-claude-haiku-5-5.jsonl
export default {
 "source": "runs/20261216-040856-tools-claude-haiku-5-5.jsonl",
 "scenario": "tools",
 "model": "claude-haiku-5-5",
 "effort": "medium",
 "turns": 9,
 "gate_attempts": 2,
 "real_seconds": 65.9,
 "cost_usd": 0.0155,
 "loop_seconds": 62.24,
 "skipped_lines": 0,
 "customer": {
  "email": "dave.marlowe@example.com",
  "subject": "Overcharged on timber",
  "name": "Dave Marlowe",
  "account": "Marlowe Building Co",
  "sap_customer_number": "10100042"
 },
 "invoices": [
  "90000229",
  "90000351",
  "90000440",
  "90000538",
  "90000609",
  "90000721",
  "90000788"
 ],
 "deliveries": [
  {
   "id": "80040451",
   "status": "delivered",
   "lookups": 1
  },
  {
   "id": "80012615",
   "status": "delivered",
   "lookups": 1
  },
  {
   "id": "80095152",
   "status": "delivered",
   "lookups": 1
  },
  {
   "id": "80039266",
   "status": "delivered",
   "lookups": 1
  },
  {
   "id": "80073912",
   "status": "delivered",
   "lookups": 1
  },
  {
   "id": "80061030",
   "status": "delivered",
   "lookups": 1
  },
  {
   "id": "80060314",
   "status": "out_for_delivery",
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
   "real_from": 1.74,
   "real_to": 36.28,
   "calls": 4,
   "errors": 1,
   "caption": "Customer record: 4 lookups, 1 failed. The agent goes on with SAP customer 10100042.",
   "at": 7.17,
   "len": 7.31
  },
  {
   "kind": "sap",
   "real_from": 1.74,
   "real_to": 21.91,
   "calls": 10,
   "errors": 0,
   "invoices_read": 9,
   "caption": "SAP: 10 reads of invoices and prices. 9 invoices looked at one by one.",
   "at": 14.48,
   "len": 6.4
  },
  {
   "kind": "carrier",
   "real_from": 36.28,
   "real_to": 36.28,
   "calls": 7,
   "errors": 0,
   "tool": "delivery_status",
   "deliveries": 7,
   "not_found": 0,
   "delivered": 6,
   "out_for_delivery": 1,
   "other": 0,
   "caption": "Delivery tool: 7 checks. 6 delivered, 1 out for delivery.",
   "at": 20.88,
   "len": 5.49
  },
  {
   "kind": "proposal",
   "real_from": 57.37,
   "real_to": 57.37,
   "attempt": 1,
   "refunds": [
    "90000229",
    "90000351",
    "90000440",
    "90000538",
    "90000609",
    "90000721"
   ],
   "held": [
    "90000788"
   ],
   "held_unconfirmed": 0,
   "total_usd": "484.50",
   "caption": "Proposal 1: refund 6 invoices (USD 484.50), hold 1.",
   "at": 26.37,
   "len": 5.07
  },
  {
   "kind": "gate",
   "real_from": 57.42,
   "real_to": 57.42,
   "attempt": 1,
   "passed": false,
   "approved": [
    "90000351",
    "90000440",
    "90000538",
    "90000609",
    "90000721"
   ],
   "held": [],
   "rejected": [
    "90000229"
   ],
   "missing": [],
   "caption": "Gate, check 1: 5 approved, 1 rejected. Invoice 90000229: no overcharge on this invoice. Sent back.",
   "at": 31.44,
   "len": 8.0
  },
  {
   "kind": "proposal",
   "real_from": 65.88,
   "real_to": 65.88,
   "attempt": 2,
   "refunds": [
    "90000351",
    "90000440",
    "90000538",
    "90000609",
    "90000721"
   ],
   "held": [
    "90000788"
   ],
   "held_unconfirmed": 0,
   "total_usd": "463.50",
   "caption": "Proposal 2: refund 5 invoices (USD 463.50), hold 1.",
   "at": 39.44,
   "len": 5.07
  },
  {
   "kind": "gate",
   "real_from": 65.94,
   "real_to": 65.94,
   "attempt": 2,
   "passed": true,
   "approved": [
    "90000351",
    "90000440",
    "90000538",
    "90000609",
    "90000721"
   ],
   "held": [],
   "rejected": [],
   "missing": [],
   "caption": "Gate, check 2: 5 approved. It passes.",
   "at": 44.51,
   "len": 4.09
  },
  {
   "kind": "approval",
   "real_from": 65.94,
   "real_to": 65.94,
   "approved": true,
   "by": "automatic (demo run, no person asked)",
   "refunds": 5,
   "caption": "Approved with 5 refunds. By: automatic (demo run, no person asked).",
   "at": 48.6,
   "len": 6.19
  },
  {
   "kind": "end",
   "real_from": 65.94,
   "real_to": 65.94,
   "caption": "Result: refunded 5 of 5 owed. Said USD 463.50, correct is USD 463.50. Van order held.",
   "at": 54.79,
   "len": 7.45
  }
 ],
 "result": {
  "refunded": 5,
  "owed": 5,
  "held": 1,
  "missed": 0,
  "wrongly_refunded": 0,
  "total_said": "463.50",
  "total_correct": "463.50",
  "all_correct": true,
  "chip": "refunded 5 of 5, 1 held"
 }
};
