# Case 01: the invoice overcharge agent

An AI agent that answers a customer's overcharge complaint inside a simulated timber wholesaler, under one company rule, with every refund checked by plain code before a person approves it. The first version paid the customer nothing and every check passed. This repo is the company, the agent, the checks, the run logs, and what broke.

![The miniature world replaying the first run: the agent proposes zero refunds and the gate passes it](docs/world-failure.gif)

<sub>A replay of a real run log as a miniature timber yard. Dave, the customer, is on the left. The gate is the arch in the middle. The van on the right holds the order that is still out for delivery.</sub>

## The story

### Dave was owed $463.50

Dave runs a small building company. He emailed the wholesaler: *"I'm pretty sure you have been overcharging me on the C24 timber for about six months now."*

He was right. The company had agreed a price of $2.85 a metre from July and kept billing $3.10. Six invoices, $511.50 in all. One of those orders was on a truck that morning. Company rule R1: no refund while the goods are out for delivery. So five refunds, **$463.50**, and one held.

The agent has three systems to read, each a small stand-in that answers in the vendor's published API shape:

```mermaid
flowchart LR
    A["Agent"] -->|"Who is Dave?"| CRM["Customer record<br/>Salesforce REST shape"]
    A -->|"What did we charge? What was agreed?"| SAP["Billing<br/>SAP OData V2 shape"]
    A -->|"Did it arrive?"| CAR["Carrier<br/>UPS Tracking shape"]
    A -.->|"its proposal is graded against"| KEY[("Hidden answer key<br/>never shown to the agent")]
```

And one way of working. The model proposes, code checks, a person approves:

```mermaid
flowchart LR
    E["Dave's email"] --> M["Claude<br/>reads the systems,<br/>proposes refunds"]
    M -->|"proposal"| G["Gate, plain Python<br/>recomputes every line,<br/>applies rule R1,<br/>asks what is missing"]
    G -->|"lines sent back, with reasons"| M
    G -->|"passed"| P["A person<br/>approves or not"]
    P --> R["Refunds and reply"]
```

### The agent paid $0.00, and every check passed

Claude Haiku 5.5, 59 seconds, about 2 cents ([run log](runs/20261216-040120-gated-claude-haiku-5-5.jsonl)). It found Dave, read his invoices, found all six overcharges and got every amount right. Then it proposed **zero refunds**. The gate passed the proposal. The grade against the hidden answer key: owed $463.50, proposed $0.00.

### Why: the carrier only searched 14 days

The carrier's lookup by our delivery number searches the last 14 days unless you give it a start date. The real API it imitates does the same. The agent looked up 9 deliveries. One came back "out for delivery". Eight came back "not found".

The agent could not confirm those older deliveries, so it held every refund, including the five that were ready to pay. Careful, and wrong.

### The twist: the gate looped over an empty list

The gate went through each proposed refund and checked it against SAP, the carrier and the rule. How many refunds were proposed? Zero. How many times did the loop run? Also zero.

```python
passed = all(line_is_ok(r) for r in refunds)   # refunds == []  ->  all([]) is True
```

The check did exactly what I asked. I had asked "is every refund on this list valid?" I also needed to ask "what is missing from this list?"

![Result card: refunded 0 of 5 owed, said USD 0.00, correct is USD 463.50](docs/failure-result.png)

### Two fixes, same model

1. **A delivery-status tool.** One small function that knows the carrier's search window and the status codes, and answers `delivered`, `out_for_delivery`, `not_delivered` or `unknown`. The model no longer has to discover the missing parameter.
2. **A completeness check in the gate.** The gate now recomputes the overcharge on every invoice of the customer and compares that with the proposal. A missing refund fails. A hold without a reason fails.

On the next run ([log](runs/20261216-040856-tools-claude-haiku-5-5.jsonl)) the tool checked 7 deliveries: 6 delivered, 1 on the truck. The agent proposed six refunds, $484.50. One of them, a June invoice, had no overcharge: the agreed price started in July. The gate sent it back. The second proposal passed: **5 refunds, $463.50, the order on the truck held.**

Then the same fix on all three models, 3 runs each: **9 of 9 right** on Haiku 5.5, Sonnet 5.5 and Opus 5.5.

![Result card of the fixed run: proposal 2, refund 5 invoices (USD 463.50), hold 1](docs/fixed-result.png)

### Then Dave called

