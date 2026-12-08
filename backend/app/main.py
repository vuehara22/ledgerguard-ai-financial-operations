"""LedgerGuard AI sandbox HTTP API."""

import os
import re
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from threading import Lock
from time import monotonic
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import service
from .database import AuditEvent, Sandbox, Store, Vendor, utc
from .docs_pdf import (
    MAX_PDF_BYTES,
    DocumentExtractionError,
    extract_invoice_document,
    generate_invoice_pdf,
)
from .policies import search_policies
from .schemas import (
    ApprovalOut,
    AuditEventOut,
    AuditRequest,
    AuditResult,
    Dashboard,
    DecisionRequest,
    ExtractedInvoice,
    Finding,
    InvoiceInput,
    InvoiceOut,
    PolicyQuery,
    PolicySearch,
    Reconciliation,
    Sample,
    VendorOut,
)
from .seed import SAMPLE_DESCRIPTIONS, sample_invoices

COOKIE = "ledgerguard_demo"
ORIGINS_DEFAULT = "http://localhost:3000,http://127.0.0.1:3000"
MAX_BODY_BYTES = MAX_PDF_BYTES + 65_536
SANDBOX_TTL_SECONDS = 43_200
REVIEWER_DATA = re.compile(
    r"(?i)[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}|\b\d{3}-\d{2}-\d{4}\b|\b(?:\d[ -]?){8,19}\b"
)


def decimal_setting(key: str, default: str) -> Decimal:
    try:
        value = Decimal(os.getenv(key, default))
    except InvalidOperation:
        raise RuntimeError(f"{key} must be a finite nonnegative decimal.") from None
    if not value.is_finite() or value < 0:
        raise RuntimeError(f"{key} must be a finite nonnegative decimal.")
    return value


def redact(reason: str) -> str:
    return REVIEWER_DATA.sub("[redacted]", reason)


