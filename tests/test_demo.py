import json

from kiro_usage import cli, demo


def test_demo_runs_every_mode_without_kiro(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "fetch_plan", lambda: (_ for _ in ()).throw(AssertionError("não deve chamar kiro-cli")))
    for args in ([], ["--by-task"], ["--by-repo"], ["--daily"], ["--history"], ["--plan"], ["--task", "SHOP-142"]):
        assert cli.main(["--demo", *args]) == 0, args
    out = capsys.readouterr().out
    assert "SHOP-142" in out and "add-checkout-flow" in out and "KIRO PRO" in out
    cli.main(["--demo", "--json"])
    d = json.loads(capsys.readouterr().out)
    assert d["active"] == 1 and any(s["context_pct"] >= 80 for s in d["sessions"])
    cli.DEMO = False


def test_demo_history_resets_on_cycle():
    from datetime import date
    rows = demo.history_rows(date(2026, 12, 3), days=5)
    assert [r[0] for r in rows][2] == "2026-12-01"
    assert rows[2][2] == rows[2][1]  # acumulado reinicia no dia 1
