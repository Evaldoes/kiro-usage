"""Histórico do saldo do plano (cada consulta ao /usage) em SQLite."""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .plan import PlanUsage

DB_FILE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "kiro-usage" / "history.sqlite3"

SCHEMA = """
CREATE TABLE IF NOT EXISTS plan_snapshots (
    ts TEXT NOT NULL,            -- ISO 8601 UTC
    used REAL NOT NULL,
    limit_ REAL NOT NULL,
    pct REAL NOT NULL,
    resets_on TEXT,
    overage_credits REAL
);
CREATE INDEX IF NOT EXISTS idx_plan_snapshots_ts ON plan_snapshots(ts);
"""


def connect(path: Path = DB_FILE) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def record(u: PlanUsage, path: Path = DB_FILE, now: datetime | None = None) -> None:
    ts = (now or datetime.now(timezone.utc)).isoformat()
    with connect(path) as con:
        con.execute(
            "INSERT INTO plan_snapshots VALUES (?, ?, ?, ?, ?, ?)",
            (ts, u.used, u.limit, u.pct, u.resets_on, u.overage_credits),
        )


def daily_usage(path: Path = DB_FILE, days: int = 30) -> list[tuple[str, float, float]]:
    """(dia local, créditos gastos no dia, uso acumulado no fim do dia).

    Gasto do dia = maior `used` do dia − maior `used` do dia anterior no mesmo ciclo;
    na virada de ciclo (used cai), o gasto do dia é o próprio `used`.
    """
    if not path.exists():
        return []
    with connect(path) as con:
        rows = con.execute("SELECT ts, used, resets_on FROM plan_snapshots ORDER BY ts").fetchall()
    last_per_day: dict[str, tuple[float, str]] = {}
    for ts, used, resets in rows:
        day = datetime.fromisoformat(ts).astimezone().strftime("%Y-%m-%d")
        prev = last_per_day.get(day)
        if prev is None or prev[1] != resets or used >= prev[0]:
            last_per_day[day] = (used, resets)
    out: list[tuple[str, float, float]] = []
    prev_used, prev_cycle = None, None
    for day in sorted(last_per_day):
        used, cycle = last_per_day[day]
        if prev_used is None:
            spent = 0.0  # sem referência anterior
        elif cycle != prev_cycle or used < prev_used:
            spent = used
        else:
            spent = used - prev_used
        out.append((day, round(spent, 4), used))
        prev_used, prev_cycle = used, cycle
    return out[-days:]
