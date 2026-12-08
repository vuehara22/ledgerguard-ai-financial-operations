from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=4)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Account = Annotated[str, StringConstraints(pattern=r"^SYN-ACCT-[0-9]{4,8}$")]
MatchStatus = Literal["Matched", "Partial Match", "Exception", "Manual Review Required"]
ApprovalState = Literal["Pending Review", "Approved", "Rejected", "Escalated", "Resolved"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Item(Input):
    sku: Text
    quantity: Quantity
    unit_price: Money


class ReceiptItem(Input):
    sku: Text
    quantity: Quantity


class InvoiceInput(Input):
    number: Text
    supplier: Text
    date: date
    po_number: Text
    currency: Literal["USD"]
    subtotal: Money
    tax: Money
    total: Money
    payment_terms: Text
    account_ref: Account
    items: Annotated[list[Item], Field(min_length=1, max_length=100)]


class PurchaseOrder(BaseModel):
    number: str
    supplier: str
    currency: Currency
    subtotal: Decimal
    tax: Decimal
    total: Decimal
    items: list[Item]


class GoodsReceipt(BaseModel):
    number: str
    po_number: str
    items: list[ReceiptItem]


class Finding(BaseModel):
    invoice_id: str
    rule_id: str
    category: str
    severity: Literal["Critical", "High", "Medium", "Low"]
    evidence: str
    exposure: Decimal
    recommended_action: str
    explanation: str
    evidence_type: Literal["Rule Violation", "Unverified Anomaly"]
    detected_at: datetime


class InvoiceOut(InvoiceInput):
    id: str
    status: MatchStatus | Literal["Not Run"]
    purchase_order: PurchaseOrder | None = None
    goods_receipt: GoodsReceipt | None = None
    findings: list[Finding] = Field(default_factory=list)
    discrepancies: list["Discrepancy"] = Field(default_factory=list)
    approval_id: str | None = None


class VendorOut(BaseModel):
    id: str
    name: str
    authorized: bool
    account_ref: Account
    payment_terms: str


class Discrepancy(BaseModel):
    field: str
    expected: str
    actual: str
    difference: str
    evidence: str
    recommended_action: str


class Reconciliation(BaseModel):
    invoice: InvoiceOut
    status: MatchStatus
    discrepancies: list[Discrepancy]
    findings: list[Finding]
    approval_id: str | None
    duration_ms: float


class AuditStage(BaseModel):
    name: str
    status: Literal["Completed", "Requires Review", "Pending"]
    detail: str


class AuditRequest(Input):
    invoice_id: Text


class PolicyQuery(Input):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=600)]
    limit: Annotated[int, Field(ge=1, le=8)] = 3


class PolicyResult(BaseModel):
    id: str
    title: str
    version: str
    section: str
    excerpt: str
    score: float


class PolicySearch(BaseModel):
    method: Literal["lexical"]
    query: str
    answer: str
    abstained: bool
    results: list[PolicyResult]


class AuditResult(Reconciliation):
    id: str
    stages: list[AuditStage]
    policy_references: list[PolicyResult]


class DecisionRequest(Input):
    decision: Literal["approve", "reject", "escalate", "resolve"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=400)]


class ApprovalOut(BaseModel):
    id: str
    invoice_id: str
    number: str
    supplier: str
    total: Decimal
    state: ApprovalState
    exposure: Decimal
    findings: list[Finding]
    policy_references: list[PolicyResult]
    review_history: list["AuditEventOut"]


class AuditEventOut(BaseModel):
    id: str
    timestamp: datetime
    actor: str
    invoice_id: str
    action: str
    previous_state: str | None
    new_state: str | None
    reason: str | None
    correlation_id: str


class CategoryCount(BaseModel):
    category: str
    count: int


class DailyCount(BaseModel):
    date: date
    count: int


class Dashboard(BaseModel):
    invoice_volume: Decimal
    invoices_processed: int
    potential_exposure: Decimal
    duplicate_exposure: Decimal
    reconciliation_rate: float
    pending_approvals: int
    average_processing_ms: float
    supplier_risk: list[CategoryCount]
    exceptions_by_category: list[CategoryCount]
    activity: list[DailyCount]
    confirmed_rule_violations: int
    unverified_anomalies: int
    estimated_savings: Decimal | None = None


class Sample(BaseModel):
    id: str
    number: str
    supplier: str
    description: str


class ExtractedInvoice(InvoiceInput):
    extracted_text: str