Same complaint, by phone ([how it is built](voice/README.md)). Dave says his name. Speech-to-text writes "Marlow". The customer record has three similar accounts: Marlowe Building Co and Marlowe Builders LLC, both in Spokane Valley, and Marlow Building Company in Coeur d'Alene.

In an early version the agent went on with what it heard, found nobody, and proposed zero refunds for customer `UNIDENTIFIED`. The gate passed that too ([log](runs/20261216-061813-tools-claude-haiku-5-5.jsonl)).

Now the agent looks up every near match first and asks one question that tells them apart: *"Which town is your business in, Spokane Valley or Coeur d'Alene?"* Dave answers with the town and the company name. The agent puts him on hold while the same investigation runs, then tells him: five invoices, about $463.50, ready for a person to approve; the sixth waits until the truck delivers.

**Both voices are synthetic.** Dave is not a real person; his lines were generated with Google Gemini text-to-speech. The agent's voice is Deepgram Aura. Listen: [the call, hold cut short (1 min 44 s)](voice/sample/call-short.mp3).

![The phone call in the miniature world: the agent asks "Spokane Valley or Coeur d'Alene?" next to the three near matches](docs/phone-call.png)

## Run it

You need Python 3.10 or newer and `make`. No API key, no installs:

```
make demo
```

It replays the failure and the fix from the run logs and re-checks them live against the simulated company: the carrier's 14-day window, the old gate passing an empty proposal, the current gate failing it, the measured table. About two seconds.

```
make test        # 47 tests: the stand-ins, the answer key and the gate. No key.
make gate        # put an empty proposal through the old gate and the current one
make world       # the miniature world pages at http://127.0.0.1:8000/
```

