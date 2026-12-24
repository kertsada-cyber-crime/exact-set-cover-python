"""Exact minimum set cover solver (Python, standard library only).

Reads one batch of set cover instances from a file and writes one answer
per instance: the fewest subsets covering the universe, or -1 if impossible.

Usage by the grader: python3 -P -s main.py
  reads  $MAKEFUN_INPUT_DIR/<id>.in (or /input/<id>.in)
  writes $MAKEFUN_OUTPUT_DIR/<id>.out (or /output/<id>.out)
With no input directory present, reads stdin and writes stdout instead
(so the listing's local check also works).

Method (original): iterative-deepening depth-first search from below.
  * bitmask integers for subsets (U <= 40 fits in one int)
  * preprocessing: dedup, drop empty and dominated subsets, forced subsets
    (an element covered by exactly one subset must take it), repeated
  * greedy upper bound (deterministic, two tie-break orders)
  * lower bound = max(ceil(remaining / largest subset), packing bound,
    largest-subsets-sum bound); the packing bound counts elements no two
    of which share a subset, each needing its own subset
  * search for a cover of k = LB, LB+1, ... subsets, branching on the
    uncovered element with the fewest candidate subsets, pruning with the
    lower bound, memoising failed (remaining-mask, depth) states
"""

import os
import sys


def _reduce(masks, full, U):
    """Apply forced-subset + dominance reductions.

    Returns (taken, full, masks) or None if the instance is impossible.
    `taken` counts subsets forced in; `full` is the still-uncovered mask.
    """
    taken = 0
    # Deduplicate: identical subsets are one subset (dominance below must
    # not drop every copy of a duplicated mask).
    masks = list(dict.fromkeys(m for m in masks if m & full))
    while True:
        masks = [m for m in masks if m & full]
        if full == 0:
            return taken, full, masks
        if not masks:
            return None
        union = 0
        for m in masks:
            union |= m
        if union & full != full:
            return None
        # Drop dominated subsets: a strict subset of another is never needed.
        n = len(masks)
        keep = []
        for i in range(n):
            a = masks[i]
            dominated = False
            for j in range(n):
                if i != j and a != masks[j] and a | masks[j] == masks[j]:
                    dominated = True
                    break
            if not dominated:
                keep.append(a)
        masks = keep
        # Forced subsets: an element covered by exactly one subset.
        cover_count = [0] * U
        only = [0] * U
        for m in masks:
            mm = m & full
            while mm:
                lsb = mm & -mm
                e = lsb.bit_length() - 1
                cover_count[e] += 1
                only[e] = m
                mm ^= lsb
        forced_set = set()
        for e in range(U):
            if full >> e & 1 and cover_count[e] == 1:
                forced_set.add(only[e])
        if not forced_set:
            return taken, full, masks
        forced = 0
        for m in forced_set:
            forced |= m
        taken += len(forced_set)
        full &= ~forced


def _greedy(full, masks):
    """Deterministic greedy cover size (upper bound), or None."""
    rem = full
    n = 0
    while rem:
        best = 0
        best_cov = 0
        for m in masks:
            c = (m & rem).bit_count()
            if c > best_cov:
                best_cov = c
                best = m
        if best_cov == 0:
            return None
        rem &= ~best
        n += 1
    return n


def _packing(rem, conf):
    """Greedy packing bound: elements pairwise sharing no subset."""
    n = 0
    m = rem
    while m:
        lsb = m & -m
        e = lsb.bit_length() - 1
        n += 1
        m &= ~conf[e]
    return n


