#!/usr/bin/env python3
"""Runs the 91 test prompts in data/prompts-test.json (code, edit, tool, prose, data, other languages) through any
OpenAI-compatible chat endpoint at temperature 0, one at a time, and records speed per answer.

usage: speedset.py URL MODEL LABEL [--max-tokens 600] [--limit N] [--ctk JSON] [--sampled SEED]
  --ctk  chat_template_kwargs sent with every request (default {"enable_thinking": false}: Qwen without thinking)
Writes results/LABEL.jsonl (one line per prompt) and prints medians per kind.

Per answer: completion tokens (server's usage), time to the first streamed piece, and the time from that piece
to the end. Speed is tokens / (end - first piece); the first piece's own tokens are counted but not timed, the
same on every server, and total wall time over the set is printed as the figure without that bias.
"""
import hashlib, http.client, json, os, statistics, sys, time, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPTS = os.path.join(HERE, "data", "prompts-test.json")


def opt(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def stream(url, body, timeout=1800):
    u = urllib.parse.urlparse(url)
    conn = http.client.HTTPConnection(u.hostname, u.port, timeout=timeout)
    t0 = time.perf_counter()
    conn.request("POST", "/v1/chat/completions", json.dumps(body), {"Content-Type": "application/json"})
    resp = conn.getresponse()
    if resp.status != 200:
        raise RuntimeError(f"HTTP {resp.status}: {resp.read()[:500]!r}")
    t_first = None
    text, usage, finish, pieces = [], None, None, 0
    for raw in resp:
        line = raw.decode().strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        chunk = json.loads(data)
        if chunk.get("usage"):
            usage = chunk["usage"]
        for choice in chunk.get("choices", []):
            delta = choice.get("delta") or {}
            got = False
            for key in ("reasoning_content", "reasoning", "content"):
                if delta.get(key):
                    text.append(delta[key]); got = True
            for tc in delta.get("tool_calls") or []:
                fn = tc.get("function") or {}
                text.append((fn.get("name") or "") + (fn.get("arguments") or "")); got = True
            if got:
                pieces += 1
                t_first = t_first or time.perf_counter()
            if choice.get("finish_reason"):
                finish = choice["finish_reason"]
    t_end = time.perf_counter()
    conn.close()
    out = (usage or {}).get("completion_tokens", 0)
    body_text = "".join(text)
    return {"prompt_tokens": (usage or {}).get("prompt_tokens"), "tokens": out, "finish": finish,
            "ttft": (t_first - t0) if t_first else None, "wall": t_end - t0,
            "decode_s": (t_end - t_first) if t_first else None, "pieces": pieces,
            "sha": hashlib.sha256(body_text.encode()).hexdigest()[:16], "chars": len(body_text)}


def main():
    url, model, label = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3]
    max_tokens, limit = int(opt("--max-tokens", 600)), int(opt("--limit", 0))
    ctk = json.loads(opt("--ctk", '{"enable_thinking": false}'))
    # --sampled SEED: send no temperature (the server's own defaults, what opencode gets) and a fixed seed per prompt
    sampled = opt("--sampled", None)
    sampling = {"seed": int(sampled)} if sampled is not None else {"temperature": 0}
    prompts = json.load(open(PROMPTS))
    if limit:
        prompts = prompts[:limit]
    stream(url, {"model": model, "messages": [{"role": "user", "content": "Say hi."}], "max_tokens": 16,
                 "stream": True, "chat_template_kwargs": ctk})  # warm-up, not recorded
    rows = []
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    path = os.path.join(HERE, "results", label + ".jsonl")
    with open(path, "w") as out:
        for i, p in enumerate(prompts):
            body = {"model": model, "messages": p["messages"], "max_tokens": max_tokens, **sampling,
                    "stream": True, "stream_options": {"include_usage": True}}
            if ctk:
                body["chat_template_kwargs"] = ctk
            if p.get("tools"):
                body["tools"] = p["tools"]
            r = stream(url, body)
            r.update(i=i, kind=p["kind"])
            r["tps"] = r["tokens"] / r["decode_s"] if r["decode_s"] and r["tokens"] > 1 else None
            rows.append(r)
            out.write(json.dumps(r) + "\n"); out.flush()
            print(f"{i:3d} {p['kind']:5s} {r['tokens']:5d} tok  ttft {r['ttft'] or 0:6.3f} s  "
                  f"{r['tps'] or 0:6.1f} tok/s  {r['finish']}", flush=True)
    print(f"\n{label}: {len(rows)} answers, {sum(r['tokens'] for r in rows)} tokens, "
          f"{sum(r['wall'] for r in rows):.1f} s wall")
    kinds = sorted({r["kind"] for r in rows})
    for k in kinds + ["all"]:
        sel = [r for r in rows if k == "all" or r["kind"] == k]
        tps = [r["tps"] for r in sel if r["tps"]]
        tok, dec = sum(r["tokens"] for r in sel), sum(r["decode_s"] or 0 for r in sel)
        print(f"  {k:5s} n={len(sel):2d}  median {statistics.median(tps):6.1f} tok/s  "
              f"pooled {tok / dec:6.1f} tok/s  median ttft {statistics.median(r['ttft'] for r in sel) * 1000:5.0f} ms")


main()
