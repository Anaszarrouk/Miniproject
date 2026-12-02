"""EDA vs synchrone : la panne du service de notification ne bloque pas la validation."""
from tests.conftest import auth
from tests.test_api_flow import book


def test_async_decoupling_survives_notifier_outage(client, container):
    cid = book(client).json()["id"]
    container.notifier.down = True
    r = client.post(f"/consultations/{cid}/validate", headers=auth("doc-1", "practitioner"))
    assert r.status_code == 200  # la commande réussit malgré la panne (découplage temporel)
    container.bus.drain()
    assert container.bus.dead_letters, "après 3 tentatives, l'événement part en DLQ"
    assert container.notifier.sent == []


def test_retry_succeeds_when_service_recovers(client, container):
    cid = book(client).json()["id"]
    client.post(f"/consultations/{cid}/validate", headers=auth("doc-1", "practitioner"))
    container.notifier.down = True
    container.bus.drain(limit=2)  # tentatives échouées (consommateur indisponible)
    container.notifier.down = False
    container.bus.drain()
    assert len(container.notifier.sent) == 2


def test_idempotent_consumer(container):
    from smarthealth.shared.events import Event
    calls = []
    container.bus.subscribe("X", lambda e: calls.append(e.event_id), "c1")
    e = Event("X", {})
    container.bus.publish(e)
    container.bus.publish(e)  # livraison en double (at-least-once)
    container.bus.drain()
    assert len(calls) == 1
