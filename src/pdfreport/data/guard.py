"""A stored query must be exactly one read-only statement: SELECT, or WITH ... SELECT."""
from __future__ import annotations

import re

from pdfreport.errors import QueryError

FORBIDDEN = {"INSERT", "UPDATE", "DELETE", "MERGE", "DROP", "CREATE", "ALTER", "TRUNCATE", "GRANT", "REVOKE",
             "CALL", "COPY", "UNDROP"}
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_$]*")


def _strip(sql: str) -> str:
    """The query with string literals, quoted names and comments removed."""
    out, i, n = [], 0, len(sql)
    while i < n:
        two = sql[i:i + 2]
        if two == "--":
            j = sql.find("\n", i)
            i = n if j < 0 else j
        elif two == "/*":
            j = sql.find("*/", i + 2)
            if j < 0:
                raise QueryError("unterminated comment")
            i = j + 2
        elif sql[i] in "'\"":
            q, j = sql[i], i + 1
            while j < n and not (sql[j] == q and sql[j:j + 2] != q * 2):
                j += 2 if sql[j:j + 2] == q * 2 else 1
            if j >= n:
                raise QueryError("unterminated quote")
            out.append(" ")
            i = j + 1
        elif sql.startswith("$$", i):
            raise QueryError("$$ literals are not allowed")
        else:
            out.append(sql[i])
            i += 1
    return "".join(out)


def check_read_only(sql: str) -> None:
    """Raise QueryError unless `sql` is a single SELECT / WITH statement."""
    body = _strip(sql).strip().rstrip(";").strip()
    if ";" in body:
        raise QueryError("only one statement is allowed")
    words = [w.upper() for w in WORD.findall(body)]
    if not words or words[0] not in ("SELECT", "WITH"):
        raise QueryError("a query must start with SELECT or WITH")
    bad = sorted(set(words) & FORBIDDEN)
    if bad:
        raise QueryError(f"read-only queries may not use {', '.join(bad)}")
