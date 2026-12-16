"""Episodes and provider summaries for one contract: the reporting provider plus its peer population."""
from __future__ import annotations

import random
from dataclasses import dataclass

from pdfreport.errors import ConfigError
from pdfreport.seed import solve
from pdfreport.seed.spec import Contract, Population, Provider

LVL_KEY, SMRY_KEY, RUN_ID = "SEED_LVL", "SEED_SMRY", "SEED_RUN"


@dataclass
class Peer:
    tin: str
    name: str
    avg: float
    costs: list[int]           # included episode risk-adjusted costs
    ids: list[int]
    cares: bool = False        # also gets care-category rows
    spends: list[int] | None = None     # episode spend before risk adjustment (default: equal to `costs`)
    factors: list[float] | None = None  # episode risk factors (default: 1.0)


@dataclass
class Built:
    lvl: list[dict]
    smry: list[dict]
    own_ids: list[int]         # included episodes of the reporting provider
    peers: list[Peer]          # peers that get care-category rows


def band_for(avg: float, c: Contract) -> str | None:
    if c.informational:
        return None
    if avg <= 0:
        return "NA"
    return "Commendable" if avg < c.cmndbl else "Acceptable" if avg <= c.acptbl else "Not Acceptable"


def bin_range(c: Contract) -> tuple[float, float] | None:
    """Minimum and width of the seven cost bins whose rounded edges equal the printed labels."""
    if not c.bin_edges:
        return None
    e = c.bin_edges
    centre = (e[-1] - e[0]) / (len(e) - 1)
    best = None
    for step in range(-100, 101):
        w = centre + step / 100
        lo = max(v - 0.5 - (k + 1) * w for k, v in enumerate(e))
        hi = min(v + 0.5 - (k + 1) * w for k, v in enumerate(e))
        if best is None or hi - lo > best[0]:
            best = (hi - lo, (lo + hi) / 2, w)
    if best[0] <= 0.05:
        raise ConfigError(f"contract {c.key}: bin_edges cannot come from equal-width bins")
    return best[1], best[2]


def adj_total(c: Contract) -> float:
    """Total risk-adjusted spend of the reporting provider's included episodes."""
    return c.cost if c.adj_cost is None else c.adj_cost


def base_adj_total(c: Contract) -> float:
    return c.base_cost if c.base_adj_cost is None else c.base_adj_cost


def _provider_values(c: Contract, own_avg: float) -> list[float]:
    """Other providers' average cost (zeros included), with the reporting provider removed."""
    avgs = sorted(c.provider_avgs)
    if own_avg > 0:
        i = min(range(len(avgs)), key=lambda k: abs(avgs[k] - own_avg) if avgs[k] else 1e18)
        del avgs[i]
    elif 0.0 in avgs:
        avgs.remove(0.0)
    rng = bin_range(c)
    if rng:                                   # the lowest and highest providers define the bins
        nz = [i for i, a in enumerate(avgs) if a > 0]
        avgs[nz[0]] = rng[0]
        avgs[nz[-1]] = rng[0] + 7 * rng[1]
    return avgs


def _small_count(avg: float) -> int:
    """Smallest episode count whose whole-dollar total reproduces `avg` closely."""
    return min(range(1, 13), key=lambda n: (abs(round(avg * n) / n - avg) > 0.03, n))


def _own_episodes(c: Contract, rng: random.Random) -> tuple[list[int], list[int]]:
    excluded_n = c.total_episodes - c.valid
    excluded = solve.integers_with_sum(rng, excluded_n, excluded_n * 1400, lo=100) if excluded_n else []
    if c.valid == 0:
        return [], excluded
    b = bin_range(c)
    if b is None:                                   # no printed histogram to reproduce
        return solve.integers_with_sum(rng, c.valid, int(adj_total(c)), lo=20, spread=0.4), excluded
    if sum(c.bin_counts) != c.valid:
        raise ConfigError(f"contract {c.key}: bin_counts must add up to {c.valid} valid episodes")
    edges = [b[0] + k * b[1] for k in range(1, 7)]
    return solve.values_in_bins(rng, list(c.bin_counts), edges, int(adj_total(c))), excluded


