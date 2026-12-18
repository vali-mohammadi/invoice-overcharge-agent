<h1 align="center">Invoice Overcharge Agent</h1>

<p align="center">
  <b>An AI agent that refunds an overcharged customer across SAP, Salesforce and UPS.<br>
  Code checks every refund. A person approves it.</b><br>
  <sub>The first version refunded $0.00 of the $463.50 owed, and every guardrail passed. Only an AI agent eval against an answer key caught the silent failure. This repo shows why and how it was fixed.</sub><br><br>
  <a href="https://www.youtube.com/watch?v=BMrzdBiciMw"><b>▶ Watch the 2-minute walkthrough on YouTube</b></a>
</p>

<p align="center">
  <!-- TODO: restore the CI badge once GitHub Actions billing is fixed and the first run is green:
  <a href="https://github.com/vali-mohammadi/invoice-overcharge-agent/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/vali-mohammadi/invoice-overcharge-agent/actions/workflows/ci.yml/badge.svg"></a>
  -->
  <a href="https://www.youtube.com/watch?v=BMrzdBiciMw"><img alt="Watch on YouTube" src="https://img.shields.io/badge/YouTube-watch%20the%20case-FF0000?logo=youtube&logoColor=white"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="Claude Opus, Sonnet and Haiku 5.5" src="https://img.shields.io/badge/Claude-Opus%20%C2%B7%20Sonnet%20%C2%B7%20Haiku%205.5-D97757?logo=anthropic&logoColor=white">
</p>

<p align="center">
  <img src="docs/world-failure.gif" alt="Replay of the first run: the agent proposes zero refunds and the gate passes it" width="760">
</p>

## Try it with your coding agent

Clone the repo, open it in Claude Code or any coding agent, and paste:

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
<summary>A prompt for product managers</summary>

```text
Explain this repository to me like a product manager, no code, under 300 words: the business problem,
what the AI agent may and may not do, what went wrong first and what it would have cost the customer,
how it was fixed, and what you would still worry about before this touches real money.
End with three questions to ask a team that wants to deploy something like this.
```
</details>

## Results

Runs graded correct, out of 3 per cell:

| Setup | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 |
|---|:-:|:-:|:-:|
| No delivery rule (baseline) | 3/3 | 3/3 | 2/3 |
| Delivery rule in the prompt | 3/3 | 1/3 | 0/3 |
| + code gate and approval | 3/3 | 0/3 | 0/3 |
| **+ delivery tool and completeness check** | **3/3** | **3/3** | **3/3** |

- **The fix was a tool and a check, not a bigger model.** With them, Haiku was right in 3 of 3 runs at about 2 cents a run. Opus cost about 33 cents a run.
- **The failure was silent.** Every wrong run with the gate refunded $0.00, and the gate approved it.
- **A check on what was proposed cannot see what is missing.** In Python, `all([])` is `True`.

<sub>36 runs, graded against an answer key the agent never sees. The baseline has no delivery rule, so it is graded on all six overcharges ($511.50). Three runs per cell show a direction; they are not a benchmark. Logs and summaries: [runs/](runs/).</sub>

## What happened

| Step | |
|---|---|
| **1. The claim** | A builder was overcharged on six timber invoices. One order was still on a truck, and company rule says no refund until delivery. Correct answer: **5 refunds, $463.50**. |
| **2. The failure** | The agent found every overcharge, then proposed **$0.00**. The carrier API searches only the last 14 days by default. Older deliveries came back "not found", so the agent held everything. |
| **3. The silent pass** | The gate checked each proposed refund. There were none, so the loop ran zero times and the gate passed. |
| **4. The fix** | A delivery-status tool that handles the search window, and a gate that recomputes what the customer is owed and rejects any proposal that leaves something out. Result: **5 refunds, $463.50, one order held.** |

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

The three systems are local stand-ins. Each answers in the shape of the vendor's published API ([details](company/README.md)). The model proposes; plain Python decides whether the proposal may reach a person.

## Run it

Needs Python 3.10+ and `make`. No API key and no installs:

```bash
make demo    # replay the failure and the fix, re-checked against the simulated company
make test    # 47 tests (2 are expected failures, see Known gaps)
make gate    # put an empty proposal through the old gate and the new one
```

