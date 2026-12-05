#!/usr/bin/env python3
"""Decode speed of a radiance server split into its factors with the server's own counters (/metrics):
tokens a decode step, and milliseconds a decode step. Fixed panel of eight code prompts, thinking off, temperature 0.
usage: stepprof.py URL LABEL [--model qwen4] [--max-tokens 600] [--reps 1] [--out ledger.jsonl]
Per prompt: completion tokens (usage) / (end - first streamed piece). Prints the median over prompts x reps."""
import json, os, re, statistics, sys, time, urllib.request

url, label = sys.argv[1], sys.argv[2]
opt = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
model = opt("--model", "qwen4"); max_tokens = int(opt("--max-tokens", "600")); reps = int(opt("--reps", "1"))
# --sampled SEED: no temperature sent (server defaults: temperature 1.0, top_k 20, top_p 0.95), fixed seed
SAMPLING = {"seed": int(opt("--sampled", "0"))} if "--sampled" in sys.argv else {"temperature": 0}
out = opt("--out", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ledger.jsonl"))
PANEL = [
    "Write a complete Python module implementing an LRU cache class with get, put, delete, a max size, and time-based expiry. Code only.",
    "Write a Python command-line script using argparse that reads a list of UCI chess moves from a file, replays them on a board class, and prints the FEN after each move. Code only.",
    "Write a TypeScript module exporting a typed event emitter class with on, off, once and emit, plus a small usage example. Code only.",
    "Write a Rust function that parses a CSV line with quoted fields and escaped quotes into a Vec<String>, with unit tests. Code only.",
    "Write pytest tests (at least ten test functions) for a Stack class with push, pop, peek, is_empty and size. Code only.",
    "Write a Go HTTP server with three JSON endpoints (list, create, delete) for an in-memory todo list, with a mutex. Code only.",
    "Write a Python class implementing a trie with insert, search, starts_with and delete, and a method listing all words with a prefix. Code only.",
    "Write a bash script that rotates log files in a directory: gzip files older than one day, delete archives older than 14 days, with a dry-run flag. Code only.",
]


def metrics():
    m = {}
    for line in urllib.request.urlopen(url + "/metrics", timeout=10).read().decode().splitlines():
        if line.startswith("#"): continue
        k, _, v = line.rpartition(" ")
        name = k.split("{")[0].split(":")[-1]
        pos = re.search(r'position="(\d+)"', k)
        try: m[name + ("@" + pos.group(1) if pos else "")] = float(v)
        except ValueError: pass
    return m


def one(prompt):
    b = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens, **SAMPLING,
         "stream": True, "stream_options": {"include_usage": True}, "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
    first = None; usage = None; text = []
    for line in urllib.request.urlopen(req, timeout=600):
        if not line.startswith(b"data: ") or b"[DONE]" in line: continue
        d = json.loads(line[6:])
        if d.get("usage"): usage = d["usage"]
        if d.get("choices") and d["choices"][0]["delta"].get("content"):
            if first is None: first = time.time()
            text.append(d["choices"][0]["delta"]["content"])
    return usage["completion_tokens"] / (time.time() - first), usage["completion_tokens"], "".join(text)


one(PANEL[0])  # warm-up, not counted
m0 = metrics(); speeds = []; toks = 0; texts = []
for _ in range(reps):
    for p in PANEL:
        s, n, t = one(p); speeds.append(s); toks += n; texts.append(t)
m1 = metrics(); d = lambda k: m1.get(k, 0) - m0.get(k, 0)
steps = d("engine_steps_decode_total"); secs = d("engine_step_seconds_decode_total"); dtok = d("decode_tokens_total")
import hashlib
row = {"label": label, "t": time.strftime("%H:%M:%S"), "median_tok_s": round(statistics.median(speeds), 1),
       "min": round(min(speeds), 1), "max": round(max(speeds), 1), "tokens": toks,
       "ms_per_step": round(1000 * secs / steps, 3) if steps else None, "tok_per_step": round(dtok / steps, 3) if steps else None,
       "engine_tok_s": round(dtok / secs, 1) if secs else None,
       "accept": [round(d(f"draft_position_accepted_total@{i}") / d(f"draft_position_reached_total@{i}"), 3)
                  for i in range(8) if d(f"draft_position_reached_total@{i}") > 0],
       "text_sha": hashlib.sha256("\x00".join(texts[:len(PANEL)]).encode()).hexdigest()[:12]}
print(json.dumps(row)); open(out, "a").write(json.dumps(row) + "\n")