def _peers(c: Contract, pop: Population, others: list[float], own_valid: int, own_cost: float,
           rng: random.Random, tin_base: int, ids: "Counter") -> list[Peer]:
    nonzero = [i for i, a in enumerate(others) if a > 0]
    n_rest_total = c.base_episodes - own_valid
    sum_rest_total = base_adj_total(c) - own_cost
    cares: set[int] = set()
    if c.categories and c.valid:                       # spread the care-category peers across the cost range
        inner = nonzero[1:-1]
        k = c.care_providers or pop.care_providers
        step = len(inner) / k
        cares = {inner[int(i * step)] for i in range(k)}
    counts: dict[int, int] = {i: (c.care_episodes or pop.care_episodes) for i in cares}
    pinned = {nonzero[0], nonzero[-1]} if c.bin_edges else set()
    for i in pinned:
        counts[i] = _small_count(others[i])
    free = [i for i in nonzero if i not in counts]
    n_free = n_rest_total - sum(counts.values())
    sum_free = sum_rest_total - sum(round(others[i] * n) for i, n in counts.items())
    if free:
        pick = solve.closest_counts if c.informational and len(free) <= 6 else solve.counts_for_mean
        for i, n in zip(free, pick([others[i] for i in free], n_free, sum_free)):
            counts[i] = n
    sums = {i: round(others[i] * n) for i, n in counts.items()}
    residue = int(round(sum_rest_total)) - sum(sums.values())
    movable = [i for i in free if counts[i] > 1] or free
    k = 0
    while residue and movable:                          # spread the leftover dollars across providers
        step = 1 if residue > 0 else -1
        sums[movable[k % len(movable)]] += step
        residue -= step
        k += 1
    peers = []
    for slot, a in enumerate(others):
        tin = f"{tin_base + slot:09d}"
        if slot in counts:
            costs = solve.integers_with_sum(rng, counts[slot], sums[slot])
            peers.append(Peer(tin, f"Synthetic Provider {tin}", sums[slot] / counts[slot], costs,
                              [ids.next() for _ in costs], slot in cares))
        else:
            peers.append(Peer(tin, f"Synthetic Provider {tin}", 0.0, [], []))
    return peers


class Counter:
    def __init__(self, start: int):
        self.value = start

    def next(self) -> int:
        self.value += 1
        return self.value


def build(c: Contract, p: Provider, pop: Population, rng: random.Random, tin_base: int, ids: Counter) -> Built:
    own_avg = adj_total(c) / c.valid if c.valid else 0.0
    others = _provider_values(c, own_avg)
    included, excluded = _own_episodes(c, rng)
    own_spends, own_factors = _own_spend(c, included)
    peers = _peers(c, pop, others, c.valid, adj_total(c), rng, tin_base, ids)
    _risk_adjust(c, peers, own_factors)
    common = {
        "RUN_RQST_ID": RUN_ID, "MSRMNT_PRD_STRT_DT": p.measure_start, "MSRMNT_PRD_END_DT": p.measure_end,
        "RUN_PRD_STRT_DT": p.run_start, "RUN_PRD_END_DT": p.run_end, "RPT_MNTH_TXT": p.report_month,
        "CNTRCT_ID": c.id, "CNTRCT_SHRT_NM": c.short, "CNTRCT_NM": c.name, "LOAD_DTM": p.load_dtm,
    }
    lvl, own_ids = [], []

    def episode(tin: str, name: str, eid: int, cost: int, excl: bool, spend: int | None = None,
                factor: float = 1.0) -> None:
        lvl.append({**common, "CNTRCT_SQNC_NBR": c.seq, "EPSD_ID": eid, "PRNCPL_ACCTBL_PROV_TIN": tin,
                    "PRNCPL_ACCTBL_PROV_NM": name, "PRNCPL_ACCTBL_PROV_CNTY_NM": p.county,
                    "RNDRG_PROV_CNTY_NM": p.county, "EPSD_SPND_AMT": cost if spend is None else spend,
                    "EPSD_RISK_FCTR": factor, "EPSD_ADJSTD_SPND_AMT": cost, "EPSD_EXCLSN_IND": "Y" if excl else "N",
                    "RSN_FOR_EXCLSN_CD": "EXCLUDED" if excl else "NA", "EPSD_INFRMTNL_IND": c.ind,
                    "PAYER_NM": p.payer, "LOAD_LOG_KEY": LVL_KEY})

    for cost, spend, factor in zip(included, own_spends, own_factors):
        eid = ids.next(); own_ids.append(eid); episode(p.tin, p.name, eid, cost, False, spend, factor)
    for cost in excluded:
        episode(p.tin, p.name, ids.next(), cost, True)
    for peer in peers:
        spends = peer.spends or peer.costs
        factors = peer.factors or [1.0] * len(peer.costs)
        for eid, cost, spend, factor in zip(peer.ids, peer.costs, spends, factors):
            episode(peer.tin, peer.name, eid, cost, False, spend, factor)
    return Built(lvl, own_rows(c, p, peers, common, own_factors, own_spends), own_ids,
                 [x for x in peers if x.cares])


def _own_spend(c: Contract, adjusted: list[int]) -> tuple[list[int], list[float]]:
    """Spend before risk adjustment and risk factor of each included episode of the reporting provider."""
    total = adj_total(c)
    if not adjusted or total == c.cost:
        return list(adjusted), [1.0] * len(adjusted)
    spends = [round(a * c.cost / total) for a in adjusted]
    spends[spends.index(max(spends))] += int(c.cost) - sum(spends)
    return spends, [round(s / a, 8) for s, a in zip(spends, adjusted)]


