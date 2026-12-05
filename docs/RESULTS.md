# Results and how they were measured

One machine: Radeon AI PRO R9700 (32 GB, gfx1201) that drives no display, Intel Core i9-13900K, 96 GB of RAM,
Linux 7.2, rootless Docker. 5 December 2026 unless a section says otherwise.

- **Stock**: `stilldeadcode/radiance:2.5.0` from Docker Hub (digest `sha256:8d34f9ae…e30d`), unmodified,
  started with `IMAGE=stilldeadcode/radiance:2.5.0 DRAFTER=dflash2-plain ./run.sh` (the drafter at its own
  depth of 7 tokens, `draft-window: adaptive`).
- **Patched**: radiance `v2.5.0` (`e96d7d3f`) plus the six patches in `patches/`, source tree
  `93a6857f…6920650`, built by `build.sh` from a fresh clone. radiance's own test suite passed in the build
  (244 of 244). Started with `./run.sh`, whose default preset is `num-speculative-tokens: 15`,
  `draft-window: adaptive`, `draft-short-from: 1`, `draft-hybrid: on`, `draft-hybrid-agree: 1`,
  `checkpoint-draft-window: true`.
- **Patched, plain preset**: the same image with `DRAFTER=dflash2-plain`, the settings of the stock runs.
  With it only the kernel patches act.
- **Model file**: `davetha/Qwen4-35B-A3B-Radiance-IQ4R-V4-DFlash2`, `qwen4-35b-a3b-iq4r-v4-df2.rad`,
  42,790,420,480 bytes, SHA-256 `4c352ed3c09b60c9f5846059f29b21cf05da381ecc34822845ef3a1cf98924d1`.
- All: `tp: 1`, `max-model-len: 200000`, `max-num-seqs: 4`, `kv-cache-dtype: i8`, `gpu-headroom-mib: 768`,
  checkpoints automatic. One request at a time unless stated.

The evening session ran five stock runs and one run of each patched preset, in this order: stock 1 to 4,
patched plain, patched, stock 5. (Stock 2 to 4 were meant to be patched runs; the harness had not swapped
the server, which the identical step times gave away, so they are extra stock runs and the patched runs
were made again.) Stock 2, 3 and 4 came from one server start, the others each from their own.

## 91 prompts, thinking off, temperature 0 (`tools/speedset.py`)

40 code, 12 file-edit, 12 tool-call, 12 prose, 8 data and 7 other-language prompts, 600 tokens each at most.
Tokens per second is each kind's tokens over its writing time (pooled); "set" is the wall time of all 91.
The code panel is `tools/stepprof.py` (eight code prompts) with the engine's own counters.

| Run | Code | Edit | Tool | Prose | Data | Set | Panel | ms a step | Tokens a step |
|---|---|---|---|---|---|---|---|---|---|
| stock 1 | 347.4 | 462.5 | 321.9 | 240.2 | 353.6 | 166.0 s | 397.7 | 12.46 | 4.79 |
| stock 2 | 343.0 | 456.3 | 327.1 | 235.9 | 354.0 | 165.3 s | 380.2 | 12.12 | 4.69 |
| stock 3 | 343.0 | 456.5 | 329.0 | 240.2 | 349.1 | 167.2 s | 379.9 | 12.12 | 4.69 |
| stock 4 | 342.7 | 455.4 | 327.6 | 242.1 | 349.7 | 166.1 s | 380.0 | 12.12 | 4.69 |
| patched, plain preset | 373.0 | 494.4 | 350.0 | 256.1 | 384.6 | 154.6 s | 409.1 | 11.61 | 4.80 |
| **patched** | **364.9** | **624.8** | **352.7** | **252.6** | **374.1** | **154.5 s** | 405.6 | 11.81 | 4.81 |
| stock 5 | 342.1 | 457.0 | 320.8 | 240.3 | 347.0 | 166.6 s | 370.8 | 12.39 | 4.63 |
| stock, mean of five | 343.6 | 457.5 | 325.3 | 239.7 | 350.7 | 166.2 s | | | |

Per-prompt rows: `results/speedset/`; the panel's rows: `results/code-panel.jsonl`.

- **Patched against stock: code +6.2%, edits +36.6%, tool calls +8.4%, prose +5.4%, data +6.7%**, the set
  7.0% shorter.
- **Plain preset against stock: code +8.5%, edits +8.1%, tool calls +7.6%, prose +6.8%, data +9.7%.** This
  is the kernel patches alone: the step goes from 12.1 to 12.5 ms to 11.6 ms with the same tokens a step.
- **The default preset costs about 2% on new code against the plain preset** (364.9 against 373.0 here; in
  five development runs of the two presets the gap was 0 to 2%, see DRAFTING.md), and pays it back many
  times on edits (624.8 against 494.4). With the lookup on, the engine cannot issue the next step ahead
  after a long match, and now and then a look-alike match replaces a draft that would have landed.
  Someone who writes only new code and never edits is better served by `DRAFTER=dflash2-plain`.
