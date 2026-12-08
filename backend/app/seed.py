"""Deterministic synthetic purchasing records."""

from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
from random import Random

SEED = 20261207
SAMPLE_DESCRIPTIONS = {
    "sample-risk": "Exact duplicate with an unverified supplier payment reference change.",
    "sample-clean": "A correctly billed, ordered, and received shipment.",
    "sample-near": "A differently formatted invoice number with the same billing fingerprints.",
    "sample-over": "The invoice exceeds the purchase order authorization.",
    "sample-quantity": "The invoiced quantity exceeds the ordered and received quantities.",
    "sample-bank": "The document lists an unverified supplier payment account.",
    "sample-receipt": "There is no goods receipt for the order.",
    "sample-price": "The invoice unit price rises above the authorized tolerance.",
    "sample-vendor": "The supplier is not approved for payment review.",
    "sample-arithmetic": "The printed invoice total does not equal subtotal plus tax.",
    "sample-policy": "The invoice requires two documented approvers.",
}
SUPPLIER_PREFIXES = (
    "Alder", "Beacon", "Cairn", "Driftwood", "Echelon", "Fairwind", "Granite", "Helix",
    "Ironleaf", "Juniper", "Keystone", "Longview", "Meridian", "Northline", "Oakspan",
    "Pinebrook", "Quarry", "Redwood", "Stonebridge", "Timberline", "Unionridge", "Verdant",
    "Westhaven", "Yellowstone", "Zenith", "Ridgeline", "Silverpeak", "Blackpine",
    "Copperfield", "Holloway", "Glacier", "Unlisted",
)
SUPPLIER_SUFFIXES = ("Industrial Supply", "Materials", "Equipment", "Logistics", "Components")


def decimal_string(value: Decimal) -> str:
    return f"{value:.2f}"


def amounts(invoice: dict) -> None:
    subtotal = sum(
        (Decimal(item["quantity"]) * Decimal(item["unit_price"])).quantize(Decimal("0.01"))
        for item in invoice["items"]
    )
    invoice.update(
        subtotal=decimal_string(subtotal),
        tax=decimal_string(subtotal * Decimal("0.05")),
    )
    invoice["total"] = decimal_string(subtotal + Decimal(invoice["tax"]))


def make_dataset() -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    rng = Random(SEED)
    vendors = [
        {
            "id": f"vendor-{i:02d}",
            "name": f"{prefix} {SUPPLIER_SUFFIXES[(i - 1) % len(SUPPLIER_SUFFIXES)]}",
            "authorized": i != 32,
            "account_ref": f"SYN-ACCT-{i:04d}",
            "payment_terms": "Net 45" if i % 4 == 0 else "Net 30",
        }
        for i, prefix in enumerate(SUPPLIER_PREFIXES, 1)
    ]
    invoices, orders, receipts = [], [], []
    scenarios = (
        "sample-original", "sample-risk", "sample-original-near", "sample-near", "sample-clean",
        "sample-over", "sample-quantity", "sample-bank", "sample-receipt", "sample-price",
        "sample-vendor", "sample-arithmetic", "sample-policy",
    )
    start = date(2026, 11, 26)
    for i in range(126):
        invoice_id = scenarios[i] if i < len(scenarios) else f"invoice-{i + 1:03d}"
        vendor = vendors[-1] if invoice_id == "sample-vendor" else vendors[i % 31]
        if invoice_id in {"sample-risk", "sample-near"}:
            invoice = deepcopy(invoices[-1])
            invoice["id"] = invoice_id
            if invoice_id == "sample-risk":
                invoice["account_ref"] = "SYN-ACCT-9001"
            else:
                invoice["number"] = invoice["number"].lower().replace("-", " ")
            invoices.append(invoice)
            continue

        po_number = f"PO-{24000+i:05d}"
        quantity = 150 if invoice_id == "sample-policy" else rng.randint(12, 47)
        unit_price = Decimal("184.00") if invoice_id == "sample-policy" else (
            Decimal(rng.randint(6200, 29800)) / 100
        )
        items = [{"sku": f"MRO-{i % 18 + 1:03d}", "quantity": str(quantity), "unit_price": str(unit_price)}]
        if i % 3 == 0 and invoice_id != "sample-policy":
            items.append({"sku": "PKG-001", "quantity": str(rng.randint(2, 10)), "unit_price": "16.75"})
        order = {
            "number": po_number, "supplier": vendor["name"], "currency": "USD", "items": deepcopy(items),
        }
        amounts(order)
        orders.append(order)
        if invoice_id != "sample-receipt":
            receipts.append({
                "number": f"GR-{18000+i:05d}",
                "po_number": po_number,
                "items": [{"sku": item["sku"], "quantity": item["quantity"]} for item in items],
            })
        invoice = {
            "id": invoice_id,
            "number": f"INV-{26080+i:05d}",
            "supplier": vendor["name"],
            "date": (start + timedelta(days=i % 12)).isoformat(),
            "po_number": po_number,
            "currency": "USD",
            "payment_terms": vendor["payment_terms"],
            "account_ref": vendor["account_ref"],
            "items": items,
        }
        if invoice_id == "sample-price":
            items[0]["unit_price"] = str((unit_price * Decimal("1.15")).quantize(Decimal("0.01")))
        if invoice_id == "sample-quantity":
            items[0]["quantity"] = str(quantity + 3)
        if invoice_id == "sample-bank":
            invoice["account_ref"] = "SYN-ACCT-9007"
        if invoice_id == "sample-over":
            invoice["po_number"] = "PO-90000"
        amounts(invoice)
        if invoice_id == "sample-over":
            undersized_order = deepcopy(order)
            undersized_order["number"] = invoice["po_number"]
            undersized_order["total"] = decimal_string(Decimal(order["total"]) - Decimal("125.00"))
            undersized_order["tax"] = decimal_string(Decimal(order["tax"]) - Decimal("125.00"))
            orders[-1] = undersized_order
            receipts[-1]["po_number"] = invoice["po_number"]
        if invoice_id == "sample-arithmetic":
            invoice["total"] = decimal_string(Decimal(invoice["total"]) + Decimal("25.00"))
        invoices.append(invoice)
    return vendors, invoices, orders, receipts


def sample_invoices() -> dict[str, dict]:
    return {
        invoice["id"]: {key: value for key, value in invoice.items() if key != "id"}
        for invoice in make_dataset()[1]
        if invoice["id"] in SAMPLE_DESCRIPTIONS
    }
