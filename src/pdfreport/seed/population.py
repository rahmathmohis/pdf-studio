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
    costs: list[int]           # included episode costs (risk factor 1.0, so spend equals adjusted spend)
    ids: list[int]
    cares: bool = False        # also gets care-category rows


@dataclass
class Built:
    lvl: list[dict]
    smry: list[dict]
    own_ids: list[int]         # included episodes of the reporting provider
    peers: list[Peer]          # peers that get care-category rows


def band_for(avg: float, c: Contract) -> str:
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
        return solve.integers_with_sum(rng, c.valid, int(c.cost), lo=20, spread=0.4), excluded
    if sum(c.bin_counts) != c.valid:
        raise ConfigError(f"contract {c.key}: bin_counts must add up to {c.valid} valid episodes")
    edges = [b[0] + k * b[1] for k in range(1, 7)]
    return solve.values_in_bins(rng, list(c.bin_counts), edges, int(c.cost)), excluded


def _peers(c: Contract, pop: Population, others: list[float], own_valid: int, own_cost: float,
           rng: random.Random, tin_base: int, ids: "Counter") -> list[Peer]:
    nonzero = [i for i, a in enumerate(others) if a > 0]
    n_rest_total = c.base_episodes - own_valid
    sum_rest_total = c.base_cost - own_cost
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
        for i, n in zip(free, solve.counts_for_mean([others[i] for i in free], n_free, sum_free)):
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
    own_avg = c.cost / c.valid if c.valid else 0.0
    others = _provider_values(c, own_avg)
    included, excluded = _own_episodes(c, rng)
    peers = _peers(c, pop, others, c.valid, c.cost, rng, tin_base, ids)
    common = {
        "RUN_RQST_ID": RUN_ID, "MSRMNT_PRD_STRT_DT": p.measure_start, "MSRMNT_PRD_END_DT": p.measure_end,
        "RUN_PRD_STRT_DT": p.run_start, "RUN_PRD_END_DT": p.run_end, "RPT_MNTH_TXT": p.report_month,
        "CNTRCT_ID": c.id, "CNTRCT_SHRT_NM": c.short, "CNTRCT_NM": c.name, "LOAD_DTM": p.load_dtm,
    }
    lvl, own_ids = [], []

    def episode(tin: str, name: str, eid: int, cost: int, excl: bool) -> None:
        lvl.append({**common, "CNTRCT_SQNC_NBR": c.seq, "EPSD_ID": eid, "PRNCPL_ACCTBL_PROV_TIN": tin,
                    "PRNCPL_ACCTBL_PROV_NM": name, "PRNCPL_ACCTBL_PROV_CNTY_NM": p.county,
                    "RNDRG_PROV_CNTY_NM": p.county, "EPSD_SPND_AMT": cost, "EPSD_RISK_FCTR": 1.0,
                    "EPSD_ADJSTD_SPND_AMT": cost, "EPSD_EXCLSN_IND": "Y" if excl else "N",
                    "RSN_FOR_EXCLSN_CD": "EXCLUDED" if excl else "NA", "EPSD_INFRMTNL_IND": "N",
                    "PAYER_NM": p.payer, "LOAD_LOG_KEY": LVL_KEY})

    for cost in included:
        eid = ids.next(); own_ids.append(eid); episode(p.tin, p.name, eid, cost, False)
    for cost in excluded:
        episode(p.tin, p.name, ids.next(), cost, True)
    for peer in peers:
        for eid, cost in zip(peer.ids, peer.costs):
            episode(peer.tin, peer.name, eid, cost, False)
    return Built(lvl, own_rows(c, p, peers, common), own_ids, [x for x in peers if x.cares])


def own_rows(c: Contract, p: Provider, peers: list[Peer], common: dict) -> list[dict]:
    base = {**common, "RQST_TYPE_CD": "INTERIM", "SPCLTY_DESC": p.specialty, "PRNCPL_ACCTBL_PROV_CNTY_NM": p.county,
            "PAYER_NM": p.payer, "EPSD_INFRMTNL_IND": "N", "LOAD_LOG_KEY": SMRY_KEY,
            "CMNDBL_THRSHLD_AMT": c.cmndbl, "ACPTBL_THRSHLD_AMT": c.acptbl,
            "GAIN_SHR_LMT_AMT": c.gain_limit if c.gain_limit is not None else round(c.cmndbl * 0.6)}
    avg = c.cost / c.valid if c.valid else 0
    rows = [{**base, "PRNCPL_ACCTBL_PROV_TIN": p.tin, "PRNCPL_ACCTBL_PROV_NM": p.name,
             "TOTL_EPSD_CNT": c.total_episodes, "EPSD_VLD_CNT": c.valid, "EPSD_INVLD_CNT": c.total_episodes - c.valid,
             "TOTL_VLD_NON_RISK_ADJSTD_PAP_SPND_AMT": c.cost, "AVG_VLD_NON_RISK_ADJSTD_PAP_SPND_AMT": avg,
             "TOTL_VLD_RISK_ADJSTD_PAP_SPND_AMT": c.cost, "AVG_VLD_RISK_ADJSTD_PAP_SPND_AMT": avg,
             "VLD_EPSD_RSK_FCTR": 1.0 if c.valid else 0.0, "QLTY_GATE_IND": c.gate,
             "COST_BAND_RATNG_TXT": c.band, "SHR_CMPNT_AMT": -c.share_amount if (c.share_type or "").startswith("RISK") else c.share_amount,
             "SHR_SVNGS_PCT": c.share_percent, "SHR_SVNGS_TYP_TXT": c.share_type, "SHR_SVNGS_AMT": c.share_amount,
             "CNTRCT_SQNC_NBR": c.seq, "STOP_LOSS_AMT": p.stop_loss}]
    for peer in peers:
        n = len(peer.costs)
        rows.append({**base, "PRNCPL_ACCTBL_PROV_TIN": peer.tin, "PRNCPL_ACCTBL_PROV_NM": peer.name,
                     "TOTL_EPSD_CNT": n, "EPSD_VLD_CNT": n, "EPSD_INVLD_CNT": 0,
                     "TOTL_VLD_NON_RISK_ADJSTD_PAP_SPND_AMT": sum(peer.costs),
                     "AVG_VLD_NON_RISK_ADJSTD_PAP_SPND_AMT": peer.avg, "TOTL_VLD_RISK_ADJSTD_PAP_SPND_AMT": sum(peer.costs),
                     "AVG_VLD_RISK_ADJSTD_PAP_SPND_AMT": peer.avg, "VLD_EPSD_RSK_FCTR": 1.0 if n else 0.0,
                     "COST_BAND_RATNG_TXT": band_for(peer.avg, c), "CNTRCT_SQNC_NBR": c.seq})
    return rows
