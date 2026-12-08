"""Sandbox transactions for invoices, reconciliation, decisions, and metrics."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from time import perf_counter
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from .database import (
    ApprovalRow,
    AuditEvent,
    AuditRun,
    FindingRow,
    GoodsReceiptRow,
    InvoiceRow,
    PurchaseOrderRow,
    ReconciliationRow,
    Sandbox,
    Vendor,
    minor,
)
from .docs_pdf import extract_invoice_pdf, generate_invoice_pdf
from .policies import search_policies
from .reconcile import Analysis, InvoiceRecord, analyze, invoice_exposure, next_approval_state
from .schemas import AuditResult, Finding, InvoiceInput, InvoiceOut, Reconciliation
from .seed import SAMPLE_DESCRIPTIONS

BASELINE_INBOX = {"sample-risk", "sample-clean"}
POLICY_QUERIES = {
    "EXACT_DUPLICATE": "duplicate invoice handling hold",
    "NEAR_DUPLICATE": "duplicate invoice handling hold",
    "BANK_CHANGE": "supplier bank account change independent verification",
    "UNAUTHORIZED_SUPPLIER": "supplier onboarding approved register",
    "MISSING_RECEIPT": "goods receipt mandatory",
    "RECEIPT_QUANTITY": "goods receipt quantity",
    "PRICE_VARIANCE": "unit price variance tolerance",
    "POLICY_APPROVAL": "invoice above 25000 approval threshold",
    "POLICY_TERMS": "invoice payment authorization terms",
}


def uuid() -> str:
    return uuid4().hex


def invoice_scope(sandbox_id: str):
    return or_(InvoiceRow.sandbox_id.is_(None), InvoiceRow.sandbox_id == sandbox_id)


def get_invoice(db: Session, sandbox_id: str, invoice_id: str) -> InvoiceRow:
    row = db.scalar(select(InvoiceRow).where(InvoiceRow.id == invoice_id, invoice_scope(sandbox_id)))
    if not row:
        raise HTTPException(404, "Invoice record was not found.")
    return row


def invoice_inputs(db: Session, sandbox_id: str, limit: int | None = None):
    return db.scalars(
        select(InvoiceRow).where(invoice_scope(sandbox_id)).order_by(InvoiceRow.sequence).limit(limit)
    ).all()


def get_result(db: Session, sandbox_id: str, invoice_id: str) -> ReconciliationRow | None:
    return db.scalar(select(ReconciliationRow).where(
        ReconciliationRow.sandbox_id == sandbox_id, ReconciliationRow.invoice_id == invoice_id,
    ))


def session_results(db: Session, sandbox_id: str):
    return db.scalars(select(ReconciliationRow).where(ReconciliationRow.sandbox_id == sandbox_id)).all()


def add_event(
    db: Session, sandbox_id: str, invoice_id: str, correlation_id: str,
    action: str, previous_state: str | None = None, new_state: str | None = None,
    reason: str | None = None, actor: str = "Sandbox reviewer",
) -> None:
    db.add(AuditEvent(
        id=uuid(), sandbox_id=sandbox_id, invoice_id=invoice_id, correlation_id=correlation_id,
        action=action, previous_state=previous_state, new_state=new_state, reason=reason,
        actor=actor, timestamp=datetime.now(UTC),
    ))


def stage(name: str, detail: str, status: str = "Completed") -> dict:
    return {"name": name, "status": status, "detail": detail}


def references(findings: list[Finding]) -> list[dict]:
    results = {}
    for finding in findings:
        query = POLICY_QUERIES.get(finding.rule_id, "purchase order requirements reconciliation")
        for entry in search_policies(query, limit=1)["results"]:
            results.setdefault(entry["id"], entry)
    return list(results.values())


def execute_analysis(
    db: Session, sandbox_id: str, row: InvoiceRow, price_tolerance: Decimal, quantity_tolerance: Decimal,
) -> tuple[Analysis, object, object, list[dict]]:
    invoice = row.input()
    stages = [stage("Invoice ingestion", f"Loaded invoice {invoice.number} from the sandbox.")]
    if row.id in SAMPLE_DESCRIPTIONS:
        extracted = InvoiceInput.model_validate(extract_invoice_pdf(
            generate_invoice_pdf(invoice.model_dump(mode="json"))
        ))
        stages.append(stage("Document extraction", f"Extracted and validated {len(extracted.items)} line items."))
        invoice = extracted
    else:
        stages.append(stage("Document extraction", "Validated the stored structured invoice fields."))

    vendor = db.scalar(select(Vendor).where(Vendor.name == invoice.supplier))
    approved = vendor is not None and vendor.authorized
    stages.append(stage(
        "Supplier verification",
        "Supplier was found in the approved register." if approved else "Supplier authorization requires review.",
        "Completed" if approved else "Requires Review",
    ))
    order = db.get(PurchaseOrderRow, row.po_number)
    receipt = db.scalar(select(GoodsReceiptRow).where(GoodsReceiptRow.po_number == row.po_number))
    order_out = order.out() if order else None
    receipt_out = receipt.out() if receipt else None
    previous = [
        InvoiceRecord(candidate.id, candidate.input(), candidate.sequence)
        for candidate in db.scalars(select(InvoiceRow).where(
            invoice_scope(sandbox_id), InvoiceRow.sequence < row.sequence, InvoiceRow.supplier == row.supplier,
        ).order_by(InvoiceRow.sequence))
    ]
    analysis = analyze(
        InvoiceRecord(row.id, invoice, row.sequence), vendor.out() if vendor else None, order_out, receipt_out,
        previous, price_tolerance, quantity_tolerance,
    )
    duplicates = [finding for finding in analysis.findings if "DUPLICATE" in finding.rule_id]
    stages.extend([
        stage("Three-way matching", f"{len(analysis.discrepancies)} invoice, PO, or receipt discrepancies.",
              "Requires Review" if analysis.discrepancies else "Completed"),
        stage("Duplicate detection", "A matching historical identifier was found." if duplicates
              else "No matching historical identifiers were found.",
              "Requires Review" if duplicates else "Completed"),
        stage("Financial risk analysis", f"{len(analysis.findings)} explainable rules triggered.",
              "Requires Review" if analysis.findings else "Completed"),
    ])
    return analysis, order_out, receipt_out, stages


def persist_result(
    db: Session, sandbox_id: str, row: InvoiceRow, analysis: Analysis, policy_evidence: list[dict],
    duration_ms: float, current: ReconciliationRow | None,
) -> ReconciliationRow:
    result = current or ReconciliationRow(id=uuid(), sandbox_id=sandbox_id, invoice_id=row.id)
    result.status = analysis.status
    result.discrepancies = [item.model_dump(mode="json") for item in analysis.discrepancies]
    result.policy_references = policy_evidence
    result.duration_ms = duration_ms
    findings_by_rule = {finding.rule_id: finding for finding in result.findings}
    for position, finding in enumerate(analysis.findings):
        stored = findings_by_rule.pop(finding.rule_id, None)
        if stored is None:
            stored = FindingRow(rule_id=finding.rule_id, detected_at=finding.detected_at)
            result.findings.append(stored)
        payload = finding.model_dump(exclude={"exposure", "invoice_id", "rule_id", "detected_at"})
        for name, value in payload.items():
            setattr(stored, name, value)
        stored.position = position
        stored.exposure = minor(finding.exposure)
    for obsolete in findings_by_rule.values():
        result.findings.remove(obsolete)
        db.delete(obsolete)
    if analysis.findings and not result.approval:
        result.approval = ApprovalRow(id=uuid(), state="Pending Review")
    if current is None:
        db.add(result)
    return result


def baseline(
    db: Session, sandbox_id: str, price_tolerance: Decimal, quantity_tolerance: Decimal,
) -> None:
    vendor_by_name = {item.name: item.out() for item in db.scalars(select(Vendor))}
    order_by_number = {item.number: item.out() for item in db.scalars(select(PurchaseOrderRow))}
    receipts_by_po = {item.po_number: item.out() for item in db.scalars(select(GoodsReceiptRow))}
    prior_records = []
    for row in invoice_inputs(db, sandbox_id):
        invoice = row.input()
        record = InvoiceRecord(row.id, invoice, row.sequence)
        seed_processed = row.id not in BASELINE_INBOX and (row.sequence < 100 or row.sequence % 3 == 0)
        if seed_processed:
            start = perf_counter()
            analysis = analyze(
                record, vendor_by_name.get(invoice.supplier), order_by_number.get(invoice.po_number),
                receipts_by_po.get(invoice.po_number), prior_records, price_tolerance, quantity_tolerance,
            )
            policy_evidence = references(analysis.findings)
            persist_result(db, sandbox_id, row, analysis, policy_evidence, (perf_counter() - start) * 1000, None)
        prior_records.append(record)


def create_sandbox(db: Session, price_tolerance: Decimal, quantity_tolerance: Decimal) -> str:
    cutoff = datetime.now(UTC) - timedelta(hours=12)
    db.execute(delete(Sandbox).where(Sandbox.created_at < cutoff))
    if db.scalar(select(func.count()).select_from(Sandbox)) >= 300:
        raise HTTPException(503, "The demo is at capacity. Please try again later.")
    sandbox_id = uuid() + uuid()
    db.add(Sandbox(id=sandbox_id, created_at=datetime.now(UTC)))
    db.flush()
    baseline(db, sandbox_id, price_tolerance, quantity_tolerance)
    return sandbox_id


def lock_sandbox(db: Session, sandbox_id: str) -> None:
    result = db.execute(
        update(Sandbox).where(Sandbox.id == sandbox_id).values(revision=Sandbox.revision + 1)
    )
    if result.rowcount != 1:
        raise HTTPException(409, "This sandbox has expired. Reload the demo.")


def invoice_out(
    row: InvoiceRow, result: ReconciliationRow | None, order=None, receipt=None,
) -> InvoiceOut:
    return InvoiceOut(
        **row.input().model_dump(), id=row.id, status=result.status if result else "Not Run",
        findings=[finding.out(row.id) for finding in result.findings] if result else [],
        approval_id=result.approval.id if result and result.approval else None,
        purchase_order=order, goods_receipt=receipt,
        discrepancies=result.discrepancies if result else [],
    )


def read_invoice(db: Session, sandbox_id: str, invoice_id: str) -> InvoiceOut:
    row = get_invoice(db, sandbox_id, invoice_id)
    order = db.get(PurchaseOrderRow, row.po_number)
    receipt = db.scalar(select(GoodsReceiptRow).where(GoodsReceiptRow.po_number == row.po_number))
    return invoice_out(row, get_result(db, sandbox_id, invoice_id), order.out() if order else None,
                       receipt.out() if receipt else None)


def submit_invoice(db: Session, sandbox_id: str, invoice: InvoiceInput) -> InvoiceOut:
    lock_sandbox(db, sandbox_id)
    if db.scalar(select(func.count()).select_from(InvoiceRow).where(InvoiceRow.sandbox_id == sandbox_id)) >= 50:
        raise HTTPException(429, "This sandbox already has 50 uploaded invoices.")
    highest = db.scalar(select(func.max(InvoiceRow.sequence)).where(invoice_scope(sandbox_id))) or 0
    row = InvoiceRow.from_input("upload-" + uuid(), invoice, highest + 1, sandbox_id)
    db.add(row)
    db.flush()
    add_event(db, sandbox_id, row.id, uuid(), "Invoice submitted", new_state="Not Run")
    return invoice_out(row, None)


def run_audit(
    db: Session, sandbox_id: str, invoice_id: str, price_tolerance: Decimal, quantity_tolerance: Decimal,
) -> AuditResult:
    lock_sandbox(db, sandbox_id)
    row = get_invoice(db, sandbox_id, invoice_id)
    if db.scalar(
        select(func.count())
        .select_from(AuditRun)
        .join(ReconciliationRow)
        .where(ReconciliationRow.sandbox_id == sandbox_id)
    ) >= 250:
        raise HTTPException(429, "This sandbox already has 250 audit executions.")
    started = perf_counter()
    audit_id = uuid()
    current = get_result(db, sandbox_id, invoice_id)
    old_status = current.status if current else "Not Run"
    analysis, order, receipt, stages = execute_analysis(db, sandbox_id, row, price_tolerance, quantity_tolerance)
    evidence = references(analysis.findings)
    stages.append(stage("Policy retrieval", f"Retrieved {len(evidence)} applicable versioned policy excerpts."))
    stages.append(stage("Recommendation generation", f"Recorded {len(analysis.findings)} rule-based actions."))
    stored = persist_result(db, sandbox_id, row, analysis, evidence, 0, current)
    state = stored.approval.state if stored.approval else None
    stages.append(stage(
        "Human review", f"Review state: {state}." if state else "No review request was required.",
        "Pending" if state == "Pending Review" else "Requires Review" if state == "Escalated" else "Completed",
    ))
    add_event(db, sandbox_id, invoice_id, audit_id, "Financial audit completed", old_status, stored.status,
              actor="LedgerGuard rules")
    db.flush()
    stages.append(stage("Audit trail registration", "Recorded the correlation ID and reconciliation status."))
    stored.duration_ms = round((perf_counter() - started) * 1000, 3)
    invoice = invoice_out(row, stored, order, receipt)
    output = AuditResult(
        id=audit_id, invoice=invoice, status=stored.status, discrepancies=analysis.discrepancies,
        findings=invoice.findings, approval_id=invoice.approval_id, duration_ms=stored.duration_ms,
        stages=stages, policy_references=evidence,
    )
    db.add(AuditRun(id=audit_id, reconciliation_id=stored.id, snapshot=output.model_dump(mode="json")))
    return output


def reconciliation_from_audit(audit: AuditResult) -> Reconciliation:
    return Reconciliation.model_validate(audit.model_dump(exclude={"id", "stages", "policy_references"}))


def audit_snapshot(db: Session, sandbox_id: str, audit_id: str) -> dict:
    row = db.scalar(select(AuditRun).join(ReconciliationRow).where(
        ReconciliationRow.sandbox_id == sandbox_id, AuditRun.id == audit_id,
    ))
    if not row:
        raise HTTPException(404, "Audit execution was not found.")
    return row.snapshot


def get_approval(db: Session, sandbox_id: str, approval_id: str) -> ApprovalRow:
    row = db.scalar(select(ApprovalRow).join(ReconciliationRow).where(
        ReconciliationRow.sandbox_id == sandbox_id, ApprovalRow.id == approval_id,
    ))
    if not row:
        raise HTTPException(404, "Approval request was not found.")
    return row


def approval_out(db: Session, sandbox_id: str, row: ApprovalRow) -> dict:
    result = row.reconciliation
    invoice = get_invoice(db, sandbox_id, result.invoice_id)
    findings = [Finding.model_validate(finding.out(invoice.id)) for finding in result.findings]
    history = db.scalars(select(AuditEvent).where(
        AuditEvent.sandbox_id == sandbox_id, AuditEvent.invoice_id == invoice.id,
        AuditEvent.action.in_(("Approval decision", "Financial audit completed")),
    ).order_by(AuditEvent.timestamp.desc(), AuditEvent.id.desc()))
    return {
        "id": row.id, "invoice_id": invoice.id, "number": invoice.number, "supplier": invoice.supplier,
        "total": invoice.input().total, "state": row.state, "exposure": invoice_exposure(findings),
        "findings": findings, "policy_references": result.policy_references,
        "review_history": [event.out() for event in history],
    }


def decide_approval(db: Session, sandbox_id: str, approval_id: str, decision: str, reason: str) -> dict:
    lock_sandbox(db, sandbox_id)
    approval = get_approval(db, sandbox_id, approval_id)
    findings = approval.reconciliation.findings
    critical = any(finding.severity == "Critical" for finding in findings)
    target = next_approval_state(approval.state, decision, critical)
    if target is None:
        if critical and decision == "approve":
            raise HTTPException(409, "Approval is blocked while a critical finding remains unresolved.")
        raise HTTPException(409, "This review does not permit the requested state transition.")
    previous = approval.state
    approval.state = target
    add_event(db, sandbox_id, approval.reconciliation.invoice_id, uuid(),
              "Approval decision", previous, target, reason)
    db.flush()
    return approval_out(db, sandbox_id, approval)


def dashboard(db: Session, sandbox_id: str) -> dict:
    invoices = {row.id: row for row in invoice_inputs(db, sandbox_id)}
    results = session_results(db, sandbox_id)
    findings_by_invoice = {
        result.invoice_id: [
            Finding.model_validate(finding.out(result.invoice_id)) for finding in result.findings
        ]
        for result in results
    }
    categories = Counter(f.category for findings in findings_by_invoice.values() for f in findings)
    rank = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
    risk_by_supplier = {vendor.name: "Clear" for vendor in db.scalars(select(Vendor))}
    for invoice_id, findings in findings_by_invoice.items():
        supplier = invoices[invoice_id].supplier
        risks = [risk_by_supplier.get(supplier, "Clear"), *(finding.severity for finding in findings)]
        risk_by_supplier[supplier] = max(risks, key=lambda risk: rank.get(risk, 0))
    distribution = Counter(risk_by_supplier.values())
    activity = Counter(invoices[result.invoice_id].date for result in results)
    evidence_counts = Counter(f.evidence_type for findings in findings_by_invoice.values() for f in findings)
    return {
        "invoice_volume": sum((invoice.input().total for invoice in invoices.values()), Decimal("0.00")),
        "invoices_processed": len(results),
        "potential_exposure": sum((invoice_exposure(value) for value in findings_by_invoice.values()), Decimal("0.00")),
        "duplicate_exposure": sum(
            (invoice_exposure([f for f in value if "DUPLICATE" in f.rule_id])
             for value in findings_by_invoice.values()),
            Decimal("0.00"),
        ),
        "reconciliation_rate": round(100 * sum(result.status == "Matched" for result in results) / len(results), 2)
        if results else 0,
        "pending_approvals": sum(
            result.approval is not None and result.approval.state in {"Pending Review", "Escalated"}
            for result in results
        ),
        "average_processing_ms": round(sum(item.duration_ms for item in results) / len(results), 3)
        if results else 0,
        "supplier_risk": [
            {"category": label, "count": distribution.get(label, 0)}
            for label in ("Critical", "High", "Medium", "Low", "Clear")
        ],
        "exceptions_by_category": [{"category": name, "count": count} for name, count in categories.most_common()],
        "activity": [{"date": date, "count": count} for date, count in sorted(activity.items())],
        "confirmed_rule_violations": evidence_counts["Rule Violation"],
        "unverified_anomalies": evidence_counts["Unverified Anomaly"],
    }