def _solve_one(U, raw_masks):
    full = (1 << U) - 1
    union = 0
    for m in raw_masks:
        union |= m
    if union & full != full:
        return -1

    red = _reduce(raw_masks, full, U)
    if red is None:
        return -1
    taken, full, masks = red
    if full == 0:
        return taken
    if not masks:
        return -1

    # Renumber elements so the least-conflicted come first: the tight
    # lowest-first packing loop then picks min-conflict elements first.
    # NOTE: `full` here is the still-uncovered mask after reduction, so
    # the universe itself must be permuted along with the masks.
    _conf0 = [0] * U
    for m in masks:
        mm = m & full
        while mm:
            lsb = mm & -mm
            e = lsb.bit_length() - 1
            _conf0[e] |= mm
            mm ^= lsb
    _perm = sorted(range(U), key=lambda e: (_conf0[e] & full).bit_count())
    _pos = [0] * U
    for _new, _e in enumerate(_perm):
        _pos[_e] = _new
    _masks2 = []
    for m in masks:
        mm = m & full
        nm = 0
        while mm:
            lsb = mm & -mm
            e = lsb.bit_length() - 1
            nm |= 1 << _pos[e]
            mm ^= lsb
        _masks2.append(nm)
    masks = _masks2
    _new_full = 0
    _fm = full
    while _fm:
        _lsb = _fm & -_fm
        _e = _lsb.bit_length() - 1
        _new_full |= 1 << _pos[_e]
        _fm ^= _lsb
    full = _new_full

    # Conflict masks: conf[e] = elements sharing a subset with e.
    # Symmetric here: both packing directions below need it.
    conf = [0] * U
    for m in masks:
        mm = m & full
        while mm:
            lsb = mm & -mm
            e = lsb.bit_length() - 1
            conf[e] |= m & full
            mm ^= lsb

    # Candidates per element: static lists of subset indices, and the
    # static candidate count used as a cheap most-constrained proxy.
    cand_lists = [[] for _ in range(U)]
    for i, m in enumerate(masks):
        mm = m & full
        while mm:
            lsb = mm & -mm
            e = lsb.bit_length() - 1
            cand_lists[e].append(i)
            mm ^= lsb
    cand_lists = [tuple(c) for c in cand_lists]
    static_deg = [len(c) for c in cand_lists]

    sizes = sorted(((m & full).bit_count() for m in masks), reverse=True)
    max_size = sizes[0]

    # Upper bound: greedy under two deterministic mask orders.
    ub = None
    for order in (masks, sorted(masks, key=lambda m: (m & full).bit_count())):
        g = _greedy(full, order)
        if g is not None and (ub is None or g < ub):
            ub = g
    if ub is None:
        return -1

    # Lower bounds at the root.
    rem_bits = full.bit_count()
    lb = (rem_bits + max_size - 1) // max_size
    pk = _packing(full, conf)
    if pk > lb:
        lb = pk
    # Largest-subsets-sum bound: fewest largest subsets whose sizes sum
    # to at least the number of uncovered elements.
    s = 0
    cnt = 0
    for sz in sizes:
        s += sz
        cnt += 1
        if s >= rem_bits:
            break
    if cnt > lb:
        lb = cnt
    if lb >= ub:
        return taken + ub

    failed = {}
    masks_l = masks
    cand_l = cand_lists
    deg_l = static_deg
    conf_l = conf
    failed_l = failed

    # Iterative deepening: is there a cover of at most `limit` subsets?
    # A failed (rem, depth) stays failed for every smaller depth too, so
    # the memo is kept across levels, not cleared.
    def search(rem, depth):
        if rem == 0:
            return True
        if depth == 0:
            return False
        f = failed_l.get(rem)
        if f is not None and depth <= f:
            return False
        pc = rem.bit_count()
        # Lower bound prune: ceil(pc / largest subset) and packing bound.
        # max_size is the largest subset overall, a valid cap on the new
        # coverage of any subset at any node.
        lbound = (pc + max_size - 1) // max_size
        pk2 = _packing(rem, conf_l)
        # Second packing pass from the highest element down.
        _m2 = rem
        _n2 = 0
        while _m2:
            _e2 = _m2.bit_length() - 1
            _n2 += 1
            _m2 &= ~conf_l[_e2]
        if _n2 > pk2:
            pk2 = _n2
        if pk2 > lbound:
            lbound = pk2
        if lbound > depth:
            if f is None or depth > f:
                failed_l[rem] = depth
            return False
        # Branch on the uncovered element with fewest subsets covering it
        # (static count as a cheap proxy for the live count).
        best_e = -1
        best_deg = 1 << 30
        mm = rem
        while mm:
            lsb = mm & -mm
            e = lsb.bit_length() - 1
            mm ^= lsb
            d = deg_l[e]
            if d < best_deg:
                best_deg = d
                best_e = e
                if d == 1:
                    break
        # Live candidates for that element, best new coverage first;
        # duplicate and dominated candidates (one covering a subset of
        # another's new elements) are dropped.
        tried = set()
        order = []
        for j in cand_l[best_e]:
            cov = masks_l[j] & rem
            if cov:
                if cov == rem:
                    return True
                if cov not in tried:
                    tried.add(cov)
                    order.append((cov.bit_count(), cov, j))
        if not order:
            if f is None or depth > f:
                failed_l[rem] = depth
            return False
        order.sort(reverse=True)
        # Drop candidates whose new coverage is a subset of another's.
        keep = []
        for bc, cov, j in order:
            dominated = False
            for _bc2, cov2, _j2 in keep:
                if cov | cov2 == cov2:
                    dominated = True
                    break
            if not dominated:
                keep.append((bc, cov, j))
        for _bc, cov, j in keep:
            if search(rem & ~cov, depth - 1):
                return True
        if f is None or depth > f:
            failed_l[rem] = depth
        return False

    for k in range(lb, ub):
        if search(full, k):
            return taken + k
    return taken + ub


def solve_all(data):
    nums = list(map(int, data.split()))
    if not nums:
        return b""
    t = nums[0]
    pos = 1
    out = []
    for _ in range(t):
        U = nums[pos]
        M = nums[pos + 1]
        pos += 2
        masks = []
        for _ in range(M):
            k = nums[pos]
            pos += 1
            m = 0
            for _ in range(k):
                m |= 1 << nums[pos]
                pos += 1
            masks.append(m)
        out.append(str(_solve_one(U, masks)))
    return ("\n".join(out) + "\n").encode()


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    names = []
    try:
        names = sorted(os.listdir(in_dir))
    except OSError:
        names = []
    if names:
        in_path = os.path.join(in_dir, names[0])
        with open(in_path, "rb") as f:
            data = f.read()
        stem = names[0]
        if stem.endswith(".in"):
            stem = stem[:-3]
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, stem + ".out"), "wb") as f:
            f.write(solve_all(data))
    else:
        sys.stdout.buffer.write(solve_all(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
