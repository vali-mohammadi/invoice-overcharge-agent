# Run logs

One JSON-lines file per agent run, written by `agent/run.py`. Each line is one event with `t` (seconds from the start) and `kind`: `start` (system prompt and the customer's message), `model_text`, `tool_call` (tool, path, the first 400 characters of the answer), `proposal`, `gate`, `approval`, `end` (tokens, cost estimate and the grade against the hidden answer key).

- `summary-bare-prompt-rule-gated.json` and `summary-tools.json`: the 36 measured runs (3 scenarios x 3 models x 3, then the fixed scenario x 3 models x 3), with the grade of each. The table in the main README comes from these two files.
- `20261216-04*.jsonl`: the individual logs from that measurement. Runs started in the same second wrote to the same file name, so some logs were overwritten and fewer than 36 files remain. The summaries hold all 36 results. (`run.py` now adds a suffix instead.)
- `20261216-040120-gated-claude-haiku-5-5.jsonl`: the failure told in the README (0 refunds, gate passed). It ran just before the measurement.
- `20261216-040856-tools-claude-haiku-5-5.jsonl`: the fix told in the README (one proposal sent back, then 5 refunds, 463.50 USD).
- `20261216-061813-tools-claude-haiku-5-5.jsonl`: the phone line's misheard name (customer `UNIDENTIFIED`, 0 refunds, gate passed).
- `20261216-062902-tools-claude-haiku-5-5.jsonl`: the investigation behind the sample call in `voice/sample/`.

Approval in every run here was automatic (`"by": "automatic (demo run, no person asked)"`). Nobody approved a refund.
