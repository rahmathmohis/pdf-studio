import threading
import time

import pytest

from pdfreport.data.access import Runner
from pdfreport.data.engine import QueryEngine
from pdfreport.errors import QueryError


class Cursor:
    def __init__(self, conn):
        self.conn, self.description = conn, [("C",)]

    def execute(self, sql, params=()):
        self.conn.calls.append((sql, params))
        if self.conn.delay:
            time.sleep(self.conn.delay)
        if "BOOM" in sql:
            raise RuntimeError("syntax error")
        self._rows = [(f"{sql}|{params}",)]

    def fetchall(self):
        return self._rows

    def close(self):
        pass


class Conn:
    def __init__(self, delay=0.0):
        self.calls, self.delay = [], delay

    def cursor(self):
        return Cursor(self)

    def is_closed(self):
        return False

    def close(self):
        pass


def test_same_query_runs_once_and_is_shared():
    conn = Conn()
    engine = QueryEngine(lambda: conn, workers=4)
    a = engine.result("SELECT 1", ("x",))
    b = engine.result("SELECT 1", ("x",))
    assert a is b and len(conn.calls) == 1
    engine.result("SELECT 1", ("y",))                     # other bound value: other query
    assert len(conn.calls) == 2
    engine.close()


def test_prefetch_runs_in_parallel():
    conns = []

    def make():
        c = Conn(delay=0.2)
        conns.append(c)
        return c
    engine = QueryEngine(make, workers=8)
    started = time.time()
    for i in range(8):
        engine.submit(f"SELECT {i}", ())
    for i in range(8):
        engine.result(f"SELECT {i}", ())
    assert time.time() - started < 1.0                    # serial would be 1.6 s
    engine.close()


def test_sql_errors_surface_on_result_and_are_retried_next_time():
    engine = QueryEngine(lambda: Conn(), workers=2)
    with pytest.raises(RuntimeError):
        engine.result("SELECT BOOM", ())
    with pytest.raises(RuntimeError):
        engine.result("SELECT BOOM", ())
    engine.close()


def test_logins_are_one_at_a_time():
    active, peak, lock = [0], [0], threading.Lock()

    def make():
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.05)
        with lock:
            active[0] -= 1
        return Conn()
    engine = QueryEngine(make, workers=6)
    for i in range(6):
        engine.submit(f"SELECT {i}", ())
    for i in range(6):
        engine.result(f"SELECT {i}", ())
    assert peak[0] == 1
    engine.close()


def test_runner_prefetch_and_run_share_one_execution_and_bad_prefetch_is_silent():
    conn = Conn()
    runner = Runner(conn, "DB", {"temp_prov_tin": "1"})
    runner.prefetch("SELECT '{temp_prov_tin}'")
    runner.prefetch("DELETE FROM x")                       # guarded: never reaches Snowflake
    runner.prefetch("")
    assert runner.run("SELECT '{temp_prov_tin}'").rows
    assert len(conn.calls) == 1
    with pytest.raises(QueryError):
        runner.run("DELETE FROM x")
