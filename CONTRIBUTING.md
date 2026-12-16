# Contributing

Issues and pull requests are welcome.

## Before you start

- For anything larger than a small fix, open an issue first so we can agree on the change.
- The demo, tests and gate use the Python standard library only. Keep it that way.

## Run the checks

```bash
make test    # 47 tests, no API key
make demo    # replay of the failure and the fix, no API key
```

`make live` and `make measure` call the Anthropic API and cost money. They are not needed for most changes.

## Changing a result

Numbers in the README come from `runs/summary-*.json`. If a change affects them, rerun `make measure`, commit the new summaries, and update the README from those files.

## Data

All company, customer and invoice data in this repo is made up. Do not add real data.
