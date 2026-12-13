import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

# Load .env from the root doctriage/ directory
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

client = genai.Client(api_key=os.environ["LLM_API_KEY"])
response = client.models.generate_content(
    model=os.environ["LLM_MODEL"],
    contents="Say 'DocTriage Phase 1 ready!' in English and Arabic.",
)
print(response.text)