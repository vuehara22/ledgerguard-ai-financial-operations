"""Explainable matching and risk analysis over typed invoice records."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from .schemas import (
    Discrepancy,
    Finding,
    GoodsReceipt,
    InvoiceInput,
    MatchStatus,
    PurchaseOrder,
    VendorOut,
)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
APPROVAL_THRESHOLD = Decimal("25000")


@dataclass(frozen=True)
class InvoiceRecord:
    id: str
    invoice: InvoiceInput
    sequence: int


@dataclass(frozen=True)
class Analysis:
    status: MatchStatus
    discrepancies: list[Discrepancy]
    findings: list[Finding]


def money(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def normalize_number(number: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", number.upper())


def quantities(items) -> dict[str, Decimal]:
    values = defaultdict(Decimal)
    for item in items:
        values[item.sku] += item.quantity
    return dict(values)


def find_duplicate(invoice: InvoiceInput, previous: list[InvoiceRecord]) -> tuple[str, str] | None:
    same_supplier = [record for record in previous if record.invoice.supplier == invoice.supplier]
    for record in same_supplier:
        if record.invoice.number == invoice.number:
            return "EXACT_DUPLICATE", record.id
    normalized = normalize_number(invoice.number)
    for record in same_supplier:
        prior = record.invoice
        if (
            normalized
            and normalize_number(prior.number) == normalized
            and (prior.currency, prior.total, prior.po_number) == (
                invoice.currency, invoice.total, invoice.po_number
            )
            and abs((prior.date - invoice.date).days) <= 7
        ):
            return "NEAR_DUPLICATE", record.id
    return None


def analyze(
    record: InvoiceRecord,
    vendor: VendorOut | None,
    order: PurchaseOrder | None,
    receipt: GoodsReceipt | None,
    previous: list[InvoiceRecord],
    price_tolerance_percent: Decimal = Decimal("2.00"),
    quantity_tolerance: Decimal = ZERO,
) -> Analysis:
    invoice = record.invoice
    findings: dict[str, Finding] = {}
    discrepancies: list[Discrepancy] = []
    detected = datetime.now(UTC)

    def flag(
        rule, category, severity, evidence, action, explanation, exposure=ZERO, *,
        anomaly=False,
    ):
        exposure = min(invoice.total, max(exposure, ZERO))
        current = findings.get(rule)
        if current:
            evidence = f"{current.evidence} {evidence}"
            exposure = min(invoice.total, current.exposure + exposure)
        findings[rule] = Finding(
            invoice_id=record.id, rule_id=rule, category=category, severity=severity,
            evidence=evidence, exposure=money(exposure), recommended_action=action,
            explanation=explanation, evidence_type="Unverified Anomaly" if anomaly else "Rule Violation",
            detected_at=detected,
        )

    def discrepancy(field, expected, actual, evidence, action):
        difference = str(actual - expected) if isinstance(expected, Decimal) else "—"
        discrepancies.append(Discrepancy(
            field=field, expected=str(expected), actual=str(actual), difference=difference,
            evidence=evidence, recommended_action=action,
        ))

    if not vendor or not vendor.authorized:
        flag("UNAUTHORIZED_SUPPLIER", "Unauthorized supplier", "Critical",
             f"{invoice.supplier} is absent from the approved supplier register.",
             "Confirm onboarding before proceeding.", "Supplier authorization is required.", invoice.total)
    if vendor:
        if invoice.account_ref != vendor.account_ref:
            flag("BANK_CHANGE", "Bank account change", "Critical",
                 f"Invoice reference ends in {invoice.account_ref[-4:]}; approved reference ends in "
                 f"{vendor.account_ref[-4:]}.",
                 "Place the invoice on hold and verify through a known supplier contact.",
                 "The document requests a different payment destination.", invoice.total, anomaly=True)
        if invoice.payment_terms != vendor.payment_terms:
            flag("POLICY_TERMS", "Payment policy violation", "Medium",
                 f"Document states {invoice.payment_terms}; approved terms are {vendor.payment_terms}.",
                 "Confirm contract terms with the supplier owner.", "Payment terms differ from the register.")

    if invoice.total > APPROVAL_THRESHOLD:
        flag("POLICY_APPROVAL", "Approval documentation", "Critical",
             f"Invoice total USD {invoice.total} exceeds USD 25,000 and has no dual-approval evidence.",
             "Obtain independent approvals before any payment review.",
             "Policy requires two documented approvers above the threshold.")

    if not order:
        action = "Locate the approved purchase order."
        discrepancy("Purchase order", "Approved PO", invoice.po_number, "No matching PO.", action)
        flag("PO_MISSING", "Purchase order mismatch", "High", f"No PO exists for {invoice.po_number}.",
             action, "The invoice has no approved purchase authorization.", invoice.total)
    else:
        for label, approved, billed in (
            ("Supplier", order.supplier, invoice.supplier), ("Currency", order.currency, invoice.currency),
        ):
            if approved != billed:
                action = f"Verify the invoice {label.lower()} with the purchase order owner."
                evidence = f"{order.number} has {approved}; invoice has {billed}."
                discrepancy(label, approved, billed, evidence, action)
                flag("PO_IDENTITY", "Purchase order mismatch", "High", evidence, action,
                     "Purchase order identity does not match the invoice.", invoice.total)
        if invoice.total > order.total:
            action = "Request a corrected bill or an approved purchase order amendment."
            evidence = f"Invoice USD {invoice.total} exceeds {order.number} USD {order.total}."
            discrepancy("Total against purchase order", order.total, invoice.total, evidence, action)
            flag("PO_TOTAL", "Purchase order mismatch", "High", evidence, action,
                 "Invoice exceeds the authorized amount.", invoice.total - order.total)
        if invoice.tax != order.tax:
            evidence = f"{order.number} tax is USD {order.tax}; invoice tax is USD {invoice.tax}."
            action = "Confirm the tax treatment for the billed shipment."
            discrepancy("Purchase order tax", order.tax, invoice.tax, evidence, action)
            flag("PO_TAX", "Tax discrepancy", "Medium", evidence, action,
                 "Tax does not match the referenced purchase order.", max(invoice.tax - order.tax, ZERO))

        ordered = quantities(order.items)
        billed = quantities(invoice.items)
        price_by_sku = {item.sku: item.unit_price for item in order.items}
        for sku in sorted(billed.keys() - ordered.keys()):
            action = "Verify the line item with Procurement."
            evidence = f"{sku} appears on the invoice but is absent from {order.number}."
            discrepancy(f"{sku} product", "Approved item", sku, evidence, action)
            line_value = sum(item.quantity * item.unit_price for item in invoice.items if item.sku == sku)
            flag("PO_PRODUCT", "Purchase order mismatch", "High", evidence, action,
                 "An invoice line has no authorized purchase order item.", line_value)
        for sku in sorted(ordered.keys() & billed.keys()):
            expected = ordered[sku]
            actual = billed[sku]
            if abs(actual - expected) > quantity_tolerance:
                action = "Verify ordered and billed quantities with Procurement."
                evidence = f"{sku}: ordered {expected}, billed {actual}."
                discrepancy(f"{sku} ordered quantity", expected, actual, evidence, action)
                flag("QUANTITY", "Quantity discrepancy", "High", evidence, action,
                     "The difference exceeds the configured quantity tolerance.",
                     max(actual - expected, ZERO) * price_by_sku[sku])
        for item in invoice.items:
            if item.sku not in price_by_sku:
                continue
            expected = price_by_sku[item.sku]
            delta = item.unit_price - expected
            if abs(delta) * 100 > expected * price_tolerance_percent:
                action = "Request an approved price change or a corrected invoice."
                evidence = f"{item.sku}: authorized USD {expected}, billed USD {item.unit_price}."
                discrepancy(f"{item.sku} unit price", expected, item.unit_price, evidence, action)
                flag("PRICE_VARIANCE", "Price variance", "High", evidence, action,
                     f"The change exceeds a {price_tolerance_percent}% price tolerance.",
                     max(delta, ZERO) * item.quantity)

    if not receipt:
        action = "Obtain a posted receipt from receiving."
        evidence = f"No receipt is on record for {invoice.po_number}."
        discrepancy("Goods receipt", "Posted receipt", "Missing", evidence, action)
        flag("MISSING_RECEIPT", "Missing goods receipt", "High", evidence, action,
             "Delivery cannot be verified from receiving records.", invoice.total)
    else:
        received = quantities(receipt.items)
        for sku, actual in sorted(quantities(invoice.items).items()):
            expected = received.get(sku, ZERO)
            if actual - expected > quantity_tolerance:
                action = "Verify the physical receipt before approving the billed quantity."
                evidence = f"{receipt.number} shows {expected} of {sku}; the invoice bills {actual}."
                discrepancy(f"{sku} received quantity", expected, actual, evidence, action)
                line_price = max(item.unit_price for item in invoice.items if item.sku == sku)
                flag("RECEIPT_QUANTITY", "Quantity discrepancy", "High", evidence, action,
                     "Invoiced units exceed the receipt quantity.", (actual - expected) * line_price)

    line_subtotal = sum((money(item.quantity * item.unit_price) for item in invoice.items), ZERO)
    computed_total = invoice.subtotal + invoice.tax
    if (line_subtotal, computed_total) != (invoice.subtotal, invoice.total):
        action = "Request a corrected invoice with balanced line and total amounts."
        if line_subtotal != invoice.subtotal:
            evidence = f"The sum of rounded lines is USD {line_subtotal}."
            discrepancy("Invoice subtotal", line_subtotal, invoice.subtotal, evidence, action)
        if computed_total != invoice.total:
            evidence = f"Subtotal plus tax equals USD {computed_total}."
            discrepancy("Invoice arithmetic", computed_total, invoice.total, evidence, action)
        flag("ARITHMETIC", "Invoice arithmetic", "High",
             f"Printed subtotal/total USD {invoice.subtotal}/{invoice.total}; calculated from "
             f"lines and tax USD {line_subtotal}/{line_subtotal + invoice.tax}.",
             action, "The printed amounts do not balance.",
             max(invoice.total - line_subtotal - invoice.tax, ZERO))

    duplicate = find_duplicate(invoice, previous)
    if duplicate:
        rule, related = duplicate
        flag(rule, "Duplicate invoice", "Critical" if rule == "EXACT_DUPLICATE" else "High",
             f"Existing invoice record {related} matches the supplier and invoice identifier.",
             "Check the earlier invoice and stop a second payment request.",
             "An invoice identifier already exists for this supplier.",
             invoice.total, anomaly=rule == "NEAR_DUPLICATE")

    status: MatchStatus = "Matched"
    if not order or not receipt or not vendor:
        status = "Manual Review Required"
    elif discrepancies:
        status = "Exception"
    elif findings:
        status = "Partial Match"
    return Analysis(status, discrepancies, list(findings.values()))


def invoice_exposure(findings: list[Finding]) -> Decimal:
    """Use one conservative exposure estimate per invoice across overlapping rules."""
    return max((finding.exposure for finding in findings), default=ZERO)


def next_approval_state(state: str, decision: str, critical: bool) -> str | None:
    transitions = {
        "Pending Review": {"approve": "Approved", "reject": "Rejected", "escalate": "Escalated"},
        "Escalated": {"approve": "Approved", "reject": "Rejected", "resolve": "Resolved"},
    }
    target = transitions.get(state, {}).get(decision)
    if critical and target == "Approved":
        return None
    return target
