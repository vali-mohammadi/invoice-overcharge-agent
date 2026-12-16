# The simulated company

Three small servers that stand in for the systems a timber wholesaler would really run. Python standard library only. No Docker, no installs. The agent reads them over HTTP; the gate checks against them; the tests start them on free ports.

## Billing (SAP side)

A stand-in for the invoice system of a tools and timber wholesaler. **It is not SAP.** It answers in the shape SAP publishes for two S/4HANA Cloud OData V2 services ([billing documents](https://api.sap.com/api/API_BILLING_DOCUMENT_SRV/overview), [pricing condition records](https://api.sap.com/api/API_SLSPRICINGCONDITIONRECORD_SRV/overview)), so tool code written against it should need only a new base address and a key to talk to a real system.

```
python3 company/seed.py            # makes company.db and answer_key.json (same data every time)
python3 company/sap_standin.py     # serves http://127.0.0.1:8701/sap/opu/odata/sap/...
python3 -m unittest discover -s tests -v
```

Try it:

```
curl "http://127.0.0.1:8701/sap/opu/odata/sap/API_BILLING_DOCUMENT_SRV/A_BillingDocument?\$filter=SoldToParty%20eq%20'10100042'&\$expand=to_Item"
```

### What is in it

- 286 billing documents for 45 customers over about seven months, 576 lines, 1,728 pricing elements, 21 price condition records.
- One customer (10100042, the contractor of the story) has an agreed timber price of 285.00 USD per 100 M from 2026-07-01. Six of his invoices used the list price of 3.10 USD per M instead. Total overcharge 511.50 USD. The newest of the six is the one that is out for delivery.
- `answer_key.json` holds the truth: the six lines, and the three that look overcharged but are not. The stand-in never serves it. The grader compares the agent's answer with it.

### The mess, on purpose (each one is real SAP behaviour)

1. The customer and the material are not on the price record; they are on its validity row. The rate is only on the record.
2. The record's own validity dates are wrong (it says January); the validity row is right (July). An invoice from June at list price is therefore correct.
3. One agreed price is "per 100 M", the list price "per 1 M".
4. A deleted record and a not-released record exist for the same customer and material, with lower prices.
5. One invoice was cancelled, reversed by a cancellation document and billed again.
6. Every line also has a statistical cost element and a tax element.
7. Invoice lines carry no customer number. Dates are `/Date(ms)/`, amounts are strings.

### Limits

Read only. Only the fields the case needs. `$filter` (eq ne gt ge lt le and or not, substringof, startswith, endswith, datetime literals, to-one navigation paths), `$select`, `$expand`, `$orderby`, `$top`, `$skip`, `$inlinecount`. No authentication, no paging links, JSON only. Not checked against a live SAP system.

## Customer record and carrier

Two more stand-ins, built the same way. **The CRM one is not Salesforce. The carrier one is not UPS.** Each answers in the shape the real service publishes, so tool code written against it should need only a new base address and real credentials. Built from Salesforce's [REST API Developer Guide](https://resources.docs.salesforce.com/latest/latest/en-us/sfdc/pdf/api_rest.pdf) and [SOQL guide](https://resources.docs.salesforce.com/latest/latest/en-us/sfdc/pdf/salesforce_soql_sosl.pdf), and UPS's published [Tracking OpenAPI file](https://github.com/UPS-API/api-documentation). Places where the files guess are marked `GUESS` in the code.

```
python3 company/seed_crm_carrier.py    # makes crm_carrier.db and answer_key_crm_carrier.json (same data every time; reads company.db, never changes it)
python3 company/crm_standin.py         # serves http://127.0.0.1:8702/services/data/v68.0/...      (Salesforce REST API shape)
python3 company/carrier_standin.py     # serves http://127.0.0.1:8703/api/track/v1/...             (UPS Tracking API shape)
```

Try them:

```
curl -G "http://127.0.0.1:8702/services/data/v68.0/query" --data-urlencode "q=SELECT Id, Name, Email, Account.Name FROM Contact WHERE Email = 'dave.marlowe@example.com'"
curl -H "transId: abc123" -H "transactionSrc: demo" "http://127.0.0.1:8703/api/track/v1/reference/details/80060314"
```

### What is in them

- **CRM:** 45 Accounts (one per SAP customer, US addresses), 61 Contacts, 9 Cases. The SAP customer number sits in the custom field `SAP_Customer_Number__c` (flagged as an external id). The standard `AccountNumber` is empty on every account.
- **The story customer** is "Marlowe Building Co", a small building contractor in Spokane Valley, WA, SAP customer 10100042. His contacts are Dave Marlowe (`dave.marlowe@example.com`) and Carol Hensley. He has one open Case, about being overcharged on C24 timber, and one old closed one. His record is found by that email or by SAP number.
- **Carrier:** one shipment per SAP delivery number (286), 361 packages, about 3,300 scans. The delivery number is the shipment's reference number. Pickup is the billing date (SAP bills at goods issue), delivery follows one to four days later, all from Portland, OR on "UPS Ground". 280 are Delivered (statusCode 011). Delivery 80060314, the newest overcharged order of the story customer, is **Out for Delivery today** (statusCode 021). Three recent deliveries of other customers are on the way (005). Two old ones sit in exception (013 and 029).
- `answer_key_crm_carrier.json` holds the truth for these two: the Account Id, the contact email, the look-alike accounts, the out-for-delivery tracking number and its status. The stand-ins never serve it. "Today" is fixed at 2026-12-16 in the data and in the carrier code.

### The mess, on purpose

1. **Two look-alike accounts:** "Marlowe Builders LLC" (also Spokane Valley, its contact is David Marlowe) and "Marlow Building Company" (Coeur d'Alene). Different SAP numbers. A name search returns three accounts; only the SAP number or the contact email is safe. The first look-alike has an open Case of its own (short decking screws), so a wrong match also brings back a wrong case.
2. **SAP numbers are not clean.** Three accounts store the number with leading zeros (`0010100017`), so an exact match on `10100017` finds nothing. Two accounts have it empty (`null`). The story customer's own number is stored plain.
3. **SOQL habits:** string literals need single quotes (double quotes are an error), `IS NULL` is not SOQL (write `= null`), a number is not a string (`= 10100042` fails against a text field), a missing `__c` gives INVALID_FIELD. An open Case is `IsClosed = false`.
4. **A child query with no children gives `null`**, not an empty list. Records carry an `attributes` object. Ids come back with 18 characters; 15 are accepted on input.
5. **Carrier status:** the type letter of an Out for Delivery scan is `I`, the same as "in transit". Only `statusCode` (021 against 005) tells them apart. Activity is newest first. Dates are `YYYYMMDD`, times `HHMMSS`, local to the scan; every number is a string.
6. **Reference search has a 14-day default window** (`fromPickUpDate` defaults to today minus 14, as in UPS's schema). The out-for-delivery order is found by its delivery number; the story customer's July invoice is a 404 until `fromPickUpDate` is given.
7. **Both headers `transId` and `transactionSrc` are required**; without them the answer is a 400 in UPS's error shape. Tracking with a lead number returns every package of a shipment, with a child number only that package; `packageCount` is the total.

### Limits

Read only. No authentication is checked on either one (an `Authorization` header is accepted and ignored; both serve a fake token at their token path, so a client that fetches one first still works). No rate limits, no 429.

- **CRM:** Account, Contact, Case only, a subset of the fields. SOQL: select lists with `Parent.Field` paths and child sub-queries, `COUNT()`, WHERE with `= != <> < > <= >= LIKE IN NOT IN AND OR NOT`, ORDER BY, LIMIT, OFFSET, date and dateTime literals. No aggregates other than `COUNT()`, no GROUP BY, no date keywords like `LAST_N_DAYS`, no SOSL. The batch size is 2000, as in Salesforce, so with this data `nextRecordsUrl` never appears (the code and a test cover it with a batch size of 2). `?fields=` returns only the requested fields, with no `attributes` and no `Id` (the guide's example; a real org probably adds both, one switch in `crm_standin.py`). A `!=` filter also matches empty values (from memory).
- **Carrier:** the three tracking paths and the token path. It does not drop shipments older than 120 days, as UPS does. Error codes other than `TW0001` and `151018` are placeholders, because UPS's error table was not readable. The two-letter status `code` is an opaque string. Milestones, signature and proof of delivery are small made-up values. Every scan is on the pickup-to-delivery path of one invented US carrier network; there are no weekends, holidays or delays.
