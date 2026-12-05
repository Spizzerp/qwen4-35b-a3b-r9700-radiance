# Drafting and the prompt cache (patches 4 to 6, and the settings)

radiance 2.5.0 verifies up to seven tokens a step that the DFlash2 drafter proposes. This page is about what
was tried on top of that on 5 December 2026, what was kept, and why. Everything here is lossless in the
engine's sense: every proposed token is verified against the model's own choice, so a setting or patch
changes how many tokens a step lands, not which tokens come out. (Numerically, a step with another number
of rows rounds differently; see "Numerics" below.)

The measurements on this page were made during development on images built from the same branch
(`radiance:qwen4-250-w2` and `-w3` in the tables). The published source tree differs from the last of them
only in the kernel self-test. The figures for the published image are in [RESULTS.md](RESULTS.md).

## Where a step's time goes

One conversation, DFlash2 at its own depth, adaptive window, patches 1 and 2 (`--profile-ops`, which
synchronises every launch, so shares only): routed experts 30%, connection reads 11%, the delta net 16%
(in, update, out), output head 5.5%, connection writes 3%, router 3%, shared expert 4%, attention about 5%,
the whole drafter about 7%. A step is 11.7 ms and lands 4.8 tokens on code. A plain step is 6.85 ms, the
drafter about 0.75 ms and each verify row about 0.59 ms.

The drafter's conditional acceptance on code is flat over its block (0.88, 0.82, 0.86, 0.85, 0.82, 0.85,
0.81), so the seventh draft is emitted 30% of the time and still pays for its row; an eighth would break
even. The block's depth is at its optimum, and the big kernels already read weights at a rate near the
card's memory bandwidth. What was left to gain is in special cases: copies, the cache, several
conversations.

## Settings tried and rejected

91 prompts, thinking off, temperature 0, against controls on both sides (code moves about 3% between two
runs of the same setting).

| Setting | Result |
|---|---|
| `draft-window: fixed` | prose 9% slower, nothing gained |
| `draft-min-accept: 1.8` | code 22% slower, prose 25% slower |
| `draft-depth0: on` | no effect for one conversation |
| `draft-hybrid-match: 4` | edits slower than without the lookup |
| `draft-hybrid-match: 12`, `16`, `24` | the same as the default 8 at 12, less gain above |
| `num-speculative-tokens: 15` (the drafter at a 16-row block) | code 4% slower: the drafter runs off its trained block |
| `draft-coupling: on`, `draft-verify: block` or `traversal` | refused: this drafter cannot couple |
| `draft-suffix: on` | refused with a block drafter; `draft-hybrid` is the lookup that works beside one |

## Settings kept

- `draft-window: adaptive`: each conversation verifies as many of the drafter's tokens as its recent
  acceptance pays for. Prose gains most from it.
- `draft-hybrid: on`: where the last eight tokens occurred earlier in the conversation, the step verifies
  the continuation of that earlier occurrence instead of the drafter's proposal. A copy (an edit
  re-emitting a region, a quoted block) then lands a whole window a step.
- `checkpoint-draft-window: true`: the drafter's 2,048-token window is stored with the prompt checkpoints.
  Without it a cache hit stops 2,048 tokens short and re-reads them to refill the drafter.
- `num-speculative-tokens: 15` with `draft-short-from: 1` (patch 4), and `draft-hybrid-agree: 1` (patch 6).

## Patch 4: the drafter's trained block under a wider window

The lookup's proposal is cut to the verify window, and the window is the drafter's block: seven tokens. A
copy runs much longer than that. Raising `num-speculative-tokens` to 15 widens the window but also makes the
drafter run a 16-row block it was not trained at.

The shared DFlash2 code in radiance has a "short block": a second, shorter query pass that
`--draft-short-from N` switches to from N conversations on. The Qwen4 plugin did not declare one. With the
patch, when the window is wider than the trained block, the trained block is declared as the short block.
`num-speculative-tokens: 15` with `draft-short-from: 1` then runs the drafter at its trained 8 rows (seven
proposals) at all times, and the rows 9 to 16 of a step are there for the lookup. Patch 3 makes those rows
cheap in the connection read.

## Patch 5: the delta net's one-launch update under the wider window

The first measurement of patch 4 cost 2% on new code although nothing about a 7-draft step had changed. A
per-op profile of the same build at both windows showed one difference: the delta net's update, one launch
a layer at a 7-token window (`gdn_conv_recurrent_update_had`, 0.85 ms a step), had become three
(`gdn_recurrent_update`, `gdn_conv_update` and a quantiser, 1.16 ms).

The plugin switched the one-launch form off for a whole deployment whenever the window was deeper than its
eight register rows. The kernel's launcher, by its own comment and code, takes a deeper cache on any step
whose rows fit, and the plugin already chooses per step. The patch adds `GdnQ::Config::fold_deep`, which
keeps the one-launch form declared under a deeper window and issues it for the steps of eight rows or
fewer; the Qwen4 plugin sets it. The step is back at 11.71 ms, the same as at the 7-token window.

## Patch 6: `--draft-hybrid-agree N`

With the lookup on, two of eight new-code prompts behind a 29K-token code context were 3 to 6% slower, at
every match length up to 16. In a context full of similar code a long match is often a look-alike and not a
copy in progress, and the lookup's proposal displaces a drafter proposal that would have been right.

