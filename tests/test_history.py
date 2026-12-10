import json
from datetime import datetime, timezone

from kiro_usage import cli, history
from kiro_usage.plan import PlanUsage


def snap(db, ts, used, resets="2027-01-01"):
    history.record(PlanUsage(used=used, limit=1000, pct=used / 10, resets_on=resets), db,
                   now=datetime.fromisoformat(ts).replace(tzinfo=timezone.utc))


def test_daily_usage_uses_last_value_per_day(tmp_path):
    db = tmp_path / "h.sqlite3"
    snap(db, "2026-12-08T15:00:00", 10)
    snap(db, "2026-12-09T15:00:00", 20)
    snap(db, "2026-12-09T18:00:00", 31.5)
    snap(db, "2026-12-10T15:00:00", 40)
    rows = history.daily_usage(db)
    assert [r[1] for r in rows] == [0.0, 21.5, 8.5]
    assert rows[-1][2] == 40


def test_cycle_reset_counts_new_usage(tmp_path):
    db = tmp_path / "h.sqlite3"
    snap(db, "2026-12-31T15:00:00", 900)
    snap(db, "2027-01-01T18:00:00", 5, resets="2027-02-01")
    assert history.daily_usage(db)[-1][1] == 5


def test_missing_db_is_empty(tmp_path):
    assert history.daily_usage(tmp_path / "nope.sqlite3") == []
    assert "Sem histórico" in cli.render_history([])


def test_cli_history_json(tmp_path, monkeypatch, capsys):
    db = tmp_path / "h.sqlite3"
    snap(db, "2026-12-09T15:00:00", 20)
    monkeypatch.setattr(history, "DB_FILE", db)
    monkeypatch.setattr(history.daily_usage, "__defaults__", (db, 30))
    cli.main(["--history", "--json"])
    assert json.loads(capsys.readouterr().out)[0]["used"] == 20


def test_plan_fetch_records_history(tmp_path, monkeypatch):
    db = tmp_path / "h.sqlite3"
    monkeypatch.setattr(cli, "fetch_plan", lambda: PlanUsage(used=1, limit=1000, pct=0.1))
    monkeypatch.setattr(history.record, "__defaults__", (db, None))
    assert cli.fetch_and_record().used == 1
    assert db.exists()
