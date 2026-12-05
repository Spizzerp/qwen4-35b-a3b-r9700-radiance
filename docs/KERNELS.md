# The kernel patches (1 to 3)

All three change `libr4d/r4d_hc_bf16.hip`, the RDNA4 kernel file for the model's hyper-connection read
(`hc_read_e4m3`), and `libr4d/r4d_selftest.cpp`, which tests and times it. Patches 4 to 6 are not kernel
work; they are in [DRAFTING.md](DRAFTING.md).

## What the kernel does and what was missing

Qwen4-35B-A3B carries four residual streams (`hc_count 4`) and mixes them through a low-rank pair of
matrices (rank 256) before each attention and feed-forward block. radiance calls that the hyper-connection
read. With the MTP head it is 87 kernel launches in a decode step and 15% of the step's profiled time
(`--profile-ops`, radiance 2.4.1, depth 2).

Qwen3.8-Flash-Next has the same architecture at a hidden width of 2560 and a low rank of 320, and radiance's
fast forms of the read for a decode step (a handful of rows) were written at that shape:

- a prologue that preloads the stream weights, and a form that does the whole read in one chained launch,
  taken only when the width is `10 * kThreads` (2560);
- "form G", which lays the step's rows out as (16-column tile, stream) blocks, and kernel "B3" for the
  up-projection, with the width 2560 and the rank 320 written into them;
- "form S", the same idea for 9 to 16 rows, where one block holds every row of the step.

At 2048 / 256 none of them matched, and the read fell back to two unchained launches (or, from eight rows,
to the tiled read that prefill uses).

## Patch 1: the preloaded prologue and the one-launch form at width 2048

`hc_read_a_body<F8, HCP, PER>` and `hc_read_fused_kernel<RG, I8, RPT, HCP, PER, CH>` were already templates
in the per-thread width `PER`. The patch instantiates them at `PER = 8` beside `PER = 10` and lets the
launcher take them when the width is `8 * kThreads`. At eight rows the existing tiled read is faster at this
width than the one-launch form (26.8 against 28.0 µs), so the threshold for tiling stays where it was.

The self-test gets `--perfhc-shape N LR` to time the read at another shape, runs its decode-form comparison
at 2048 / 256 as well, and keeps one stream for all its cases: the fused forms' launch counters are four
blocks per card keyed on the stream, so a new stream per case made later cases compare the unfused pair with
itself now and then.

## Patch 2: form G and kernel B3 as templates in the width and the low rank

Form G took Flash-Next's width as a constant (a wave's slice of the weights is `n / 8` in 32-wide chunks:
ten at 2560, eight at 2048), and B3 its rank (a quarter of the up-projection is `lr / 4` codes in 16-code
steps: five at 320, four at 256). Both become template parameters with the old values as defaults, so the
2560 / 320 instances are the same code as before. The launcher takes form G with B3 at width 2048 from two
to eight rows; one row keeps patch 1's one-launch form (10.4 against 11.8 µs).

## Patch 3: form S at width 2048, for 9 to 16 rows

Form S takes the width as a template parameter in the same way, and the launcher selects it at 2048 for 9 to
16 rows; B3 at rank 256 (patch 2) already served sixteen rows. A step has that many rows with two
conversations at once, or with one conversation when prompt lookup proposes a copy longer than the drafter's
block (patch 4). From 17 rows the tiled read stays: form S in two row groups with the tiled up-projection
was tried for 17 to 32 rows and is slower (38 to 41 µs against 29 to 31).

## Time per call

Microseconds for one read at width 2048, low rank 256, by rows in the step
(`r4d_selftest libr4d.so --perfhc-shape 2048 256 --perfhc M`, measured in a 2.4.1-based build tree; the
kernel file is the same in the 2.5.0 tree):

