from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class LetterType(str, Enum):
    MAHNUNG = "mahnung"                  # Payment reminder / dunning notice
    KUENDIGUNG = "kuendigung"            # Contract or lease termination
    BEHOERDE = "behoerde"                # Government / tax / immigration notice
    RECHNUNG = "rechnung"                # Standard invoice / bill
    VERTRAG = "vertrag"                  # Contract update / terms change
    SONSTIGES = "sonstiges"              # Other / general correspondence


class UrgencyLevel(str, Enum):
    HIGH = "high"        # Immediate action required (<= 7 days or legal/financial penalty)
    MEDIUM = "medium"    # Action needed soon (8–30 days)
    LOW = "low"          # Informational or > 30 days


class Deadline(BaseModel):
    date: Optional[str] = Field(
        default=None,
        description="ISO date (YYYY-MM-DD) if explicitly stated or unambiguously derivable, else null.",
    )
    description_en: str = Field(
        ...,
        description="Short English description of what must happen by this deadline.",
    )
    description_ar: str = Field(
        ...,
        description="Short Modern Standard Arabic description of what must happen by this deadline.",
    )
    evidence_quote: str = Field(
        ...,
        description="Exact verbatim German substring from the letter proving this deadline.",
    )


class AmountDue(BaseModel):
    amount: float = Field(..., description="Numeric monetary amount (e.g., 149.50).")
    currency: str = Field(default="EUR", description="3-letter currency code, usually EUR.")
    evidence_quote: str = Field(
        ...,
        description="Exact verbatim German substring from the letter stating this amount.",
    )


class TriageResult(BaseModel):
    """Structured output returned directly by the LLM."""

    letter_type: LetterType = Field(
        ...,
        description="Category of the German letter.",
    )
    urgency: UrgencyLevel = Field(
        ...,
        description="Urgency level based on deadlines and consequences.",
    )
    sender_name: str = Field(
        ...,
        description="Name of the company, authority, or person who sent the letter.",
    )
    summary_en: str = Field(
        ...,
        description="Clear, plain-English 2–3 sentence summary explaining what the letter is about and what the recipient must do.",
    )
    summary_ar: str = Field(
        ...,
        description="Clear, natural Modern Standard Arabic 2–3 sentence summary explaining what the letter is about and what the recipient must do.",
    )
    action_items_en: list[str] = Field(
        default_factory=list,
        description="Concrete step-by-step actions the recipient should take, in English.",
    )
    action_items_ar: list[str] = Field(
        default_factory=list,
        description="Concrete step-by-step actions the recipient should take, in Modern Standard Arabic.",
    )
    deadlines: list[Deadline] = Field(
        default_factory=list,
        description="All deadlines mentioned in the letter, each backed by an exact German quote.",
    )
    amounts_due: list[AmountDue] = Field(
        default_factory=list,
        description="All payment amounts requested or owed, each backed by an exact German quote.",
    )
    key_evidence_quotes: list[str] = Field(
        default_factory=list,
        description="1 to 3 exact verbatim German sentences from the letter supporting the classification and urgency.",
    )
class CitationCheck(BaseModel):
        quote: str
        verified: bool
        field: str  # e.g., "deadline", "amount_due", or "key_evidence"

class TriageResponse(BaseModel):
        """API response returned by FastAPI after citation verification."""

        result: TriageResult
        citations: list[CitationCheck] = Field(default_factory=list)
        citation_pass_rate: float = Field(
            ...,
            description="Fraction of extracted quotes verified verbatim in the source text (0.0 to 1.0).",
        )
        source_char_count: int

