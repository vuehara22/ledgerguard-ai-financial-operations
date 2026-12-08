import json
from io import BytesIO
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from app.docs_pdf import (
    FORMAT_MARKER,
    MAX_PDF_BYTES,
    DocumentExtractionError,
    extract_document_text,
    extract_invoice_pdf,
    generate_invoice_pdf,
)
from app.policies import policy_chunks, search_policies

INVOICE = {
    "number": "INV-10499",
    "supplier": "Atlas Synthetic Supply",
    "date": "2026-06-10",
    "po_number": "PO-1024",
    "currency": "USD",
    "subtotal": "18.20",
    "tax": "1.38",
    "total": "19.58",
    "payment_terms": "Net 30",
    "account_ref": "SYN-ACCT-0001",
    "items": [{"sku": "FASTENER-01", "quantity": "2", "unit_price": "9.10"}],
}
FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
POLICY_TEST_CASES = json.loads((FIXTURES / "evaluations" / "policy_queries.json").read_text())


def _pdf_with_text(text: str | None = None) -> bytes:
    output = BytesIO()
    canvas = Canvas(output, invariant=1)
    if text:
        canvas.drawString(40, 700, text)
    canvas.showPage()
    canvas.save()
    return output.getvalue()


def test_pdf_roundtrip_and_real_text():
    pdf = generate_invoice_pdf(INVOICE)
    assert pdf == generate_invoice_pdf(INVOICE)
    assert extract_invoice_pdf(pdf) == INVOICE
    assert "Atlas Synthetic Supply" in extract_document_text(pdf)


def test_multipage_pdf_roundtrip():
    invoice = {**INVOICE, "items": INVOICE["items"] * 50}
    assert extract_invoice_pdf(generate_invoice_pdf(invoice)) == invoice


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "valid PDF header"),
        (b"%PDF-1.7\n", "could not be read"),
        (b"x" * (MAX_PDF_BYTES + 1), "upload limit"),
        (_pdf_with_text(), "no selectable text"),
        (_pdf_with_text("Unsupported layout"), "manual review"),
        (_pdf_with_text(FORMAT_MARKER), "Required PDF fields"),
    ],
    ids=["invalid-header", "truncated", "size", "no-text", "layout", "missing-fields"],
)
def test_rejects_unsupported_document(data, message):
    with pytest.raises(DocumentExtractionError, match=message):
        extract_invoice_pdf(data)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("account_ref", "867530900", "synthetic payment account reference"),
        ("account_ref", "SYN-ACCT-ABC", "synthetic payment account reference"),
        ("date", "2026-99-01", "YYYY-MM-DD"),
        ("subtotal", "18.123", "two decimal places"),
        ("currency", "EUR", "USD"),
    ],
)
def test_rejects_invalid_fields(field, value, message):
    pdf = generate_invoice_pdf({**INVOICE, field: value})
    with pytest.raises(DocumentExtractionError, match=message):
        extract_invoice_pdf(pdf)


def test_policy_index_preserves_versions():
    chunks = policy_chunks()
    assert len(chunks) == 16
    assert len({chunk.id for chunk in chunks}) == 8
    assert all(chunk.version == "1.0" and chunk.excerpt for chunk in chunks)


@pytest.mark.parametrize(
    "case", POLICY_TEST_CASES, ids=[case["policy"] or "abstain" for case in POLICY_TEST_CASES]
)
def test_top_policy_evidence(case):
    response = search_policies(case["query"])
    assert response["method"] == "lexical"
    assert response["abstained"] is (case["policy"] is None)
    if case["policy"] is None:
        assert response["results"] == []
        return
    evidence = response["results"][0]
    assert evidence["id"] == case["policy"]
    assert evidence["section"] == case["section"]
    assert evidence["version"] == "1.0"
    assert response["answer"] == evidence["excerpt"]


def test_checked_in_pdfs_match_evaluation_samples():
    from app.seed import sample_invoices

    sample_data = sample_invoices()
    cases = json.loads((FIXTURES / "evaluations" / "invoice_cases.json").read_text())
    assert {case["invoice_id"] for case in cases} == set(sample_data)
    for invoice_id, invoice in sample_data.items():
        path = FIXTURES / "invoices" / f"{invoice_id}.pdf"
        assert extract_invoice_pdf(path.read_bytes()) == invoice
