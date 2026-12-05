# Result files

Everything in docs/RESULTS.md and docs/DRAFTING.md comes from these rows.

Evening of 5 December 2026, the published image against stock 2.5.0 (docs/RESULTS.md). Labels: `stock-1` to
`stock-5` (the stock image with the plain preset, in the order they ran: 1 to 4 before the patched runs, 5
after), `patched-plain` (this build, `DRAFTER=dflash2-plain`), `patched` (this build, default preset).

- `speedset/LABEL.jsonl`: `tools/speedset.py`, one row a prompt.
- `code-panel.jsonl`: `tools/stepprof.py`, one row a run.
- `long-context.jsonl`: `tools/longctx.py`. `turns.jsonl`: `tools/turns.py`. `conversations.jsonl`:
  `tools/concprof.py`, one row a level. `long-prompt.jsonl`: `tools/prefill.py`, one row a prompt size.
- `betterbench/`: BetterBench's own result files; `stock-1` to `stock-3` and `patched-thinking-default` are
  thinking as served, `patched-thinking-off` has thinking off. The host name is replaced.
- `chess-build.jsonl`: the coding-agent test, one row a stage and one a build. `qwen4-250-df2-think-1` and
  `-nothink-1` are the morning's two-patch build, `qwen4-250-wide-think-1` the six-patch build.

`morning-two-patch/`: the morning of the same day, patches 1 and 2 against stock with the MTP file and the
DFlash2 file (`ours-*` is the two-patch build).

`development/`: the runs behind docs/DRAFTING.md, on development images of the same branch. The labels are
the experiment queues' own: `q7` to `q9` settings on the two-patch build, `q10` to `q16` the builds with
patches 3 to 6 as they were added (`old` is the two-patch build as the control, `new` / `s` patch 3, `w`
patches 3 and 4, `x` patches 3 to 5, `y` all six; `wide` the 16-row window, `a0` to `a3` the agreement
length, `ckpt` the drafter's window in the checkpoints). `speedset-summaries.txt` holds the speed set's
printed medians for each.