The scheduler has both proposals in hand when it chooses. With `--draft-hybrid-agree N` it takes the
lookup's only when its first N tokens are the drafter's own first N. 0, the default, is the behaviour of
2.5.0.

| Agree | Code (91 prompts) | Edits | Long context: new code | Long context: rework |
|---|---|---|---|---|
| patches 1 and 2 only, 7-token window | 374.5 / 373.4 | 494.9 / 490.9 | 417.0 / 408.0 | 350.5 / 353.5 |
| 0 | 366.7 | 632.7 | 406.5 | 559.8 |
| **1** | **373.0** | **614.7** | **412.2** | **570.6** |
| 2 | 368.9 | 623.6 | 413.5 | 544.6 |
| 3 | 371.9 | 610.9 | 412.3 | 501.1 |

One run each on `-w3`; the first row is the control before and after. Code moves 1 to 2% between runs, so
the table supports "1 is no worse than 0 on code and keeps the gain", not a ranking of 1 against 2. It does
not show the lookup to be free on new code: in the release measurement (RESULTS.md) the default preset
wrote code at 364.9 tok/s against 373.0 for the plain preset on the same image, and over all the runs of
both the gap is 0 to 2%. At 3 the drafter's
third token is too often not the copy's and the rework gain goes.

## The wide setup against patches 1 and 2 alone

`num-speculative-tokens: 15`, `draft-window: adaptive`, `draft-short-from: 1`, `draft-hybrid: on`,
`draft-hybrid-agree: 1`, `checkpoint-draft-window: true` (what `run.sh` sets by default), development
images, thinking off, temperature 0. "Before" is patches 1 and 2 with the adaptive window only.

| | Before | Wide setup |
|---|---|---|
| New code, 91-prompt set | 370 to 380 tok/s over the day | 365 to 373 |
| File edits | 491 to 501 | 615 |
| Tool calls / prose | 351 / 256 | 359 / 257 |
| Behind a 29K-token code context: new code | 408 to 419 | 412 |
| Behind it: reworking code from the context | 351 | 571 |
| First token of an agent-like turn (`tools/turns.py`) | 0.36 s | 0.17 s |
| Total at 1 / 2 / 4 conversations (`tools/concprof.py`) | 401 / 567 / 803 | 398 / 606 / 794 |

- `tools/longctx.py`: eight new-code tasks and six tasks that rework code from a 29,493-token context of
  Python standard-library source. Three of the eight new-code prompts vary 10 to 20% from run to run (the
  adaptive window makes the text non-reproducible), so that column is good to about 2%.
- `tools/turns.py`: a growing conversation, eight turns of about 700 new tokens each. A turn resumes at
  the last 2,048-token checkpoint and re-reads what follows, so the first token is not the 0.04 s of an
  exact repeat. `prefix-resume: nearest` brought it to 0.12 s here (the turn resumes at its tail snapshot);
  it is not in `run.sh` because it was not run through the coding-agent test. Add it with
  `EXTRA='    prefix-resume: nearest'`.
- Two conversations gain from patch 3 (a 16-row step). Four are 1 to 3% slower with the wide setup than
  without (794 against 803; 777 and 793 in two other runs).

## Costs and things observed

- **New code with nothing to copy: 0 to 2% slower** with the lookup on than without. After a long match
  the engine cannot issue the next step ahead (about 0.1 to 0.2 ms on the code panel's step), and a
  look-alike match that passes the agreement check can still replace a better draft.
- **Four conversations at once: about 1 to 3% slower** with the wide setup. Patch 3 alone and the lookup at
  the 7-token window are level there.
- **After a cache hit with `checkpoint-draft-window`, the drafter accepts a little less on some texts.**
  One of the eight long-context prompts is 512 to 514 tok/s in every run with it and 536 to 539 without,
  two are 1% lower, one 2% higher, the same in every run. This is stock 2.5.0 behaviour. The first token of
  the turn is 0.2 to 0.3 s earlier, which outweighs it for any answer of ordinary length.
- **Thinking text is not helped.** In the coding-agent session three quarters of the tokens are thinking
  text, which the drafter predicts worse than code (first draft accepted 69% of the time against 88%; 3.0
  tokens a step over the session). None of the patches target it.
- The lookup holds back the engine's "step issued ahead" after a long match, which costs about 0.1 ms on
  those steps.

## Numerics

`tools/numdiff.py`, 40 prompts of 400 tokens with log-probabilities, positions where two answers still
share their context:

| Pair | Identical answers | A first difference every | Mean abs. difference | 99th percentile | Largest |
|---|---|---|---|---|---|
| patches 1+2 against itself, two runs | 26 of 40 | 849 positions | 0.0013 | 0.039 | 0.46 |
| patches 1+2 against all six, 7-token window | 27 of 40 | 942 | 0.0015 | 0.044 | 0.71 |
| wide window: three-launch update against one-launch (patch 5) | 23 of 40 | 675 | 0.0019 | 0.064 | 0.60 |
| patches 1+2, 7-token window, against all six, wide setup | 23 of 40 | 699 | 0.0022 | 0.076 | 0.44 |

With the adaptive window a build does not repeat its own text at temperature 0 (first row). The six-patch
build is about as far from the two-patch build as that. This is not a proof of equal quality; the
coding-agent run in RESULTS.md is the check of the served model.
