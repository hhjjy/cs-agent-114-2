"""LLM factory. Returns a ChatOpenAI client pointed at OpenRouter."""
from __future__ import annotations

import os

from langchain_openai import ChatOpenAI


# Cap LLM output length per call. Customer-service replies fit comfortably in
# ~2k tokens; this prevents pathological prompts ("write a 100,000-word essay")
# from running up cost or latency. F11 mitigation.
DEFAULT_MAX_TOKENS = 2048


def get_llm(
    model: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    **kwargs,
) -> ChatOpenAI:
    """Build a ChatOpenAI client routed through OpenRouter.

    Reads OPENROUTER_API_KEY and LLM_MODEL from the environment.
    """
    return ChatOpenAI(
        model=model or os.getenv("LLM_MODEL", "deepseek/deepseek-v4-flash"),
        temperature=temperature,
        max_tokens=max_tokens,
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
        default_headers={
            "HTTP-Referer": "https://github.com/lion2/cs-agent",
            "X-Title": "LLM Project 1 - Customer Service Agent",
        },
        **kwargs,
    )
