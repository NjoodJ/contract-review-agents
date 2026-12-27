"""
Runtime configuration, read from the environment.

The pipeline talks to any OpenAI-compatible endpoint, so the same code runs
against a self-hosted vLLM server, a local Ollama instance, or a hosted API
without changes. Contracts are sensitive documents; the default points at a
local server on purpose.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMConfig:
    base_url: str = os.getenv("LLM_BASE_URL", "http://localhost:8000/v1")
    model: str = os.getenv("LLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")
    api_key: str = os.getenv("LLM_API_KEY", "EMPTY")
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.0"))
    timeout: float = float(os.getenv("LLM_TIMEOUT", "120"))
    max_retries: int = int(os.getenv("LLM_MAX_RETRIES", "2"))


# The clause categories this pipeline reviews. They are a subset of the 41
# CUAD categories, chosen because each one feeds a concrete risk rule.
TARGET_CATEGORIES: tuple[str, ...] = (
    "Governing Law",
    "Cap On Liability",
    "Uncapped Liability",
    "Non-Compete",
    "Exclusivity",
    "Renewal Term",
    "Notice Period To Terminate Renewal",
    "Termination For Convenience",
    "Change Of Control",
    "Anti-Assignment",
)

# Short definitions given to the extraction agent. Precise definitions do
# more for extraction quality than a longer prompt does.
CATEGORY_DEFINITIONS: dict[str, str] = {
    "Governing Law": "Which state or country's law governs the contract.",
    "Cap On Liability": "A limit on the amount of damages a party can be liable for.",
    "Uncapped Liability": "Liability that is explicitly not limited, or excluded from a cap.",
    "Non-Compete": "A restriction on a party competing with the counterparty.",
    "Exclusivity": "An exclusive dealing commitment, such as exclusive supply or territory.",
    "Renewal Term": "The contract renews automatically after the initial term.",
    "Notice Period To Terminate Renewal": "Notice required to stop an automatic renewal.",
    "Termination For Convenience": "A party may terminate without cause.",
    "Change Of Control": "Rights triggered when a party is acquired or merges.",
    "Anti-Assignment": "Assignment of the contract requires consent or is prohibited.",
}
