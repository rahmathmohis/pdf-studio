from pdfreport import pipeline


def test_all_stops_at_the_first_failing_step(monkeypatch, tmp_path, capsys):
    calls = []
    monkeypatch.setattr(pipeline.setup, "init", lambda env, dry: calls.append("init") or 0)
    monkeypatch.setattr(pipeline.setup, "load_metadata", lambda env, dry: calls.append("load") or 1)
    monkeypatch.setattr(pipeline.setup, "seed", lambda *a: calls.append("seed") or 0)
    assert pipeline.run(tmp_path / ".env", "352528741", "interim", tmp_path / "r.pdf", tmp_path, tmp_path) == 1
    assert calls == ["init", "load"]
    assert "stopped at load-metadata" in capsys.readouterr().out