def create_app(database_url: str | None = None) -> FastAPI:
    store = Store(database_url or os.getenv("DATABASE_URL", "sqlite:///./ledgerguard.db"))
    allowed_origins = [value.strip() for value in os.getenv("LEDGERGUARD_ALLOWED_ORIGINS", ORIGINS_DEFAULT).split(",")
                       if value.strip()]
    secure_cookies = os.getenv("LEDGERGUARD_SECURE_COOKIES", "").lower() in {"1", "true", "yes"}
    price_tolerance = decimal_setting("PRICE_TOLERANCE_PERCENT", "2.00")
    quantity_tolerance = decimal_setting("QUANTITY_TOLERANCE", "0")
    samples = sample_invoices()
    request_limits = {}
    limits_lock = Lock()
    limit_window = 0

    def limit_request(request: Request, operation: str, count: int) -> None:
        nonlocal limit_window
        source = request.client.host if request.client else "unknown"
        key = (operation, source)
        minute = int(monotonic() // 60)
        with limits_lock:
            if minute != limit_window:
                limit_window = minute
                request_limits.clear()
            if request_limits.get(key, 0) >= count or len(request_limits) >= 4096:
                raise HTTPException(429, "The demo request limit was reached. Try again in a minute.",
                                    headers={"Retry-After": "60"})
            request_limits[key] = request_limits.get(key, 0) + 1

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        store.initialize()
        yield
        store.engine.dispose()

    application = FastAPI(
        title="LedgerGuard AI", version="0.1.0", lifespan=lifespan, max_body_size=MAX_BODY_BYTES,
        description="Financial operations decision support over isolated synthetic demo records.",
    )

    @application.middleware("http")
    async def protect_sandbox(request: Request, call_next):
        scoped = request.url.path.startswith("/api/v1/")
        if scoped and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            site = request.headers.get("sec-fetch-site")
            # A same-origin browser request passes through the Next.js reverse proxy.
            direct_origin = f"{request.url.scheme}://{request.url.netloc}"
            if (site in {"cross-site", "same-site"} and origin not in allowed_origins) or (
                origin and site != "same-origin" and origin not in [direct_origin, *allowed_origins]
            ):
                return JSONResponse({"detail": "This origin is not authorized for sandbox mutations."},
                                    status_code=403, headers={"Cache-Control": "no-store"})
        response = await call_next(request)
        if scoped:
            response.headers["Cache-Control"] = "private, no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    application.add_middleware(
        CORSMiddleware, allow_origins=allowed_origins, allow_credentials=True,
        allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
    )
    @application.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, error: RequestValidationError):
        details = [
            {"loc": item["loc"], "msg": item["msg"], "type": item["type"]}
            for item in error.errors()
        ]
        return JSONResponse({"detail": details}, status_code=422)

    router = APIRouter(prefix="/api/v1")

    def get_db() -> Iterator[Session]:
        with Session(store.engine) as db:
            yield db
            db.commit()

    DB = Annotated[Session, Depends(get_db, scope="function")]

    def sandbox_id(
        request: Request, response: Response, db: DB,
    ) -> str:
        token = request.cookies.get(COOKIE, "")
        if re.fullmatch(r"[0-9a-f]{64}", token):
            row = db.get(Sandbox, token)
            if row and utc(row.created_at) > datetime.now(UTC) - timedelta(seconds=SANDBOX_TTL_SECONDS):
                return token
        limit_request(request, "new sandbox", 24)
        token = service.create_sandbox(db, price_tolerance, quantity_tolerance)
        # Commit the new session before a browser can dispatch requests with its cookie.
        db.commit()
        set_session_cookie(response, token)
        return token

    def set_session_cookie(response: Response, token: str) -> None:
        response.set_cookie(
            COOKIE, token, max_age=SANDBOX_TTL_SECONDS, httponly=True, secure=secure_cookies,
            samesite="lax", path="/api/v1/",
        )

    Scope = Annotated[str, Depends(sandbox_id, scope="function")]

    @application.get("/health")
    def health():
        return {"status": "ok"}

    @router.get("/dashboard", response_model=Dashboard)
    def executive_dashboard(db: DB, sandbox: Scope):
        return service.dashboard(db, sandbox)

    @router.get("/vendors", response_model=list[VendorOut])
    def vendors(db: DB):
        return [item.out() for item in db.scalars(select(Vendor).order_by(Vendor.name))]

    @router.get("/invoices", response_model=list[InvoiceOut])
    def invoices(db: DB, sandbox: Scope):
        results = {row.invoice_id: row for row in service.session_results(db, sandbox)}
        rows = service.invoice_inputs(db, sandbox)
        return [service.invoice_out(row, results.get(row.id)) for row in rows]

    @router.get("/samples", response_model=list[Sample])
    def sample_list():
        return [
            {"id": key, "number": value["number"], "supplier": value["supplier"],
             "description": SAMPLE_DESCRIPTIONS[key]}
            for key, value in sorted(samples.items(), key=lambda item: item[0] != "sample-risk")
        ]

    def pdf_for_sample(sample_id: str) -> bytes:
        if sample_id not in samples:
            raise HTTPException(404, "Synthetic sample was not found.")
        return generate_invoice_pdf(samples[sample_id])

    def extract(data: bytes, strategy: str = "deterministic") -> dict:
        extractor = extract_invoice_document
        if strategy == "llm":
            from .llm_extraction import extract_invoice_document_with_llm

            extractor = extract_invoice_document_with_llm
        try:
            structured, raw_text = extractor(data)
            return {**structured, "extracted_text": raw_text}
        except DocumentExtractionError as error:
            raise HTTPException(422, str(error)) from None

    @router.get("/samples/{sample_id}/pdf")
    def sample_pdf(sample_id: str):
        return Response(
            pdf_for_sample(sample_id), media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{sample_id}.pdf"'},
        )

    @router.get("/samples/{sample_id}/extract", response_model=ExtractedInvoice)
    def sample_extract(sample_id: str):
        return extract(pdf_for_sample(sample_id))

    @router.post("/invoices/upload", response_model=ExtractedInvoice)
    def upload_invoice(
        request: Request, sandbox: Scope, file: Annotated[UploadFile, File()],
        strategy: Literal["deterministic", "llm"] = "deterministic",
    ):
        limit_request(request, "document extraction", 12)
        if file.content_type != "application/pdf" or not (file.filename or "").lower().endswith(".pdf"):
            raise HTTPException(415, "Upload a PDF file with the application/pdf media type.")
        data = file.file.read(MAX_PDF_BYTES + 1)
        if len(data) > MAX_PDF_BYTES:
            raise HTTPException(413, "PDF exceeds the 5 MiB document limit.")
        return extract(data, strategy)

    @router.post("/invoices/submit", status_code=201, response_model=InvoiceOut)
    def submit_invoice(invoice: InvoiceInput, db: DB, sandbox: Scope):
        return service.submit_invoice(db, sandbox, invoice)

    @router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
    def invoice_detail(invoice_id: str, db: DB, sandbox: Scope):
        return service.read_invoice(db, sandbox, invoice_id)

    @router.post("/invoices/{invoice_id}/reconcile", response_model=Reconciliation)
    def reconcile_invoice(invoice_id: str, db: DB, sandbox: Scope):
        return service.reconciliation_from_audit(
            service.run_audit(db, sandbox, invoice_id, price_tolerance, quantity_tolerance),
        )

    @router.post("/audits/run", response_model=AuditResult)
    def run_audit(body: AuditRequest, db: DB, sandbox: Scope):
        return service.run_audit(db, sandbox, body.invoice_id, price_tolerance, quantity_tolerance)

    @router.get("/audits/{audit_id}", response_model=AuditResult)
    def audit_result(audit_id: str, db: DB, sandbox: Scope):
        return service.audit_snapshot(db, sandbox, audit_id)

    @router.get("/exceptions", response_model=list[Finding])
    def exceptions(db: DB, sandbox: Scope):
        return [
            finding.out(result.invoice_id)
            for result in service.session_results(db, sandbox)
            for finding in result.findings
        ]

    @router.get("/approvals", response_model=list[ApprovalOut])
    def approvals(db: DB, sandbox: Scope):
        return [
            service.approval_out(db, sandbox, row.approval)
            for row in service.session_results(db, sandbox) if row.approval
        ]

    @router.get("/approvals/{approval_id}", response_model=ApprovalOut)
    def approval(approval_id: str, db: DB, sandbox: Scope):
        return service.approval_out(db, sandbox, service.get_approval(db, sandbox, approval_id))

    @router.post("/approvals/{approval_id}/decision", response_model=ApprovalOut)
    def decision(body: DecisionRequest, approval_id: str, db: DB, sandbox: Scope):
        return service.decide_approval(db, sandbox, approval_id, body.decision, redact(body.reason))

    @router.post("/policies/search", response_model=PolicySearch)
    def policy_search(body: PolicyQuery):
        return search_policies(body.query, body.limit)

    @router.get("/audit-events", response_model=list[AuditEventOut])
    def audit_events(db: DB, sandbox: Scope):
        return [
            row.out() for row in db.scalars(select(AuditEvent).where(AuditEvent.sandbox_id == sandbox)
                                           .order_by(AuditEvent.timestamp.desc(), AuditEvent.id.desc()))
        ]

    @router.post("/demo/reset")
    def reset_demo(request: Request, response: Response, db: DB, sandbox: Scope):
        limit_request(request, "demo reset", 12)
        service.lock_sandbox(db, sandbox)
        db.execute(delete(Sandbox).where(Sandbox.id == sandbox))
        new_sandbox = service.create_sandbox(db, price_tolerance, quantity_tolerance)
        set_session_cookie(response, new_sandbox)
        return {"status": "reset"}

    application.include_router(router)
    return application


app = create_app()
