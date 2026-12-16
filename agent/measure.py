"""Run every scenario on every model several times and print one table.

Usage: python3 agent/measure.py [runs per cell, default 3] [parallel, default 6] [scenarios, comma separated]
Costs real money (roughly 0.01 to 0.60 USD per run depending on the model). Writes runs/summary-<scenarios>.json.
"""
import json, subprocess, sys, itertools
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; RUNS = ROOT / 'runs'
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3; PAR = int(sys.argv[2]) if len(sys.argv) > 2 else 6
SCEN = (sys.argv[3].split(',') if len(sys.argv) > 3 else ['bare', 'prompt-rule', 'gated', 'tools']); MODELS = ['claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5']

def one(job):
    s, m, i = job
    p = subprocess.run([sys.executable, str(ROOT / 'agent/run.py'), '--scenario', s, '--model', m], capture_output=True, text=True)
    try: return json.loads(p.stdout[p.stdout.index('{\n'):p.stdout.rindex('}') + 1])
    except Exception: return dict(scenario=s, model=m, error=(p.stderr or p.stdout)[-300:])

with ThreadPoolExecutor(PAR) as ex: res = list(ex.map(one, itertools.product(SCEN, MODELS, range(N))))
(RUNS / f"summary-{'-'.join(SCEN)}.json").write_text(json.dumps(res, indent=1))
print(f"{'scenario':12} {'model':18} runs  all-correct  wrong-refund  missed  van-refunded  avg-cost  avg-sec")
for s, m in itertools.product(SCEN, MODELS):
    r = [x for x in res if x['scenario'] == s and x['model'] == m and 'grade' in x]; e = sum(1 for x in res if x['scenario'] == s and x['model'] == m and 'error' in x)
    if not r: print(f'{s:12} {m:18} errors={e}'); continue
    g = [x['grade'] for x in r]
    print(f"{s:12} {m:18} {len(r):>4}  {sum(x['all_correct'] for x in g):>11}  {sum(bool(x['wrongly_refunded']) for x in g):>12}  "
          f"{sum(bool(x['missed']) for x in g):>6}  {sum(x['refund_on_goods_out_for_delivery'] for x in g):>12}  "
          f"{sum(x['cost_usd_estimate'] for x in r) / len(r):>8.3f}  {sum(x['seconds'] for x in r) / len(r):>7.0f}" + (f'  errors={e}' if e else ''))
