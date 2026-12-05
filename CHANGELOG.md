# Changelog

## 0.1.0 (5 December 2026)

First release. Base: radiance 2.5.0 (tag `v2.5.0`, commit `e96d7d3f`, 4 December 2026), the first release
that serves Qwen4-35B-A3B. Six patches:

- **1 and 2**, `libr4d/r4d_hc_bf16.hip`: the hyper-connection read's fast decode forms for one to eight rows
  at this model's width and low rank. One conversation 6 to 8% faster than stock 2.5.0 with the DFlash2
  drafter, 5 to 10% with the MTP head.
- **3**, the same file: the form for nine to sixteen rows (27 to 15 µs a call). Two conversations at once
  about 7% faster, and long copies cheap to verify.
- **4**, the Qwen4 plugin: the DFlash2 drafter keeps its trained 8-row block while the verify window is 16
  rows, so prompt lookup can land a copy of up to 15 tokens a step.
- **5**, the delta-net block: its one-launch update stays in use under that wider window on steps of eight
  rows or fewer (it was dropped for the whole deployment, 0.3 ms a step).
- **6**, the scheduler: `--draft-hybrid-agree N`, the lookup's copy only where its first N tokens are the
  drafter's own, so a look-alike match in a context full of code does not displace a good draft.

With them and `run.sh`'s settings, against stock 2.5.0 on the same card: new code 6% faster (8.5% with
the plain preset, which leaves the lookup off), file edits 37% faster, reworking code from a long context
75% faster, the first token of an agent turn at 0.14 s instead of 0.35 s, two conversations at once 8%
faster, four at once 3% slower. BetterBench weighted 290 tok/s with thinking as served (stock 276), 337
with thinking off. The figures and their limits are in the README and docs/RESULTS.md.

- `build.sh` (official tag + patches, source tree checked, radiance's 244 tests run in the build), `run.sh`
  (200K context, four conversations, the wide drafting setup by default, a plain preset that also runs on
  the stock image, an MTP preset, prompt caching left on).
- Tools: the 91-prompt speed set, the code panel with the engine's step counters, long prompts, a long code
  context (new code and rework), agent-like turns, conversations at once, and a numerical comparison of two
  builds.
- Coding-agent test with the DFlash2 file: 159 of 159 with thinking on, on the six-patch build and on the
  two-patch build before it; 155 of 159 with thinking off (two-patch build, one run).
- Patches 1 and 2 were first written and measured on radiance 2.4.1 with the then unmerged Qwen4 support
  (4 December); the kernel file they change is identical in 2.5.0, and the numbers on that base are in
  docs/RESULTS.md.
