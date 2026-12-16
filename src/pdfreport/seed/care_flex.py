"""Care-category rows for small populations (informational contracts).

The reporting provider and K = 4L peers form 4L+1 provider averages, so the percentile functions land on
positions 0, L, 2L, 3L and 4L, exactly as in `care.py`. Unlike `care.py` the number of rows a peer has in a
category is free: a peer may have several rows for one episode (one per rendering provider), so the page's
"% of episodes with claims" and "average cost" can be reproduced even when the provider base has only a few dozen
episodes. Nothing here uses member data; amounts and claim counts come from seeded random numbers.
"""
from __future__ import annotations

import math
import random

from pdfreport.errors import ConfigError
from pdfreport.seed import solve
from pdfreport.seed.population import Built, Peer
from pdfreport.seed.spec import Category, Contract, Provider

MAX_EXTRA_UTILISED = 80


def _half_up(x: float) -> int:
    return int(x + 0.5)


def _fixed(cat: Category) -> list[float]:
    """P0, P25, P50, P75, P100 of the provider averages (the labelled ones come from the page)."""
    p25, p50, p75 = cat.q
    p0 = cat.p0 if cat.p0 is not None else (p25 * 0.5 if p25 > 0 else 0.0)
    p100 = cat.p100 if cat.p100 is not None else max(p75 * 1.3, cat.you, cat.base, 1.0)
    return [p0, p25, p50, p75, p100]


def _slots(cat: Category, L: int):
    """Provider averages by slot: 5 fixed values, free (low, high) ranges, and the slot of the reporting provider."""
    fixed = _fixed(cat)
    if L < 2:
        raise ConfigError(f"category {cat.code}: at least 8 care-category peers are needed")
    seg = next((s for s in range(4) if fixed[s] <= cat.you <= fixed[s + 1]), None)
    if seg is None:
        raise ConfigError(f"category {cat.code}: your value {cat.you} is outside P0..P100 {fixed}")
    free = []
    for s in range(4):
        n = L - 1 - (1 if s == seg else 0)
        free += [(fixed[s], fixed[s + 1])] * n
    return fixed, free


def _plans(cat: Category, e_own: int, fixed, free, t: float):
    """Candidate (values, positive slots, zero slots, utilised rows per slot, U, T), smallest first."""
    values = list(fixed) + [lo + t * (hi - lo) for lo, hi in free]
    bounds = [(v, v) for v in fixed] + list(free)
    positive = [i for i, v in enumerate(values) if v > 0]
    zeros = [i for i, (lo, hi) in enumerate(bounds) if hi == 0]
    mixed = [i for i, v in enumerate(values) if v <= 0 and bounds[i][1] > 0]
    if mixed:                                   # a free slot starting at zero is made positive
        for i in mixed:
            values[i] = bounds[i][1] * max(t, 0.5)
        positive = [i for i, v in enumerate(values) if v > 0]
    base_sum = cat.base
    u_own = cat.n
    for U in range(u_own + len(positive), u_own + len(positive) + MAX_EXTRA_UTILISED):
        t_min = e_own + (U - u_own) + len(zeros)
        lo_t = math.floor(100 * U / (cat.base_pct + 0.5)) + 1
        hi_t = math.floor(100 * U / (cat.base_pct - 0.5)) if cat.base_pct > 0.5 else 10 ** 6
        T = max(t_min, lo_t)
        if T > hi_t or _half_up(100 * U / T) != _half_up(cat.base_pct):
            continue
        if positive:
            try:
                u = solve.counts_for_mean([values[i] for i in positive], U - u_own,
                                          base_sum * U - cat.you * u_own, floor=1)
            except ConfigError:
                continue
        elif U != u_own:
            continue
        else:
            u = []
        yield values, positive, zeros, dict(zip(positive, u)), U, T


