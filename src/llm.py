"""
Model client with structured-output validation and retry.

Open models served locally are good at following a JSON schema most of the
time, and most of the time is not good enough for a pipeline. Every call is
parsed and validated; on failure the model gets the error back once or
twice before the call is marked failed. A failed call is recorded, not
silently dropped.
"""

import json
import re
from typing import Callable, Protocol

from pydantic import BaseModel, ValidationError

from .config import LLMConfig


class ChatFn(Protocol):
    def __call__(self, system: str, user: str) -> str: ...


def openai_chat(config: LLMConfig | None = None) -> ChatFn:
    """Return a chat function bound to an OpenAI-compatible endpoint."""
    from openai import OpenAI  # imported lazily: tests run without it

    cfg = config or LLMConfig()
    client = OpenAI(base_url=cfg.base_url, api_key=cfg.api_key, timeout=cfg.timeout)

    def chat(system: str, user: str) -> str:
        resp = client.chat.completions.create(
            model=cfg.model,
            temperature=cfg.temperature,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""

    return chat


JSON_BLOCK = re.compile(r"(\{.*\}|\[.*\])", re.DOTALL)


def parse_json(raw: str):
    """Pull the first JSON object or array out of a model response."""
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    match = JSON_BLOCK.search(raw)
    if not match:
        raise ValueError("no JSON found in response")
    return json.loads(match.group(1))


def structured_call(
    chat: ChatFn,
    system: str,
    user: str,
    schema: type[BaseModel],
    max_retries: int = 2,
) -> tuple[BaseModel | None, str | None]:
    """Call the model and validate against `schema`. Returns (result, error)."""
    prompt, last_error = user, None
    for _ in range(max_retries + 1):
        raw = chat(system, prompt)
        try:
            return schema.model_validate(parse_json(raw)), None
        except (ValueError, json.JSONDecodeError, ValidationError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"[:400]
            prompt = (
                f"{user}\n\nYour previous answer could not be parsed:\n{last_error}\n"
                "Reply again with valid JSON only, matching the requested format."
            )
    return None, last_error
