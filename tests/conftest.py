from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from smarthealth.app import Container, create_app
from smarthealth.consultations.adapters.outbound import InMemoryConsultationRepository
from smarthealth.shared.security import issue_token

NOW = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)


class FixedClock:
    def now(self):
        return NOW


@pytest.fixture
def container():
    return Container(repo=InMemoryConsultationRepository(), clock=FixedClock())


@pytest.fixture
def client(container):
    return TestClient(create_app(container))


def auth(sub, role, **kw):
    return {"Authorization": "Bearer " + issue_token(sub, role, **kw)}


def future(hours=24):
    return (NOW + timedelta(hours=hours)).isoformat()
