# Invoice overcharge agent. Everything except `live`, `live-before`, `dave` and `measure` runs offline with Python 3.10+ only.
PY    ?= python3
MODEL ?= claude-haiku-5-5
LIVE  = uv run --quiet --extra live python

.PHONY: demo test gate live live-before dave measure world help
help:          ## list the commands
	@grep -E '^[a-z-]+:.*##' Makefile | sed 's/:.*##/\t/'

demo:          ## no key: replay the failure and the fix, re-checked live against the simulated company
	@$(PY) agent/replay.py

test:          ## no key: stand-ins, answer key and gate (including the empty-proposal test)
	@$(PY) -m unittest discover -s tests

gate:          ## no key: put an empty proposal through the old and the current gate
	@$(PY) agent/check_proposal.py --empty

live:          ## real agent, fixed version (needs ANTHROPIC_API_KEY and uv; about 0.02 USD on Haiku)
	@$(LIVE) agent/run.py --scenario tools --model $(MODEL)

live-before:   ## real agent, version before the fix (raw carrier API, gate without the completeness check)
	@$(LIVE) agent/run.py --scenario gated --model $(MODEL)

dave:          ## play Dave: make dave MSG="your complaint"  (sent as an email from Dave's address)
	@test -n "$(MSG)" || { echo 'Usage: make dave MSG="I think invoice 90000440 was overcharged"'; exit 1; }
	@$(LIVE) agent/run.py --scenario tools --model $(MODEL) --channel email --body "$(MSG)"

measure:       ## every scenario x 3 models x 3 runs (36 runs, about 7.50 USD)
	@$(LIVE) agent/measure.py 3

world:         ## the miniature world pages at http://127.0.0.1:8000/
	@echo "Open http://127.0.0.1:8000/  (Ctrl+C to stop)"; $(PY) -m http.server 8000 --bind 127.0.0.1 --directory world
