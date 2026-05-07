"""Smoke test that the LLM client works against OpenRouter."""
import os

import pytest
from dotenv import load_dotenv

load_dotenv()

from src.agent.llm import get_llm


@pytest.mark.skipif(
    not os.getenv("OPENROUTER_API_KEY")
    or os.getenv("OPENROUTER_API_KEY", "").endswith("REPLACE_ME"),
    reason="OPENROUTER_API_KEY not set in .env",
)
def test_get_llm_returns_working_chat_model():
    llm = get_llm()
    response = llm.invoke("Reply with exactly: OK")
    assert "OK" in response.content.upper()
