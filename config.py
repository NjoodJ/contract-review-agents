import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(override=True)


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"

OUTPUT_DIR.mkdir(exist_ok=True)


OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "EMPTY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "http://localhost:8000/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "Qwen/Qwen2.5-7B-Instruct")
MOCK_MODE = os.getenv("MOCK_MODE", "false").lower() == "true"

MAX_SECTION_CHARS = 6000
MIN_SECTION_CHARS = 200
FIXED_CHUNK_CHARS = 2000
MAX_LLM_RETRIES = 2