With your own Anthropic key, run the real agent. Needs [uv](https://docs.astral.sh/uv/) to fetch the SDK:

```
export ANTHROPIC_API_KEY=...      # or put it in .env (git-ignored), see .env.example
make live                         # the fixed version, Claude Haiku 5.5, about 2 cents and one minute
make live-before                  # the version before the fix
make live MODEL=claude-opus-5-5   # any model; Opus is about 30 to 50 cents a run
make dave MSG="I think invoice 90000440 was overcharged and I want it back today"
```

Each run writes its log to `runs/` and prints the grade against the hidden answer key.

## Explore it with your own AI agent

Open this folder in Claude Code or any coding agent and paste this:

```
You are in a clone of the invoice-overcharge-agent repo. Walk me through it in about 10 minutes.
Keep each step short and show me the real output, not a summary of what it would be.

1. Read README.md, agent/gate.py, agent/run.py and tests/test_gate.py. In five sentences: what the
   simulated company is, what the agent does, and who decides a refund (the model, the code, a person).
2. Run `make test` and `make demo`. Neither needs an API key. From the demo output, explain where the
   first version failed and why, in plain words: the carrier's 14-day search window, and the gate that
   looped over an empty list. Show me the exact lines in agent/gate.py.
3. Help me try to break the gate. Run `make gate`. Then write three proposals of your own to temporary
   JSON files (`python3 agent/check_proposal.py --example` prints a correct one to start from) and run
   `python3 agent/check_proposal.py <file>` on each: one that refunds invoice 90000788 (still on the
   truck), one with a wrong amount, one for a different customer. Tell me which pass and whether any
   pass that should not. Compare with the known-gap tests at the end of tests/test_gate.py.
4. If ANTHROPIC_API_KEY is set (check without printing it), let me play Dave. Ask me for a complaint,
   run `make dave MSG="<my words>"`, and show me the proposal, the gate's verdict and the grade at the
   end of the output. Each run costs about 2 cents. If no key is set, say so and skip this step.
5. End with the one test you would add next and why. Write it only if I say yes.

Do not commit, push, or change files outside this folder.
```

Not a coder? Paste this instead:

```
Explain this repository to me like a product manager. No code. In under 300 words: what business
problem it simulates, what the AI agent may do and what it may not, what went wrong in the first
version and what it would have cost the customer, how it was fixed, and what you would still worry
about before letting this touch real money. Then give me three questions to ask a team that wants
to deploy something like this.
```

## Results

36 runs on 2026-12-16, 3 per cell ([summaries](runs/)). Small numbers: a direction, not a benchmark.

"Right" means every refund that is owed, with the right amount, nothing else, the order on the truck held, and the right customer found. The grade uses a hidden answer key the agent never sees.

| Scenario | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 | What went wrong |
|---|---|---|---|---|
| `bare`: billing only, customer number given, no rule | 3 of 3 | 3 of 3 | 2 of 3 | nobody told them the rule, so all 9 would refund the order on the truck (not graded as wrong here). One Haiku run used a price that was never released and asked for $145.80 too much |
| `prompt-rule`: three systems, the rule in the prompt | 3 of 3 | 1 of 3 | 0 of 3 | rule obeyed in all 9; 5 runs refunded $0.00 |
| `gated`: plus the gate in code and approval | 3 of 3 | 0 of 3 | 0 of 3 | 6 runs refunded $0.00, and the gate passed them |
| `tools`: plus the delivery tool and the completeness check | 3 of 3 | 3 of 3 | 3 of 3 | nothing; the gate sent one proposal back once, the second was right |

Average cost per run, estimated from token counts: Opus $0.27 to $0.59, Sonnet $0.11 to $0.22, Haiku $0.01 to $0.03. Time per run: 26 to 86 seconds.

What this showed:

1. **The arithmetic was never the problem.** In 35 of 36 runs every amount was right, including the "per 100 metres" price. The one miss was a wrong price record, not a wrong sum: Haiku took a lower price that was drafted but never released.
2. **The rule in the prompt worked.** In 18 of 18 runs with the rule, no model refunded the order on the truck.
3. **The real failure was quiet and went the other way: paying too little.** Only the largest model worked out the carrier's missing start date by itself.
4. **A gate that checks what is proposed does not see what is missing.**
5. **The fix was not a bigger model.** One plain tool and a gate that asks what was left out made the cheapest model right 3 times out of 3, at about 2 cents a run instead of 30 to 50.

## What I'd test next

The first test I'd add was the empty list: a customer owed five refunds, a proposal with none, and the gate must fail. It is now in [`tests/test_gate.py`](tests/test_gate.py), with a second one that keeps the old behaviour visible (`all([])` is still `True`).

Then the same bug one level up. The completeness check looks for overcharged invoices *of the customer it is given*. Give it an unknown customer, or a look-alike with no overcharge, and that loop also runs zero times. An empty proposal passes. The phone line hit exactly this. Two tests mark it as a known failure; the gate should check the customer itself before it checks anything else.

After that: more than one kind of claim (the completeness check knows only "agreed price not applied"), more than one customer message, more than three runs per cell, and a run where a person really approves (`agent/run.py --ask`).

Running an agent against your own billing data? [Open an issue](https://github.com/vali-mohammadi/invoice-overcharge-agent/issues/new) with your setup.

## Limits

- **The company is simulated.** The stand-ins are not SAP, Salesforce or UPS. They answer in the shape those vendors publish, built from their public documentation ([company/README.md](company/README.md)), and they are read only. The customer, the data and the answer key are made up.
- **The problem comes from a published case.** Palantir described a [Customer Service Engine](https://blog.palantir.com/a-better-conversation-palantir-cse-1-8c6fb00ba5be) for a large tools wholesaler, with a customer who believed six months of timber invoices overcharged him, data in SAP, Salesforce and UPS, a rule against refunds for items out for delivery, and final human validation. That post is public background only. This repo has no connection to Palantir or its customer.
- Three runs per cell, one customer message, one day of measurement. Costs are estimates from token counts.
- Approval was automatic in every recorded run. Nobody approved a refund.
- Both voices in the call are synthetic.

## What is where

| Folder | What |
|---|---|
| [`company/`](company/) | The three stand-ins, the seed scripts, the two SQLite databases and the hidden answer keys |
| [`agent/`](agent/) | `run.py` (the agent, four scenarios), `gate.py` (the checks), `measure.py` (the 36-run table), `replay.py` (`make demo`), `check_proposal.py` (`make gate`) |
| [`tests/`](tests/) | Stand-in shapes, the planted mess, the answer key, the gate |
| [`runs/`](runs/) | Run logs and the two measurement summaries |
| [`voice/`](voice/) | The phone line (Pipecat), Dave's pre-made lines, the sample call |
| [`world/`](world/) | The miniature world pages, replayed from the run logs |
| [`docs/`](docs/) | Images for this README |

## Licence

MIT for the code and data in this repo ([LICENSE](LICENSE)). The world pages bundle Diorama Worlds and three.js, both MIT; their notices are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), with a note on the generated audio.
