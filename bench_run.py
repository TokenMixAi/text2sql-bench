import json, time, re, sqlite3, os
from concurrent.futures import ThreadPoolExecutor
import urllib.request, urllib.error

os.chdir(os.path.dirname(os.path.abspath(__file__)))
KEY = "YOUR_API_KEY_HERE"
URL = "https://api.tokenmix.ai/v1/chat/completions"
MODELS = ["claude-opus-4.8","claude-sonnet-5","gpt-5.5","gemini-3.1-pro",
          "deepseek-v4-pro","kimi-k2.7-code","qwen3.7-plus","glm-5.2",
          "deepseek-v4-flash","grok-4.1-fast-reasoning","gpt-5.4-mini","qwen3.5-flash"]
Q = json.load(open('questions.json'))
DDL, QUESTIONS = Q['ddl'], Q['questions']
PROMPT = """You are given a SQLite database with this schema:

{ddl}

Write a single SQLite query to answer the following question. Return only the SQL query, with no explanation and no markdown fences.

Question: {q}"""

def sse_call(model, prompt, use_temp=True):
    body = {"model": model, "messages":[{"role":"user","content":prompt}], "stream": True,
            "stream_options":{"include_usage":True}}
    if use_temp: body["temperature"] = 0
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
          headers={"Authorization":"Bearer "+KEY, "Content-Type":"application/json"})
    t0=time.time(); first=None; content=[]; usage=None
    r = urllib.request.urlopen(req, timeout=280)
    for raw in r:
        line = raw.decode('utf-8','ignore').strip()
        if not line.startswith('data:'): continue
        payload = line[5:].strip()
        if payload == '[DONE]': break
        try: ch = json.loads(payload)
        except Exception: continue
        if ch.get('usage'): usage = ch['usage']
        for c in ch.get('choices') or []:
            d = c.get('delta') or {}
            if d.get('content'):
                if first is None: first = time.time()-t0
                content.append(d['content'])
    return {"text":"".join(content), "usage":usage, "ttft":first, "total_s":round(time.time()-t0,2)}

def extract_sql(text):
    t = text.strip()
    m = re.search(r"```(?:sql)?\s*(.*?)```", t, re.S|re.I)
    if m: t = m.group(1).strip()
    m2 = re.search(r"(?is)\b(SELECT|WITH)\b", t)
    if m2: t = t[m2.start():]
    t = t.split(';')[0].strip()
    return t

def norm_rows(rows):
    out=[]
    for r in rows:
        t=[]
        for v in r:
            if isinstance(v,(int,float)): t.append(round(float(v),2))
            else: t.append(str(v).strip() if v is not None else '')
        out.append(tuple(t))
    return sorted(out, key=lambda x: [str(i) for i in x])

def grade(sql, expected):
    try:
        con = sqlite3.connect('file:shop.db?mode=ro', uri=True); con.execute("PRAGMA query_only=1")
        rows = con.execute(sql).fetchmany(10000); con.close()
    except Exception as e:
        return False, "sql_error: "+str(e)[:120]
    got = norm_rows(rows)
    exp = [tuple(x) for x in expected]
    exp = norm_rows(exp)
    return (got == exp), None if got==exp else "wrong_result"

def run_one(args):
    model, q = args
    prompt = PROMPT.format(ddl=DDL, q=q['q'])
    rec = {"model":model, "qid":q['id']}
    for attempt in range(2):
        try:
            use_temp = (attempt==0)
            out = sse_call(model, prompt, use_temp)
            rec.update(out); rec['used_temperature'] = use_temp
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode('utf-8','ignore')[:300]
            if attempt==0 and ('temperature' in msg.lower() or e.code==400):
                continue
            rec['error'] = f"http {e.code}: {msg}"; return rec
        except Exception as e:
            rec['error'] = "transport: "+str(e)[:200]
            if attempt==0: continue
            return rec
    if 'text' in rec:
        sql = extract_sql(rec['text'])
        rec['sql'] = sql
        ok, why = grade(sql, next(x['expected'] for x in QUESTIONS if x['id']==q['id']))
        rec['pass'] = ok
        if why: rec['fail_reason'] = why
    return rec

if __name__ == '__main__':
    import sys
    if '--hard' in sys.argv:
        QUESTIONS = [q for q in QUESTIONS if q['id'] >= 'q11']
        OUT = 'results_hard.json'
    else:
        QUESTIONS = [q for q in QUESTIONS if q['id'] < 'q11']
        OUT = 'results.json'
    start_utc = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    tasks = [(m,q) for m in MODELS for q in QUESTIONS]
    print(f"start {start_utc}, {len(tasks)} calls", flush=True)
    results=[]
    with ThreadPoolExecutor(max_workers=6) as ex:
        for i, rec in enumerate(ex.map(run_one, tasks)):
            results.append(rec)
            tag = 'PASS' if rec.get('pass') else ('ERR' if rec.get('error') else 'fail')
            print(f"[{i+1}/120] {rec['model']} {rec['qid']} {tag} {rec.get('total_s','')}s", flush=True)
    end_utc = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    json.dump({"start":start_utc,"end":end_utc,"results":results}, open(OUT,'w'), indent=1)
    print("done", start_utc, "->", end_utc)
