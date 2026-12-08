"""Generate and extract the LedgerGuard synthetic invoice format."""

import re
from collections.abc import Mapping
from datetime import date
from decimal import Decimal
from io import BytesIO
from typing import Any

from pypdf import PdfReader
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PAGES = 8
MAX_ITEMS = 100
MAX_EXTRACTED_CHARS = 32_000
MAX_PAGE_CONTENT_BYTES = 256_000
FORMAT_MARKER = "LedgerGuard Invoice Template 1"
FIELDS = {
    "Invoice number": "number",
    "Supplier": "supplier",
    "Invoice date": "date",
    "Purchase order": "po_number",
    "Currency": "currency",
    "Subtotal": "subtotal",
    "Tax": "tax",
    "Total": "total",
    "Payment terms": "payment_terms",
    "Payment account reference": "account_ref",
}
AMOUNT = re.compile(r"[0-9]{1,10}(?:\.[0-9]{1,2})?")
QUANTITY = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,4})?")
REFERENCE = re.compile(r"[A-Za-z0-9_./ -]{1,64}")
ACCOUNT_REFERENCE = re.compile(r"SYN-ACCT-[0-9]{4,8}")


class DocumentExtractionError(ValueError):
    """The document could not be safely parsed as a supported invoice."""


def generate_invoice_pdf(invoice: Mapping[str, Any]) -> bytes:
    output = BytesIO()
    pdf = Canvas(output, pagesize=letter, invariant=1)
    pdf.setTitle(f"Synthetic Invoice {invoice['number']}")
    pdf.setAuthor("LedgerGuard AI")
    items = invoice["items"]
    for item_start in range(0, max(1, len(items)), 24):
        pdf.setFillColor("#10241E")
        pdf.rect(0, 690, 612, 102, fill=1, stroke=0)
        pdf.setFillColor("#FFFFFF")
        pdf.setFont("Helvetica-Bold", 24)
        pdf.drawString(48, 746, "Supplier Invoice")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(48, 722, "Synthetic financial data | LedgerGuard AI")
        pdf.setFillColor("#10241E")
        pdf.setFont("Helvetica", 9)
        pdf.drawString(48, 660, FORMAT_MARKER)
        y = 630
        if item_start == 0:
            for label, key in FIELDS.items():
                pdf.drawString(48, y, f"{label}: {invoice[key] or ''}")
                y -= 18
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(48, y - 10, "Item: SKU | Quantity | Unit price")
        pdf.setFont("Helvetica", 10)
        for item in items[item_start : item_start + 24]:
            y -= 16
            pdf.drawString(
                48, y - 10, f"Item: {item['sku']} | {item['quantity']} | {item['unit_price']}"
            )
        pdf.setFont("Helvetica", 9)
        pdf.drawString(48, 42, "Sandbox sample. Do not use for payment.")
        pdf.showPage()
    pdf.save()
    return output.getvalue()


def _read_text(data: bytes) -> str:
    if len(data) > MAX_PDF_BYTES:
        raise DocumentExtractionError("The PDF exceeds the 5 MB upload limit.")
    if not data.startswith(b"%PDF-"):
        raise DocumentExtractionError("Upload a PDF document with a valid PDF header.")

    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise DocumentExtractionError("Encrypted PDF files require manual review.")
        if not 1 <= len(reader.pages) <= MAX_PAGES:
            raise DocumentExtractionError("The PDF must contain one to eight pages.")

        pages = []
        for page in reader.pages:
            contents = page.get_contents()
            if contents is not None and len(contents.get_data()) > MAX_PAGE_CONTENT_BYTES:
                raise DocumentExtractionError("The PDF page content exceeds the processing limit.")
            pages.append(page.extract_text() or "")
    except DocumentExtractionError:
        raise
    except Exception as exc:
        raise DocumentExtractionError("The PDF could not be read. Review it manually.") from exc

    extracted = "\n".join(pages).strip()
    if not extracted:
        raise DocumentExtractionError(
            "The PDF has no selectable text. A scanned invoice requires OCR or manual review."
        )
    if len(extracted) > MAX_EXTRACTED_CHARS:
        raise DocumentExtractionError("The PDF contains too much text for the supported invoice layout.")
    return extracted


def _parse_line_items(lines: list[str]) -> list[dict[str, str]]:
    items = []
    for line in lines:
        if not line.startswith("Item:") or line == "Item: SKU | Quantity | Unit price":
            continue
        values = [value.strip() for value in line.removeprefix("Item:").split("|")]
        if len(values) != 3:
            raise DocumentExtractionError("The PDF contains an incomplete line item.")
        sku, quantity, price = values
        if not (REFERENCE.fullmatch(sku) and QUANTITY.fullmatch(quantity) and AMOUNT.fullmatch(price)):
            raise DocumentExtractionError("The PDF contains an invalid line item.")
        if Decimal(quantity) <= 0:
            raise DocumentExtractionError("Invoice line item quantities must be positive.")
        items.append({"sku": sku, "quantity": quantity, "unit_price": price})
    if not 1 <= len(items) <= MAX_ITEMS:
        raise DocumentExtractionError("The invoice must contain one to 100 valid line items.")
    return items


def _parse_fields(lines: list[str]) -> dict[str, str]:
    fields = {}
    for line in lines:
        label, separator, value = line.partition(":")
        if not separator or label not in FIELDS:
            continue
        key = FIELDS[label]
        if key in fields:
            raise DocumentExtractionError(f"The PDF repeats the {label.lower()} field.")
        value = value.strip()
        if not value or len(value) > 120 or not value.isprintable():
            raise DocumentExtractionError(f"The PDF contains an invalid {label.lower()} field.")
        fields[key] = value

    missing = [label.lower() for label, key in FIELDS.items() if key not in fields]
    if missing:
        raise DocumentExtractionError(f"Required PDF fields are missing: {', '.join(missing)}.")
    for key in ("number", "po_number"):
        if not REFERENCE.fullmatch(fields[key]):
            raise DocumentExtractionError(
                "The PDF contains an invalid invoice or purchase order reference."
            )
    try:
        parsed_date = date.fromisoformat(fields["date"])
        if parsed_date.isoformat() != fields["date"]:
            raise ValueError("Use YYYY-MM-DD.")
    except ValueError as exc:
        raise DocumentExtractionError("The invoice date must use YYYY-MM-DD.") from exc
    if fields["currency"] != "USD":
        raise DocumentExtractionError("This invoice template supports USD amounts.")
    if not all(AMOUNT.fullmatch(fields[key]) for key in ("subtotal", "tax", "total")):
        raise DocumentExtractionError(
            "Invoice amounts must be nonnegative and use at most two decimal places."
        )
    if not ACCOUNT_REFERENCE.fullmatch(fields["account_ref"]):
        raise DocumentExtractionError("Use an approved synthetic payment account reference.")
    return fields


def extract_invoice_pdf(data: bytes) -> dict[str, Any]:
    """Extract and validate the required fields from a supported text PDF."""
    invoice, _ = extract_invoice_document(data)
    return invoice


def extract_invoice_document(data: bytes) -> tuple[dict[str, Any], str]:
    """Return the extracted fields and plain text from a single PDF parse."""
    text = _read_text(data)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if FORMAT_MARKER not in lines:
        raise DocumentExtractionError("This PDF layout is unsupported and requires manual review.")
    return {**_parse_fields(lines), "items": _parse_line_items(lines)}, text


def extract_document_text(data: bytes) -> str:
    """Return text from an eligible PDF for document review."""
    return _read_text(data)
