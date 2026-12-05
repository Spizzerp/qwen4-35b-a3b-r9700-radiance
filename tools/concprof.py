#!/usr/bin/env python3
"""Total decode speed of a radiance server with 1, 2 and 4 conversations at once, with the server's own counters.
usage: concprof.py URL LABEL [--levels 1,2,4] [--max-tokens 600] [--out FILE]
Each level: every conversation writes the eight code prompts of stepprof.py in its own order (thinking off,
temperature 0); total = completion tokens of all / wall time from the first request to the last answer.
Also ms a decode step and tokens a step from /metrics over the level."""
import json, os, sys, threading, time, urllib.request
here = os.path.dirname(os.path.abspath(__file__))
url, label = sys.argv[1].rstrip("/"), sys.argv[2]
opt = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
levels = [int(x) for x in opt("--levels", "1,2,4").split(",")]; max_tokens = int(opt("--max-tokens", "600"))
out = opt("--out", os.path.join(here, "results", "conc.jsonl"))
src = open(os.path.join(here, "stepprof.py")).read()
PANEL = eval(src[src.index("PANEL = [") + 8: src.index("]\n", src.index("PANEL = [")) + 1])


def metrics():
    m = {}
    for line in urllib.request.urlopen(url + "/metrics", timeout=10).read().decode().splitlines():
        if line.startswith("#"): continue
        k, _, v = line.rpartition(" ")
        if "position=" in k: continue
        try: m[k.split("{")[0].split(":")[-1]] = float(v)
        except ValueError: pass
    return m


def one(prompt):
    b = {"model": "qwen4", "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens, "temperature": 0,
         "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=900).read())["usage"]["completion_tokens"]


one(PANEL[0])
for n in levels:
    toks = [0] * n
    def work(i):
        for j in range(len(PANEL)): toks[i] += one(PANEL[(j + 3 * i) % len(PANEL)])
    m0 = metrics(); t0 = time.time()
    th = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    [t.start() for t in th]; [t.join() for t in th]
    wall = time.time() - t0; m1 = metrics(); d = lambda k: m1.get(k, 0) - m0.get(k, 0)
    steps = d("engine_steps_decode_total"); secs = d("engine_step_seconds_decode_total")
    r = {"label": label, "conc": n, "t": time.strftime("%H:%M:%S"), "total_tok_s": round(sum(toks) / wall, 1),
         "tokens": sum(toks), "wall_s": round(wall, 1), "ms_per_step": round(1000 * secs / steps, 3) if steps else None,
         "tok_per_step": round(d("decode_tokens_total") / steps, 3) if steps else None}
    os.makedirs(os.path.dirname(out), exist_ok=True); print(json.dumps(r)); open(out, "a").write(json.dumps(r) + "\n")
