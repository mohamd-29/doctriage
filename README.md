# DocTriage — German Letter Triage & Citation-Verified Extraction

**DocTriage** is a backend API and evaluation pipeline that analyzes German administrative and legal letters (*Mahnung*, *Kündigung*, *Behördenbrief*, *Rechnung*, *Vertragsanpassung*), extracts structured deadlines and Euro amounts, and returns plain-language **English & Modern Standard Arabic (العربية الفصحى)** summaries and action items—with **deterministic verbatim citation verification** to prevent hallucinated quotes.

> **Privacy Note:** All development, tests, and evaluation metrics use **100% synthetic German letters** generated with `Faker (de_DE)` and `Jinja2`—zero real personal documents are stored or sent.

---

## Key Features

- **Structured LLM Extraction (`Pydantic v2` + Gemini):** Enforces strict JSON output matching `TriageResult` (category, urgency, sender, bilingual summaries, action items, deadlines, amounts due, and evidence quotes).
- **Deterministic Citation Verifier:** Normalizes whitespace/line wraps and verifies every extracted `evidence_quote` verbatim against the source German text, computing a `citation_pass_rate` (`0.0–1.0`) per request.
- **FastAPI REST API:** Exposes `/health`, `/triage/text`, and `/triage/pdf` (with `pypdf` text extraction, CORS, and clean `400`/`422`/`502` error mapping).
- **Reproducible Synthetic Dataset:** Fixed-seed (`SEED = 42`) generator producing 65 realistic German letters across 6 categories with exact ground-truth JSON labels.
- **Automated Testing:** Fast, offline `pytest` suite mocking upstream LLM calls to test quote verification, pass-rate calculation, and HTTP status codes.

---

## Evaluation Results (65 Synthetic German Letters)

Evaluated via `eval/run_eval.py` against `eval/data/dataset.jsonl` (`mahnung`: 12, `kuendigung`: 10, `behoerde`: 12, `rechnung`: 12, `vertrag`: 10, `sonstiges`: 9).

| Metric | Baseline (`v1`) | Tuned (`v2`) | Change |
| :--- | :---: | :---: | :---: |
| **Letters Evaluated** | 65 / 65 (0 errors) | 63 / 65 (2 API errors*) | -2 |
| **Letter Type Accuracy** | 100.0% | **100.0%** | — |
| **Urgency Accuracy** | 76.9% | **98.4%** | **+21.5%** |
| **Deadline Extraction Recall** | 98.5% | **98.4%** | -0.1% |
| **Amount Extraction Recall** | 98.5% | **96.8%** | -1.7% |
| **Avg Citation Pass Rate** | 100.0% | **100.0%** | — |
| **Avg Latency** | 5.6 s | 18.3 s** | +12.7 s |

*\*The 2 errors in `v2` were caused by a deprecated fallback model ID (`gemini-3-flash-preview`, returning `404`), since removed from `_FALLBACK_MODELS`.*  
*\*\*Higher `v2` latency reflects switching to `gemini-2.5-flash-lite` during upstream rate-limit/demand spikes.*

### What Changed in `v2` Prompt Tuning
- Refined **Rule 4 (Urgency Calibration)** in `backend/app/llm.py` to separate *contract termination confirmations (`Kündigung`)* and *distant price adjustments (`Vertragsanpassung` > 30 days)* from *time-bound government/payment notices (8–30 days)*.
- **Remaining Edge Cases (3 / 63):**
  - 2 `vertrag` letters omitted the new recurring monthly base price (*Grundpreis*) because `amounts_due` targets one-time amounts owed.
  - 1 `behoerde` letter (14-day deadline) was escalated from `medium` to `high` due to penalty wording (*"kann Ihr Antrag abgelehnt werden"*).

---
---

### Run with Docker
```bash
cp .env.example .env   # add your LLM_API_KEY
docker compose up --build
```
API docs will be available at `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)`.

---

## Project Structure

```text
doctriage/
├── backend/
│   ├── app/
│   │   ├── llm.py           # Gemini adapter with structured outputs & fallback models
│   │   ├── main.py          # FastAPI endpoints (/health, /triage/text, /triage/pdf)
│   │   ├── pipeline.py      # PDF extraction & deterministic citation verifier
│   │   └── schemas.py       # Pydantic v2 models & enums
│   ├── tests/
│   │   └── test_pipeline.py # Offline pytest suite (7 passing tests)
│   ├── .dockerignore
│   ├── Dockerfile
│   └── pyproject.toml       # Managed with uv (Python 3.13+)
├── eval/
│   ├── generate_letters.py  # Jinja2 + Faker (de_DE) synthetic dataset generator
│   ├── run_eval.py          # Evaluation harness producing JSON & Markdown reports
│   ├── data/                # dataset.jsonl & individual .txt letters
│   └── results/             # baseline & v2 evaluation logs (.json / .md)
├── android/                 # Planned Kotlin / Jetpack Compose client (RTL Arabic UI)
├── .env.example             # Environment variable template (API key excluded)
├── docker-compose.yml
└── README.md
```