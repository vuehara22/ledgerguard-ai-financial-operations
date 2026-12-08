"""Portable relational persistence for the local financial operations sandbox."""

from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    create_engine,
    event,
    func,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship
from sqlalchemy.pool import StaticPool

from .policies import policy_chunks
from .schemas import GoodsReceipt, InvoiceInput, PurchaseOrder, VendorOut
from .seed import make_dataset

Key = Annotated[str, mapped_column(String(64))]
Label = Annotated[str, mapped_column(String(120))]
Amount = Annotated[int, mapped_column(BigInteger)]


class Base(DeclarativeBase):
    pass


class Sandbox(Base):
    __tablename__ = "sandboxes"

    id: Mapped[Key] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revision: Mapped[int] = mapped_column(default=0)


class Vendor(Base):
    __tablename__ = "vendors"

    id: Mapped[Key] = mapped_column(primary_key=True)
    name: Mapped[Label] = mapped_column(unique=True)
    authorized: Mapped[bool]
    payment_terms: Mapped[Label]
    account: Mapped["VendorAccount"] = relationship(back_populates="vendor", lazy="joined")

    def out(self) -> VendorOut:
        return VendorOut(
            id=self.id, name=self.name, authorized=self.authorized,
            payment_terms=self.payment_terms, account_ref=self.account.reference,
        )


class VendorAccount(Base):
    __tablename__ = "vendor_accounts"

    vendor_id: Mapped[Key] = mapped_column(ForeignKey("vendors.id"), primary_key=True)
    reference: Mapped[Key] = mapped_column(unique=True)
    vendor: Mapped[Vendor] = relationship(back_populates="account")


class PurchaseOrderRow(Base):
    __tablename__ = "purchase_orders"

    number: Mapped[Key] = mapped_column(primary_key=True)
    supplier: Mapped[Label] = mapped_column(ForeignKey("vendors.name"))
    currency: Mapped[str] = mapped_column(String(3))
    subtotal: Mapped[Amount]
    tax: Mapped[Amount]
    total: Mapped[Amount]
    items: Mapped[list["PurchaseOrderItem"]] = relationship(lazy="selectin")

    def out(self) -> PurchaseOrder:
        return PurchaseOrder(
            number=self.number, supplier=self.supplier, currency=self.currency, subtotal=as_money(self.subtotal),
            tax=as_money(self.tax), total=as_money(self.total), items=[item.out() for item in self.items],
        )


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    po_number: Mapped[Key] = mapped_column(ForeignKey("purchase_orders.number"), index=True)
    sku: Mapped[Label]
    quantity: Mapped[Amount]
    unit_price: Mapped[Amount]

    def out(self) -> dict:
        return item_payload(self)


class GoodsReceiptRow(Base):
    __tablename__ = "goods_receipts"

    number: Mapped[Key] = mapped_column(primary_key=True)
    po_number: Mapped[Key] = mapped_column(ForeignKey("purchase_orders.number"), unique=True)
    items: Mapped[list["GoodsReceiptItem"]] = relationship(lazy="selectin")

    def out(self) -> GoodsReceipt:
        return GoodsReceipt(
            number=self.number, po_number=self.po_number,
            items=[{"sku": item.sku, "quantity": as_quantity(item.quantity)} for item in self.items],
        )


class GoodsReceiptItem(Base):
    __tablename__ = "goods_receipt_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    receipt_number: Mapped[Key] = mapped_column(ForeignKey("goods_receipts.number"), index=True)
    sku: Mapped[Label]
    quantity: Mapped[Amount]


