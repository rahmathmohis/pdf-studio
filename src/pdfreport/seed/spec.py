"""Typed seed specification, read from a TOML file. Every error names the contract and field."""
from __future__ import annotations

import csv
import tomllib
from dataclasses import MISSING, dataclass, field, fields
from datetime import date, datetime
from pathlib import Path

from pdfreport.errors import ConfigError


def _build(cls, raw: dict, where: str):
    """Create a dataclass from a dict, rejecting unknown and missing keys with a clear message."""
    names = {f.name for f in fields(cls)}
    unknown = sorted(set(raw) - names)
    if unknown:
        raise ConfigError(f"{where}: unknown field(s) {unknown}")
    missing = [f.name for f in fields(cls)
               if f.default is MISSING and f.default_factory is MISSING and f.name not in raw]
    if missing:
        raise ConfigError(f"{where}: missing field(s) {missing}")
    return cls(**raw)


@dataclass(frozen=True)
class Provider:
    tin: str
    name: str
    payer: str
    specialty: str
    county: str
    report_month: str
    measure_start: date
    measure_end: date
    run_start: date
    run_end: date
    load_dtm: datetime
    report_date: date
    stop_loss: float = 0


@dataclass(frozen=True)
class Metric:
    id: str
    name: str
    desc: str
    group: str                 # "Gain Sharing" or "Informational"
    q: tuple[float, float, float]
    you: float | None = None   # None means "N/A" on the page
    std: float | None = None   # minimum standard (gain sharing rows)
    base: float | None = None  # provider base average (informational rows)
    ok: str | None = None      # achieved indicator
    p0: float = 0
    p100: float | None = None


@dataclass(frozen=True)
class Category:
    code: str
    name: str
    n: int                     # included episodes with claims in the category
    you: float                 # average adjusted cost per utilising episode
    base_pct: float
    base: float
    q: tuple[float, float, float]
    p0: float | None = None
    p100: float | None = None


@dataclass(frozen=True)
class Contract:
    key: str
    id: str
    name: str
    short: str
    seq: int
    total_episodes: int
    valid: int
    cost: float                # total spend of the reporting provider's included episodes (not risk adjusted)
    base_episodes: int
    base_cost: float           # total spend of every included episode of the contract (not risk adjusted)
    provider_avgs: tuple[float, ...]
    cmndbl: float | None = None           # thresholds, band, gate and history are absent in informational contracts
    acptbl: float | None = None
    band: str | None = None
    gate: str | None = None
    history: tuple[float, float] | None = None
    share_type: str | None = None
    share_amount: float = 0
    share_percent: float | None = None
    gain_limit: float | None = None
    care_providers: int | None = None     # peers with care-category rows; must be a multiple of 4
    care_episodes: int | None = None
    bin_edges: tuple[float, ...] = ()
    bin_counts: tuple[int, ...] = ()
    drugs: tuple[tuple[str, int], ...] = ()
    metrics: tuple[Metric, ...] = ()
    categories: tuple[Category, ...] = ()
    informational: bool = False           # EPSD_INFRMTNL_IND = 'Y' everywhere; no thresholds, gain share or history
    adj_cost: float | None = None         # total risk-adjusted spend of the provider's included episodes (default: cost)
    base_adj_cost: float | None = None    # total risk-adjusted spend of the provider base (default: base_cost)
    base_rsk_fctr: float | None = None    # average risk factor of the provider base (default 1)
    care_min_episodes: int = 1            # care-category peers are the ones with the most episodes (informational)

    @property
    def ind(self) -> str:
        return "Y" if self.informational else "N"


@dataclass(frozen=True)
class Population:
    care_providers: int = 12
    care_episodes: int = 40
    seed: int = 20260210
    tin_start: int = 800_000_000      # first peer TIN; each contract uses its own block of 100,000
    id_start: int = 1_000_000         # first episode id
    audit_row: bool = True            # write the report-date row (only one spec should)


@dataclass(frozen=True)
class Spec:
    provider: Provider
    contracts: tuple[Contract, ...]
    population: Population = field(default_factory=Population)


def _avgs(value, base: Path, where: str) -> tuple[float, ...]:
    if isinstance(value, str):
        with open(base / value, newline="", encoding="utf-8") as fh:
            return tuple(float(r["avg"]) for r in csv.DictReader(fh))
    if isinstance(value, list):
        return tuple(float(v) for v in value)
    raise ConfigError(f"{where}: provider_avgs must be a CSV file name or a list")


def load(path: Path) -> Spec:
    with open(path, "rb") as fh:
        raw = tomllib.load(fh)
    provider = _build(Provider, raw["provider"], "provider")
    contracts = []
    for c in raw["contract"]:
        where = f"contract {c.get('key', '?')}"
        c = dict(c)
        c["provider_avgs"] = _avgs(c.get("provider_avgs", []), path.parent, where)
        c["history"] = tuple(c["history"]) if "history" in c else None
        c["bin_edges"] = tuple(c.get("bin_edges", ()))
        c["bin_counts"] = tuple(c.get("bin_counts", ()))
        c["drugs"] = tuple((n, a) for n, a in c.get("drugs", ()))
        c["metrics"] = tuple(_build(Metric, {**m, "q": tuple(m["q"])}, f"{where}, metric {m.get('id', '?')}")
                             for m in c.get("metrics", ()))
        c["categories"] = tuple(_build(Category, {**k, "q": tuple(k["q"])}, f"{where}, category {k.get('code', '?')}")
                                for k in c.get("categories", ()))
        built = _build(Contract, c, where)
        if not built.informational:
            absent = [n for n in ("cmndbl", "acptbl", "band", "gate", "history") if getattr(built, n) is None]
            if absent:
                raise ConfigError(f"{where}: missing field(s) {absent}")
        contracts.append(built)
    return Spec(provider, tuple(contracts), _build(Population, raw.get("population", {}), "population"))
