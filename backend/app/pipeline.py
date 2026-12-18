import io
import re
from pypdf import PdfReader

from app.llm import extract
from app.schemas import CitationCheck, TriageResponse, TriageResult


class PDFExtractionError(Exception):
    """Raised when a PDF cannot be parsed or contains no extractable text."""


def _normalize_whitespace(text: str) -> str:
    """Collapse newlines, tabs, and repeated spaces for resilient quote matching."""
    return re.sub(r"\s+", " ", text).strip()


def verify_quote(quote: str, source_text: str) -> bool:
    """Return True if quote appears verbatim in source_text (ignoring line-break differences)."""
    if not quote or not quote.strip():
        return False
    norm_quote = _normalize_whitespace(quote)
    norm_source = _normalize_whitespace(source_text)
    return norm_quote in norm_source


def verify_citations(result: TriageResult, source_text: str) -> tuple[list[CitationCheck], float]:
    """Check every evidence quote in TriageResult against the original German text."""
    checks: list[CitationCheck] = []

    for deadline in result.deadlines:
        checks.append(
            CitationCheck(
                quote=deadline.evidence_quote,
                verified=verify_quote(deadline.evidence_quote, source_text),
                field="deadline",
            )
        )

    for amount in result.amounts_due:
        checks.append(
            CitationCheck(
                quote=amount.evidence_quote,
                verified=verify_quote(amount.evidence_quote, source_text),
                field="amount_due",
            )
        )

    for quote in result.key_evidence_quotes:
        checks.append(
            CitationCheck(
                quote=quote,
                verified=verify_quote(quote, source_text),
                field="key_evidence",
            )
        )

    if not checks:
        return checks, 1.0

    verified_count = sum(1 for c in checks if c.verified)
    pass_rate = round(verified_count / len(checks), 4)
    return checks, pass_rate


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract plain text from all pages of an uploaded PDF."""
    if not pdf_bytes:
        raise PDFExtractionError("Uploaded PDF file is empty.")

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        raise PDFExtractionError(f"Could not read PDF file: {exc}") from exc

    pages_text: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            pages_text.append(text)

    combined = "\n\n".join(pages_text).strip()
    if not combined:
        raise PDFExtractionError(
            "No extractable text found in PDF. Scanned/image-only PDFs require OCR."
        )
    return combined


def run_triage_text(letter_text: str) -> TriageResponse:
    """Full pipeline for plain text: LLM extraction -> deterministic citation verification."""
    cleaned = letter_text.strip()
    if not cleaned:
        raise ValueError("Letter text cannot be empty.")

    result = extract(cleaned)
    citations, pass_rate = verify_citations(result, cleaned)

    return TriageResponse(
        result=result,
        citations=citations,
        citation_pass_rate=pass_rate,
        source_char_count=len(cleaned),
    )


def run_triage_pdf(pdf_bytes: bytes) -> TriageResponse:
    """Full pipeline for PDF uploads: pypdf extraction -> LLM -> citation verification."""
    text = extract_text_from_pdf(pdf_bytes)
    return run_triage_text(text)