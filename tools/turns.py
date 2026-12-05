#!/usr/bin/env python3
"""Agent-like turns on a growing conversation: a 29K-token code context and a task, then eight more turns, each
adding the model's answer and a new user message of about 400 tokens (a slice of other source as a 'tool result' and
an instruction). Measures, for turns 2 to 9: time to first token, tokens read again (prompt - cached), decode tok/s.
usage: turns.py URL LABEL [--out FILE]   (temperature 0, thinking off, 300 tokens a turn)"""
import json, os, statistics, sys, time, urllib.request
here = os.path.dirname(os.path.abspath(__file__))
url, label = sys.argv[1].rstrip("/"), sys.argv[2]
opt = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
out = opt("--out", os.path.join(here, "results", "turns.jsonl"))
lib = os.path.dirname(os.__file__)
rd = lambda f: open(os.path.join(lib, f), errors="replace").read()
src = "".join(f"\n# file: {f}\n" + rd(f) for f in ["textwrap.py", "bisect.py", "heapq.py", "shlex.py", "fnmatch.py", "glob.py", "queue.py", "sched.py", "string.py", "csv.py", "copy.py", "reprlib.py"]
              if os.path.exists(os.path.join(lib, f)))[:120000]
extra = rd("argparse.py")
ASKS = ["Now add a docstring to heappush and show only that function.", "Explain in three sentences what TextWrapper._split does.",
        "Write a unit test for bisect_left.", "Show shlex.quote again with a type hint on its parameter.",
        "Write a short function that uses fnmatch.filter to list Python files.", "Rename the variable `q` in sched.py's run method and show the method.",
        "Write a function that merges two sorted lists with heapq.merge.", "Summarise what this conversation changed, in five bullet points."]


def turn(messages):
    b = {"model": "qwen4", "messages": messages, "max_tokens": 300, "temperature": 0, "stream": True,
         "stream_options": {"include_usage": True}, "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
    t0 = time.time(); first = None; usage = None; text = []
    for line in urllib.request.urlopen(req, timeout=900):
        if not line.startswith(b"data: ") or b"[DONE]" in line: continue
        d = json.loads(line[6:])
        if d.get("usage"): usage = d["usage"]
        if d.get("choices") and d["choices"][0]["delta"].get("content"):
            if first is None: first = time.time()
            text.append(d["choices"][0]["delta"]["content"])
    end = time.time()
    cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    return {"ttft": round(first - t0, 3), "prompt": usage["prompt_tokens"], "reread": usage["prompt_tokens"] - cached,
            "tok_s": round(usage["completion_tokens"] / (end - first), 1)}, "".join(text)


msgs = [{"role": "user", "content": "Here is a code base.\n" + src + "\n\nList the public functions of heapq.py."}]
rows = []
r, text = turn(msgs)
for i, ask in enumerate(ASKS):
    msgs += [{"role": "assistant", "content": text},
             {"role": "user", "content": "Tool result:\n" + extra[i * 1600:(i + 1) * 1600] + "\n\n" + ask}]
    r, text = turn(msgs); rows.append(r)
res = {"label": label, "t": time.strftime("%H:%M:%S"), "ttft_median": statistics.median(x["ttft"] for x in rows),
       "ttft": [x["ttft"] for x in rows], "reread": [x["reread"] for x in rows], "prompt_last": rows[-1]["prompt"],
       "tok_s_median": statistics.median(x["tok_s"] for x in rows)}
os.makedirs(os.path.dirname(out), exist_ok=True); print(json.dumps(res)); open(out, "a").write(json.dumps(res) + "\n")
