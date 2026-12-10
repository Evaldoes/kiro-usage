import json
from pathlib import Path

from kiro_usage.cli import main, render_by_repo, render_daily
from kiro_usage.parser import load_all, load_session


def _ev(ts, payload):
    return json.dumps({"id": "x", "timestamp": ts, "payload": payload})


def make_session(root: Path, name="sess_a", workspace="/r/repo-a", finished=True, main_credits=3.5):
    d = root / "abc" / name
    d.mkdir(parents=True)
    (d / "session.json").write_text(json.dumps({
        "title": "Teste", "workspacePaths": [workspace], "createdAt": "2026-12-09T10:00:00Z"}))
    lines = [
        _ev("2026-12-09T10:00:01Z", {"type": "turn_start"}),
        _ev("2026-12-09T10:00:02Z", {"type": "session_metadata", "key": "creditSplit",
                                     "value": {"main": 1.0, "delegated": 0, "auxiliary": 0.01}}),
        _ev("2026-12-09T10:00:03Z", {"type": "tool_call", "toolName": "execute_bash"}),
        _ev("2026-12-09T10:00:04Z", {"type": "session_metadata", "key": "contextUsage",
                                     "value": {"usagePercentage": 12.5}}),
        _ev("2026-12-09T10:00:05Z", {"type": "session_metadata", "key": "creditSplit",
                                     "value": {"main": main_credits, "delegated": 0.5, "auxiliary": 0.01}}),
    ]
    if finished:
        lines.append(_ev("2026-12-09T10:00:06Z", {"type": "turn_end"}))
    lines.append('{"partial')  # linha truncada não deve quebrar
    (d / "messages.jsonl").write_text("\n".join(lines) + "\n")
    return d


def test_credit_split_is_cumulative_last_wins(tmp_path):
    s = load_session(make_session(tmp_path))
    assert round(s.credits, 2) == 4.01
    assert s.context_pct == 12.5
    assert s.tools["execute_bash"] == 1
    assert s.turns == 1 and not s.active
    assert s.workspace == "/r/repo-a" and s.title == "Teste"


def test_open_turn_is_active_only_if_recent(tmp_path):
    from datetime import datetime, timezone
    s = load_session(make_session(tmp_path, finished=False))
    assert not s.active  # evento antigo: turno interrompido
    s.last_event_at = datetime.now(timezone.utc)
    assert s.active


def test_aggregations(tmp_path):
    make_session(tmp_path, "sess_a", "/r/a", main_credits=1)
    make_session(tmp_path, "sess_b", "/r/b", main_credits=2)
    sessions = load_all(tmp_path)
    assert len(sessions) == 2
    assert "2026-12-09" in render_daily(sessions)
    by_repo = render_by_repo(sessions).splitlines()
    assert by_repo[1].endswith("/r/b")  # maior gasto primeiro


def test_cli_summary(tmp_path, capsys):
    make_session(tmp_path)
    assert main(["--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Créditos: 4.01" in out and "execute_bash" in out


def test_cli_missing_root(tmp_path):
    assert main(["--root", str(tmp_path / "nope")]) == 1


def test_cli_json(tmp_path, capsys):
    make_session(tmp_path)
    main(["--root", str(tmp_path), "--json"])
    d = json.loads(capsys.readouterr().out)
    assert d["total_credits"] == 4.01 and d["sessions"][0]["repo"] == "repo-a"


def test_task_from_jira_key_and_openspec_change(tmp_path, capsys):
    d = make_session(tmp_path)
    with (d / "messages.jsonl").open("a") as fh:
        fh.write(_ev("2026-12-09T10:00:07Z", {"type": "user", "content": "Repo x, branch SHOP-142, task 2"}) + "\n")
        fh.write(_ev("2026-12-09T10:00:08Z", {"type": "tool_call", "toolName": "fs_read",
                                              "args": {"path": "openspec/changes/my-change/tasks.md"}}) + "\n")
        fh.write(_ev("2026-12-09T10:00:09Z", {"type": "tool_call", "toolName": "fs_read",
                                              "args": {"path": "openspec/changes/archive/old/tasks.md"}}) + "\n")
    s = load_session(d)
    assert s.jira == "SHOP-142" and s.change == "my-change" and s.task == "SHOP-142"
    main(["--root", str(tmp_path), "--by-task"])
    assert "SHOP-142" in capsys.readouterr().out


def test_task_falls_back_to_change(tmp_path):
    s = load_session(make_session(tmp_path))
    assert s.task == "-"
    s.changes["x-change"] += 1
    assert s.task == "x-change"


def test_task_report(tmp_path, capsys):
    d = make_session(tmp_path)
    with (d / "messages.jsonl").open("a") as fh:
        fh.write(_ev("2026-12-09T10:00:07Z", {"type": "user", "content": "branch SHOP-142"}) + "\n")
        fh.write(_ev("2026-12-09T10:30:00Z", {"type": "tool_call", "toolName": "fs_write",
                                              "args": {"path": "src/a.ts", "text": "x"}}) + "\n")
    assert main(["--root", str(tmp_path), "--task", "SHOP-142"]) == 0
    out = capsys.readouterr().out
    assert "## Kiro: SHOP-142" in out and "**4.01**" in out
    assert "0h30min" in out and "`src/a.ts`" in out and "fs_write (1)" in out
    assert main(["--root", str(tmp_path), "--task", "NOPE-1"]) == 1
