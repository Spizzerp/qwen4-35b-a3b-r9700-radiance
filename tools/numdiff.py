#!/usr/bin/env python3
"""How far two engine builds are apart numerically, measured on what they serve.
  numdiff.py record URL LABEL [--n 40] [--max-tokens 400]   greedy answers with logprobs (top 5) -> numdiff/LABEL.json
  numdiff.py compare A B                                      positions with the same context in both
record: the first --n prompts of the 91-prompt set, temperature 0, thinking off.
compare: for each prompt the two answers share a context up to and including the first token that differs. Over
those positions: how often the top token is the same, the difference in its log-probability, and at each first
difference the gap between the top two candidates in A (a flip between near-ties is rounding, not a change of
the model)."""
import json, os, statistics, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
opt = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d


def record(url, label):
    n = int(opt("--n", "40")); mt = int(opt("--max-tokens", "400"))
    prompts = json.load(open(os.path.join(HERE, "data", "prompts-test.json")))
    prompts = prompts["prompts"] if isinstance(prompts, dict) else prompts
    out = []
    for p in prompts[:n]:
        b = {"model": "qwen4", "messages": p["messages"], "max_tokens": mt, "temperature": 0, "logprobs": True,
             "top_logprobs": 5, "chat_template_kwargs": {"enable_thinking": False}}
        if p.get("tools"): b["tools"] = p["tools"]
        r = json.load(urllib.request.urlopen(urllib.request.Request(url + "/v1/chat/completions", json.dumps(b).encode(),
                                             {"Content-Type": "application/json"}), timeout=600))
        lp = (r["choices"][0].get("logprobs") or {}).get("content") or []
        # token ids, not strings: a byte-level piece of a multi-byte character has an empty string, and two
        # different ones would compare equal
        out.append([{"t": x["id"], "s": x["token"], "lp": x["logprob"], "top": [(y["id"], y["logprob"]) for y in x.get("top_logprobs", [])]} for x in lp])
    os.makedirs(os.path.join(HERE, "numdiff"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "numdiff", label + ".json"), "w"))
    print(label, "prompts", len(out), "tokens", sum(len(o) for o in out), "with logprobs", sum(1 for o in out if o))


def compare(a, b):
    A = json.load(open(os.path.join(HERE, "numdiff", a + ".json"))); B = json.load(open(os.path.join(HERE, "numdiff", b + ".json")))
    same = 0; diffs = []; flips = []; ident = 0
    for x, y in zip(A, B):
        k = 0
        while k < min(len(x), len(y)) and x[k]["t"] == y[k]["t"]:
            diffs.append(abs(x[k]["lp"] - y[k]["lp"])); k += 1
        same += k
        if k == len(x) == len(y): ident += 1
        elif k < min(len(x), len(y)):
            top = x[k]["top"]; gap = top[0][1] - top[1][1] if len(top) > 1 else float("nan")
            # B's chosen token as A scored it
            inA = dict((t, l) for t, l in top).get(y[k]["t"])
            flips.append((gap, x[k]["lp"] - inA if inA is not None else float("nan")))
    q = statistics.quantiles(diffs, n=100) if len(diffs) > 100 else []
    print(f"{a} vs {b}: {len(A)} prompts, {ident} identical answers, {same} same-context positions before a first difference")
    print(f"  |d logprob| of the chosen token: mean {statistics.mean(diffs):.5f}  median {statistics.median(diffs):.5f}"
          + (f"  p99 {q[98]:.5f}" if q else "") + f"  max {max(diffs):.5f}")
    if flips:
        g = sorted(f[0] for f in flips)
        print(f"  first differences: {len(flips)} (one per {same / len(flips):.0f} positions); top-2 gap in {a} at them: "
              f"median {statistics.median(g):.4f}  max {g[-1]:.4f} nats; over 0.1 nats: {sum(1 for v in g if v > 0.1)}")


if sys.argv[1] == "record": record(sys.argv[2], sys.argv[3])
else: compare(sys.argv[2], sys.argv[3])
