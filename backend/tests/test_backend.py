from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.reconcile import invoice_exposure, money, next_approval_state
from app.schemas import Finding

API = "/api/v1"
GUIDED = "sample-risk"


@pytest.fixture
def client(tmp_path):
    url = f"sqlite:///{tmp_path / 'sandbox.sqlite3'}"
    with TestClient(create_app(url)) as client:
        yield client


def run_guided_audit(client):
    response = client.post(f"{API}/audits/run", json={"invoice_id": GUIDED})
    assert response.status_code == 200, response.text
    return response.json()


def decision(client, approval_id, target, reason="Verification with the assigned reviewer."):
    return client.post(
        f"{API}/approvals/{approval_id}/decision", json={"decision": target, "reason": reason},
    )


def test_decimal_precision_and_rounding():
    assert money(Decimal("19.99") * Decimal("3")) == Decimal("59.97")
    assert money(Decimal("0.105")) == Decimal("0.11")


def test_audit_rerun_deduplicates_exposure_findings_and_approvals(client):
    before = client.get(f"{API}/dashboard").json()
    first = run_guided_audit(client)
    assert {item["rule_id"] for item in first["findings"]} == {"EXACT_DUPLICATE", "BANK_CHANGE"}
    assert {item["id"] for item in first["policy_references"]} == {"FIN-005", "FIN-007"}
    assert first["invoice"]["purchase_order"]["number"] == first["invoice"]["po_number"]
    assert first["invoice"]["goods_receipt"]["po_number"] == first["invoice"]["po_number"]
    assert len(first["stages"]) == 10
    assert first["duration_ms"] > 0
    assert invoice_exposure([Finding.model_validate(row) for row in first["findings"]]) == Decimal("2175.02")
    after = client.get(f"{API}/dashboard").json()
    assert Decimal(after["potential_exposure"]) - Decimal(before["potential_exposure"]) == Decimal("2175.02")
    assert Decimal(after["duplicate_exposure"]) - Decimal(before["duplicate_exposure"]) == Decimal("2175.02")
    assert after["invoices_processed"] == before["invoices_processed"] + 1
    assert after["pending_approvals"] == before["pending_approvals"] + 1

    second = run_guided_audit(client)
    assert second["id"] != first["id"]
    assert second["findings"] == first["findings"]
    assert second["approval_id"] == first["approval_id"]
    assert client.get(f"{API}/audits/{first['id']}").json() == first
    assert client.get(f"{API}/dashboard").json()["potential_exposure"] == after["potential_exposure"]
    scoped = [row for row in client.get(f"{API}/exceptions").json() if row["invoice_id"] == GUIDED]
    assert len(scoped) == 2
    assert sum(row["invoice_id"] == GUIDED for row in client.get(f"{API}/approvals").json()) == 1


def test_state_transitions_and_critical_payment_restrictions(client):
    audit = run_guided_audit(client)
    approval_id = audit["approval_id"]
    assert decision(client, approval_id, "approve").status_code == 409
    assert decision(client, approval_id, "resolve").status_code == 409
    escalated = decision(client, approval_id, "escalate", "Recheck with fictitious alice@example.test.")
    assert escalated.status_code == 200, escalated.text
    assert escalated.json()["state"] == "Escalated"
    assert decision(client, approval_id, "approve").status_code == 409
    assert decision(client, approval_id, "resolve").json()["state"] == "Resolved"
    assert decision(client, approval_id, "approve").status_code == 409
    assert run_guided_audit(client)["approval_id"] == approval_id
    assert client.get(f"{API}/approvals/{approval_id}").json()["state"] == "Resolved"
    events = client.get(f"{API}/audit-events").json()
    escalation = next(row for row in events if row["new_state"] == "Escalated")
    assert escalation["previous_state"] == "Pending Review"
    assert "[redacted]" in escalation["reason"]
    assert audit["id"] in {row["correlation_id"] for row in events}
    assert next_approval_state("Pending Review", "approve", critical=False) == "Approved"


