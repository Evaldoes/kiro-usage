"""CLI: resumo de créditos do kiro-cli e modo --watch."""
from __future__ import annotations

from .i18n import L

import argparse
import json
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .parser import DEFAULT_ROOT, Session, load_all
from .plan import PlanPoller, fetch_plan, plan_to_dict, render_plan


def _local(dt: datetime | None) -> str:
    return dt.astimezone().strftime("%Y-%m-%d %H:%M") if dt else "-"


def _short(text: str, n: int) -> str:
    return text if len(text) <= n else text[: n - 1] + "…"


def _bar(pct: float, width: int = 10) -> str:
    filled = round(min(max(pct, 0), 100) / 100 * width)
    return "█" * filled + "░" * (width - filled)


def filter_sessions(sessions: list[Session], days: int | None, workspace: str | None) -> list[Session]:
    out = sessions
    if days is not None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        out = [s for s in out if s.last_event_at and s.last_event_at >= cutoff]
    if workspace:
        out = [s for s in out if workspace in s.workspace]
    return out


CONTEXT_WARN = 80.0


def render_sessions(sessions: list[Session], limit: int, context_warn: float = CONTEXT_WARN) -> str:
    rows = sorted(sessions, key=lambda s: s.last_event_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)[:limit]
    lines = [f"{L('LAST EVENT', 'ÚLTIMO EVENTO'):16}  {L('CREDITS', 'CRÉDITOS'):>9}  {L('CONTEXT', 'CONTEXTO'):>17} {'TOOLS':>5}  {'REPO':20}  {L('TITLE', 'TÍTULO')}"]
    for s in rows:
        flag = "●" if s.active else " "
        lines.append(
            f"{_local(s.last_event_at):16}  {s.credits:9.2f}  {_bar(s.context_pct)} {s.context_pct:4.1f}%{'⚠' if s.context_pct >= context_warn else ' '} "
            f"{sum(s.tools.values()):5}  {_short(Path(s.workspace).name or '-', 20):20} {flag}{_short(s.title, 50)}"
        )
    return "\n".join(lines)


def render_daily(sessions: list[Session]) -> str:
    # créditos são acumulados por sessão; atribuídos ao dia do último evento
    per_day: dict[str, float] = defaultdict(float)
    for s in sessions:
        if s.last_event_at:
            per_day[s.last_event_at.astimezone().strftime("%Y-%m-%d")] += s.credits
    lines = [f"{L('DAY', 'DIA'):10}  {L('CREDITS', 'CRÉDITOS'):>9}"]
    for day in sorted(per_day):
        lines.append(f"{day:10}  {per_day[day]:9.2f}")
    return "\n".join(lines)


def render_by_repo(sessions: list[Session]) -> str:
    per: dict[str, list[float]] = defaultdict(lambda: [0.0, 0])
    for s in sessions:
        k = s.workspace or "-"
        per[k][0] += s.credits
        per[k][1] += 1
    lines = [f"{L('CREDITS', 'CRÉDITOS'):>9}  {L('SESSIONS', 'SESSÕES'):>7}  REPO"]
    for k, (c, n) in sorted(per.items(), key=lambda kv: -kv[1][0]):
        lines.append(f"{c:9.2f}  {n:7}  {k}")
    return "\n".join(lines)


def render_by_task(sessions: list[Session]) -> str:
    per: dict[str, dict] = {}
    for s in sessions:
        g = per.setdefault(s.task, {"credits": 0.0, "n": 0, "changes": set(), "repos": set(), "last": None})
        g["credits"] += s.credits
        g["n"] += 1
        if s.change:
            g["changes"].add(s.change)
        if s.workspace:
            g["repos"].add(Path(s.workspace).name)
        if s.last_event_at and (g["last"] is None or s.last_event_at > g["last"]):
            g["last"] = s.last_event_at
    lines = [f"{'TASK':14}  {L('CREDITS', 'CRÉDITOS'):>9}  {L('SESSIONS', 'SESSÕES'):>7}  {L('LAST EVENT', 'ÚLTIMO EVENTO'):16}  CHANGE / REPOS"]
    for k, g in sorted(per.items(), key=lambda kv: -kv[1]["credits"]):
        detail = ", ".join(sorted(g["changes"])) or "-"
        detail += f"  [{', '.join(sorted(g['repos']))}]" if g["repos"] else ""
        lines.append(f"{_short(k, 14):14}  {g['credits']:9.2f}  {g['n']:7}  {_local(g['last']):16}  {detail}")
    return "\n".join(lines)


