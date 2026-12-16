# The miniature world

Three small pages that replay real runs as a miniature timber yard. Every step, count and caption comes from a run log; nothing is hand-timed.

| Page | What it replays |
|---|---|
| `scenario-1.html` | The failure: [runs/20261216-040120-gated-claude-haiku-5-5.jsonl](../runs/20261216-040120-gated-claude-haiku-5-5.jsonl). Zero refunds, gate passed. |
| `scenario-2.html` | The fix, same model: [runs/20261216-040856-tools-claude-haiku-5-5.jsonl](../runs/20261216-040856-tools-claude-haiku-5-5.jsonl). One proposal sent back, then 5 refunds. |
| `scenario-3.html` | The phone call, with sound (`call-short.mp3`, the same as `voice/sample/call-short.mp3`). The picture follows the audio clock. |
| `index.html` | All three on one page. |

Each scenario page is one offline HTML file. Open it in a browser, or run `make world` and go to http://127.0.0.1:8000/ (the phone call page needs the local server in some browsers, for the audio). Click a numbered part to see what it is and what it may do.

## How they were made

The pages were built with the [Diorama Worlds](https://github.com/educlopez/diorama) kit (MIT, commit `be15bd8`), which bundles [three.js](https://threejs.org) (MIT). Both licence notices are in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md) and inside each built page.

The source is here for reading: `scene.js` (the world and its timing), `layer.js` (caption, step bar, chips, cards), `call.js` (the audio clock for the call), `story-*.js` (the steps, written from the run logs), `scenario-*.js` (one entry per page). To rebuild a page, get the kit at that commit, run `npm ci` in `skills/diorama-worlds`, then:

```
node <kit>/skills/diorama-worlds/scripts/build-world.mjs world/scenario-1.js world/scenario-1.html
```

The scripts that wrote `story-*.js` from the logs are not part of this repo.
