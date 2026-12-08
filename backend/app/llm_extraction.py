"""Optional layout extraction with locally verified PDF evidence."""

import json
import os
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .docs_pdf import (
    FIELDS,
    DocumentExtractionError,
    _parse_fields,
    _parse_line_items,
    extract_document_text,
)

OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses"
MAX_PROVIDER_RESPONSE_BYTES = 65_536
MAX_CANDIDATES = 120
CANDIDATE_LABELS = {
    **{label.casefold(): label for label in FIELDS},
    "invoice #": "Invoice number",
    "vendor": "Supplier",
    "vendor name": "Supplier",
    "billing date": "Invoice date",
    "po #": "Purchase order",
    "purchase order #": "Purchase order",
    "invoice currency": "Currency",
    "net subtotal": "Subtotal",
    "sales tax": "Tax",
    "amount due": "Total",
    "terms": "Payment terms",
    "sandbox account reference": "Payment account reference",
    "item": "Item",
    "line item": "Item",
}
ITEM_HEADING = "SKU | Quantity | Unit price"
SELECTOR_INSTRUCTIONS = (
    "Identify the evidence lines for the requested invoice fields. Each candidate has only a line "
    "number and a recognized field name. Choose the first eligible line for a repeated field and "
    "include every item line in document order. Return evidence line numbers only."
)


@dataclass(frozen=True)
class EvidenceLine:
    number: int
    label: str
    value: str

    def descriptor(self) -> dict[str, str | int]:
        return {"line": self.number, "label": self.label}

    def canonical_text(self) -> str:
        return f"{self.label}: {self.value}"


LineSelector = Callable[[list[dict[str, str | int]]], dict[str, Any]]


def _candidate_lines(text: str) -> list[EvidenceLine]:
    lines = []
    for number, line in enumerate(text.splitlines(), start=1):
        label, separator, value = line.strip().partition(":")
        canonical_label = CANDIDATE_LABELS.get(label.strip().casefold())
        if not separator or not canonical_label or not value.strip() or value.strip() == ITEM_HEADING:
            continue
        lines.append(EvidenceLine(number, canonical_label, value.strip()))
        if len(lines) > MAX_CANDIDATES:
            raise DocumentExtractionError(
                "Too many invoice evidence lines. Review the document manually."
            )
    return lines


def _evidence_index(
    candidates: list[EvidenceLine],
) -> tuple[dict[str, dict[int, EvidenceLine]], list[int]]:
    grouped: dict[str, dict[int, EvidenceLine]] = defaultdict(dict)
    for line in candidates:
        grouped[line.label][line.number] = line

    for label in FIELDS:
        matches = grouped[label]
        if not matches:
            raise DocumentExtractionError(f"No evidence line found for {label.lower()}.")
        if len({line.value for line in matches.values()}) != 1:
            raise DocumentExtractionError(
                f"Conflicting evidence for {label.lower()}. Review the PDF manually."
            )

    item_numbers = list(grouped["Item"])
    if not item_numbers:
        raise DocumentExtractionError("No line-item evidence found. Review the PDF manually.")
    return grouped, item_numbers


def _grounded_fields(candidates: list[EvidenceLine], selector: LineSelector) -> dict[str, Any]:
    grouped, item_numbers = _evidence_index(candidates)
    selection = selector([line.descriptor() for line in candidates])
    if not isinstance(selection, dict) or selection.keys() != {*FIELDS.values(), "items"}:
        raise DocumentExtractionError(
            "The extraction provider did not return a complete evidence selection."
        )

    selected_fields = []
    for label, field in FIELDS.items():
        number = selection[field]
        if type(number) is not int or number not in grouped[label]:
            raise DocumentExtractionError(f"The provider returned invalid evidence for {label.lower()}.")
        selected_fields.append(grouped[label][number].canonical_text())

    items = selection["items"]
    if (
        not isinstance(items, list)
        or any(type(number) is not int for number in items)
        or items != item_numbers
    ):
        raise DocumentExtractionError("The provider did not select all line-item evidence in order.")
    return {
        **_parse_fields(selected_fields),
        "items": _parse_line_items([grouped["Item"][number].canonical_text() for number in items]),
    }


def _selection_schema() -> dict[str, Any]:
    properties = {field: {"type": "integer"} for field in FIELDS.values()}
    properties["items"] = {"type": "array", "items": {"type": "integer"}}
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


class _NoProviderRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _provider_selector(candidates: list[dict[str, str | int]]) -> dict[str, Any]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise DocumentExtractionError("The server has no configured extraction provider credential.")

    request_body = {
        "model": os.environ.get("LEDGERGUARD_LLM_MODEL", "gpt-4.1-mini"),
        "instructions": SELECTOR_INSTRUCTIONS,
        "input": json.dumps(candidates),
        "store": False,
        "max_output_tokens": 2_048,
        "text": {
            "format": {
                "type": "json_schema",
                "name": "invoice_evidence_lines",
                "strict": True,
                "schema": _selection_schema(),
            },
        },
    }
    request = Request(
        OPENAI_RESPONSES_URL,
        data=json.dumps(request_body).encode(),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with build_opener(_NoProviderRedirects()).open(request, timeout=8) as response:
            raw_body = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
        if len(raw_body) > MAX_PROVIDER_RESPONSE_BYTES:
            raise DocumentExtractionError(
                "The extraction provider response exceeded the processing limit."
            )
        body = json.loads(raw_body)
        if body["status"] != "completed":
            raise DocumentExtractionError("The extraction provider did not complete the request.")
        selections = [
            json.loads(content["text"])
            for item in body["output"]
            if item.get("type") == "message"
            for content in item["content"]
            if content.get("type") == "output_text"
        ]
    except DocumentExtractionError:
        raise
    except (URLError, TimeoutError, KeyError, ValueError, TypeError, AttributeError) as exc:
        raise DocumentExtractionError(
            "The extraction provider could not return valid evidence."
        ) from exc
    if len(selections) != 1 or not isinstance(selections[0], dict):
        raise DocumentExtractionError("The extraction provider did not return an evidence selection.")
    return selections[0]


def extract_invoice_document_with_llm(
    data: bytes, *, selector: LineSelector | None = None
) -> tuple[dict[str, Any], str]:
    """Use an opt-in model to select local evidence lines without sending values."""
    if selector is None:
        if os.environ.get("LEDGERGUARD_ENABLE_LLM_EXTRACTION") != "1":
            raise DocumentExtractionError("LLM extraction is disabled in this sandbox.")
        selector = _provider_selector

    text = extract_document_text(data)
    return _grounded_fields(_candidate_lines(text), selector), text
