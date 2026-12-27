import json
import os
import re
from typing import Any, Dict, List

from dotenv import load_dotenv
from openai import OpenAI

from config import OPENAI_BASE_URL, OPENAI_MODEL
from constants import MOCK_KEYWORDS


load_dotenv(override=True)


def safe_json_loads(value: str) -> Dict[str, Any]:
    if not value:
        return {
            "_raw_model_output": value,
            "_parse_error": "Model output was empty."
        }

    text = value.strip()

    if text.startswith("```json"):
        text = text.replace("```json", "", 1).strip()

    if text.startswith("```"):
        text = text.replace("```", "", 1).strip()

    if text.endswith("```"):
        text = text[:-3].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")

        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass

    return {
        "_raw_model_output": value,
        "_parse_error": "Model output was not valid JSON."
    }


def split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.;])\s+|\n+", text or "")
    return [part.strip() for part in parts if len(part.strip()) > 10]


def mock_response(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    if "contract clause extraction" in system_prompt:
        section_text = user_prompt.split("Contract section:", 1)[-1]
        clauses = []

        for sentence in split_sentences(section_text):
            lowered = sentence.lower()

            for category, keywords in MOCK_KEYWORDS.items():
                if any(keyword in lowered for keyword in keywords):
                    clauses.append({"category": category, "text": sentence.strip('"')})

        return {"clauses": clauses}

    return {
        "message": "Mock response"
    }


def run_json_llm(system_prompt: str, user_prompt: str) -> Dict[str, Any]:
    if os.getenv("MOCK_MODE", "false").lower() == "true":
        return mock_response(system_prompt, user_prompt)

    api_key = os.getenv("OPENAI_API_KEY", "EMPTY")
    base_url = os.getenv("OPENAI_BASE_URL", OPENAI_BASE_URL)
    model = os.getenv("OPENAI_MODEL", OPENAI_MODEL)

    client = OpenAI(api_key=api_key, base_url=base_url)

    try:
        response = client.chat.completions.create(
            model=model,
            temperature=0.0,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
        )
    except Exception as exc:
        return {
            "error": f"LLM request failed: {exc}"
        }

    content = response.choices[0].message.content
    return safe_json_loads(content)
