"""Leitura das sessões do kiro-cli em ~/.kiro/sessions/<hash>/sess_*/."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_ROOT = Path.home() / ".kiro" / "sessions"
ACTIVE_WINDOW = timedelta(minutes=5)
WRITE_TOOLS = {"fs_write", "write", "str_replace", "create_file", "edit_file"}
JIRA_RE = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")
CHANGE_RE = re.compile(r"openspec/changes/(?!archive/)([a-z0-9][a-z0-9-]*[a-z0-9])")


@dataclass
class Session:
    id: str
    path: Path
    title: str = ""
    workspace: str = ""
    created_at: datetime | None = None
    last_event_at: datetime | None = None
    credits_main: float = 0.0
    credits_delegated: float = 0.0
    credits_auxiliary: float = 0.0
    context_pct: float = 0.0
    turns: int = 0
    tools: Counter = field(default_factory=Counter)
    jira_keys: Counter = field(default_factory=Counter)
    changes: Counter = field(default_factory=Counter)
    files: Counter = field(default_factory=Counter)  # arquivos escritos via ferramentas de escrita

    @property
    def credits(self) -> float:
        return self.credits_main + self.credits_delegated + self.credits_auxiliary

    @property
    def active(self) -> bool:
        """Turno aberto e evento recente (turnos interrompidos não ficam ativos para sempre)."""
        if self._open_turns <= 0 or self.last_event_at is None:
            return False
        return datetime.now(timezone.utc) - self.last_event_at < ACTIVE_WINDOW

    _open_turns: int = 0

    @property
    def jira(self) -> str:
        return self.jira_keys.most_common(1)[0][0] if self.jira_keys else ""

    @property
    def change(self) -> str:
        return self.changes.most_common(1)[0][0] if self.changes else ""

    @property
    def task(self) -> str:
        """Chave de agrupamento: card do Jira, senão change do OpenSpec."""
        return self.jira or self.change or "-"


def _ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def apply_event(s: Session, ev: dict) -> None:
    p = ev.get("payload") or {}
    t = p.get("type")
    ts = _ts(ev.get("timestamp"))
    if ts and (s.last_event_at is None or ts > s.last_event_at):
        s.last_event_at = ts
    if t == "session_metadata":
        v = p.get("value") or {}
        if p.get("key") == "creditSplit":
            # valores acumulados da sessão
            s.credits_main = float(v.get("main") or 0)
            s.credits_delegated = float(v.get("delegated") or 0)
            s.credits_auxiliary = float(v.get("auxiliary") or 0)
        elif p.get("key") == "contextUsage":
            s.context_pct = float(v.get("usagePercentage") or 0)
    elif t == "user":
        text = p.get("content") if isinstance(p.get("content"), str) else json.dumps(p.get("content"))
        s.jira_keys.update(JIRA_RE.findall(text))
        s.changes.update(CHANGE_RE.findall(text))
    elif t == "tool_call":
        s.tools[p.get("toolName") or "?"] += 1
        args = p.get("args") or {}
        if p.get("toolName") in WRITE_TOOLS and isinstance(args.get("path"), str):
            s.files[args["path"]] += 1
        s.changes.update(CHANGE_RE.findall(json.dumps(args)))
    elif t == "turn_start":
        s.turns += 1
        s._open_turns += 1
    elif t == "turn_end":
        s._open_turns = max(0, s._open_turns - 1)


def load_session(dir_: Path) -> Session:
    s = Session(id=dir_.name, path=dir_)
    meta = dir_ / "session.json"
    if meta.exists():
        try:
            m = json.loads(meta.read_text())
            s.title = m.get("title") or ""
            s.workspace = (m.get("workspacePaths") or [""])[0]
            s.created_at = _ts(m.get("createdAt"))
        except (json.JSONDecodeError, OSError):
            pass
    msgs = dir_ / "messages.jsonl"
    if msgs.exists():
        with msgs.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    apply_event(s, json.loads(line))
                except json.JSONDecodeError:
                    continue  # linha parcial durante escrita
    if s.created_at is None:
        s.created_at = s.last_event_at
    return s


def find_sessions(root: Path = DEFAULT_ROOT) -> list[Path]:
    return sorted(p.parent for p in root.glob("*/sess_*/messages.jsonl"))


def load_all(root: Path = DEFAULT_ROOT) -> list[Session]:
    return [load_session(d) for d in find_sessions(root)]
