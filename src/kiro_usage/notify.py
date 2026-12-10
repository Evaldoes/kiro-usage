"""Notificações de desktop (notify-send) com estado para não repetir avisos."""
from __future__ import annotations

from .i18n import L

import json
import os
import shutil
import subprocess
from pathlib import Path

from .parser import Session
from .plan import PlanUsage

STATE_FILE = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "kiro-usage" / "notified.json"


def load_state(path: Path = STATE_FILE) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def save_state(state: dict, path: Path = STATE_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state))


def pending_alerts(plan: PlanUsage | None, sessions: list[Session], state: dict,
                   thresholds: list[int], session_limit: float,
                   context_limit: float = 0) -> list[tuple[str, str, str]]:
    """Retorna (urgência, título, corpo) e marca no `state` o que foi avisado."""
    alerts: list[tuple[str, str, str]] = []
    if plan:
        cycle = plan.resets_on or "?"
        done = set(state.get("plan", {}).get(cycle, []))
        crossed = [t for t in sorted(thresholds) if plan.pct >= t and t not in done]
        if crossed:
            t = crossed[-1]  # só o maior limite cruzado
            urg = "critical" if t >= 100 else "normal"
            alerts.append((urg, L("Kiro: {t}% of plan used", "Kiro: {t}% do plano usado").format(t=t),
                           L("{u:.0f} of {l:.0f} credits · {r:.0f} left · resets {c}",
                             "{u:.0f} de {l:.0f} créditos · restam {r:.0f} · renova {c}").format(
                               u=plan.used, l=plan.limit, r=plan.remaining, c=cycle)))
            done.update(crossed)
        proj = plan.projection()
        if proj and proj > plan.limit and "projection" not in done:
            alerts.append(("normal", L("Kiro: projected over plan", "Kiro: projeção acima do plano"),
                           L("At the current pace: ~{p:.0f} of {l:.0f} credits by {c}",
                             "No ritmo atual: ~{p:.0f} de {l:.0f} créditos até {c}").format(
                               p=proj, l=plan.limit, c=cycle)))
            done.add("projection")
        state["plan"] = {cycle: sorted(done, key=str)}  # descarta ciclos antigos
    if session_limit > 0:
        seen = set(state.get("sessions", []))
        for s in sessions:
            if s.credits >= session_limit and s.id not in seen:
                alerts.append(("normal", L("Kiro: session over {n:.0f} credits", "Kiro: sessão passou de {n:.0f} créditos")
                               .format(n=session_limit),
                               L("{c:.1f} credits", "{c:.1f} créditos").format(c=s.credits)
                               + f" · {Path(s.workspace).name} · {s.title}"))
                seen.add(s.id)
        state["sessions"] = sorted(seen)
    if context_limit > 0:
        warned = set(state.get("context", []))
        for s in sessions:
            if s.active and s.context_pct >= context_limit and s.id not in warned:
                alerts.append(("normal", L("Kiro: context at {p:.0f}%", "Kiro: contexto em {p:.0f}%").format(p=s.context_pct),
                               L("Session near the limit (may compact)", "Sessão perto do limite (pode compactar)")
                               + f" · {Path(s.workspace).name} · {s.title}"))
                warned.add(s.id)
        state["context"] = sorted(warned)
    return alerts


def send(urgency: str, title: str, body: str) -> None:
    exe = shutil.which("notify-send")
    if exe:
        subprocess.run([exe, "-a", "Kiro Usage", "-i", "utilities-system-monitor",
                        "-u", urgency, title, body], check=False)
