"""Small deterministic numeric helpers used by the seed builders."""
from __future__ import annotations

import math
import random

from pdfreport.errors import ConfigError


def apportion(weights: list[float], total: int, floor: int = 0) -> list[int]:
    """Split `total` into integers proportional to `weights` (largest remainder), each at least `floor`."""
    n = len(weights)
    if total < floor * n:
        raise ConfigError(f"cannot give {n} parts at least {floor} from a total of {total}")
    spare = total - floor * n
    s = sum(weights)
    raw = [spare * w / s for w in weights]
    out = [int(math.floor(r)) for r in raw]
    order = sorted(range(n), key=lambda i: raw[i] - out[i], reverse=True)
    for i in order[: spare - sum(out)]:
        out[i] += 1
    return [floor + v for v in out]


def counts_for_mean(avgs: list[float], total: int, target_sum: float, floor: int = 1) -> list[int]:
    """Counts n_i >= floor summing to `total` so that sum(n_i * avgs_i) is close to `target_sum`.

    Uses an exponential tilt n_i ~ exp(-t * avg_i) and bisects on t.
    """
    lo, hi = min(avgs), max(avgs)
    target_mean = target_sum / total
    if not lo <= target_mean <= hi:
        raise ConfigError(f"target mean {target_mean:.1f} is outside the provider range {lo:.1f}-{hi:.1f}")
    scale = sum(avgs) / len(avgs) or 1.0

    def mean_for(t: float) -> tuple[list[int], float]:
        w = [math.exp(-t * (a - scale) / scale) for a in avgs]
        c = apportion(w, total, floor)
        return c, sum(n * a for n, a in zip(c, avgs)) / total

    a, b = -60.0, 60.0
    best = mean_for(0.0)
    for _ in range(80):
        mid = (a + b) / 2
        c, m = mean_for(mid)
        best = min(best, (c, m), key=lambda x: abs(x[1] - target_mean))
        if m > target_mean:
            a = mid
        else:
            b = mid
    return best[0]


def closest_counts(avgs: list[float], total: int, target_sum: float, floor: int = 1) -> list[int]:
    """Exhaustive version of `counts_for_mean` for a handful of providers: the counts n_i >= floor that sum to
    `total` and put sum(n_i * avgs_i) nearest to `target_sum` (ties: the most even split)."""
    import itertools
    k = len(avgs)
    spare = total - floor * k
    if spare < 0:
        raise ConfigError(f"cannot give {k} parts at least {floor} from a total of {total}")
    best = None
    for cuts in itertools.combinations(range(spare + k - 1), k - 1):
        parts = [b - a - 1 for a, b in zip((-1, *cuts), (*cuts, spare + k - 1))]
        counts = [floor + v for v in parts]
        key = (abs(sum(n * a for n, a in zip(counts, avgs)) - target_sum), max(counts))
        if best is None or key < best[0]:
            best = (key, counts)
    return best[1]


def integers_with_sum(rng: random.Random, n: int, total: int, lo: int = 1, hi: int | None = None,
                      spread: float = 0.5) -> list[int]:
    """n integers in [lo, hi] that sum to exactly `total`, with a lognormal-looking spread."""
    if n == 0:
        if total:
            raise ConfigError("cannot place a non-zero total on zero items")
        return []
    if total < lo * n or (hi is not None and total > hi * n):
        raise ConfigError(f"total {total} cannot be split into {n} values within [{lo}, {hi}]")
    out = apportion([math.exp(rng.gauss(0, spread)) for _ in range(n)], total, lo)
    if hi is not None:                       # push any excess above `hi` onto items with room
        excess = 0
        for i, v in enumerate(out):
            if v > hi:
                excess += v - hi
                out[i] = hi
        i = 0
        while excess:
            room = min(excess, hi - out[i % n])
            out[i % n] += room
            excess -= room
            i += 1
    return out


def values_in_bins(rng: random.Random, counts: list[int], edges: list[float], total: int) -> list[int]:
    """Integer values, `counts[k]` of them inside bin k, summing to `total`.

    `edges` has len(counts)-1 interior boundaries; the first bin starts at 20 and the last ends
    one bin width above the last edge. Values stay one dollar inside each boundary.
    """
    width = (edges[-1] - edges[0]) / (len(edges) - 1)
    bounds = [20.0, *edges, edges[-1] + width]
    spans = [(math.floor(bounds[k]) + 1, math.ceil(bounds[k + 1]) - 1) for k in range(len(counts))]
    lows = [lo for (lo, _), c in zip(spans, counts) for _ in range(c)]
    highs = [hi for (_, hi), c in zip(spans, counts) for _ in range(c)]
    if not sum(lows) <= total <= sum(highs):
        raise ConfigError(f"total {total} is outside the achievable range {sum(lows)}-{sum(highs)} for the bins")
    pos = [rng.random() for _ in lows]
    a, b = -1.0, 1.0
    for _ in range(60):                      # shift every position by the same amount until the sum fits
        mid = (a + b) / 2
        s = sum(lo + min(1.0, max(0.0, p + mid)) * (hi - lo) for p, lo, hi in zip(pos, lows, highs))
        a, b = (mid, b) if s < total else (a, mid)
    vals = [int(round(lo + min(1.0, max(0.0, p + a)) * (hi - lo))) for p, lo, hi in zip(pos, lows, highs)]
    step = 1 if sum(vals) < total else -1
    i = 0
    while sum(vals) != total:                # fix the rounding residue one dollar at a time
        j = i % len(vals)
        if lows[j] <= vals[j] + step <= highs[j]:
            vals[j] += step
        i += 1
    return vals
