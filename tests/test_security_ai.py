import pytest

from smarthealth.ai.agent import PreDiagnosisAgent
from smarthealth.ai.mcp import McpClient
from smarthealth.shared.security import AuthError, FieldCipher, Principal, issue_token, verify_token
from tests.conftest import auth


def test_missing_and_tampered_token(client):
    assert client.get("/patients/pat-1/history").status_code == 401
    t = issue_token("pat-1", "patient") + "x"
    assert client.get("/patients/pat-1/history", headers={"Authorization": f"Bearer {t}"}).status_code == 401
    with pytest.raises(AuthError):
        verify_token(issue_token("a", "patient", ttl=-1))


def test_patient_cannot_read_other_patient(client):
    assert client.get("/patients/pat-2/history", headers=auth("pat-1", "patient")).status_code == 403


def test_patient_cannot_validate(client):
    assert client.post("/consultations/C1/validate", headers=auth("pat-1", "patient")).status_code == 403


def test_mfa_required_for_sensitive_action(client):
    h = auth("doc-1", "practitioner", mfa=False)
    assert client.post("/assistant/ask", headers=h, json={"patient_id": "pat-1", "question": "x"}).status_code == 403
    assert client.post("/consultations/C1/validate", headers=h).status_code == 403


def test_untrusted_device_denied(client):
    assert client.post("/consultations/C1/validate", headers=auth("doc-1", "practitioner", device_trusted=False)).status_code == 403


def test_audit_records_denials(client):
    client.get("/patients/pat-2/history", headers=auth("pat-1", "patient"))
    log = client.get("/audit", headers=auth("adm-1", "admin")).json()
    assert any(not e["allow"] and e["action"] == "history:read" for e in log)
    assert client.get("/audit", headers=auth("doc-1", "practitioner")).status_code == 403


def test_field_encryption_roundtrip_and_context_binding(container):
    raw = container.records.raw("pat-1")
    assert "pénicilline" not in raw  # chiffré au repos
    assert container.records.get("pat-1")["allergies"] == ["pénicilline"]
    c = FieldCipher()
    tok = c.encrypt("secret", "pat-1")
    with pytest.raises(Exception):
        c.decrypt(tok, "pat-2")  # AAD différente -> rejet


def test_rag_retrieves_relevant_protocol_and_flags_allergy(client):
    r = client.post("/assistant/ask", headers=auth("doc-1", "practitioner"),
                    json={"patient_id": "pat-1", "question": "douleur thoracique avec essoufflement et sueurs"})
    body = r.json()
    assert r.status_code == 200 and body["sources"][0]["id"] == "PROTO-CARDIO-01"
    assert body["requires_human_validation"] and "PAS un diagnostic" in body["disclaimer"]
    assert "pénicilline" in body["answer"]


def test_rag_scrubs_pii():
    from smarthealth.ai.rag import scrub_pii
    assert "[REDACTED]" in scrub_pii("patient 12345678 joint à a.b@mail.tn") and "12345678" not in scrub_pii("cin 12345678")


def test_mcp_discovery_and_least_privilege(container):
    ok = Principal("agent", "agent_ia", True, True, ["record:read"])
    cl = McpClient(container.mcp, ok)
    assert {t["name"] for t in cl.list_tools()} == {"get_patient_record", "search_history"}
    assert "result" in cl.call("get_patient_record", patient_id="pat-1")
    assert cl.call("search_history", patient_id="pat-1")["error"]["code"] == -32001  # portée absente
    assert cl.call("outil_inexistant")["error"]["code"] == -32601


def test_agent_without_scope_is_refused(container):
    ag = PreDiagnosisAgent(McpClient(container.mcp, Principal("a", "agent_ia", True, True, [])), container.rag)
    assert "error" in ag.run("pat-1", "fièvre")


def test_iot_alert_flow(client, container):
    h = auth("dev-9", "iot_device")
    assert client.post("/iot/readings", headers=h, json={"device_id": "dev-9", "patient_id": "pat-2", "metric": "glucose_mgdl", "value": 110}).json()["severity"] == "normal"
    assert client.post("/iot/readings", headers=h, json={"device_id": "dev-9", "patient_id": "pat-2", "metric": "glucose_mgdl", "value": 340}).json()["severity"] == "critical"
    container.bus.drain()
    assert container.read_model.alerts("pat-2")[0]["metric"] == "glucose_mgdl"
    assert any("ALERTE critical" in n["message"] for n in container.notifier.sent)
    assert client.post("/iot/readings", headers=auth("pat-1", "patient"), json={"device_id": "x", "patient_id": "pat-1", "metric": "heart_rate", "value": 80}).status_code == 403


def test_observability_endpoints(client):
    client.get("/health")
    assert "http_requests_total" in client.get("/metrics").text
    assert isinstance(client.get("/traces").json(), list)