def test_upload_submit_and_reset_isolate_browser_sandboxes(client):
    assert client.get(f"{API}/dashboard").status_code == 200
    first_cookie = client.cookies["ledgerguard_demo"]
    sample = client.get(f"{API}/samples/sample-clean/pdf")
    assert sample.headers["content-type"] == "application/pdf"
    post = client.post(
        f"{API}/invoices/upload", files={"file": ("synthetic.pdf", sample.content, "application/pdf")},
    )
    assert post.status_code == 200, post.text
    fields = post.json()
    assert fields.pop("extracted_text")
    uploaded = client.post(f"{API}/invoices/submit", json=fields)
    assert uploaded.status_code == 201, uploaded.text
    uploaded_id = uploaded.json()["id"]
    audit_id = run_guided_audit(client)["id"]

    client.cookies.clear()
    second_login = client.get(f"{API}/dashboard")
    assert second_login.status_code == 200
    second_cookie = client.cookies["ledgerguard_demo"]
    assert second_cookie != first_cookie
    assert client.get(f"{API}/invoices/{uploaded_id}").status_code == 404
    assert client.get(f"{API}/audits/{audit_id}").status_code == 404
    assert client.post(f"{API}/demo/reset").status_code == 200
    assert client.cookies["ledgerguard_demo"] != second_cookie
    client.cookies.clear()
    client.cookies.set("ledgerguard_demo", first_cookie, domain="testserver.local", path="/api/v1/")
    assert client.get(f"{API}/invoices/{uploaded_id}").status_code == 200
    assert client.get(f"{API}/audits/{audit_id}").status_code == 200
    assert client.post(f"{API}/demo/reset").status_code == 200
    assert client.get(f"{API}/invoices/{uploaded_id}").status_code == 404
    assert client.get(f"{API}/invoices/{GUIDED}").json()["status"] == "Not Run"
    assert client.get(f"{API}/audit-events").json() == []


def test_api_validation_unknown_records_cors_and_upload_errors(client):
    assert client.get("/health").json() == {"status": "ok"}
    response = client.get(f"{API}/dashboard")
    assert response.headers["cache-control"] == "private, no-store"
    assert "HttpOnly" in response.headers["set-cookie"]
    assert client.get(f"{API}/invoices/unknown").status_code == 404
    assert client.post(f"{API}/audits/run", json={"id": "unknown"}).status_code == 422
    invalid = client.post(f"{API}/invoices/submit", json={"account_ref": "unsafe"})
    assert invalid.status_code == 422 and '"unsafe"' not in invalid.text
    cross_site = client.post(
        f"{API}/demo/reset", headers={"Origin": "https://untrusted.example", "Sec-Fetch-Site": "cross-site"},
    )
    assert cross_site.status_code == 403
    unsupported = client.post(
        f"{API}/invoices/upload", files={"file": ("note.txt", b"example", "text/plain")},
    )
    assert unsupported.status_code == 415
    invalid_pdf = client.post(
        f"{API}/invoices/upload", files={"file": ("example.pdf", b"example", "application/pdf")},
    )
    assert invalid_pdf.status_code == 422
    oversized = client.post(
        f"{API}/invoices/upload", files={"file": ("example.pdf", b"0" * (5 * 1024**2 + 1), "application/pdf")},
    )
    assert oversized.status_code == 413


def test_policy_search_returns_versioned_evidence_and_abstains(client):
    result = client.post(
        f"{API}/policies/search", json={"query": "Can one manager approve an invoice above $25,000?"},
    ).json()
    assert result["method"] == "lexical"
    assert not result["abstained"]
    assert result["results"][0]["id"] == "FIN-001"
    assert result["results"][0]["version"]
    unknown = client.post(f"{API}/policies/search", json={"query": "polymer chromatography experiments"}).json()
    assert unknown["abstained"] and unknown["results"] == []


def test_document_upload_rate_is_limited_before_extraction(client):
    assert client.get(f"{API}/dashboard").status_code == 200
    for _ in range(12):
        response = client.post(
            f"{API}/invoices/upload", files={"file": ("example.pdf", b"example", "application/pdf")},
        )
        assert response.status_code == 422
    rejected = client.post(
        f"{API}/invoices/upload", files={"file": ("example.pdf", b"example", "application/pdf")},
    )
    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "60"
