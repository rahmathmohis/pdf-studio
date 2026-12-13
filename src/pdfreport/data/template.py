"""Compile a stored SQL template into SQL with bind markers.

A quoted placeholder alone ('{temp_prov_tin}') becomes one bind marker. A placeholder inside a longer string literal
('[{cntrct_seq_nbr}. {temp_cntrct_nm}] Overall') splits the literal into a concatenation of bound pieces. {db_name} is
the only placeholder allowed outside a literal; it is replaced by the validated database name. A $$...$$ string is treated as an ordinary quoted string.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from pdfreport.config import IDENT
from pdfreport.errors import QueryError

NAME = re.compile(r"\{(\w+)\}")


@dataclass(frozen=True)
class Compiled:
    sql: str
    names: tuple[str, ...]      # bound value names in marker order


def _literal(body: str, names: list[str], allowed: set[str]) -> str:
    """One string literal (without its quotes) -> SQL text, binding every placeholder inside it."""
    pieces = NAME.split(body)       # text, name, text, name, ... text
    if len(pieces) == 1:
        return f"'{body}'"
    parts: list[str] = []
    for i, piece in enumerate(pieces):
        if i % 2 == 0:
            if piece:
                parts.append(f"'{piece}'")
            continue
        if piece not in allowed:
            raise QueryError(f"unknown placeholder {{{piece}}}; allowed: {', '.join(sorted(allowed))}")
        names.append(piece)
        parts.append("?")
    return parts[0] if len(parts) == 1 else "(" + " || ".join(parts) + ")"


def compile_template(sql: str, db_name: str, allowed: set[str]) -> Compiled:
    if not IDENT.match(db_name):
        raise QueryError("database name is not a valid identifier")
    out: list[str] = []
    names: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    break
                j += 1
            else:
                raise QueryError("unterminated string literal in query")
            out.append(_literal(sql[i + 1:j], names, allowed))
            i = j + 1
        elif sql.startswith("$$", i):
            end = sql.find("$$", i + 2)
            if end < 0:
                raise QueryError("unterminated $$ string")
            out.append(_literal(sql[i + 2:end].replace("'", "''"), names, allowed))
            i = end + 2
        elif ch == "{":
            m = NAME.match(sql, i)
            if not m or m.group(1) != "db_name":
                raise QueryError(f"placeholder at position {i} must be {{db_name}} outside a quoted string")
            out.append(db_name)
            i = m.end()
        else:
            out.append(ch)
            i += 1
    return Compiled("".join(out), tuple(names))
