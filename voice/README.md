# The phone line

The same agent and the same gate, answering a phone call. Built with [Pipecat](https://github.com/pipecat-ai/pipecat) 1.18.

**Both voices are synthetic.** Dave is not a real person. His four lines were generated once with Google Gemini text-to-speech (`make_dave.py`, one emotion per line) and are played from `dave/`. The agent's voice is Deepgram Aura. The hold music is generated from scratch by `make_hold.py`.

Listen: [`sample/call.mp3`](sample/call.mp3) (full call, 3 min 07 s) or [`sample/call-short.mp3`](sample/call-short.mp3) (hold cut short, 1 min 44 s). Every turn, tool call and the investigation result, with seconds from the start: [`sample/call.jsonl`](sample/call.jsonl).

## How it works

```mermaid
flowchart TB
    D["Dave, scripted caller<br/>4 pre-made audio lines"] -->|audio| E["Deepgram Flux<br/>speech to text, end of turn"]
    E --> L["Claude Haiku 5.5, low effort<br/>talks, never decides a refund"]
    L --> T["Deepgram Aura<br/>text to speech"]
    T -->|audio| D
    L -->|find_customer| C["customer record stand-in<br/>returns every near match"]
    L -->|start_invoice_check| R["agent/run.py --scenario tools<br/>SAP, CRM, carrier, gate: 40 to 90 s"]
    R -->|hold music while it runs| L
    L -->|read_check_result| L
```

Two speeds. The investigation takes 40 to 90 seconds, too long for a live conversation. So a fast model keeps talking, and the slow investigation runs in the background while hold music plays. The voice model only reports what the gate let through. It says "ready for a person to approve", never "approved".

## The finding only a phone line has

Speech-to-text heard "Marlowe" as "Marlow". In an early version the agent built an email address from what it heard, matched nobody, sent customer `UNIDENTIFIED` into the investigation and proposed zero refunds. The gate passed it ([run log](../runs/20261216-061813-tools-claude-haiku-5-5.jsonl)). The company data really holds a "Marlow Building Company" in another town.

The fix, in order:

1. `find_customer` looks the heard name up loosely and returns every near match: company, town, contacts.
2. The agent asks one question that tells them apart: "Spokane Valley or Coeur d'Alene?"
3. `start_invoice_check` takes a customer number, and code refuses any number that did not come from `find_customer`.
4. The agent does not speak before the lookup returns. Otherwise the caller answers a question that was cut off.

The gate itself still trusts the customer number it is given. That gap has two tests marked as known failures in `tests/test_gate.py`.

## Run a call

Needs `ANTHROPIC_API_KEY` and `DEEPGRAM_API_KEY` in `.env` (Deepgram gives free credit on sign-up). `GEMINI_API_KEY` only to remake Dave's lines.

```
uv venv .venv-voice --python 3.12 && uv pip install --python .venv-voice/bin/python -r voice/requirements.txt
.venv-voice/bin/python voice/bot.py                                   # terminal 1: the agent
.venv-voice/bin/pipecat eval run voice/scenarios/dave.yaml --audio --record-dir voice/calls/harness -v   # terminal 2: Dave
```

Each call writes `voice/calls/<time>/` (git-ignored): `call-stereo.wav` (Dave left, agent right) and `call.jsonl`. `python3 voice/gaps.py voice/calls/<time>` measures how long Dave waits after each line.

Switches: `VOICE_STT=nova` (plain Deepgram Nova with silence detection instead of Flux), `VOICE_EAGER=1` (Flux eager end of turn), `ELEVENLABS_API_KEY` + `ELEVENLABS_VOICE_ID` (another voice; the ElevenLabs free plan has no commercial licence, so do not publish audio made on it).

## Measured

How long Dave waits after each of his three lines (one take per setting, so differences under half a second mean nothing):

| Setting | Wait after each line |
|---|---|
| Deepgram Nova + fixed silence (0.8 s) | 3.3 s, 2.4 s, 6.2 s |
| Deepgram Flux (it decides the end of the turn) | 2.4 s, 2.4 s, 3.0 s |
| Flux + eager end of turn | 2.6 s, 2.0 s, 2.5 s |

Where the wait goes (Pipecat `UserBotLatencyObserver`, seconds from the caller's last sound to the agent's first sound):

| Part | Plain answer | Answer that needs a tool call |
|---|---|---|
| silence before the turn counts | 0.20 | 0.20 |
| Flux finishing the transcript | 0.28 to 0.79 | 0.63 to 0.70 |
| Claude Haiku, first token | 0.55 to 1.15 | 0.49 to 0.79, twice |
| the tool itself | - | 0.15 to 0.85 |
| Deepgram Aura, first audio | 0.31 to 0.34 | 0.30 to 0.34 |
| **total** | **1.5 to 2.7** | **2.8 to 4.1** |

The slow answers are the ones with a tool call, because the model is asked twice. The usual fix is to run the lookup in code on the caller's first sentence and hand the matches to the model, so one model call remains. Not built yet.

## Limits

One scripted caller, three lines. Approval is automatic in these runs; nobody approved anything. Turn detection and latency were measured on one take per setting.
