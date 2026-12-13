"""Dry run of a query the assistant wrote: Snowflake compiles it and says which columns it returns. No rows are fetched."""
from __future__ import annotations

from pdfreport.data.guard import check_read_only
from pdfreport.data.template import compile_template
from pdfreport.designer.validate import VALUES
from pdfreport.errors import QueryError


def make(conn, db: str):
    """A function sql -> column names, using a connection opened with paramstyle='qmark'."""
    def dry_run(sql: str) -> list[str]:
        compiled = compile_template(sql.strip(), db, VALUES)
        check_read_only(compiled.sql)
        cur = conn.cursor()
        try:
            cur.execute(f"SELECT * FROM ({compiled.sql.rstrip().rstrip(';')}) LIMIT 0", ["0"] * len(compiled.names))
            return [d[0] for d in cur.description]
        except Exception as exc:
            raise QueryError(f"dry run failed: {str(exc).splitlines()[0][:300]}") from None
    return dry_run