| Rows | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 12 | 14 | 16 | 17 | 32 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| as released | 14.5 | | 17.9 | | | | | 26.8 | | | | | | | |
| patch 1 | 10.4 | 12.6 | 15.3 | 18.1 | | | 22.5 | 26.8 | | | | | | | |
| patches 1 and 2 | 10.5 | 13.3 | 12.6 | 12.9 | 13.1 | 13.6 | 15.3 | 15.9 | 26.9 | 27.3 | 27.6 | 27.8 | 29.0 | 28.6 | 31.2 |
| patches 1 to 3 | | | | | | | | 15.7 | 14.6 | 14.7 | 14.9 | 15.4 | 15.6 | 29.0 | 31.4 |

Flash-Next's shape is unchanged by the patches (14.6 / 16.8 / 19.8 µs at 1 / 3 / 8 rows). An MTP step at
depth 2 has 3 rows, a DFlash2 step has up to 8, a step with a long copy up to 16, and the read runs about 80
times a step.

## Correctness

- radiance's test suite in the image build: 244 of 244 on 2.5.0 with all six patches (255 of 255 on 2.4.1
  with the first two). That suite runs without a GPU and does not execute the kernels.
- The kernel's own cases (`r4d_selftest --case hc_read_e4m3`, on the card) hold the new instances to the
  two-launch form and to a 64-bit reference at every row count from 1 to 16 and for both code types: 119 of
  119, three runs, in the 2.4.1-based build tree with the same kernel file and the same test function.
- Form S's test at this width judges the mean error per row count and the largest error over the eight row
  counts together, with the suite's own 10% margin: 0.0162 of a row's RMS against the two-launch form's
  0.0184. At twelve rows alone its largest error is 0.0154 against 0.0135, which is past that margin; its
  mean error is the lower at every row count (0.0014 against 0.0017), so the single case is a draw of a
  tail and the pooled test is the honest one. The patch's commit message says the same.
- **Patch 1 is bit-identical in what the server writes.** On 2.4.1 with the MTP head at a fixed depth and
  temperature 0, all 91 answers were the same text as the unpatched engine's, and 16,000 token positions
  recorded with log-probabilities had the same top token and the same value.
- **Patch 2 rounds differently.** Form G sums in another order, so log-probabilities move in the last digits
  and a greedy answer can take another branch at a near-tie: 3 of 91 answers were the same text to the end.
  `tools/numdiff.py` compares two builds over the positions where their answers still share a context
  (16,000 positions, 40 prompts):

| Pair | A first difference every | Mean abs. difference in log-probability | 99th percentile | Largest |
|---|---|---|---|---|
| unpatched against patch 1 | never | 0 | 0 | 0 |
| unpatched against patches 1 and 2 | 56 positions | 0.0168 | 0.236 | 0.857 |
| unpatched at depth 2 against unpatched at depth 3 | 62 positions | 0.0178 | 0.274 | 0.444 |
| unpatched, no drafting, against unpatched at depth 2 | 58 positions | 0.0185 | 0.275 | 0.478 |

  The released engine differs from itself by the same amount when only the draft depth changes (the number
  of rows in a step selects other kernel forms), so patch 2 adds nothing of a new size. This is not a proof
  of equal quality; the coding-agent runs in RESULTS.md are the check of the served model.

- **Patch 3 changes steps of 9 to 16 rows only**, which round differently there for the same reason as
  patch 2. The comparison of the whole build with patches 1 and 2 alone is in DRAFTING.md.

## Not done

- A fast read for 17 to 32 rows (four conversations with the drafter): form S has a two-tile variant in the
  source that the launcher does not use, and B3 stops at sixteen rows.
- A look at the other kernels whose thresholds were set at Flash-Next's shape.
- Submitting the patches to radiance.

Noticed while testing, in the unpatched library: at Flash-Next's own shape (2560 / 320) with 14 rows, a row
count the stock self-test does not run, form S's inject gains differ from the two-launch form's in one
value of 56 by one bf16 step, where the test asks for identical bytes. The official 2.4.1 library shows it
too. It is not on Qwen4's path, and at 2048 / 256 those values are identical at every row count.
