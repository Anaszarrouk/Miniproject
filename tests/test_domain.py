from datetime import timedelta

import pytest

from smarthealth.consultations.domain.model import Consultation, DomainError, Status, TimeSlot
from tests.conftest import NOW


def mk(start_h=24, dur=30, existing=()):
    return Consultation.schedule("C1", "pat-1", "doc-1", TimeSlot(NOW + timedelta(hours=start_h), dur),
                                 "palpitations", NOW, list(existing))


def test_schedule_emits_event():
    c = mk()
    assert c.status is Status.REQUESTED and c.events[0][0] == "ConsultationRequested"


def test_past_slot_rejected():
    with pytest.raises(DomainError):
        mk(start_h=-1)


@pytest.mark.parametrize("d", [5, 14, 61, 240])
def test_duration_bounds(d):
    with pytest.raises(DomainError):
        mk(dur=d)


def test_double_booking_rejected():
    a = mk()
    with pytest.raises(DomainError, match="indisponible"):
        mk(start_h=24.25, existing=[a])


def test_adjacent_slots_ok():
    a = mk(dur=30)
    b = Consultation.schedule("C2", "pat-2", "doc-1", TimeSlot(a.slot.end, 30), "x", NOW, [a])
    assert b.status is Status.REQUESTED


def test_only_assigned_practitioner_validates():
    c = mk()
    with pytest.raises(DomainError):
        c.validate("doc-2")
    c.validate("doc-1")
    assert c.status is Status.VALIDATED
    with pytest.raises(DomainError):
        c.validate("doc-1")  # transition invalide


def test_cancel_window():
    with pytest.raises(DomainError, match="2 h"):
        mk(start_h=1).cancel(NOW)
    c = mk(start_h=5)
    c.cancel(NOW)
    assert c.status is Status.CANCELLED
