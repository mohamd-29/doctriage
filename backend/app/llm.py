import os
import time
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import ValidationError

from app.schemas import TriageResult

# Load root .env file (doctriage/.env)
_ROOT_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(_ROOT_DIR / ".env")

SYSTEM_INSTRUCTION = """
You are a precise German administrative and legal document triage assistant.
Your job is to extract structured information from German letters and translate summaries and action items into clear English and Modern Standard Arabic (العربية الفصحى).

STRICT RULES:
1. Verbatim Evidence Quotes: Every `evidence_quote` and `key_evidence_quotes` entry MUST be an exact, character-for-character substring copied directly from the input German letter. Never paraphrase, translate, or fix typos inside evidence quotes.
2. No Hallucinated Data: Only extract deadlines and monetary amounts explicitly stated in the text (including principal amounts, fees, and total amounts). If a deadline has no exact calendar date, set `date` to null. If no amounts are due, return an empty list `[]`.
3. Bilingual Clarity: Write `summary_en`, `summary_ar`, `action_items_en`, and `action_items_ar` in plain, accessible language so a newcomer in Germany immediately understands what the letter means and what steps to take next.
4. Urgency Calibration (Follow strictly):
   - `high`: Overdue payment notice (`Mahnung`), ANY contract termination or cancellation confirmation (`Kündigung`), OR any letter with an explicit deadline of 7 days or less from the letter date.
   - `medium`: Non-termination action or payment required within 8 to 30 days from the letter date (including government requests like `Aufforderung zur Mitwirkung` whose deadline is 8–30 days away).
   - `low`: Informational letters with no action required, OR contract adjustments (`Vertragsanpassung`) taking effect more than 30 days from the letter date.
""".strip()

_TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}
_FALLBACK_MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


class LLMExtractionError(Exception):
    """Raised when the LLM fails to return valid structured triage data."""


def _get_client_and_models() -> tuple[genai.Client, list[str]]:
    api_key = os.getenv("LLM_API_KEY")
    primary_model = os.getenv("LLM_MODEL", "gemini-3.5-flash-lite").strip()
    if not api_key:
        raise LLMExtractionError("LLM_API_KEY is missing from environment variables.")

    # Build ordered list: primary model first, followed by unique fallbacks
    models = [primary_model] + [m for m in _FALLBACK_MODELS if m != primary_model]
    return genai.Client(api_key=api_key), models


def extract(letter_text: str) -> TriageResult:
    """Send German letter text to Gemini and return a validated TriageResult."""
    cleaned_text = letter_text.strip()
    if not cleaned_text:
        raise LLMExtractionError("Cannot triage an empty document.")

    client, models = _get_client_and_models()
    response = None
    last_error: Exception | None = None

    for model_name in models:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=f"Analyze and triage the following German letter:\n\n{cleaned_text}",
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_mime_type="application/json",
                    response_schema=TriageResult,
                    temperature=0.1,
                ),
            )
            break
        except APIError as exc:
            last_error = exc
            # Fail over to next model if overloaded (503) or model ID is unavailable (404)
            if exc.code in (_TRANSIENT_STATUS_CODES | {404}):
                time.sleep(1)
                continue
            raise LLMExtractionError(f"Gemini API error ({exc.code}): {exc.message}") from exc
        except Exception as exc:
            raise LLMExtractionError(f"Unexpected error calling Gemini: {exc}") from exc

    if response is None:
        detail = f"{last_error.code}: {last_error.message}" if isinstance(last_error, APIError) else str(last_error)
        raise LLMExtractionError(f"All Gemini models unavailable ({detail})") from last_error

    if isinstance(response.parsed, TriageResult):
        return response.parsed

    if not response.text:
        raise LLMExtractionError("Gemini returned an empty response.")

    try:
        return TriageResult.model_validate_json(response.text)
    except ValidationError as exc:
        raise LLMExtractionError(f"LLM output failed schema validation: {exc}") from exc