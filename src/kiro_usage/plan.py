"""Saldo do plano via `kiro-cli chat --v2 --no-interactive "/usage"` (consulta ao servidor)."""
from __future__ import annotations

from .i18n import L

import json
import os
import re
import subprocess
from pathlib import Path
from dataclasses import dataclass
import calendar
from datetime import date

ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]")
def _kiro_bin() -> str:
    # widgets do painel podem rodar sem ~/.local/bin no PATH
    import os
    import shutil

    return shutil.which("kiro-cli") or os.path.expanduser("~/.local/bin/kiro-cli")


ARGS = ["chat", "--v2", "--no-interactive", "/usage"]


@dataclass
class PlanUsage:
    used: float
    limit: float
    pct: float
    plan: str = ""
    resets_on: str = ""
    overages_enabled: bool | None = None
    overage_credits: float = 0.0

    @property
    def remaining(self) -> float:
        return self.limit - self.used

    def projection(self, today: date | None = None) -> float | None:
        """Uso estimado na renovação, mantendo o ritmo do ciclo atual (ciclo mensal)."""
        try:
            end = date.fromisoformat(self.resets_on)
        except ValueError:
            return None
        start = _previous_month(end)
        today = today or date.today()
        total = (end - start).days
        elapsed = (today - start).days + 1  # conta o dia de hoje
        if total <= 0 or elapsed <= 0:
            return None
        return self.used / min(elapsed, total) * total


def _previous_month(d: date) -> date:
    y, m = (d.year - 1, 12) if d.month == 1 else (d.year, d.month - 1)
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def parse_usage(text: str) -> PlanUsage | None:
    text = ANSI.sub("", text)
    m = re.search(r"Credits \(([\d.,]+) of ([\d.,]+) covered in plan\),\s*([\d.]+)%", text)
    if not m:
        return None
    num = lambda s: float(s.replace(",", ""))
    u = PlanUsage(used=num(m[1]), limit=num(m[2]), pct=float(m[3]))
    if h := re.search(r"resets on (\S+)\s*\|\s*(.+)", text):
        u.resets_on, u.plan = h[1], h[2].strip()
    if o := re.search(r"Overages:\s*(\w+)", text):
        u.overages_enabled = o[1].lower() == "enabled"
    if c := re.search(r"Overages credits:\s*([\d.,]+)", text):
        u.overage_credits = num(c[1])
    return u


_STATE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "kiro-usage"
PROBE_DIR = _STATE / "probe"
LEGACY_SESSIONS = Path.home() / ".kiro" / "sessions" / "cli"


def fetch_plan(timeout: float = 60) -> PlanUsage | None:
    # roda numa pasta própria: cada /usage cria uma sessão vazia, que é apagada em seguida
    PROBE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run([_kiro_bin(), *ARGS], capture_output=True, text=True,
                           timeout=timeout, cwd=PROBE_DIR)
    except (OSError, subprocess.TimeoutExpired):
        return None
    finally:
        cleanup_probe_sessions()
    return parse_usage(r.stdout + r.stderr)


def cleanup_probe_sessions(sessions_dir: Path = LEGACY_SESSIONS, probe_dir: Path = PROBE_DIR) -> int:
    """Apaga só sessões criadas pela consulta: cwd == probe_dir, sem turnos e sem mensagens."""
    removed = 0
    for meta in sessions_dir.glob("*.json"):
        try:
            d = json.loads(meta.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        turns = ((d.get("session_state") or {}).get("conversation_metadata") or {}).get("user_turn_metadatas")
        log = meta.with_suffix(".jsonl")
        if d.get("cwd") != str(probe_dir) or turns or (log.exists() and log.stat().st_size > 0):
            continue
        for f in (meta, log, meta.with_suffix(".history")):
            f.unlink(missing_ok=True)
        removed += 1
    return removed


def plan_to_dict(u: PlanUsage | None) -> dict:
    if u is None:
        return {"ok": False}
    return {"ok": True, "plan": u.plan, "used": u.used, "limit": u.limit, "pct": u.pct,
            "remaining": round(u.remaining, 4), "resets_on": u.resets_on,
            "overages_enabled": u.overages_enabled, "overage_credits": u.overage_credits,
            "projection": None if (p := u.projection()) is None else round(p, 2)}


def render_plan(u: PlanUsage | None) -> str:
    if u is None:
        return L("Plan: could not query (kiro-cli /usage).", "Plano: não foi possível consultar (kiro-cli /usage).")
    over = {True: L("overage on", "overage habilitado"), False: L("overage off", "overage desabilitado"),
            None: "overage ?"}[u.overages_enabled]
    width = 20
    filled = round(min(u.pct, 100) / 100 * width)
    return (
        L("Plan {p}: {u:.2f}/{l:.0f} credits  ", "Plano {p}: {u:.2f}/{l:.0f} créditos  ").format(
            p=u.plan or "?", u=u.used, l=u.limit)
        + f"{'█' * filled}{'░' * (width - filled)} {u.pct:.1f}%  "
        + L("{r:.2f} left  (resets {d}; {o}, extra {x:.2f})", "restam {r:.2f}  (renova {d}; {o}, extra {x:.2f})").format(
            r=u.remaining, d=u.resets_on or "?", o=over, x=u.overage_credits)
        + _projection_text(u)
    )


def _projection_text(u: PlanUsage) -> str:
    p = u.projection()
    if p is None:
        return ""
    warn = L("  ⚠ over the plan", "  ⚠ acima do plano") if p > u.limit else ""
    return L("\n  Projection to {d}: {p:.0f} credits ({x:.0f}% of plan)",
             "\n  Projeção até {d}: {p:.0f} créditos ({x:.0f}% do plano)").format(
        d=u.resets_on, p=p, x=p / u.limit * 100) + warn


class PlanPoller:
    """Consulta o saldo em thread de fundo; `line()` nunca bloqueia."""

    def __init__(self, interval: float, fetch=fetch_plan):
        import threading

        self.interval = interval
        self._fetch = fetch
        self._line: str | None = None
        self._updated: str = ""
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> "PlanPoller":
        if self.interval > 0:
            self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _run(self) -> None:
        from datetime import datetime

        while not self._stop.is_set():
            line = render_plan(self._fetch())
            with self._lock:
                self._line, self._updated = line, datetime.now().strftime("%H:%M")
            self._stop.wait(self.interval)

    def line(self) -> str | None:
        if self.interval <= 0:
            return None
        with self._lock:
            if self._line is None:
                return L("Plan: checking…", "Plano: consultando…")
            return f"{self._line}  [{L('at', 'às')} {self._updated}]"
