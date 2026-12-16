# Security

## Data

This repo contains no real customer, invoice or payment data. The company, its systems and its records are simulated. Do not add real data in issues or pull requests.

## Keys

API keys belong in `.env`, which git ignores. Never commit a key or paste one into an issue.

## Reporting a problem

Report security problems privately through a [GitHub security advisory](https://github.com/vali-mohammadi/invoice-overcharge-agent/security/advisories/new). If that is not available to you, open an issue that says you have a security report, without the details, and you will be contacted.

## Scope

This is a case study, not a production service. The refund gate in `agent/gate.py` has a known gap: an unknown customer still passes. See the README.
