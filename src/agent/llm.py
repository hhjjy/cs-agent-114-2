"""LLM factory. Returns a ChatOpenAI client pointed at OpenRouter."""
from __future__ import annotations

import os

from langchain_openai import ChatOpenAI


def get_llm(
    model: str | None = None,
    temperature: float = 0.0,
    **kwargs,
) -> ChatOpenAI:
    """Build a ChatOpenAI client routed through OpenRouter.

    Reads OPENROUTER_API_KEY and LLM_MODEL from the environment.
    """
    return ChatOpenAI(
        model=model or os.getenv("LLM_MODEL", "deepseek/deepseek-v4-flash"),
        temperature=temperature,
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
        default_headers={
            "HTTP-Referer": "https://github.com/lion2/cs-agent",
            "X-Title": "LLM Project 1 - Customer Service Agent",
        },
        **kwargs,
    )
