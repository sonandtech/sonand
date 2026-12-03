from datetime import UTC, date, datetime, time, timedelta

from app.modules.tickets import sla
from app.modules.tickets.models import Status, Ticket

TZ = sla.TZ
CAL = sla.Calendar()  # seg–sex, 08–18h


def local(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=TZ)


def test_minutes_between_same_day_and_outside_hours():
    # 2026-03-02 é segunda-feira
    assert CAL.minutes_between(local(2026, 3, 2, 9), local(2026, 3, 2, 11, 30)) == 150
    assert CAL.minutes_between(local(2026, 3, 2, 6), local(2026, 3, 2, 9)) == 60
    assert CAL.minutes_between(local(2026, 3, 2, 17), local(2026, 3, 2, 23)) == 60
    assert CAL.minutes_between(local(2026, 3, 2, 12), local(2026, 3, 2, 11)) == 0


def test_minutes_between_skips_night_weekend_and_holidays():
    # sexta 17h → segunda 9h = 1h + 1h
    assert CAL.minutes_between(local(2026, 3, 6, 17), local(2026, 3, 9, 9)) == 120
    cal = sla.Calendar(holidays=frozenset({date(2026, 3, 9)}))
    assert cal.minutes_between(local(2026, 3, 6, 17), local(2026, 3, 10, 9)) == 120


def test_add_minutes_rolls_over_to_next_business_day():
    due = CAL.add_minutes(local(2026, 3, 6, 17), 120)  # sexta 17h + 2h úteis
    assert due == local(2026, 3, 9, 9).astimezone(UTC)
    # aberto às 6h começa a contar às 8h
    assert CAL.add_minutes(local(2026, 3, 2, 6), 30) == local(2026, 3, 2, 8, 30)
    # termina exatamente no fim do expediente
    assert CAL.add_minutes(local(2026, 3, 2, 8), 600) == local(2026, 3, 2, 18)


def test_add_and_between_are_inverse():
    start = local(2026, 3, 4, 15, 20)
    for minutes in (1, 59, 600, 1441, 5000):
        assert CAL.minutes_between(start, CAL.add_minutes(start, minutes)) == minutes


def test_always_on():
    cal = sla.Calendar(always_on=True)
    start = local(2026, 3, 7, 23)  # sábado
    assert cal.add_minutes(start, 90) == start + timedelta(minutes=90)
    assert cal.minutes_between(start, start + timedelta(hours=5)) == 300


def test_custom_hours():
    cal = sla.Calendar(start=time(9), end=time(12), workdays=frozenset({5}))  # só sábado
    assert cal.add_minutes(local(2026, 3, 2, 10), 200) == local(2026, 3, 14, 9, 20)


def _ticket(**kw):
    t = Ticket(status=Status.open, sla_paused_minutes=0)
    for k, v in kw.items():
        setattr(t, k, v)
    return t


def test_status_of():
    now = datetime(2026, 3, 2, 12, tzinfo=UTC)
    h = timedelta(hours=1)
    assert sla.status_of(_ticket(resolution_due_at=None), now).state == "none"
    s = sla.status_of(
        _ticket(first_response_due_at=now + 3 * h, resolution_due_at=now + 8 * h), now
    )
    assert (s.state, s.target) == ("ok", "first_response")
    s = sla.status_of(_ticket(first_response_due_at=now + h, resolution_due_at=now + 8 * h), now)
    assert s.state == "due_soon"
    s = sla.status_of(
        _ticket(
            first_response_due_at=now - h,
            first_response_at=now - 2 * h,
            resolution_due_at=now + 5 * h,
        ),
        now,
    )
    assert (s.state, s.target) == ("ok", "resolution")
    s = sla.status_of(_ticket(first_response_due_at=now - h, resolution_due_at=now + 5 * h), now)
    assert s.state == "breached"
    s = sla.status_of(_ticket(resolution_due_at=now - h, sla_paused_at=now - 2 * h), now)
    assert s.state == "paused"
    s = sla.status_of(
        _ticket(status=Status.closed, resolution_due_at=now, resolved_at=now - h), now
    )
    assert s.state == "met"
