from tests.conftest import auth, future


def book(client, hours=24, dur=30):
    return client.post("/consultations", headers=auth("pat-1", "patient"), json={
        "patient_id": "pat-1", "practitioner_id": "doc-1", "start": future(hours),
        "duration_min": dur, "reason": "palpitations"})


def test_end_to_end_flow_with_cqrs_eventual_consistency(client, container):
    r = book(client)
    assert r.status_code == 201
    cid = r.json()["id"]
    # CQRS : le modèle de lecture n'est PAS encore à jour (cohérence à terme)
    assert container.read_model.history("pat-1") == []
    assert container.bus.pending() > 0
    container.bus.drain()
    h = container.read_model.history("pat-1")
    assert h[0]["status"] == "REQUESTED" and h[0]["patient_name"] == "Amel Ben Salah"
    assert client.post(f"/consultations/{cid}/validate", headers=auth("doc-1", "practitioner")).status_code == 200
    container.bus.drain()
    assert container.read_model.history("pat-1")[0]["status"] == "VALIDATED"
    assert {n["channel"] for n in container.notifier.sent} == {"sms", "email"}


def test_business_rule_violation_is_422(client):
    assert book(client).status_code == 201
    assert book(client).status_code == 422  # double réservation


def test_read_model_rebuild_from_event_log(client, container):
    book(client)
    container.bus.drain()
    container.read_model._db.execute("DELETE FROM history_view")
    assert container.read_model.history("pat-1") == []
    assert container.read_model.rebuild(container.bus) >= 1
    assert len(container.read_model.history("pat-1")) == 1


def test_history_search_denormalized(client, container):
    book(client)
    container.bus.drain()
    r = client.get("/patients/pat-1/history", params={"q": "mansour"}, headers=auth("pat-1", "patient"))
    assert r.status_code == 200 and len(r.json()) == 1