def task_report(sessions: list[Session], key: str) -> str | None:
    """Relatório de uma task (card do Jira ou change do OpenSpec), pronto para colar em card/PR."""
    sel = [s for s in sessions if key in (s.task, s.jira, s.change) or key in s.jira_keys or key in s.changes]
    if not sel:
        return None
    sel.sort(key=lambda s: s.created_at or s.last_event_at or datetime.min.replace(tzinfo=timezone.utc))
    from collections import Counter

    tools: Counter = sum((s.tools for s in sel), start=Counter())
    files: Counter = sum((s.files for s in sel), start=Counter())
    changes = sorted({c for s in sel for c in s.changes})
    repos = sorted({Path(s.workspace).name for s in sel if s.workspace})
    busy = sum(((s.last_event_at - s.created_at) for s in sel if s.created_at and s.last_event_at), timedelta())
    first = sel[0].created_at
    last = max((s.last_event_at for s in sel if s.last_event_at), default=None)

    def hm(td: timedelta) -> str:
        m = int(td.total_seconds() // 60)
        return f"{m // 60}h{m % 60:02d}min"

    out = [
        f"## Kiro: {key}",
        "",
        L("- Credits: **{c:.2f}** across {n} session(s)", "- Créditos: **{c:.2f}** em {n} sessão(ões)").format(
            c=sum(s.credits for s in sel), n=len(sel)),
        L("- Period: {a} → {b} · run time: {t}", "- Período: {a} → {b} · tempo de execução: {t}").format(
            a=_local(first), b=_local(last), t=hm(busy)),
        L("- Repositories: ", "- Repositórios: ") + (", ".join(repos) or "-"),
        L("- OpenSpec changes: ", "- Changes OpenSpec: ") + (", ".join(changes) or "-"),
        L("- Tools: ", "- Ferramentas: ") + (", ".join(f"{n} ({c})" for n, c in tools.most_common()) or "-"),
        "",
        L("| Session | Repo | Credits | Context | Duration |", "| Sessão | Repo | Créditos | Contexto | Duração |"),
        "|---|---|---:|---:|---:|",
    ]
    for s in sel:
        dur = hm(s.last_event_at - s.created_at) if s.created_at and s.last_event_at else "-"
        out.append(f"| {s.title or s.id} | {Path(s.workspace).name or '-'} | {s.credits:.2f} | {s.context_pct:.0f}% | {dur} |")
    if files:
        out += ["", L("Files written by Kiro (shell commands not included):",
                      "Arquivos escritos pelo Kiro (comandos de shell não entram):")]
        out += [f"- `{f}`" for f in sorted(files)]
    return "\n".join(out)


def render_summary(sessions: list[Session], limit: int) -> str:
    total = sum(s.credits for s in sessions)
    tools = sum((s.tools for s in sessions), start=__import__("collections").Counter())
    top = ", ".join(f"{n} ({c})" for n, c in tools.most_common(5)) or "-"
    return (
        L("Sessions: {n}   Credits: {c:.2f}   Active: {a}\nTop tools: {t}\n\n",
          "Sessões: {n}   Créditos: {c:.2f}   Ativas: {a}\nTools mais usadas: {t}\n\n").format(
            n=len(sessions), c=total, a=sum(s.active for s in sessions), t=top)
        + render_sessions(sessions, limit)
    )


def summary_to_dict(sessions: list[Session], limit: int) -> dict:
    today = datetime.now().astimezone().strftime("%Y-%m-%d")
    rows = sorted(sessions, key=lambda s: s.last_event_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return {
        "total_credits": round(sum(s.credits for s in sessions), 4),
        "today_credits": round(sum(s.credits for s in sessions
                                   if s.last_event_at and s.last_event_at.astimezone().strftime("%Y-%m-%d") == today), 4),
        "active": sum(s.active for s in sessions),
        "sessions": [
            {"title": s.title, "repo": Path(s.workspace).name, "task": s.task, "credits": round(s.credits, 4),
             "context_pct": s.context_pct, "active": s.active,
             "last_event": s.last_event_at.isoformat() if s.last_event_at else None}
            for s in rows[:limit]
        ],
    }


DEMO = False


def fetch_and_record():
    """Consulta o saldo e grava no histórico (falha de gravação não derruba a consulta)."""
    from . import history

    if DEMO:
        from . import demo

        return demo.plan()

    u = fetch_plan()
    if u is not None:
        try:
            history.record(u)
        except Exception as exc:  # noqa: BLE001
            print(L("warning: could not save history: ", "aviso: não gravou histórico: ") + str(exc), file=sys.stderr)
    return u


def render_history(rows: list[tuple[str, float, float]]) -> str:
    if not rows:
        return L("No history yet: it is recorded on every balance check (--plan, --watch, widget).",
                 "Sem histórico ainda: ele é gravado a cada consulta do saldo (--plan, --watch, widget).")
    peak = max((spent for _, spent, _ in rows), default=0) or 1
    lines = [f"{L('DAY', 'DIA'):10}  {L('SPENT', 'GASTO'):>8}  {L('CUMULATIVE', 'ACUMULADO'):>10}"]
    for day, spent, used in rows:
        lines.append(f"{day:10}  {spent:8.2f}  {used:10.2f}  {'█' * round(spent / peak * 30)}")
    return "\n".join(lines)


def watch(args: argparse.Namespace) -> None:
    baseline: dict[str, float] = {}
    started = datetime.now(timezone.utc)
    poller = PlanPoller(args.plan_interval, fetch=fetch_and_record).start()
    try:
        while True:
            plan_line = poller.line()
            sessions = filter_sessions(load_all(args.root), None, args.workspace)
            for s in sessions:
                baseline.setdefault(s.id, s.credits if (s.last_event_at or started) < started else 0.0)
            recent = [s for s in sessions if s.last_event_at and s.last_event_at >= started - timedelta(minutes=args.window)]
            gained = sum(s.credits - baseline.get(s.id, 0) for s in sessions)
            out = [
                f"kiro-usage --watch  {datetime.now().strftime('%H:%M:%S')}  "
                + L("(every {i}s, Ctrl+C to quit)", "(intervalo {i}s, Ctrl+C para sair)").format(i=args.interval),
                L("Credits spent since watch started: ", "Créditos gastos desde o início do watch: ") + f"{gained:.2f}",
                *([plan_line] if plan_line else []),
                "",
                render_sessions(recent, args.limit, args.context_limit) if recent else L("No session activity in the last {w} min.", "Nenhuma sessão com atividade nos últimos {w} min.").format(w=args.window),
            ]
            sys.stdout.write("\x1b[2J\x1b[H" + "\n".join(out) + "\n")
            sys.stdout.flush()
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print()
    finally:
        poller.stop()


def run_notify(plan, sessions: list[Session], args: argparse.Namespace) -> None:
    from . import notify

    state = notify.load_state()
    thresholds = [int(t) for t in args.thresholds.split(",") if t.strip()]
    for alert in notify.pending_alerts(plan, sessions, state, thresholds, args.session_limit,
                                       args.context_limit):
        notify.send(*alert)
    notify.save_state(state)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kiro-usage", description=L("Credits and context usage for kiro-cli (local sessions).", "Créditos e contexto do kiro-cli (sessões locais)."))
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT, help=L("sessions directory (default: ~/.kiro/sessions)", "diretório de sessões (padrão: ~/.kiro/sessions)"))
    ap.add_argument("--days", type=int, help=L("only sessions active in the last N days", "só sessões com atividade nos últimos N dias"))
    ap.add_argument("--workspace", help=L("filter by part of the repo path", "filtra por trecho do caminho do repo"))
    ap.add_argument("--limit", type=int, default=20, help=L("max sessions listed", "máx. de sessões listadas"))
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--daily", action="store_true", help=L("credits per day", "créditos por dia"))
    g.add_argument("--by-repo", action="store_true", help=L("credits per repository", "créditos por repositório"))
    g.add_argument("--task", metavar=L("KEY", "CHAVE"), help=L("Markdown report for one task (Jira key or OpenSpec change)", "relatório de uma task (card do Jira ou change), em Markdown"))
    g.add_argument("--by-task", action="store_true", help=L("credits per Jira key / OpenSpec change", "créditos por card do Jira / change do OpenSpec"))
    g.add_argument("--watch", action="store_true", help=L("live view", "atualiza ao vivo"))
    g.add_argument("--history", action="store_true",
                   help=L("daily plan spend from recorded history (--days, default 30)", "gasto diário do plano a partir do histórico gravado (--days, padrão 30)"))
    g.add_argument("--plan", action="store_true", help=L("plan balance (asks the server via kiro-cli)", "saldo do plano (consulta o servidor via kiro-cli)"))
    ap.add_argument("--json", action="store_true", help=L("JSON output (summary or --plan), for widgets", "saída JSON (resumo ou --plan), p/ widgets"))
    ap.add_argument("--notify", action="store_true",
                    help=L("with --plan: desktop notifications (plan thresholds, projection, costly sessions), once each", "com --plan: envia notificações (limites do plano, projeção, sessões caras) sem repetir"))
    ap.add_argument("--thresholds", default="50,80,100", help=L("--notify: plan %% thresholds", "--notify: %% do plano que geram aviso"))
    ap.add_argument("--session-limit", type=float, default=50, help=L("--notify: credits per session (0 disables)", "--notify: créditos por sessão (0 desativa)"))
    ap.add_argument("--context-limit", type=float, default=CONTEXT_WARN,
                    help=L("context %% that shows ⚠ and (with --notify) alerts for active sessions", "%% de contexto que marca ⚠ e (com --notify) avisa em sessão ativa"))
    ap.add_argument("--interval", type=float, default=2.0, help=L("--watch refresh interval in seconds", "intervalo do --watch em segundos"))
    ap.add_argument("--plan-interval", type=float, default=300,
                    help=L("--watch: seconds between plan balance checks (0 disables)", "--watch: segundos entre consultas do saldo do plano (0 desativa)"))
    ap.add_argument("--window", type=int, default=60, help=L("--watch: show sessions active in the last N min", "--watch: mostra sessões ativas nos últimos N min"))
    ap.add_argument("--demo", action="store_true", help=L("use fake data (no kiro-cli needed; nothing is saved)", "usa dados fictícios (sem kiro-cli; nada é gravado)"))
    args = ap.parse_args(argv)

    global DEMO
    DEMO = args.demo
    if args.demo:
        from . import demo

        args.root = demo.build_sessions()
        args.notify = False

    if args.history:
        from . import history

        if args.demo:
            from . import demo

            rows = demo.history_rows(days=args.days or 30)
        else:
            rows = history.daily_usage(days=args.days or 30)
        if args.json:
            print(json.dumps([{"day": d, "spent": sp, "used": us} for d, sp, us in rows]))
        else:
            print(render_history(rows))
        return 0
    if args.plan:
        u = fetch_and_record()
        if args.notify:
            run_notify(u, load_all(args.root) if args.root.exists() else [], args)
        if args.json:
            print(json.dumps(plan_to_dict(u)))
        else:
            print(render_plan(u))
        return 0 if u else 1
    if not args.root.exists():
        print(L("Directory not found: ", "Diretório não encontrado: ") + str(args.root), file=sys.stderr)
        return 1
    if args.watch:
        watch(args)
        return 0
    sessions = filter_sessions(load_all(args.root), args.days, args.workspace)
    if args.json:
        print(json.dumps(summary_to_dict(sessions, args.limit)))
    elif args.daily:
        print(render_daily(sessions))
    elif args.task:
        report = task_report(sessions, args.task)
        if report is None:
            print(L("No sessions found for {k}.", "Nenhuma sessão encontrada para {k}.").format(k=args.task), file=sys.stderr)
            return 1
        print(report)
    elif args.by_task:
        print(render_by_task(sessions))
    elif args.by_repo:
        print(render_by_repo(sessions))
    else:
        print(render_summary(sessions, args.limit))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