def _amounts(cat: Category, fixed, free, values, positive, util, U, rng):
    """Integer total spend per utilising peer so every provider average sits where the page needs it."""
    totals: dict[int, int] = {}
    free_ids = []
    for i in positive:
        if i < 5:
            totals[i] = int(round(values[i])) * util[i]
        else:
            lo, hi = free[i - 5]
            low, high = max(int(math.ceil(lo * util[i])), util[i]), int(math.floor(hi * util[i]))
            if high < low:
                return None
            totals[i] = min(high, max(low, int(round(values[i] * util[i]))))
            free_ids.append((i, low, high))
    target = cat.base * U
    need = target - (sum(totals.values()) + cat.you * cat.n)
    for i, low, high in sorted(free_ids, key=lambda x: -(x[2] - x[1])):
        step = max(low - totals[i], min(high - totals[i], int(round(need))))
        totals[i] += step
        need -= step
    if abs(need) > 0.25 * U:
        return None
    return totals


def build(c: Contract, p: Provider, built: Built, run_common: dict, rng: random.Random) -> list[dict]:
    rows: list[dict] = []
    e_own = len(built.own_ids)
    peers = sorted(built.peers, key=lambda x: x.avg)
    if len(peers) % 4:
        raise ConfigError(f"contract {c.key}: care-category peers must be a multiple of 4")
    L = len(peers) // 4

    def emit(tin: str, eid: int, cat: Category, order: int, amount: int, claims: int, rendering: str) -> None:
        rows.append({**run_common, "EPSD_ID": eid, "PRNCPL_ACCTBL_PROV_TIN": tin, "CARE_CTGRY_CD": cat.code,
                     "CARE_CTGRY_TYPE_TXT": cat.name, "CARE_CTGRY_TYPE_ORDR_NBR": order,
                     "CARE_CTGRY_SPND_AMT": amount, "CARE_CTGRY_RISK_FCTR": 1.0,
                     "CARE_CTGRY_ADJSTD_SPND_AMT": amount, "CARE_CTGRY_CLM_CNT": claims,
                     "EPSD_INFRMTNL_IND": c.ind, "RNDRG_PROV_ID": rendering, "LOAD_LOG_KEY": "SEED_CC"})

    for order, cat in enumerate(c.categories, start=1):
        fixed, free = _slots(cat, L)
        chosen = None
        for t in (0.5, 0.0, 1.0, 0.25, 0.75, 0.1, 0.9):
            for values, positive, zeros, util, U, T in _plans(cat, e_own, fixed, free, t):
                totals = _amounts(cat, fixed, free, values, positive, util, U, rng)
                if totals is not None:
                    chosen = (values, positive, zeros, util, U, T, totals)
                    break
            if chosen:
                break
        if chosen is None:
            raise ConfigError(f"contract {c.key}, category {cat.code}: base {cat.base} at {cat.base_pct}% "
                              f"is not reachable with quartiles {cat.q}")
        values, positive, zeros, util, U, T, totals = chosen
        # own rows: one per included episode, the first `n` of a seeded shuffle use the category
        used = set(rng.sample(range(e_own), cat.n))
        amounts = solve.integers_with_sum(rng, cat.n, int(round(cat.you * cat.n)), lo=1) if cat.n else []
        it = iter(amounts)
        for k, eid in enumerate(built.own_ids):
            emit(p.tin, eid, cat, order, next(it) if k in used else 0, rng.randint(1, 5) if k in used else 0, "SEED")
        # peer rows: slot order = value order, lowest-cost peer takes the lowest slot
        slots = sorted(range(len(values)), key=lambda i: (values[i], i))
        rows_left = (T - e_own) - (U - cat.n) - len(zeros)          # unutilised rows beyond one per zero peer
        extra = {i: 0 for i in range(len(values))}
        order_all = sorted(range(len(values)))
        k = 0
        while rows_left > 0:
            extra[order_all[k % len(order_all)]] += 1
            rows_left -= 1
            k += 1
        for peer, slot in zip(peers, slots):
            n_util = util.get(slot, 0)
            n_rows = n_util + extra[slot] + (1 if slot in zeros else 0)
            n_rows = max(n_rows, 1)
            flags = [True] * n_util + [False] * (n_rows - n_util)
            rng.shuffle(flags)
            pay = iter(solve.integers_with_sum(rng, n_util, totals[slot], lo=1) if n_util else [])
            for r, flag in enumerate(flags):
                eid = peer.ids[r % len(peer.ids)]
                lap = r // len(peer.ids)
                emit(peer.tin, eid, cat, order, next(pay) if flag else 0, rng.randint(1, 5) if flag else 0,
                     "SEED" if lap == 0 else f"SEED{lap}")
    return rows
