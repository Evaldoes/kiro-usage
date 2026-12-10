from datetime import date

from kiro_usage.notify import pending_alerts
from kiro_usage.parser import Session
from kiro_usage.plan import PlanUsage


def plan(used, resets="2027-01-01"):
    return PlanUsage(used=used, limit=1000, pct=used / 10, plan="KIRO PRO", resets_on=resets)


def test_projection_uses_monthly_cycle():
    p = plan(100)
    # ciclo 01/12 → 01/01 (31 dias); dia 10 = 10 dias decorridos
    assert round(p.projection(date(2026, 12, 10))) == 310
    assert plan(10, resets="2027-03-31").projection(date(2027, 3, 1)) is not None  # fev curto
    assert plan(1, resets="").projection() is None


def test_plan_threshold_alerts_only_once_and_only_highest():
    state = {}
    a = pending_alerts(plan(850), [], state, [50, 80, 100], 0)
    titles = [t for _, t, _ in a]
    assert "Kiro: 80% do plano usado" in titles and not any("50%" in t for t in titles)
    assert not [x for x in pending_alerts(plan(860), [], state, [50, 80, 100], 0) if "plano usado" in x[1]]
    a = pending_alerts(plan(1000), [], state, [50, 80, 100], 0)
    assert a[0][0] == "critical"


def test_new_cycle_resets_alerts():
    state = {}
    pending_alerts(plan(600), [], state, [50], 0)
    assert pending_alerts(plan(600, resets="2027-02-01"), [], state, [50], 0)


def test_session_limit_alert_once():
    s = Session(id="sess_x", path=None, title="T", workspace="/r/a", credits_main=60)
    state = {}
    assert len(pending_alerts(None, [s], state, [], 50)) == 1
    assert pending_alerts(None, [s], state, [], 50) == []


def test_context_alert_only_for_active_sessions_once():
    from datetime import datetime, timezone
    s = Session(id="sess_c", path=None, title="T", workspace="/r/a", context_pct=85,
                last_event_at=datetime.now(timezone.utc), _open_turns=1)
    idle = Session(id="sess_d", path=None, context_pct=95)
    state = {}
    a = pending_alerts(None, [s, idle], state, [], 0, 80)
    assert len(a) == 1 and "85%" in a[0][1]
    assert pending_alerts(None, [s], state, [], 0, 80) == []