class InvoiceRow(Base):
    __tablename__ = "invoices"
    __table_args__ = (Index("ix_invoice_scope_sequence", "sandbox_id", "sequence"),)

    id: Mapped[Key] = mapped_column(primary_key=True)
    sandbox_id: Mapped[str | None] = mapped_column(ForeignKey("sandboxes.id", ondelete="CASCADE"))
    sequence: Mapped[int]
    number: Mapped[Label]
    supplier: Mapped[Label]
    date: Mapped[Key]
    po_number: Mapped[Label]
    currency: Mapped[str] = mapped_column(String(3))
    subtotal: Mapped[Amount]
    tax: Mapped[Amount]
    total: Mapped[Amount]
    payment_terms: Mapped[Label]
    account_ref: Mapped[Key]
    items: Mapped[list["InvoiceItem"]] = relationship(lazy="selectin", passive_deletes=True)

    def input(self) -> InvoiceInput:
        return InvoiceInput(
            number=self.number, supplier=self.supplier, date=self.date, po_number=self.po_number,
            currency=self.currency, subtotal=as_money(self.subtotal), tax=as_money(self.tax),
            total=as_money(self.total), payment_terms=self.payment_terms, account_ref=self.account_ref,
            items=[item.out() for item in self.items],
        )

    @classmethod
    def from_input(
        cls, invoice_id: str, invoice: InvoiceInput, sequence: int, sandbox_id: str | None = None,
    ) -> "InvoiceRow":
        payload = invoice.model_dump(exclude={"items", "subtotal", "tax", "total", "date"})
        return cls(
            id=invoice_id, sandbox_id=sandbox_id, sequence=sequence, **payload,
            date=invoice.date.isoformat(), subtotal=minor(invoice.subtotal), tax=minor(invoice.tax),
            total=minor(invoice.total),
            items=[InvoiceItem(**item_columns(item)) for item in invoice.model_dump()["items"]],
        )


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[Key] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True)
    sku: Mapped[Label]
    quantity: Mapped[Amount]
    unit_price: Mapped[Amount]

    def out(self) -> dict:
        return item_payload(self)


class ReconciliationRow(Base):
    __tablename__ = "reconciliations"
    __table_args__ = (UniqueConstraint("sandbox_id", "invoice_id", name="uq_reconciliation_invoice"),)

    id: Mapped[Key] = mapped_column(primary_key=True)
    sandbox_id: Mapped[Key] = mapped_column(ForeignKey("sandboxes.id", ondelete="CASCADE"), index=True)
    invoice_id: Mapped[Key] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"))
    status: Mapped[Key]
    discrepancies: Mapped[list[dict]] = mapped_column(JSON)
    policy_references: Mapped[list[dict]] = mapped_column(JSON)
    duration_ms: Mapped[float]
    approval: Mapped["ApprovalRow | None"] = relationship(
        lazy="joined", back_populates="reconciliation", passive_deletes=True,
    )
    findings: Mapped[list["FindingRow"]] = relationship(
        lazy="selectin", passive_deletes=True, order_by="FindingRow.position",
    )


