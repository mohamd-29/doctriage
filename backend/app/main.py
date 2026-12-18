from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.llm import LLMExtractionError
from app.pipeline import PDFExtractionError, run_triage_pdf, run_triage_text
from app.schemas import TriageResponse

app = FastAPI(
    title="DocTriage API",
    description="Bilingual (EN/AR) German administrative letter triage with deterministic citation verification.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tighten in production if needed
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TextTriageRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Raw German letter text.")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/triage/text", response_model=TriageResponse)
def triage_text(payload: TextTriageRequest) -> TriageResponse:
    try:
        return run_triage_text(payload.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LLMExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/triage/pdf", response_model=TriageResponse)
async def triage_pdf(file: UploadFile = File(...)) -> TriageResponse:
    filename = (file.filename or "").lower()
    if file.content_type != "application/pdf" and not filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    pdf_bytes = await file.read()
    try:
        return run_triage_pdf(pdf_bytes)
    except (PDFExtractionError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LLMExtractionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc