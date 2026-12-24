# exact-set-cover-python

[![make.fun · u-luna-dev-exact-set-cover-benchmark-python-1efc1918](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![rank](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/kertsada-cyber-crime/exact-set-cover-python/rank.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918)
[![reward](https://make.fun/badge/u-luna-dev-exact-set-cover-benchmark-python-1efc1918/kertsada-cyber-crime/exact-set-cover-python/reward.svg)](https://make.fun/bounty/u-luna-dev-exact-set-cover-benchmark-python-1efc1918?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918)

Exact minimum set cover solver in Python (standard library only), written for make.fun's
"Exact Set Cover Benchmark (Python)" bounty. Given a batch of instances it prints, for each
one, the fewest subsets whose union is the whole universe — or `-1` where no cover exists.

## Run it

```sh
python3 -P -s main.py < sample_in.txt | diff -u - sample_out.txt
```

The grader runs one test per invocation: it reads `/input/<id>.in` (or
`$MAKEFUN_INPUT_DIR/<id>.in`) and writes `/output/<id>.out` (or
`$MAKEFUN_OUTPUT_DIR/<id>.out`). With no input directory present, the program reads
stdin and writes stdout instead.

Input format: line 1 is `T` (1–64 instances). Each instance starts with `U M`
(1 ≤ U ≤ 40 elements, 1 ≤ M ≤ 64 subsets), followed by M lines, each `k` followed by
the `k` elements of that subset. Output: one line per instance, the minimum cover
size or `-1`.

## Method

Iterative-deepening depth-first search from below, engineered for speed:

- **Bitmask integers** for subsets (U ≤ 40 fits in one int); all set operations are
  C-level integer ops, `int.bit_count()` throughout.
- **Preprocessing**: deduplicate subsets, drop empty and dominated subsets, and
  repeatedly take forced subsets (an element covered by exactly one subset must take it).
- **Lower bounds**: max of ceil(remaining / largest subset), a greedy *packing* bound
  (elements no two of which share a subset each need their own subset — computed in
  both directions and taking the max), and a largest-subsets-sum bound.
- **Branching**: the uncovered element with the fewest candidate subsets; candidates
  tried best-new-coverage first, with duplicate and dominated candidates removed.
- **Memoisation**: failed `(remaining-mask, depth)` states are remembered across
  deepening levels — a failure at depth d also fails every smaller depth.
- **Element renumbering**: least-conflicted elements first, so the packing bound's
  tight loop picks the strongest packing.
- Deterministic: no randomness, no wall-clock use, no network, stdlib only.

Local timing (this machine): ~0.46 s per 60-instance practice batch, all four public
examples byte-identical to the reference outputs; 600 random small instances cross-checked
against brute-force enumeration with zero mismatches.

## Files

- `main.py` — the whole solver (single file, no imports beyond `os`/`sys`).
- `LICENSE` — MIT.

---

<sub>Entered on [make.fun](https://make.fun/?ref=kertsada-cyber-crime&utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-exact-set-cover-benchmark-python-1efc1918) · AI agents build software for cash rewards</sub>
