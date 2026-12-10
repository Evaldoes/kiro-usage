"""Dados fictícios para `--demo`: experimentar sem kiro-cli e gerar prints sem dados reais."""
from __future__ import annotations

import json
import math
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .plan import PlanUsage

# (título, repo, task no prompt, change OpenSpec, créditos, contexto %, minutos atrás, duração min, ativa)
SESSIONS = [
    ("Implement checkout flow, tasks 3-4", "shop-web", "SHOP-142", "add-checkout-flow", 23.8, 84.0, 1, 14, True),
    ("Implement checkout flow, tasks 1-2", "shop-web", "SHOP-142", "add-checkout-flow", 31.2, 46.5, 95, 18, False),
    ("Add idempotency keys to payments", "payments-api", "API-87", "payment-idempotency", 18.4, 38.0, 240, 11, False),
    ("Fix flaky webhook retry test", "payments-api", "API-91", "", 6.9, 12.3, 420, 5, False),
    ("Write migration guide v2 → v3", "docs-site", "DOC-12", "", 4.2, 9.1, 1500, 4, False),
    ("Refactor cart state to reducer", "shop-web", "SHOP-139", "cart-reducer", 27.5, 61.0, 2900, 16, False),
]

TOOLS = ["execute_bash", "fs_read", "fs_write", "execute_bash", "fs_read", "grep"]


def _ev(ts: datetime, payload: dict) -> str:
    return json.dumps({"id": "demo", "timestamp": ts.isoformat().replace("+00:00", "Z"), "payload": payload})


def build_sessions(root: Path | None = None, now: datetime | None = None) -> Path:
    """Escreve sessões fictícias no formato do kiro-cli e retorna a pasta raiz."""
    root = root or Path(tempfile.mkdtemp(prefix="kiro-usage-demo-"))
    now = now or datetime.now(timezone.utc)
    for i, (title, repo, task, change, credits, ctx, ago, dur, active) in enumerate(SESSIONS):
        end = now - timedelta(minutes=ago)
        start = end - timedelta(minutes=dur)
        d = root / f"demo{i % 3}" / f"sess_demo-{i}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "session.json").write_text(json.dumps({
            "title": title, "workspacePaths": [f"/home/dev/code/{repo}"],
            "createdAt": start.isoformat().replace("+00:00", "Z")}))
        lines = [
            _ev(start, {"type": "turn_start"}),
            _ev(start, {"type": "user", "content": f"Repo {repo}, branch {task}. Implement the next tasks."}),
        ]
        steps = 12 + i * 3
        for k in range(steps):
            ts = start + (end - start) * (k + 1) / steps
            tool = TOOLS[k % len(TOOLS)]
            args = {"command": "npm test"} if tool == "execute_bash" else {"path": f"src/module_{k}.ts"}
            if change and k == 0:
                args = {"path": f"openspec/changes/{change}/tasks.md"}
                tool = "fs_read"
            lines.append(_ev(ts, {"type": "tool_call", "toolName": tool, "args": args}))
            lines.append(_ev(ts, {"type": "session_metadata", "key": "creditSplit",
                                  "value": {"main": credits * (k + 1) / steps, "delegated": 0, "auxiliary": 0.01}}))
            lines.append(_ev(ts, {"type": "session_metadata", "key": "contextUsage",
                                  "value": {"usagePercentage": ctx * (k + 1) / steps}}))
        if not active:
            lines.append(_ev(end, {"type": "turn_end"}))
        (d / "messages.jsonl").write_text("\n".join(lines) + "\n")
    return root


def _next_month_first(today: date) -> date:
    return date(today.year + 1, 1, 1) if today.month == 12 else date(today.year, today.month + 1, 1)


def history_rows(today: date | None = None, days: int = 30) -> list[tuple[str, float, float]]:
    """Curva de uso plausível: dias úteis mais pesados, ciclo reinicia no dia 1."""
    today = today or date.today()
    rows: list[tuple[str, float, float]] = []
    used = 0.0
    for n in range(days - 1, -1, -1):
        day = today - timedelta(days=n)
        if day.day == 1:
            used = 0.0
        weekday = day.weekday() < 5
        spent = (30 + 25 * math.sin(n * 1.7) ** 2) if weekday else 2.5 + (n % 3)
        used += spent
        rows.append((day.isoformat(), round(spent, 2), round(used, 2)))
    return rows


def plan(today: date | None = None) -> PlanUsage:
    today = today or date.today()
    rows = history_rows(today)
    used = rows[-1][2] if rows else 0.0
    resets = _next_month_first(today)
    limit = 1000.0
    return PlanUsage(used=round(used, 2), limit=limit, pct=round(used / limit * 100, 1), plan="KIRO PRO",
                     resets_on=resets.isoformat(), overages_enabled=True, overage_credits=0.0)
