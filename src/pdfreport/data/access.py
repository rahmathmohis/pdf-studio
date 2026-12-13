"""The one place that executes SQL for the renderer: compile, guard, bind, run."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache

from pdfreport.data.guard import check_read_only
from pdfreport.data.template import Compiled, compile_template
from pdfreport.errors import QueryError

RUN_NAMES = ("temp_prov_tin", "temp_prov_nm", "temp_cntrct_id", "temp_cntrct_nm", "msrmnt_prd_strt_dt",
             "cntrct_seq_nbr", "epsd_infrmtnl_ind")


@dataclass(frozen=True)
class Result:
    rows: list[tuple]
    columns: list[str]

    @property
    def first(self):
        """First cell of the first row, or None."""
        return self.rows[0][0] if self.rows else None


class Runner:
    """Runs stored SQL templates against one connection (opened with paramstyle='qmark').

    `values` holds the run values (provider, contract, period). Extra values for one call, such as clm_data_1, go in `extra`.
    """

    def __init__(self, conn, db_name: str, values: Mapping[str, str]):
        self._conn, self._db, self._values = conn, db_name, dict(values)

    def with_values(self, **changes: str) -> "Runner":
        return Runner(self._conn, self._db, {**self._values, **changes})

    @property
    def values(self) -> Mapping[str, str]:
        return self._values

    def run(self, sql: str, extra: Mapping[str, str] | None = None, *, what: str = "query") -> Result:
        allowed = set(self._values) | set(extra or {})
        try:
            compiled = _compile(sql, self._db, frozenset(allowed))
            check_read_only(compiled.sql)
        except QueryError as exc:
            raise QueryError(f"{what}: {exc}; query starts {sql.strip()[:80]!r}") from None
        values = {**self._values, **(extra or {})}
        try:
            cur = self._conn.cursor()
            cur.execute(compiled.sql, tuple(values[n] for n in compiled.names))
            return Result([tuple(r) for r in cur.fetchall()], [d[0] for d in cur.description])
        except QueryError:
            raise
        except Exception as exc:
            raise QueryError(f"{what} failed: {type(exc).__name__}: {str(exc)[:300]}") from None

    def exists(self, sql: str, *, what: str = "query") -> bool:
        return bool(self.run(sql, what=what).rows)


@lru_cache(maxsize=512)
def _compile(sql: str, db: str, allowed: frozenset[str]) -> Compiled:
    return compile_template(sql, db, set(allowed))