- The edit prompts are full rewrites of a given file with a change, which is what a copy-aware drafter is
  for; 12 prompts.
- The stock runs wrote different text for the same prompts at temperature 0 from one server start to the
  next (the adaptive window reacts to timing); within one start the text repeated.

## Behind a long code context (`tools/longctx.py`)

A 29,493-token prompt of Python standard-library source, cached after the first request, then eight
new-code tasks (the panel's) and six tasks that rework code from the context (add type hints to a class,
rename a parameter throughout a module, and the like). 600 tokens each, thinking off, temperature 0. Mean
tok/s over the tasks, with the engine's ms a step and tokens a step.

| Run | New code | Rework | First token |
|---|---|---|---|
| stock 1 to 5 | 376.3 / 370.1 / 367.7 / 376.1 / 364.7 | 334.0 / 332.1 / 332.5 / 329.6 / 334.0 | 0.33 to 0.36 s |
| stock, mean | 371.0 (12.7 ms, 4.6) | 332.4 (12.5 ms, 4.1) | |
| patched, plain preset | 399.6 (12.0 ms, 4.8) | 350.6 (12.0 ms, 4.2) | 0.36 s |
| **patched** | **410.8** (12.0 ms, 4.8) | **581.6** (13.9 ms, 8.1) | **0.04 s** |

- Rework: +75% over stock, +66% over the plain preset. A step lands 8.1 tokens instead of 4.1 to 4.2.
- New code: +10.7% over stock here, but three of the eight tasks move 10 to 20% between runs, so that
  column is good to a few percent and does not separate the two patched presets.
- The first token is that of a repeat with a new last line: with the drafter's window in the checkpoints
  the hit runs to the last 2,048-token boundary instead of stopping one boundary short.

Rows: `results/long-context.jsonl`.

## Agent-like turns (`tools/turns.py`)

The same context and a first question, then eight turns that each add the model's answer and a new user
message of about 400 tokens (a slice of other source as a "tool result", and an instruction). 300 tokens a
turn, thinking off. Median over the eight turns.

| Run | First token | Tokens read again a turn |
|---|---|---|
| stock 1 to 5 | 0.34 / 0.36 / 0.37 / 0.37 / 0.33 s | 2,050 to 3,860 |
| patched, plain preset | 0.34 s | 2,150 to 3,820 |
| **patched** | **0.14 s** | 570 to 2,110 |

A turn resumes at the last 2,048-token checkpoint, so about 700 new tokens plus up to 2,047 older ones are
read again; stock and the plain preset read a further 2,048 to refill the drafter's window.
`prefix-resume: nearest` (a stock option, not in `run.sh`) brought the patched build to 0.12 s in a
development run where it otherwise measured 0.17 s. Rows: `results/turns.jsonl`.

## Conversations at once (`tools/concprof.py`)

Each conversation writes the panel's eight code prompts; total tok/s of all, thinking off, temperature 0.

| Run | 1 | 2 | 4 |
|---|---|---|---|
| stock 1 to 5 | 373.8 / 378.0 / 371.2 / 370.0 / 369.2 | 573.5 / 561.7 / 563.5 / 566.9 / 561.1 | 830.6 / 816.3 / 813.5 / 815.2 / 810.8 |
| stock, mean | 372.4 | 565.3 | 817.3 |
| patched, plain preset | 407.3 | 611.8 | 827.4 |
| **patched** | **391.2** | **610.3** | **793.6** |