The real agent needs an Anthropic API key and [uv](https://docs.astral.sh/uv/). uv installs the `live` extra from `pyproject.toml`:

```bash
export ANTHROPIC_API_KEY=...       # or put it in .env, see .env.example
make live                          # fixed agent on Haiku 5.5, about 2 cents
make live-before                   # the version before the fix
make dave MSG="Invoice 90000440 was overcharged and I want it back today"
make measure                       # the full eval: 36 runs, about 7.50 USD
```

<details>
<summary>The phone version</summary>

The same complaint arrives by phone ([how it is built](voice/README.md)). Speech-to-text hears "Marlow", and the CRM has three near matches. The agent asks one question that tells them apart (*"Spokane Valley or Coeur d'Alene?"*), runs the same investigation, and reports five refunds ready for approval.

Both voices are synthetic: Google Gemini TTS plays the customer, Deepgram Aura plays the agent. [Listen (1 min 44 s)](voice/sample/call-short.mp3)

<img src="docs/phone-call.png" alt="The agent asks which town, next to the three near-match accounts" width="760">
</details>

## Known gaps

- **An unknown customer still passes.** If the gate cannot find the customer, the completeness loop runs zero times again. Two tests mark this as an expected failure ([tests/test_gate.py](tests/test_gate.py)).
- One claim type, one customer message, 3 runs per cell.
- Approval was automatic in every recorded run. No person approved a refund.
- The company, customer and data are made up. The problem shape comes from a public [Palantir write-up](https://blog.palantir.com/a-better-conversation-palantir-cse-1-8c6fb00ba5be). There is no connection to Palantir or its customer.

Running an agent against your own billing data? [Open an issue](https://github.com/vali-mohammadi/invoice-overcharge-agent/issues/new/choose).

<details>
<summary>Repo layout</summary>

| Folder | Contents |
|---|---|
| [`agent/`](agent/) | The agent, the gate, the eval and the demo replay |
| [`company/`](company/) | SAP, Salesforce and UPS stand-ins, seed data, hidden answer keys |
| [`tests/`](tests/) | Tests for the stand-ins, the answer key and the gate |
| [`runs/`](runs/) | Every run log and the eval summaries |
| [`voice/`](voice/) | Phone line (Pipecat) and a sample call |
| [`world/`](world/) | The miniature replay pages (`make world`) |
</details>

## Follow Agent Deployed

Agent Deployed simulates one piece of a real company, then solves its problem with AI agents. This repo is one of those cases.

<p>
  <a href="https://www.youtube.com/@AgentDeployed"><img alt="YouTube" src="https://img.shields.io/badge/YouTube-Agent%20Deployed-FF0000?logo=youtube&logoColor=white"></a>
  <a href="https://www.instagram.com/agentdeployed/"><img alt="Instagram" src="https://img.shields.io/badge/Instagram-Agent%20Deployed-E4405F?logo=instagram&logoColor=white"></a>
  <a href="#"><!-- TODO link --><img alt="TikTok" src="https://img.shields.io/badge/TikTok-Agent%20Deployed-000000?logo=tiktok&logoColor=white"></a>
  <a href="https://www.linkedin.com/in/vali-mohammadi/"><img alt="LinkedIn" src="https://img.shields.io/badge/LinkedIn-Vali%20Mohammadi-0A66C2?logo=data:image/svg%2bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCI%2BPHBhdGggZmlsbD0id2hpdGUiIGQ9Ik0yMC40NDcgMjAuNDUyaC0zLjU1NHYtNS41NjljMC0xLjMyOC0uMDI3LTMuMDM3LTEuODUyLTMuMDM3LTEuODUzIDAtMi4xMzYgMS40NDUtMi4xMzYgMi45Mzl2NS42NjdIOS4zNTFWOWgzLjQxNHYxLjU2MWguMDQ2Yy40NzctLjkgMS42MzctMS44NSAzLjM3LTEuODUgMy42MDEgMCA0LjI2NyAyLjM3IDQuMjY3IDUuNDU1djYuMjg2ek01LjMzNyA3LjQzM2MtMS4xNDQgMC0yLjA2My0uOTI2LTIuMDYzLTIuMDY1IDAtMS4xMzguOTItMi4wNjMgMi4wNjMtMi4wNjMgMS4xNCAwIDIuMDY0LjkyNSAyLjA2NCAyLjA2MyAwIDEuMTM5LS45MjUgMi4wNjUtMi4wNjQgMi4wNjV6bTEuNzgyIDEzLjAxOUgzLjU1NVY5aDMuNTY0djExLjQ1MnpNMjIuMjI1IDBIMS43NzFDLjc5MiAwIDAgLjc3NCAwIDEuNzI5djIwLjU0MkMwIDIzLjIyNy43OTIgMjQgMS43NzEgMjRoMjAuNDUxQzIzLjIgMjQgMjQgMjMuMjI3IDI0IDIyLjI3MVYxLjcyOUMyNCAuNzc0IDIzLjIgMCAyMi4yMjIgMGguMDAzeiIvPjwvc3ZnPg%3D%3D"></a>
</p>

## Licence

MIT. See [LICENSE](LICENSE). Third-party notices are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). To cite this work, use [CITATION.cff](CITATION.cff).
