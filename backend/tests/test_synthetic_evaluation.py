import json
from pathlib import Path

import pytest

from app.reconcile import InvoiceRecord, analyze
from app.schemas import GoodsReceipt, InvoiceInput, PurchaseOrder, VendorOut
from app.seed import make_dataset

DATA_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "evaluations" / "invoice_cases.json"
EXPECTED = json.loads(DATA_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def scenario_results():
    vendors, invoices, orders, receipts = make_dataset()
    vendor_index = {row["name"]: VendorOut.model_validate(row) for row in vendors}
    order_index = {row["number"]: PurchaseOrder.model_validate(row) for row in orders}
    receipt_index = {row["po_number"]: GoodsReceipt.model_validate(row) for row in receipts}
    results = {}
    previous = []
    for sequence, row in enumerate(invoices):
        invoice = InvoiceInput.model_validate({key: value for key, value in row.items() if key != "id"})
        record = InvoiceRecord(row["id"], invoice, sequence)
        results[record.id] = analyze(
            record,
            vendor_index.get(invoice.supplier),
            order_index.get(invoice.po_number),
            receipt_index.get(invoice.po_number),
            previous,
        )
        previous.append(record)
    return results


@pytest.mark.parametrize("case", EXPECTED, ids=[case["invoice_id"] for case in EXPECTED])
def test_synthetic_rule_evaluation(case, scenario_results):
    result = scenario_results[case["invoice_id"]]
    assert result.status == case["expected_status"]
    assert sorted(finding.rule_id for finding in result.findings) == case["expected_rule_ids"]
    assert all(finding.evidence and finding.recommended_action for finding in result.findings)