Two at once gain 8% (patch 3's 16-row read). Four at once are 2.9% slower than stock with the default
preset and 1.2% faster with the plain one: with four conversations a step has up to 64 rows, a path no
patch here touches, and the lookup's cost is not paid back by code that copies nothing. Rows:
`results/conversations.jsonl`.

## BetterBench 0.6.1 (github.com/GGZ14/BetterBench)

Full run, 20 passes per category, temperature 0.7, concurrency levels 1 / 2 / 4
(`tools/betterbench-conc124.json`). Median decode tokens per second. Result files: `results/betterbench/`
(the machine's host name is replaced in them).

| Run | Weighted | Code | Reasoning | Prose | JSON | File edit | Summarization | Chat | Math |
|---|---|---|---|---|---|---|---|---|---|
| **patched, thinking as served** | **290.1** | 312.3 | 231.1 | 205.2 | 382.2 | 330.7 | 289.7 | 230.7 | 430.4 |
| stock 1, thinking as served | 277.8 | 297.6 | 221.1 | 203.0 | 368.5 | 300.5 | 284.9 | 205.2 | 367.5 |
| stock 2, thinking as served | 276.7 | 299.3 | 208.8 | 199.7 | 377.4 | 305.4 | 280.1 | 211.3 | 361.6 |
| stock 3, thinking as served | 272.7 | 287.1 | 214.6 | 198.0 | 377.6 | 293.9 | 279.1 | 235.9 | 371.4 |
| patched, thinking off | 336.6 | 365.8 | 214.9 | 185.6 | 587.4 | 357.4 | 321.6 | 324.2 | 443.3 |

| Run | Total tok/s at 1 / 2 / 4 requests | First token (short prompt) | Cold prefill tok/s at 1.5K / 5.9K / 12K / 24K / 47K tokens |
|---|---|---|---|
| patched, thinking as served | 276 / 409 / 550 | 35 ms | 10,073 / 9,938 / 9,780 / 9,695 / 9,626 |
| stock 1 | 259 / 396 / 537 | 35 ms | 10,920 / 9,882 / 9,863 / 9,681 / 9,592 |
| stock 2 | 261 / 388 / 535 | 35 ms | 10,911 / 9,933 / 9,770 / 9,707 / 9,616 |
| stock 3 | 252 / 383 / 530 | 35 ms | 10,909 / 10,088 / 9,841 / 9,708 / 9,608 |
| patched, thinking off | 287 / 419 / 553 | 36 ms | 10,742 / 10,106 / 9,871 / 9,749 / 9,667 |

- Weighted, as served: 290.1 against a stock mean of 275.7 (+5.2%). The benchmark's prompts are new text
  with little to copy, so it shows the kernel patches and not the lookup.
- Categories have a run-to-run spread of 5 to 25% (answers are sampled), which the three stock rows show;
  a single cell says little. The file's author reports 272 for the stock engine on a quick run.
- With thinking as served about 78% of replies reach the benchmark's token limit while still thinking, so
  those rows mostly measure the speed of thinking text. The thinking-off row measures answers.
- Prefill is the same for both builds: the patches touch decode paths.

## Long prompts and the prompt cache (`tools/prefill.py`, patched)

A prompt never seen before, then the same prompt again with a 600-token code answer. Thinking off.

| Prompt tokens | Cold read | Prefill | Repeat: first token | Repeat: tokens from cache | Code behind it |
|---|---|---|---|---|---|
| 8,072 | 0.83 s | 9,688 tok/s | 0.21 s | 6,144 | 273 tok/s |
| 31,096 | 3.33 s | 9,333 tok/s | 0.07 s | 30,720 | 360 tok/s |
| 104,690 | 11.40 s | 9,180 tok/s | 0.07 s | 104,448 | 347 tok/s |

Stock and the plain preset: the same cold reads, repeats at 0.43 / 0.29 / 0.29 s with 4,096 / 28,672 /
102,400 tokens from the cache. The "code behind it" column is one 600-token answer and moves by 20% between
runs. Rows: `results/long-prompt.jsonl`.

## Memory

From the patched server's start-up report: 18.53 GiB of weights and 8.70 GiB of KV cache (800,080 tokens,
four full conversations) on the card, about 29.5 GiB in use of 31.9. In pinned system RAM: the n-gram table
(19.07 GiB), the token embedding (0.97 GiB) and 40 prompt checkpoints of 74 MiB (2.89 GiB; 2.54 GiB without
the drafter's window in them).

## A coding-agent session

A chess game specified in five stages (board and legal moves, game state and notation, a computer opponent,
a command line, play in the browser) built by the model through the opencode agent in one continuing
session, with a time cap per stage (25, 20, 15, 12 and 18 minutes) and 159 hidden tests refereed by the
python-chess library. The harness is not in this repository; the rows are in `results/chess-build.jsonl`.

| Run | Hidden tests | Agent time | Output tokens | Steps |
|---|---|---|---|---|
| all six patches, default preset, thinking on (evening) | 159 / 159 | 41.0 min | 429,338 (78% thinking) | 195 |
| patches 1 and 2, plain preset, thinking on (morning) | 159 / 159 | 36.4 min | 380,437 (67% thinking) | 240 |
| patches 1 and 2, plain preset, thinking off (morning) | 155 / 159 | 16.1 min | 89,632 | 234 |
| 2.4.1 base with patches 1 and 2, MTP file, thinking on (4 Dec) | 159 / 159 | 50.4 min | 324,492 | 228 |
| 2.4.1 base with patches 1 and 2, MTP file, thinking off (4 Dec) | 159 / 159 | 51.3 min | 219,109 | 397 |

- One run per row. With thinking on every stage finished inside its cap in all three runs.
- **The evening run took longer because it wrote more**, 13% more tokens, most of them thinking; a
  thinking-on build has used 324K, 380K and 429K tokens in three runs. The agent time follows that count
  and says nothing about the engine. From the servers' own request lines, tokens over writing time for the
  whole session: 248 tok/s in the evening against 237 in the morning, and a median first token of 0.29 s
  against 0.39 s. That is two different sessions, not a controlled comparison.
- Thinking text drafts worse than code: over the evening session a step landed 3.0 tokens (4.8 on the code
  panel), and the first draft was accepted 69% of the time (88%). Rows 8 to 15 of a step, the lookup's,
  were reached 1,840 times and accepted 92 to 95% of the time; that was 2.5% of the session's tokens.
- The image used for the evening run was a development build of the same branch (the published tree
  differs from it in the kernel self-test only).
- With thinking off the first stage ended after 584 s when the model asked for a web search, which the test
  sandbox cancels; 65 of its 67 tests passed and the later stages did not return to the faults (castling
  restrictions, insufficient material with same-coloured bishops, one mate in one).
- No stock-engine run of this test was made.

## The morning: patches 1 and 2 only

Before patches 3 to 6 existed, the first two were measured against stock with both drafters
(`results/morning-two-patch/`). 91 prompts, thinking off, temperature 0; the MTP file is
`zihaomu/Qwen4-35B-A3B-Radiance-IQR-V4` (`qwen4-35b-a3b-iqr-v4.rad`, 42,168,680,448 bytes) with
`num-speculative-tokens: 2`, `draft-suffix: on`.

| Run | Code | Edit | Tool | Prose | Data | Set | Panel | ms a step | Tokens a step |
|---|---|---|---|---|---|---|---|---|---|
| stock, MTP file, first | 255.6 | 427.0 | 261.6 | 227.3 | 267.2 | 200.3 s | 265.5 | 9.48 | 2.53 |
| patches 1 and 2, MTP file | 273.4 | 468.0 | 274.1 | 244.4 | 285.0 | 188.0 s | 283.9 | 8.93 | 2.54 |
| stock, MTP file, second | 254.1 | 424.8 | 259.5 | 226.2 | 265.9 | 201.5 s | 263.3 | 9.59 | 2.53 |
| stock, DFlash2 file, first | 343.7 | 456.0 | 325.8 | 241.7 | 351.2 | 166.2 s | 402.7 | 12.68 | 4.80 |
| patches 1 and 2, DFlash2 file | 371.0 | 493.6 | 350.1 | 254.9 | 379.9 | 155.1 s | 407.4 | 11.75 | 4.86 |
| stock, DFlash2 file, second | 340.5 | 459.8 | 319.0 | 240.0 | 352.6 | 167.8 s | 407.4 | 12.67 | 4.81 |

With the MTP head: code +7.3%, edits +9.9%, tool calls +5.2%, prose +7.8%. With DFlash2: code +8.4%, edits
+7.8%, tool calls +8.6%, prose +5.8%, which the evening's plain-preset row repeats. BetterBench that morning:
291.8 weighted with thinking as served (stock 272.7), 338.3 with thinking off.

## The same two patches on radiance 2.4.1 (4 December)

Before 2.5.0 patches 1 and 2 were written on 2.4.1 with zihaomu's then unmerged Qwen4 branch, with the MTP
file. `libr4d/r4d_hc_bf16.hip` is byte for byte the same in both trees with those two patches. 91 prompts,
thinking off:

| Build on 2.4.1 | Code | Edit | Tool | Prose | Set |
|---|---|---|---|---|---|
| unpatched, depth 3, no suffix decoding (the published settings) | 249 | 271 | 245 | 217 | 219.6 s |
| unpatched, depth 2 + suffix decoding | 256 | 427 | 260 | 228 | 200.8 s |
| patch 1 | 266.3 | 434.2 | 270.2 | 237.1 | 193.9 s |
| patches 1 and 2 | 275.1 | 472.7 | 281.7 | 244.1 | 187.8 s |

On that base, at temperature 0 with a fixed draft depth, patch 1 gave the same text as the unpatched engine
for all 91 prompts; the numerical comparison of patch 2 is in [KERNELS.md](KERNELS.md).

Settings that gave nothing on that base with the MTP head: fixed depths 3, 4 and 5, `draft-depth: adaptive`,
`draft-window: adaptive`, `draft-hybrid` on top of suffix decoding, `draft-suffix-min-match: 4`,
`draft-coupling`, `draft-verify: traversal`, and a `rad-tune` file.

## What was not measured

- Any accuracy benchmark (GSM8K or similar), or a comparison of the four-bit file with the original weights.
- Context above 200K (the model's window is 1M), more than four conversations, two cards.
- The stock engine in the coding-agent test, and the published image itself in it (a development build of
  the same branch was used).
- The kernel self-test's device cases in the 2.5.0 build tree (they ran in a 2.4.1-based tree with the same
  kernel file).
- `prefix-resume: nearest` in the coding-agent test.
- Other languages than those in the 91 prompts; image input beyond solid colours.
