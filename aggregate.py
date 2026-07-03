import json, statistics, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open('results.json'))
rows = d['results']
models = []
for m in sorted(set(r['model'] for r in rows)):
    rs = [r for r in rows if r['model']==m]
    passed = sum(1 for r in rs if r.get('pass'))
    errs = sum(1 for r in rs if r.get('error'))
    pt = sum((r.get('usage') or {}).get('prompt_tokens',0) for r in rs)
    ct = sum((r.get('usage') or {}).get('completion_tokens',0) for r in rs)
    rt = sum(((r.get('usage') or {}).get('completion_tokens_details') or {}).get('reasoning_tokens',0) for r in rs)
    lat = [r['total_s'] for r in rs if r.get('total_s')]
    ttft = [r['ttft'] for r in rs if r.get('ttft')]
    models.append(dict(model=m, passed=passed, errors=errs, prompt_tokens=pt, completion_tokens=ct,
        reasoning_tokens=rt, median_s=round(statistics.median(lat),1) if lat else None,
        median_ttft=round(statistics.median(ttft),2) if ttft else None))
models.sort(key=lambda x:(-x['passed'], x['completion_tokens']))
print(f"{'model':28} {'pass':>5} {'err':>3} {'ptok':>6} {'ctok':>7} {'rtok':>7} {'med_s':>6} {'ttft':>5}")
for m in models:
    print(f"{m['model']:28} {m['passed']:>4}/10 {m['errors']:>3} {m['prompt_tokens']:>6} {m['completion_tokens']:>7} {m['reasoning_tokens']:>7} {m['median_s']:>6} {m['median_ttft']:>5}")
print("\nwindow:", d['start'], "->", d['end'])
fails = [(r['model'],r['qid'],r.get('fail_reason') or r.get('error','')[:60]) for r in rows if not r.get('pass')]
print(f"\n{len(fails)} failures:")
for f in fails: print(" ", *f)
