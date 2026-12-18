from unittest.mock import patch
from fastapi.testclient import TestClient

from app.llm import LLMExtractionError
from app.main import app
from app.pipeline import PDFExtractionError, verify_citations, verify_quote
from app.schemas import AmountDue, Deadline, LetterType, TriageResult, UrgencyLevel

client = TestClient(app)

SAMPLE_LETTER = """
Stadtwerke Musterstadt GmbH
Letzte Mahnung vor Liefersperre

Bitte überweisen Sie den Gesamtbetrag von 189,50 EUR
bis spätestens zum 22.12.2026 auf unser Konto.
""".strip()


def _make_mock_result(
    deadline_quote: str = "bis spätestens zum 22.12.2026 auf unser Konto.",
    amount_quote: str = "Gesamtbetrag von 189,50 EUR",
    key_quote: str = "Letzte Mahnung vor Liefersperre",
) -> TriageResult:
    return TriageResult(
        letter_type=LetterType.MAHNUNG,
        urgency=UrgencyLevel.HIGH,
        sender_name="Stadtwerke Musterstadt GmbH",
        summary_en="Final payment reminder for 189.50 EUR due by December 22, 2026.",
        summary_ar="تذكير نهائي بالدفع بمبلغ 189.50 يورو مستحق بحلول 22 ديسمبر 2026.",
        action_items_en=["Pay 189.50 EUR by 22.12.2026."],
        action_items_ar=["ادفع مبلغ 189.50 يورو بحلول 22 ديسمبر 2026."],
        deadlines=[
            Deadline(
                date="2026-12-22",
                description_en="Payment due",
                description_ar="الموعد النهائي للدفع",
                evidence_quote=deadline_quote,
            )
        ],
        amounts_due=[
            AmountDue(
                amount=189.5,
                currency="EUR",
                evidence_quote=amount_quote,
            )
        ],
        key_evidence_quotes=[key_quote],
    )


def test_verify_quote_handles_whitespace_and_rejects_hallucinations():
    assert verify_quote("189,50 EUR bis spätestens zum 22.12.2026", SAMPLE_LETTER) is True
    assert verify_quote("Bitte zahlen Sie 999,00 EUR", SAMPLE_LETTER) is False
    assert verify_quote("   ", SAMPLE_LETTER) is False


def test_verify_citations_calculates_pass_rate():
    # 2 valid quotes, 1 hallucinated quote -> 2/3 = 0.6667
    mock_result = _make_mock_result(amount_quote="HALLUCINATED AMOUNT 999,00 EUR")
    checks, pass_rate = verify_citations(mock_result, SAMPLE_LETTER)

    assert len(checks) == 3
    assert pass_rate == round(2 / 3, 4)
    verified_map = {c.field: c.verified for c in checks}
    assert verified_map["deadline"] is True
    assert verified_map["key_evidence"] is True
    assert verified_map["amount_due"] is False


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch("app.pipeline.extract")
def test_triage_text_endpoint_happy_path(mock_extract):
    mock_extract.return_value = _make_mock_result()

    response = client.post("/triage/text", json={"text": SAMPLE_LETTER})
    assert response.status_code == 200
    data = response.json()
    assert data["result"]["letter_type"] == "mahnung"
    assert data["citation_pass_rate"] == 1.0
    assert len(data["citations"]) == 3


@patch("app.pipeline.extract")
def test_triage_text_endpoint_llm_failure_returns_502(mock_extract):
    mock_extract.side_effect = LLMExtractionError("Upstream Gemini 503")

    response = client.post("/triage/text", json={"text": SAMPLE_LETTER})
    assert response.status_code == 502
    assert "503" in response.json()["detail"]


def test_triage_pdf_rejects_non_pdf_file():
    response = client.post(
        "/triage/pdf",
        files={"file": ("note.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 400
    assert "Only PDF" in response.json()["detail"]


@patch("app.pipeline.extract_text_from_pdf")
def test_triage_pdf_unreadable_returns_422(mock_pdf_extract):
    mock_pdf_extract.side_effect = PDFExtractionError("No extractable text found in PDF.")

    response = client.post(
        "/triage/pdf",
        files={"file": ("scan.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert response.status_code == 422
    assert "No extractable text" in response.json()["detail"]