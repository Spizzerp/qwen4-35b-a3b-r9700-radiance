#!/usr/bin/env python3
"""Decode speed behind a long code context (about 29K tokens of Python source, cached after the first request):
eight new-code tasks (stepprof's panel) and six tasks that rework code from the context.
usage: longctx.py URL LABEL [--chars 120000] [--max-tokens 600] [--out FILE]
Per task: completion tokens / (end - first streamed piece), temperature 0, thinking off. Prints both medians."""
import glob, json, os, statistics, sys, time, urllib.request
here = os.path.dirname(os.path.abspath(__file__))
url, label = sys.argv[1].rstrip("/"), sys.argv[2]
opt = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
chars = int(opt("--chars", "120000")); max_tokens = int(opt("--max-tokens", "600")); out = opt("--out", os.path.join(here, "results", "longctx.jsonl"))
files = ["textwrap.py", "bisect.py", "heapq.py", "shlex.py", "fnmatch.py", "glob.py", "queue.py", "sched.py", "string.py", "csv.py", "copy.py", "reprlib.py"]
lib = os.path.dirname(os.__file__)
src = "".join(f"\n# file: {f}\n" + open(os.path.join(lib, f), errors="replace").read() for f in files if os.path.exists(os.path.join(lib, f)))[:chars]
s2 = open(os.path.join(here, "stepprof.py")).read()
PANEL = eval(s2[s2.index("PANEL = [") + 8: s2.index("]\n", s2.index("PANEL = [")) + 1])
REWORK = [
    "Rewrite the whole of textwrap.py's TextWrapper class from the code above with type hints on every method. Change nothing else. Code only.",
    "Print bisect.py from the code above again in full, renaming the parameter `lo` to `start` and `hi` to `stop` everywhere. Code only.",
    "Print heapq.py's pure-Python functions heappush, heappop, heapreplace, heappushpop and heapify from the code above again, each with one added debug log line at its start. Code only.",
    "Rewrite shlex.py's split, join and quote functions and the shlex class __init__ from the code above so that every string literal uses double quotes. Code only.",
    "Print fnmatch.py from the code above again in full with a short comment above every function. Code only.",
    "Print sched.py from the code above again in full, renaming the class `scheduler` to `Scheduler`. Code only.",
]


def one(task):
    b = {"model": "qwen4", "messages": [{"role": "user", "content": "Here is a code base.\n" + src + "\n\n" + task}],
         "max_tokens": max_tokens, "temperature": 0, "stream": True, "stream_options": {"include_usage": True},
         "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
    t0 = time.time(); first = None; usage = None
    for line in urllib.request.urlopen(req, timeout=900):
        if not line.startswith(b"data: ") or b"[DONE]" in line: continue
        d = json.loads(line[6:])
        if d.get("usage"): usage = d["usage"]
        if d.get("choices") and d["choices"][0]["delta"].get("content") and first is None: first = time.time()
    return usage["completion_tokens"] / (time.time() - first), first - t0, usage


def metrics():
    m = {}
    for line in urllib.request.urlopen(url + "/metrics", timeout=10).read().decode().splitlines():
        if line.startswith("#") or "position=" in line: continue
        k, _, v = line.rpartition(" ")
        try: m[k.split("{")[0].split(":")[-1]] = float(v)
        except ValueError: pass
    return m


def steps(m0, m1):
    d = lambda k: m1.get(k, 0) - m0.get(k, 0)
    n = d("engine_steps_decode_total")
    return (round(1000 * d("engine_step_seconds_decode_total") / n, 3), round(d("decode_tokens_total") / n, 3)) if n else (None, None)


_, _, u = one(PANEL[0])   # fills the cache
m0 = metrics(); new = [one(p) for p in PANEL]; m1 = metrics(); rew = [one(p) for p in REWORK]; m2 = metrics()
r = {"label": label, "t": time.strftime("%H:%M:%S"), "prompt_tokens": u["prompt_tokens"],
     "new_code_median": round(statistics.median(x[0] for x in new), 1), "new_code": [round(x[0], 1) for x in new],
     "rework_median": round(statistics.median(x[0] for x in rew), 1), "rework": [round(x[0], 1) for x in rew],
     "ttft_median": round(statistics.median(x[1] for x in new + rew), 3),
     "new_code_mean": round(statistics.mean(x[0] for x in new), 1), "rework_mean": round(statistics.mean(x[0] for x in rew), 1),
     "new_ms_tok_per_step": steps(m0, m1), "rework_ms_tok_per_step": steps(m1, m2)}
os.makedirs(os.path.dirname(out), exist_ok=True); print(json.dumps(r)); open(out, "a").write(json.dumps(r) + "\n")