def _risk_adjust(c: Contract, peers: list[Peer], own_factors: list[float]) -> None:
    """Give the peers' episodes spends and risk factors so the provider base reproduces the printed totals.

    The base total spend and the base average risk factor are both printed; two numbers fix a line
    `factor = r0 + d * (1 - adjusted / mean adjusted)` over the peers' episodes.
    """
    if base_adj_total(c) == c.base_cost and c.base_rsk_fctr is None:
        return
    adjusted = [a for peer in peers for a in peer.costs]
    if not adjusted:
        return
    n = len(adjusted)
    mean = sum(adjusted) / n
    target_spend = c.base_cost - c.cost
    mean_factor = c.base_rsk_fctr if c.base_rsk_fctr is not None else (base_adj_total(c) and c.base_cost / base_adj_total(c))
    r0 = (mean_factor * c.base_episodes - sum(own_factors)) / n
    spread = sum(a * (1 - a / mean) for a in adjusted)
    d = (target_spend - r0 * sum(adjusted)) / spread if spread else 0.0
    factors = [r0 + d * (1 - a / mean) for a in adjusted]
    if min(factors) <= 0.2 or max(factors) >= 3:
        raise ConfigError(f"contract {c.key}: the printed base totals need risk factors outside 0.2-3")
    spends = [round(a * f) for a, f in zip(adjusted, factors)]
    step = 1 if sum(spends) < target_spend else -1
    k = 0
    while sum(spends) != int(target_spend):          # settle the leftover dollars on the largest episodes
        spends[sorted(range(n), key=lambda i: -adjusted[i])[k % n]] += step
        k += 1
    factors = [round(f, 8) for f in factors]
    at = 0
    for peer in peers:
        m = len(peer.costs)
        peer.spends, peer.factors = spends[at:at + m], factors[at:at + m]
        at += m


def own_rows(c: Contract, p: Provider, peers: list[Peer], common: dict, own_factors: list[float] | None = None,
             own_spends: list[int] | None = None) -> list[dict]:
    info = c.informational
    base = {**common, "RQST_TYPE_CD": "INTERIM", "SPCLTY_DESC": p.specialty, "PRNCPL_ACCTBL_PROV_CNTY_NM": p.county,
            "PAYER_NM": p.payer, "EPSD_INFRMTNL_IND": c.ind, "LOAD_LOG_KEY": SMRY_KEY,
            "CMNDBL_THRSHLD_AMT": c.cmndbl, "ACPTBL_THRSHLD_AMT": c.acptbl,
            "GAIN_SHR_LMT_AMT": None if info else (c.gain_limit if c.gain_limit is not None else round(c.cmndbl * 0.6))}
    total_adj = adj_total(c)
    avg = c.cost / c.valid if c.valid else 0
    adj_avg = total_adj / c.valid if c.valid else 0
    factor = sum(own_factors) / len(own_factors) if own_factors else (1.0 if c.valid else 0.0)
    share = None if info else (-c.share_amount if (c.share_type or "").startswith("RISK") else c.share_amount)
    rows = [{**base, "PRNCPL_ACCTBL_PROV_TIN": p.tin, "PRNCPL_ACCTBL_PROV_NM": p.name,
             "TOTL_EPSD_CNT": c.total_episodes, "EPSD_VLD_CNT": c.valid, "EPSD_INVLD_CNT": c.total_episodes - c.valid,
             "TOTL_VLD_NON_RISK_ADJSTD_PAP_SPND_AMT": c.cost, "AVG_VLD_NON_RISK_ADJSTD_PAP_SPND_AMT": avg,
             "TOTL_VLD_RISK_ADJSTD_PAP_SPND_AMT": total_adj, "AVG_VLD_RISK_ADJSTD_PAP_SPND_AMT": adj_avg,
             "VLD_EPSD_RSK_FCTR": factor, "QLTY_GATE_IND": c.gate,
             "COST_BAND_RATNG_TXT": c.band, "SHR_CMPNT_AMT": share,
             "SHR_SVNGS_PCT": None if info else c.share_percent, "SHR_SVNGS_TYP_TXT": None if info else c.share_type,
             "SHR_SVNGS_AMT": None if info else c.share_amount,
             "CNTRCT_SQNC_NBR": c.seq, "STOP_LOSS_AMT": p.stop_loss}]
    for peer in peers:
        n = len(peer.costs)
        spend = sum(peer.spends or peer.costs)
        factors = peer.factors or [1.0] * n
        rows.append({**base, "PRNCPL_ACCTBL_PROV_TIN": peer.tin, "PRNCPL_ACCTBL_PROV_NM": peer.name,
                     "TOTL_EPSD_CNT": n, "EPSD_VLD_CNT": n, "EPSD_INVLD_CNT": 0,
                     "TOTL_VLD_NON_RISK_ADJSTD_PAP_SPND_AMT": spend,
                     "AVG_VLD_NON_RISK_ADJSTD_PAP_SPND_AMT": spend / n if n else 0,
                     "TOTL_VLD_RISK_ADJSTD_PAP_SPND_AMT": sum(peer.costs),
                     "AVG_VLD_RISK_ADJSTD_PAP_SPND_AMT": peer.avg,
                     "VLD_EPSD_RSK_FCTR": sum(factors) / n if n else 0.0,
                     "COST_BAND_RATNG_TXT": band_for(peer.avg, c), "CNTRCT_SQNC_NBR": c.seq})
    return rows
