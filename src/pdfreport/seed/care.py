"""Care-category rows: the reporting provider plus a few peers whose order statistics match the page."""
from __future__ import annotations

import random

from pdfreport.errors import ConfigError
from pdfreport.seed import solve
from pdfreport.seed.population import Built, Peer
from pdfreport.seed.spec import Category, Contract, Provider

# Provider averages (the reporting provider plus its peers) are sorted; with 4L+1 of them the
# percentile functions land exactly on positions 0, L, 2L, 3L, 4L.


def _order_stats(cat: Category, L: int, on_top: bool = False) -> tuple[list[float], int | None, int]:
    """The 4L+1 provider averages implied by the quartile labels, with the reporting provider placed in."""
    p25, p50, p75 = cat.q
    p0 = cat.p0 if cat.p0 is not None else (p25 * 0.5 if p25 > 0 else 0.0)
    p100 = cat.p100 if cat.p100 is not None else max(p75 * 1.3, cat.you, cat.base, 1.0)
    f = [v for v in (p0, p25, p50, p75) for _ in range(L)] + [p100]
    if on_top:                       # the reporting provider is the highest; a peer just below can move freely
        f[4 * L] = max(cat.you, p75)
        f[4 * L - 1] = (p75 + f[4 * L]) / 2
        return f, None, 4 * L
    for j in range(1, 4 * L):
        if j % L and f[j - 1] <= cat.you <= f[j + 1]:
            f[j] = cat.you
            return f, (None if cat.p100 is not None else 4 * L), j
    raise ConfigError(f"category {cat.code}: cannot place your value {cat.you} among quartiles {cat.q}")


def _utilising(e_own: int, u_own: int, positives: int, zeros: int, e_p: int, e_z: int, base_pct: float) -> list[int]:
    """Candidate totals of utilising peer episodes that make the base percentage round to `base_pct`."""
    total = e_own + positives * e_p + zeros * e_z
    want = int(base_pct + 0.5)
    ideal = round(base_pct / 100 * total)
    lo, hi = u_own + positives, u_own + positives * e_p
    ok = [u for u in range(lo, hi + 1) if int(100 * u / total + 0.5) == want]
    return [u - u_own for u in sorted(ok, key=lambda u: abs(u - ideal))[:40]]


def _pivot(f: list[float], L: int, positive: list[int], counts_total: int, target: float,
           pivot_free: int | None, e_p: int) -> list[float] | None:
    """Tune one provider's average so the utilising-episode mean hits the base average."""
    pivots = ([pivot_free] if pivot_free is not None else []) + [i for i in reversed(positive) if i % L]
    for pv in pivots:
        if pv not in positive:
            continue
        for pattern in ("even", "inverse", "direct"):
            w = [1.0 if pattern == "even" else (1 / f[i] if pattern == "inverse" else f[i]) for i in positive]
            counts = dict(zip(positive, solve.apportion(w, counts_total, 1)))
            if any(c > e_p for c in counts.values()):
                continue
            x = (target - sum(counts[i] * f[i] for i in positive if i != pv)) / counts[pv]
            if f[pv - 1] <= x <= (f[pv + 1] if pv < 4 * L else float("inf")) and x > 0:
                g = list(f)
                g[pv] = x
                return g, counts
    return None


def _solve_category(cat: Category, e_own: int, L: int, max_e: int = 40):
    """Return (13 values, own slot, e_p, e_z, utilising count per peer slot, peer slots in order)."""
    try:
        return _solve(cat, e_own, L, False, max_e)
    except ConfigError:
        return _solve(cat, e_own, L, True, max_e)


def _solve(cat: Category, e_own: int, L: int, on_top: bool, max_e: int):
    f, pivot_free, own = _order_stats(cat, L, on_top)
    peer_slots = [i for i in range(4 * L + 1) if i != own]
    positive = [i for i in peer_slots if f[i] > 0]
    zeros = len(peer_slots) - len(positive)
    for e_p in sorted({max_e} | {e for e in (30, 20, 10) if e < max_e}, reverse=True):
        for e_z in range(1, e_p + 1):
            for peers_util in _utilising(e_own, cat.n, len(positive), zeros, e_p, e_z, cat.base_pct):
                if not positive:
                    return f, own, e_p, e_z, [0] * len(peer_slots), peer_slots
                target = cat.base * (cat.n + peers_util) - cat.you * cat.n
                hit = _pivot(f, L, positive, peers_util, target, pivot_free, e_p)
                if hit:
                    g, counts = hit
                    return g, own, e_p, e_z, [counts.get(i, 0) for i in peer_slots], peer_slots
    raise ConfigError(f"category {cat.code}: base {cat.base} at {cat.base_pct}% is not reachable with quartiles {cat.q}")


def build(c: Contract, p: Provider, built: Built, run_common: dict, rng: random.Random) -> list[dict]:
    rows: list[dict] = []
    e_own = len(built.own_ids)
    peers = sorted(built.peers, key=lambda x: x.avg)         # lowest-cost peer takes the lowest value

    def emit(tin: str, eid: int, cat: Category, order: int, amount: int, claims: int) -> None:
        rows.append({**run_common, "EPSD_ID": eid, "PRNCPL_ACCTBL_PROV_TIN": tin, "CARE_CTGRY_CD": cat.code,
                     "CARE_CTGRY_TYPE_TXT": cat.name, "CARE_CTGRY_TYPE_ORDR_NBR": order,
                     "CARE_CTGRY_SPND_AMT": amount, "CARE_CTGRY_RISK_FCTR": 1.0,
                     "CARE_CTGRY_ADJSTD_SPND_AMT": amount, "CARE_CTGRY_CLM_CNT": claims,
                     "EPSD_INFRMTNL_IND": "N", "RNDRG_PROV_ID": "SEED", "LOAD_LOG_KEY": "SEED_CC"})

    def fill(tin: str, ids: list[int], cat: Category, order: int, util: int, value: float) -> None:
        chosen = set(rng.sample(range(len(ids)), util))
        amounts = solve.integers_with_sum(rng, util, round(value * util), lo=1) if util else []
        it = iter(amounts)
        for k, eid in enumerate(ids):
            emit(tin, eid, cat, order, next(it) if k in chosen else 0, rng.randint(1, 5) if k in chosen else 0)

    for order, cat in enumerate(c.categories, start=1):
        f, own, e_p, e_z, util, slots = _solve_category(cat, e_own, len(peers) // 4, min(len(x.ids) for x in peers))
        fill(p.tin, built.own_ids, cat, order, cat.n, cat.you)
        ranked = sorted(slots, key=lambda i: f[i])
        for peer, slot in zip(peers, ranked):
            u = util[slots.index(slot)]
            e = e_p if f[slot] > 0 else e_z
            fill(peer.tin, peer.ids[:e], cat, order, u, f[slot])
    return rows