class FindingRow(Base):
    __tablename__ = "risk_findings"
    __table_args__ = (UniqueConstraint("reconciliation_id", "rule_id", name="uq_finding_rule"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    reconciliation_id: Mapped[Key] = mapped_column(ForeignKey("reconciliations.id", ondelete="CASCADE"))
    position: Mapped[int]
    rule_id: Mapped[Key]
    category: Mapped[Label]
    severity: Mapped[Key]
    exposure: Mapped[Amount]
    evidence: Mapped[str]
    explanation: Mapped[str]
    evidence_type: Mapped[Label]
    recommended_action: Mapped[str]
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    def out(self, invoice_id: str) -> dict:
        return {
            "invoice_id": invoice_id, "rule_id": self.rule_id, "category": self.category,
            "severity": self.severity, "evidence": self.evidence, "exposure": as_money(self.exposure),
            "recommended_action": self.recommended_action, "explanation": self.explanation,
            "evidence_type": self.evidence_type, "detected_at": utc(self.detected_at),
        }


class ApprovalRow(Base):
    __tablename__ = "approvals"

    id: Mapped[Key] = mapped_column(primary_key=True)
    reconciliation_id: Mapped[Key] = mapped_column(
        ForeignKey("reconciliations.id", ondelete="CASCADE"), unique=True,
    )
    state: Mapped[Label]
    reconciliation: Mapped[ReconciliationRow] = relationship(back_populates="approval")


class AuditRun(Base):
    __tablename__ = "audit_runs"

    id: Mapped[Key] = mapped_column(primary_key=True)
    reconciliation_id: Mapped[Key] = mapped_column(
        ForeignKey("reconciliations.id", ondelete="CASCADE"), index=True,
    )
    snapshot: Mapped[dict] = mapped_column(JSON)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_scope_invoice", "sandbox_id", "invoice_id", "timestamp"),)

    id: Mapped[Key] = mapped_column(primary_key=True)
    sandbox_id: Mapped[Key] = mapped_column(ForeignKey("sandboxes.id", ondelete="CASCADE"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    invoice_id: Mapped[Key] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"))
    actor: Mapped[Key]
    action: Mapped[Label]
    previous_state: Mapped[str | None] = mapped_column(String(120))
    new_state: Mapped[str | None] = mapped_column(String(120))
    reason: Mapped[str | None]
    correlation_id: Mapped[Key]

    def out(self) -> dict:
        return {
            "id": self.id, "timestamp": utc(self.timestamp), "actor": self.actor, "invoice_id": self.invoice_id,
            "action": self.action, "previous_state": self.previous_state, "new_state": self.new_state,
            "reason": self.reason, "correlation_id": self.correlation_id,
        }


class PolicyDocument(Base):
    __tablename__ = "policy_documents"

    id: Mapped[Key] = mapped_column(primary_key=True)
    title: Mapped[Label]
    version: Mapped[Key]
    sections: Mapped[list[dict]] = mapped_column(JSON)


def utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def minor(value) -> int:
    return int(Decimal(value) * 100)


def as_money(value: int) -> Decimal:
    return (Decimal(value) / 100).quantize(Decimal("0.00"))


def quantity_scale(value) -> int:
    return int(Decimal(value) * 10000)


def as_quantity(value: int) -> Decimal:
    return Decimal(value) / 10000


def item_columns(item: dict) -> dict:
    return {
        "sku": item["sku"],
        "quantity": quantity_scale(item["quantity"]),
        "unit_price": minor(item["unit_price"]),
    }


def item_payload(item: PurchaseOrderItem | InvoiceItem) -> dict:
    return {"sku": item.sku, "quantity": as_quantity(item.quantity), "unit_price": as_money(item.unit_price)}


class Store:
    def __init__(self, url: str):
        options = {}
        if url.startswith("sqlite"):
            options["connect_args"] = {"check_same_thread": False, "timeout": 20}
            if url in {"sqlite://", "sqlite:///:memory:"}:
                options["poolclass"] = StaticPool
            if url.startswith("sqlite:///") and ":memory:" not in url:
                Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(url, **options)
        if self.engine.dialect.name == "sqlite":
            @event.listens_for(self.engine, "connect")
            def set_sqlite_options(connection, _):
                connection.execute("PRAGMA foreign_keys=ON")
                if options.get("poolclass") != StaticPool:
                    connection.execute("PRAGMA journal_mode=WAL")

    @contextmanager
    def transaction(self):
        with Session(self.engine) as session, session.begin():
            yield session

    def initialize(self) -> None:
        Base.metadata.create_all(self.engine)
        with self.transaction() as session:
            if session.scalar(select(func.count()).select_from(Vendor)):
                return
            vendors, invoices, orders, receipts = make_dataset()
            session.add_all([
                Vendor(
                    id=row["id"], name=row["name"], authorized=row["authorized"], payment_terms=row["payment_terms"],
                    account=VendorAccount(reference=row["account_ref"]),
                )
                for row in vendors
            ])
            session.flush()
            session.add_all([
                PurchaseOrderRow(
                    number=row["number"], supplier=row["supplier"], currency=row["currency"],
                    subtotal=minor(row["subtotal"]), tax=minor(row["tax"]), total=minor(row["total"]),
                    items=[PurchaseOrderItem(**item_columns(item)) for item in row["items"]],
                )
                for row in orders
            ])
            session.flush()
            session.add_all([
                GoodsReceiptRow(
                    number=row["number"], po_number=row["po_number"],
                    items=[
                        GoodsReceiptItem(sku=item["sku"], quantity=quantity_scale(item["quantity"]))
                        for item in row["items"]
                    ],
                )
                for row in receipts
            ])
            session.add_all([
                InvoiceRow.from_input(
                    row["id"], InvoiceInput.model_validate({key: value for key, value in row.items() if key != "id"}),
                    sequence,
                )
                for sequence, row in enumerate(invoices)
            ])
            policy_rows = {}
            for chunk in policy_chunks():
                if chunk.id not in policy_rows:
                    policy_rows[chunk.id] = PolicyDocument(
                        id=chunk.id, title=chunk.title, version=chunk.version, sections=[],
                    )
                policy_rows[chunk.id].sections.append({"section": chunk.section, "excerpt": chunk.excerpt})
            session.add_all(policy_rows.values())
