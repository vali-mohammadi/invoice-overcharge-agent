<h1 align="center">Invoice Overcharge Agent</h1>

<p align="center">
  <b>An AI agent that refunds an overcharged customer across SAP, Salesforce and UPS,<br>
  with every refund checked by code and approved by a person.</b><br>
  <sub>The first version paid the customer $0.00 and every check passed. This repo shows why, and the fix.</sub>
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Claude" src="https://img.shields.io/badge/Claude-Haiku%20%C2%B7%20Sonnet%20%C2%B7%20Opus%205.5-D97757?logo=anthropic&logoColor=white">
  <img alt="Tests" src="https://img.shields.io/badge/tests-47%20offline-2EA44F">
  <img alt="Eval" src="https://img.shields.io/badge/eval-36%20graded%20runs-6E40C9">
  <img alt="Demo needs no API key" src="https://img.shields.io/badge/demo-no%20API%20key-0A7EA4">
  <img alt="Voice" src="https://img.shields.io/badge/voice-Pipecat-555">
  <img alt="License MIT" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

<p align="center">
  <img src="docs/world-failure.gif" alt="Replay of the first run: the agent proposes zero refunds and the gate passes it" width="760">
</p>

## Try it with your coding agent

Clone the repo, open it in Claude Code (or any coding agent) and paste:

```text
Walk me through this repo in 10 minutes. Show real output, not summaries.
1. Read README.md and agent/gate.py. In 5 sentences: the company, the agent, who decides a refund.
2. Run `make test` and `make demo` (no API key needed). Explain why the first version paid $0,
   and show me the exact lines in agent/gate.py.
3. Help me break the gate: write 3 bad proposals (`python3 agent/check_proposal.py --example`
   prints a good one) and run `python3 agent/check_proposal.py <file>` on each. Which pass wrongly?
4. If ANTHROPIC_API_KEY is set (don't print it), let me play the customer: `make dave MSG="..."`.
5. Suggest the one test you would add next. Write it only if I say yes.
Don't commit, push, or touch files outside this folder.
```

<details>
<summary>Not a coder? A prompt for product managers</summary>

```text
Explain this repository to me like a product manager, no code, under 300 words: the business problem,
what the AI agent may and may not do, what went wrong first and what it would have cost the customer,
how it was fixed, and what you would still worry about before this touches real money.
End with three questions to ask a team that wants to deploy something like this.
```
</details>

## Key results

| Setup | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|:-:|:-:|:-:|
| Rule in the prompt | 3/3 | 1/3 | 0/3 |
| + code gate and approval | 3/3 | 0/3 | 0/3 |
| **+ delivery tool and completeness check** | **3/3** | **3/3** | **3/3** |

- **The fix was not a bigger model.** One small tool and a better check made the cheapest model right every time, at about 2 cents a run instead of 30–50.
- **The failure was silent.** With the gate in place, the wrong runs paid $0.00, and the gate approved them.
- **A check that validates what was proposed cannot see what is missing.** `all([])` is `True`.

<sub>36 runs, 3 per cell, graded against a hidden answer key. A direction, not a benchmark. [All logs](runs/)</sub>

## What happened

| | |
|---|---|
| **1. The claim** | A builder was overcharged on six timber invoices. One order was still on a truck, and company rule says no refund until delivery. Correct answer: **5 refunds, $463.50**. |
| **2. The failure** | The agent found every overcharge, then proposed **$0.00**. The carrier API only searches 14 days back, so older deliveries came back "not found" and the agent held everything. |
| **3. The silent pass** | The gate checked each proposed refund. Zero refunds, so the loop ran zero times, and it passed. |
| **4. The fix** | A delivery-status tool that knows the search window, and a gate that recomputes what the customer is owed and fails anything missing. Result: **5 refunds, $463.50, one held.** |

<p align="center">
  <img src="docs/failure-result.png" alt="Before: refunded $0.00 of $463.50" width="49%">
  <img src="docs/fixed-result.png" alt="After: 5 invoices refunded, $463.50, 1 held" width="49%">
</p>

## How it works

```mermaid
flowchart LR
    E["Customer email<br/>or phone call"] --> M["Claude<br/>reads 3 systems,<br/>proposes refunds"]
    M --> G["Gate (plain Python)<br/>recomputes every line,<br/>applies the delivery rule,<br/>checks nothing is missing"]
    G -->|"rejected, with reasons"| M
    G -->|"passed"| P["Person approves"]
    M -.-> CRM["Salesforce-shaped CRM"]
    M -.-> SAP["SAP-shaped billing"]
    M -.-> UPS["UPS-shaped carrier"]
```

The three systems are local stand-ins that answer in each vendor's published API shape. Grading uses an answer key the agent never sees.

## Run it

Python 3.10+ and `make`. No key, no installs:

```bash
make demo    # replays the failure and the fix, re-checked live (about 2 s)
make test    # 47 tests
make gate    # an empty proposal through the old gate and the new one
```

With an Anthropic key (needs [uv](https://docs.astral.sh/uv/)):

```bash
export ANTHROPIC_API_KEY=...       # or .env, see .env.example
make live                          # fixed agent, Haiku 5.5, ~2 cents
make live-before                   # the version before the fix
make dave MSG="Invoice 90000440 was overcharged and I want it back today"
```

<details>
<summary>The phone version</summary>

Same complaint by phone ([how it is built](voice/README.md)). Speech-to-text hears "Marlow"; the CRM has three near matches. The agent asks one question that tells them apart (*"Spokane Valley or Coeur d'Alene?"*), runs the same investigation, and reports five refunds ready for approval.

Both voices are synthetic: the customer is Google Gemini TTS, the agent is Deepgram Aura. [Listen (1 min 44 s)](voice/sample/call-short.mp3)

<img src="docs/phone-call.png" alt="The agent asks which town, next to the three near-match accounts" width="760">
</details>

## Known gaps

- **Unknown customer still passes.** Give the gate a customer it cannot find and the completeness loop runs zero times again. Two tests mark this as an expected failure ([tests/test_gate.py](tests/test_gate.py)).
- One claim type, one customer message, 3 runs per cell. Approval was automatic in every recorded run.
- The company, the customer and the data are made up. The problem shape comes from a public [Palantir write-up](https://blog.palantir.com/a-better-conversation-palantir-cse-1-8c6fb00ba5be); no connection to Palantir or its customer.

Running an agent against your own billing data? [Open an issue](https://github.com/vali-mohammadi/invoice-overcharge-agent/issues/new).

<details>
<summary>Repo layout</summary>

| Folder | What |
|---|---|
| [`agent/`](agent/) | The agent, the gate, the eval, the demo replay |
| [`company/`](company/) | SAP, Salesforce and UPS stand-ins, seed data, hidden answer keys |
| [`tests/`](tests/) | Stand-in shapes, answer key, gate |
| [`runs/`](runs/) | All run logs and eval summaries |
| [`voice/`](voice/) | Phone line (Pipecat) and a sample call |
| [`world/`](world/) | The miniature replay pages (`make world`) |
</details>

MIT licence. Third-party notices in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
