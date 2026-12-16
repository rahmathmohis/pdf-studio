"""Runs report SQL in parallel and remembers the answers.

A report issues hundreds of small, independent SELECTs. Run one after another they cost one network round trip each
(about 0.3 s), so the engine keeps a small pool of connections, starts every query it can see coming as soon as it
can see it (`submit`), and hands the same answer to every caller that asks for the same SQL with the same bound
values (`result`). Only read-only SELECTs reach it (the Runner guards them first), so caching cannot hide a write.
"""
from __future__ import annotations

import threading
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Callable

Key = tuple[str, tuple]
DEFAULT_WORKERS = 8


class Answer:
    """Rows and column names of one query."""

    __slots__ = ("rows", "columns")

    def __init__(self, rows: list[tuple], columns: list[str]):
        self.rows, self.columns = rows, columns


def _execute(conn, sql: str, params: tuple) -> Answer:
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        rows = [tuple(r) for r in cur.fetchall()]
        return Answer(rows, [d[0] for d in (cur.description or [])])
    finally:
        try:
            cur.close()
        except Exception:
            pass


class QueryEngine:
    """`connect()` opens one qmark-style connection; each worker thread opens its own the first time it runs."""

    def __init__(self, connect: Callable[[], object], workers: int = DEFAULT_WORKERS):
        self._connect = connect
        self._pool = ThreadPoolExecutor(max_workers=max(1, workers), thread_name_prefix="sql")
        self._local = threading.local()
        self._conns: list = []
        self._cache: dict[Key, Future] = {}
        self._lock = threading.Lock()
        self._login = threading.Lock()      # logins one at a time: parallel logins made the connector stall
        self.executed = 0                  # queries actually sent to Snowflake (for the status line and tests)

    @classmethod
    def single(cls, conn) -> "QueryEngine":
        """An engine over one existing connection, executing in the caller's thread (tests, one-off scripts)."""
        return _InlineEngine(conn)

    def _conn(self):
        conn = getattr(self._local, "conn", None)
        if conn is None or (hasattr(conn, "is_closed") and conn.is_closed()):
            with self._login:
                conn = self._connect()
            self._local.conn = conn
            with self._lock:
                self._conns.append(conn)
        return conn

    def _drop(self) -> None:
        conn, self._local.conn = getattr(self._local, "conn", None), None
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    def _work(self, sql: str, params: tuple) -> Answer:
        self.executed += 1
        try:
            return _execute(self._conn(), sql, params)
        except Exception as exc:
            text = str(exc).lower()
            if not any(w in text for w in ("timed out", "connection", "network", "session")):
                raise                              # a real SQL error: report it as it is
            self._drop()                           # a broken connection: open a fresh one and try once more
            return _execute(self._conn(), sql, params)

    def submit(self, sql: str, params: tuple) -> Future:
        """Start the query unless it is running or done already. Never raises: errors surface in `result`."""
        key = (sql, params)
        with self._lock:
            fut = self._cache.get(key)
            if fut is None or (fut.done() and fut.exception() is not None):
                fut = self._pool.submit(self._work, sql, params)
                self._cache[key] = fut
        return fut

    def result(self, sql: str, params: tuple) -> Answer:
        return self.submit(sql, params).result()

    def reset(self) -> None:
        """Close every pooled connection and forget answers still in flight; the next query logs in again."""
        with self._lock:
            conns, self._conns = self._conns, []
            self._cache = {k: f for k, f in self._cache.items() if f.done() and f.exception() is None}
            self._local = threading.local()
        for conn in conns:
            try:
                conn.close()
            except Exception:
                pass

    def forget(self) -> None:
        """Drop every remembered answer (the source data changed, or the user asked for fresh data)."""
        with self._lock:
            self._cache = {k: f for k, f in self._cache.items() if not f.done()}

    @property
    def cached(self) -> int:
        return len(self._cache)

    def close(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)
        for conn in self._conns:
            try:
                conn.close()
            except Exception:
                pass
        self._conns.clear()


class _InlineEngine(QueryEngine):
    """Same interface, one connection, no threads: results are computed when first asked for."""

    def __init__(self, conn):
        self._conn_obj, self._cache, self._lock, self.executed = conn, {}, threading.Lock(), 0

    def submit(self, sql: str, params: tuple) -> Future:
        """Lazy here: nothing runs until `result` asks, so a prefetch of a query nobody needs costs nothing."""
        fut = self._cache.get((sql, params))
        return fut if fut is not None else Future()

    def result(self, sql: str, params: tuple) -> Answer:
        key = (sql, params)
        fut = self._cache.get(key)
        if fut is None:
            self.executed += 1
            answer = _execute(self._conn_obj, sql, params)      # errors propagate and are not remembered
            fut = Future()
            fut.set_result(answer)
            self._cache[key] = fut
        return fut.result()

    def close(self) -> None:
        pass

    def reset(self) -> None:
        self._cache = {k: f for k, f in self._cache.items() if f.exception() is None}
