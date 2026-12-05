#!/usr/bin/env python3
"""Cold prefill speed and code speed behind a long prompt, for the Qwen4 radiance server.
usage: prefill.py URL MODEL LABEL [--chars 30000,120000,400000] [--src GLOB]
  --src  Python files that fill the prompt (default: this Python's standard library; the published figures used
         the sources of our own chess-build test, so token counts differ a little)
At each size: a prompt never seen before (a random first line, then source code), prefill speed =
prompt tokens / time to first token; then 600 tokens of code behind the same, now cached, prefix. Thinking off.
Appends one JSON line per size to prefill.jsonl beside this script."""
import glob, json, os, sys, time, uuid, urllib.request

url, model, label = sys.argv[1], sys.argv[2], sys.argv[3]
opt = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
sizes = [int(x) for x in opt("--chars", "30000,120000,400000").split(",")]
src = "".join(f"\n# file: {p}\n" + open(p, errors="replace").read()
              for p in sorted(glob.glob(opt("--src", os.path.join(os.path.dirname(os.__file__), "*.py")))))
assert len(src) >= max(sizes), f"only {len(src)} chars of source"
CODE = "Write pytest tests (at least ten test functions) for the legal move generation of a chess Board class with legal_moves(), push() and fen(), covering castling, en passant, promotion and pins. Code only."


def run(msg, max_tokens):
    b = {"model": model, "messages": [{"role": "user", "content": msg}], "max_tokens": max_tokens, "temperature": 0,
         "stream": True, "stream_options": {"include_usage": True}, "chat_template_kwargs": {"enable_thinking": False}}
    t0 = time.time(); first = None; usage = None
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"})
    for line in urllib.request.urlopen(req, timeout=1800):
        if not line.startswith(b"data: ") or b"[DONE]" in line:
            continue
        d = json.loads(line[6:])
        if d.get("usage"):
            usage = d["usage"]
        if first is None and d.get("choices") and (d["choices"][0]["delta"].get("content") or d["choices"][0]["delta"].get("reasoning_content")):
            first = time.time()
    return first - t0, time.time() - first, usage


for n in sizes:
    ctx = f"# session {uuid.uuid4().hex}\n" + src[:n]
    msg = "Here is some existing code for reference:\n```python\n" + ctx + "\n```\n\n" + CODE
    ttft, _, u = run(msg, 8)
    ttft2, dec, u2 = run(msg, 600)
    row = {"label": label, "chars": n, "prompt_tokens": u["prompt_tokens"], "cold_ttft_s": round(ttft, 2),
           "prefill_tok_s": round(u["prompt_tokens"] / ttft), "cached_ttft_s": round(ttft2, 2),
           "cached_tokens": (u2.get("prompt_tokens_details") or {}).get("cached_tokens"),
           "code_tokens": u2["completion_tokens"], "code_tok_s": round(u2["completion_tokens"] / dec, 1)}
    print(json.dumps(row), flush=True)
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "prefill.jsonl"), "a").write(json.dumps(row) + "\n")
