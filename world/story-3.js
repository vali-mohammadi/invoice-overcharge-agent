// Written by scripts/world/call_to_story.py from a recorded call and its run log. Do not edit by hand: rebuild it.
// Sources: voice/sample/call.jsonl, runs/20261216-062902-tools-claude-haiku-5-5.jsonl
export default {
 "source": "runs/20261216-062902-tools-claude-haiku-5-5.jsonl",
 "scenario": "tools",
 "model": "claude-haiku-5-5",
 "effort": "medium",
 "turns": 13,
 "gate_attempts": 2,
 "real_seconds": 97.3,
 "cost_usd": 0.0278,
 "skipped_lines": 0,
 "invoices": [
  "90000351",
  "90000440",
  "90000538",
  "90000609",
  "90000721",
  "90000229",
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
 },
 "customer": {
  "email": "dave.marlowe@example.com",
  "subject": "Overcharged on timber",
  "name": "Dave Marlowe",
  "account": "Marlowe Building Co",
  "sap_customer_number": "10100042"
 },
 "loop_seconds": 105.64,
 "steps": [
  {
   "kind": "crm",
   "real_from": 1.78,
   "real_to": 32.21,
   "calls": 7,
   "errors": 2,
   "caption": "Customer record: 7 lookups, 2 failed. The agent goes on with SAP customer 10100042.",
   "at": 29.61,
   "len": 2.78
  },
  {
   "kind": "sap",
   "real_from": 1.78,
   "real_to": 36.16,
   "calls": 12,
   "errors": 2,
   "invoices_read": 9,
   "caption": "SAP: 12 reads of invoices and prices, 2 failed. 9 invoices looked at one by one.",
   "at": 32.39,
   "len": 3.18
  },
  {
   "kind": "carrier",
   "real_from": 79.87,
   "real_to": 79.88,
   "calls": 7,
   "errors": 0,
   "tool": "delivery_status",
   "deliveries": 7,
   "not_found": 0,
   "delivered": 6,
   "out_for_delivery": 1,
   "other": 0,
   "caption": "Delivery tool: 7 checks. 6 delivered, 1 out for delivery.",
   "at": 35.57,
   "len": 2.78
  },
  {
   "kind": "proposal",
   "real_from": 91.38,
   "real_to": 91.38,
   "attempt": 1,
   "refunds": [
    "90000351",
    "90000440",
    "90000538",
    "90000609",
    "90000721"
   ],
   "held": [
    "90000229",
    "90000788"
   ],
   "held_unconfirmed": 0,
   "total_usd": "463.50",
   "caption": "Proposal 1: refund 5 invoices (USD 463.50), hold 2.",
   "at": 38.35,
   "len": 1.59
  },
  {
   "kind": "gate",
   "real_from": 91.44,
   "real_to": 91.44,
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
   "caption": "Gate, check 1: 5 approved, 1 rejected. Invoice 90000229: held, but code finds no overcharge on it. Sent back.",
   "at": 39.94,
   "len": 2.28
  },
  {
   "kind": "proposal",
   "real_from": 97.25,
   "real_to": 97.25,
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
   "at": 42.22,
   "len": 1.59
  },
  {
   "kind": "gate",
   "real_from": 97.31,
   "real_to": 97.31,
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
   "at": 43.81,
   "len": 2.28
  }
 ],
 "call": {
  "source": "voice/sample/call.jsonl",
  "audio_measured_from": "voice/calls/20261216-062832/call-stereo.wav",
  "audio": "call-short.mp3",
  "audio_seconds": 104.74,
  "full_seconds": 187.72,
  "cut": [
   42.0,
   125.0
  ],
  "hold": {
   "on": 37.71,
   "off": 46.09,
   "real_seconds": 91.4,
   "played_seconds": 8.4
  },
  "check": {
   "at": 29.46,
   "run_seconds": 97.3,
   "shown_seconds": 16.5
  },
  "lookup": {
   "at": 17.31,
   "heard": "Dave Marlow, Marlow Building",
   "matches": [
    {
     "customer_number": "10100009",
     "company": "Marlowe Builders LLC",
     "town": "Spokane Valley",
     "contacts": [
      "David Marlowe"
     ]
    },
    {
     "customer_number": "10100030",
     "company": "Marlow Building Company",
     "town": "Coeur d'Alene",
     "contacts": [
      "Dan Marlow"
     ]
    },
    {
     "customer_number": "10100042",
     "company": "Marlowe Building Co",
     "town": "Spokane Valley",
     "contacts": [
      "Dave Marlowe",
      "Carol Hensley"
     ]
    }
   ],
   "right": 2,
   "confirmed_at": 29.46
  },
  "speech": {
   "caller": [
    [
     7.52,
     13.94
    ],
    [
     14.5,
     15.56
    ],
    [
     25.48,
     27.58
    ],
    [
     67.12,
     68.58
    ],
    [
     87.9,
     89.14
    ],
    [
     89.62,
     90.52
    ],
    [
     91.3,
     91.62
    ]
   ],
   "agent": [
    [
     2.04,
     2.36
    ],
    [
     2.88,
     4.92
    ],
    [
     5.7,
     6.68
    ],
    [
     18.52,
     24.54
    ],
    [
     30.9,
     31.5
    ],
    [
     31.96,
     36.86
    ],
    [
     48.62,
     52.06
    ],
    [
     52.58,
     55.64
    ],
    [
     56.12,
     57.92
    ],
    [
     58.5,
     62.1
    ],
    [
     62.6,
     65.38
    ],
    [
     71.68,
     73.58
    ],
    [
     73.94,
     78.96
    ],
    [
     79.38,
     82.78
    ],
    [
     83.28,
     84.14
    ],
    [
     84.5,
     86.5
    ],
    [
     93.46,
     96.28
    ],
    [
     96.84,
     99.14
    ],
    [
     99.68,
     100.72
    ],
    [
     101.12,
     102.52
    ],
    [
     102.92,
     103.56
    ]
   ]
  },
  "result_at": 49.84,
  "why_from": 67.12,
  "why_to": 86.5,
  "happy_at": 87.9,
  "chapters": [
   0.0,
   7.37,
   29.46,
   46.09,
   66.97,
   87.75
  ],
  "captions": [
   {
    "at": 0.0,
    "who": null,
    "text": "Dave calls the wholesaler about his timber bills. A voice agent answers.",
    "end": 2.04,
    "chapter": 0
   },
   {
    "at": 1.89,
    "who": "Agent",
    "text": "Hello, thank you for calling the timber and tools wholesaler.",
    "end": 6.68,
    "chapter": 0
   },
   {
    "at": 5.56,
    "who": "Agent",
    "text": "How can I help you today?",
    "end": 6.68,
    "chapter": 0
   },
   {
    "at": 7.37,
    "who": "Dave",
    "text": "Yeah. Hi. Dave Marlow.",
    "end": 15.56,
    "chapter": 1
   },
   {
    "at": 8.72,
    "who": "Dave",
    "text": "Marlow Building. Look.",
    "end": 15.56,
    "chapter": 1
   },
   {
    "at": 10.07,
    "who": "Dave",
    "text": "You lot have been overcharging me on timber for months,",
    "end": 15.56,
    "chapter": 1
   },
   {
    "at": 13.44,
    "who": "Dave",
    "text": "and I'm fed up with it.",
    "end": 15.56,
    "chapter": 1
   },
   {
    "at": 17.31,
    "who": null,
    "text": "The agent looks up the name it heard: 3 customers look alike.",
    "end": 18.52,
    "chapter": 1
   },
   {
    "at": 18.37,
    "who": "Agent",
    "text": "I'm sorry to hear you're frustrated, Dave.",
    "end": 24.54,
    "chapter": 1
   },
   {
    "at": 20.78,
    "who": "Agent",
    "text": "Which town is your business in,",
    "end": 24.54,
    "chapter": 1
   },
   {
    "at": 22.56,
    "who": "Agent",
    "text": "Spokane Valley or Coeur d'Alene?",
    "end": 24.54,
    "chapter": 1
   },
   {
    "at": 25.33,
    "who": "Dave",
    "text": "Marlow Building Co, Spokane Valley.",
    "end": 27.58,
    "chapter": 1
   },
   {
    "at": 29.46,
    "who": null,
    "text": "Confirmed: Marlowe Building Co, Spokane Valley. The invoice check starts.",
    "end": 30.9,
    "chapter": 2
   },
   {
    "at": 30.75,
    "who": "Agent",
    "text": "Thank you, Dave.",
    "end": 36.86,
    "chapter": 2
   },
   {
    "at": 31.94,
    "who": "Agent",
    "text": "I'm putting you on a short hold of about a minute",
    "end": 36.86,
    "chapter": 2
   },
   {
    "at": 34.19,
    "who": "Agent",
    "text": "while I check your invoices against your agreed prices.",
    "end": 36.86,
    "chapter": 2
   },
   {
    "at": 37.71,
    "who": null,
    "text": "On hold. Delivery tool: 6 delivered, 1 still out for delivery.",
    "end": 48.62,
    "chapter": 2
   },
   {
    "at": 39.94,
    "who": null,
    "text": "The gate sends proposal 1 back: invoice 90000229 has no overcharge.",
    "end": 48.62,
    "chapter": 2
   },
   {
    "at": 43.81,
    "who": null,
    "text": "Proposal 2: refund 5, hold 1. The gate passes.",
    "end": 48.62,
    "chapter": 2
   },
   {
    "at": 48.47,
    "who": "Agent",
    "text": "Thank you for holding, Dave.",
    "end": 65.38,
    "chapter": 3
   },
   {
    "at": 49.84,
    "who": "Agent",
    "text": "We found five invoices with overcharges,",
    "end": 65.38,
    "chapter": 3
   },
   {
    "at": 51.8,
    "who": "Agent",
    "text": "totaling about four hundred and sixty-three dollars",
    "end": 65.38,
    "chapter": 3
   },
   {
    "at": 54.81,
    "who": "Agent",
    "text": "and fifty cents.",
    "end": 65.38,
    "chapter": 3
   },
   {
    "at": 56.08,
    "who": "Agent",
    "text": "They are ready for a person to approve,",
    "end": 65.38,
    "chapter": 3
   },
   {
    "at": 58.56,
    "who": "Agent",
    "text": "and one invoice is waiting",
    "end": 65.38,
    "chapter": 3
   },
   {
    "at": 59.84,
    "who": "Agent",
    "text": "because its timber is still out for delivery,",
    "end": 65.38,
    "chapter": 3
   },
   {
    "at": 62.54,
    "who": "Agent",
    "text": "so it can only be looked at once that delivery arrives.",
    "end": 65.38,
    "chapter": 3
   },
   {
    "at": 66.97,
    "who": "Dave",
    "text": "Hang on. Why not all six?",
    "end": 68.58,
    "chapter": 4
   },
   {
    "at": 71.53,
    "who": "Agent",
    "text": "The sixth one is also an overcharge,",
    "end": 86.5,
    "chapter": 4
   },
   {
    "at": 73.81,
    "who": "Agent",
    "text": "about forty-eight dollars on the C24 timber.",
    "end": 86.5,
    "chapter": 4
   },
   {
    "at": 76.16,
    "who": "Agent",
    "text": "Its delivery is still out for delivery,",
    "end": 86.5,
    "chapter": 4
   },
   {
    "at": 78.24,
    "who": "Agent",
    "text": "and we can't refund until the carrier confirms it has arrived.",
    "end": 86.5,
    "chapter": 4
   },
   {
    "at": 81.97,
    "who": "Agent",
    "text": "Once it's delivered,",
    "end": 86.5,
    "chapter": 4
   },
   {
    "at": 83.54,
    "who": "Agent",
    "text": "that amount can be looked at for approval too.",
    "end": 86.5,
    "chapter": 4
   },
   {
    "at": 87.75,
    "who": "Dave",
    "text": "Fine, that's fair enough thanks.",
    "end": 91.62,
    "chapter": 5
   },
   {
    "at": 93.31,
    "who": "Agent",
    "text": "You're welcome, Dave,",
    "end": 103.56,
    "chapter": 5
   },
   {
    "at": 94.23,
    "who": "Agent",
    "text": "and thanks for your patience while we checked.",
    "end": 103.56,
    "chapter": 5
   },
   {
    "at": 96.79,
    "who": "Agent",
    "text": "The five refunds are ready for a person to approve,",
    "end": 103.56,
    "chapter": 5
   },
   {
    "at": 99.56,
    "who": "Agent",
    "text": "and we'll review the sixth once your delivery arrives.",
    "end": 103.56,
    "chapter": 5
   },
   {
    "at": 102.31,
    "who": "Agent",
    "text": "Have a good day.",
    "end": 103.56,
    "chapter": 5
   },
   {
    "at": 103.91,
    "who": null,
    "text": "The call ends. A person still has to approve before any money moves.",
    "end": 999,
    "chapter": 5
   }
  ],
  "notes": [
   {
    "at": 17.31,
    "to": 29.46,
    "text": "The line heard \"Dave Marlow, Marlow Building\". The real name is spelled Marlowe."
   },
   {
    "at": 29.46,
    "to": 37.71,
    "text": "Behind the call: customer record 7 lookups, SAP 12 reads."
   },
   {
    "at": 37.71,
    "to": 46.09,
    "text": "Hold cut for this video: 1 min 31 s on the real call, 8 s here. The check is shown faster."
   },
   {
    "at": 67.12,
    "to": 87.6,
    "text": "Delivery 80060314: out for delivery. Rule R1: no refund until it is delivered."
   }
  ]
 }
};
