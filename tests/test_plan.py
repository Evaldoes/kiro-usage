from kiro_usage import cli, plan
from kiro_usage.plan import parse_usage, render_plan

SAMPLE = """\x1b[1mEstimated Usage | resets on 2027-01-01 | KIRO PRO\x1b[0m
Credits (31.82 of 1000 covered in plan), 3.2%
Overages: Enabled
Overages credits: 0.00 credits
"""


def test_parse_usage():
    u = parse_usage(SAMPLE)
    assert (u.used, u.limit, u.pct) == (31.82, 1000, 3.2)
    assert u.plan == "KIRO PRO" and u.resets_on == "2027-01-01"
    assert u.overages_enabled is True and round(u.remaining, 2) == 968.18


def test_parse_usage_unrecognized():
    assert parse_usage("error: not logged in") is None
    assert "não foi possível" in render_plan(None)


def test_cli_plan(monkeypatch, capsys):
    monkeypatch.setattr(cli, "fetch_plan", lambda: parse_usage(SAMPLE))
    assert cli.main(["--plan"]) == 0
    assert "restam 968.18" in capsys.readouterr().out


def test_poller_runs_in_background():
    import threading, time
    gate = threading.Event()

    def slow_fetch():
        gate.wait(2)
        return parse_usage(SAMPLE)

    p = plan.PlanPoller(60, fetch=slow_fetch).start()
    assert p.line() == "Plano: consultando…"  # não bloqueia
    gate.set()
    for _ in range(100):
        if "restam" in (p.line() or ""):
            break
        time.sleep(0.01)
    assert "restam 968.18" in p.line()
    p.stop()


def test_poller_disabled():
    assert plan.PlanPoller(0).start().line() is None


def test_plan_json(monkeypatch, capsys):
    import json
    monkeypatch.setattr(cli, "fetch_plan", lambda: parse_usage(SAMPLE))
    cli.main(["--plan", "--json"])
    d = json.loads(capsys.readouterr().out)
    assert d["ok"] and d["remaining"] == 968.18
    assert plan.plan_to_dict(None) == {"ok": False}


def test_cleanup_only_removes_empty_probe_sessions(tmp_path):
    import json
    probe = tmp_path / "probe"
    cli_dir = tmp_path / "cli"
    cli_dir.mkdir()

    def sess(name, cwd, turns=(), log=""):
        (cli_dir / f"{name}.json").write_text(json.dumps({
            "cwd": str(cwd), "session_state": {"conversation_metadata": {"user_turn_metadatas": list(turns)}}}))
        (cli_dir / f"{name}.jsonl").write_text(log)

    sess("probe_empty", probe)
    sess("probe_used", probe, log='{"kind":"Prompt"}\n')
    sess("probe_turns", probe, turns=[{}])
    sess("user_empty", tmp_path / "other")
    assert plan.cleanup_probe_sessions(cli_dir, probe) == 1
    left = sorted(p.stem for p in cli_dir.glob("*.json"))
    assert left == ["probe_turns", "probe_used", "user_empty"]
    assert not (cli_dir / "probe_empty.jsonl").exists()
