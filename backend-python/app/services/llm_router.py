"""
Universal LLM Router using LiteLLM.

Replaces the hardcoded Anthropic client with a routing layer that supports
OpenAI, Google Gemini, Anthropic, and NVIDIA NIM out of the box based on the
configured LLM_MODEL in environment settings.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, date, datetime

from litellm import acompletion
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.token_usage import TokenUsage
from app.utils.resilience import retry_with_backoff

logger = logging.getLogger(__name__)
settings = get_settings()

# Configure LiteLLM globally
# It will automatically pick up API keys from os.environ, but we can also set them explicitly if we want.
import os

if settings.anthropic_api_key:
    os.environ["ANTHROPIC_API_KEY"] = settings.anthropic_api_key
if settings.gemini_api_key:
    os.environ["GEMINI_API_KEY"] = settings.gemini_api_key
if settings.openai_api_key:
    os.environ["OPENAI_API_KEY"] = settings.openai_api_key
if settings.nvidia_api_key:
    os.environ["NVIDIA_API_KEY"] = settings.nvidia_api_key
if settings.openrouter_api_key:
    os.environ["OPENROUTER_API_KEY"] = settings.openrouter_api_key

# Models/providers that support response_format=json_object
# For openrouter, check the individual model's supported_parameters
_JSON_MODE_PROVIDERS = ("openai", "anthropic", "nvidia_nim")
# OpenRouter models known to support response_format
_OPENROUTER_JSON_MODE_MODELS = (
    "openrouter/google/gemma-4",
    "openrouter/google/gemma-4-31b-it",
    "openrouter/google/gemma-4-26b-a4b-it",
    "openrouter/nvidia/nemotron-3-super-120b-a12b",
    "openrouter/nvidia/nemotron-nano-9b-v2",
    "openrouter/openai/gpt-oss-20b",
    "openrouter/mistralai/magistral-medium-2509",
)


def _supports_json_mode(model: str) -> bool:
    """Return True if the model supports response_format=json_object."""
    # Strip :free suffix for comparison
    base = model.split(":")[0]
    if any(base.startswith(p) for p in _JSON_MODE_PROVIDERS):
        return True
    return base in _OPENROUTER_JSON_MODE_MODELS


# ── Token budget enforcement ───────────────────────────────────────────────


async def check_token_budget(user_id: str, db: AsyncSession) -> None:
    """
    Check whether the user has exceeded their daily token budget.
    """
    today = date.today()
    result = await db.execute(
        select(TokenUsage).where(
            TokenUsage.user_id == user_id,
            TokenUsage.usage_date == today,
        )
    )
    usage = result.scalar_one_or_none()
    if usage and usage.total_tokens >= settings.max_daily_tokens_per_user:
        raise TokenBudgetExceeded(
            f"Daily token budget ({settings.max_daily_tokens_per_user:,}) exceeded. "
            "Resets at midnight UTC."
        )


async def record_token_usage(
    user_id: str,
    input_tokens: int,
    output_tokens: int,
    db: AsyncSession,
) -> None:
    """Record token usage for the current day."""
    today = date.today()
    result = await db.execute(
        select(TokenUsage).where(
            TokenUsage.user_id == user_id,
            TokenUsage.usage_date == today,
        )
    )
    usage = result.scalar_one_or_none()

    if usage:
        usage.input_tokens += input_tokens
        usage.output_tokens += output_tokens
        usage.total_tokens += input_tokens + output_tokens
        usage.updated_at = datetime.now(UTC)
    else:
        usage = TokenUsage(
            user_id=user_id,
            usage_date=today,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
        )
        db.add(usage)

    await db.flush()


class TokenBudgetExceeded(Exception):
    """Raised when a user has exceeded their daily token cap."""

    pass


# ── Core LLM helpers ──────────────────────────────────────────────────────


@retry_with_backoff(
    max_retries=3,
    base_delay=1.0,
    retryable_exceptions=(
        Exception,
    ),  # Let litellm handle provider specific exceptions or we catch all temporary ones
)
async def ask_for_json(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 2000,
    user_id: str | None = None,
    db: AsyncSession | None = None,
) -> dict:
    """
    Send a prompt to the configured LLM and parse the response as JSON.
    Tracks token usage if ``user_id`` and ``db`` are provided.
    """
    response = await acompletion(
        model=settings.llm_model,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"}
        if _supports_json_mode(settings.llm_model)
        else None,
    )

    # Track tokens
    if user_id and db and response.usage:
        await record_token_usage(
            user_id, response.usage.prompt_tokens, response.usage.completion_tokens, db
        )

    text = response.choices[0].message.content or ""

    # Strip markdown code fences
    cleaned = re.sub(r"```json\s*", "", text, flags=re.IGNORECASE)
    cleaned = cleaned.replace("```", "").strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM did not return valid JSON. Raw output:\n{text}") from exc


@retry_with_backoff(
    max_retries=3,
    base_delay=1.0,
    retryable_exceptions=(Exception,),
)
async def ask_for_text(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 1200,
    user_id: str | None = None,
    db: AsyncSession | None = None,
) -> str:
    """Send a prompt to the configured LLM and return the plain-text response."""
    response = await acompletion(
        model=settings.llm_model,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    if user_id and db and response.usage:
        await record_token_usage(
            user_id, response.usage.prompt_tokens, response.usage.completion_tokens, db
        )

    return (response.choices[0].message.content or "").strip()


@retry_with_backoff(
    max_retries=3,
    base_delay=1.0,
    retryable_exceptions=(Exception,),
)
async def chat_with_agent(
    messages: list[dict],
    max_tokens: int = 1500,
    user_id: str | None = None,
    db: AsyncSession | None = None,
) -> tuple[str, dict | None]:
    """
    Send a conversation to the LLM. Supports tool calling for 'update_cv_data'.
    Returns a tuple of (response_text, extracted_cv_data_if_tool_was_called).
    """
    tools = [
        {
            "type": "function",
            "function": {
                "name": "update_cv_data",
                "description": "Updates the CV data structure when you have gathered enough information from the user (such as their experience, education, skills). Call this tool periodically as you learn more about the user to save the structured data.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "contact_info": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "email": {"type": "string"},
                                "phone": {"type": "string"},
                                "location": {"type": "string"},
                                "linkedin": {"type": "string"},
                            },
                        },
                        "summary": {"type": "string"},
                        "skills": {"type": "array", "items": {"type": "string"}},
                        "experience": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "role": {"type": "string"},
                                    "company": {"type": "string"},
                                    "duration": {"type": "string"},
                                    "description": {"type": "string"},
                                },
                            },
                        },
                        "education": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "degree": {"type": "string"},
                                    "institution": {"type": "string"},
                                    "year": {"type": "string"},
                                },
                            },
                        },
                    },
                },
            },
        }
    ]

    response = await acompletion(
        model=settings.llm_model,
        max_tokens=max_tokens,
        messages=messages,
        tools=tools,
        tool_choice="auto",
    )

    if user_id and db and response.usage:
        await record_token_usage(
            user_id, response.usage.prompt_tokens, response.usage.completion_tokens, db
        )

    response_message = response.choices[0].message

    cv_data = None
    response_text = response_message.content or ""

    # Check for tool calls
    if hasattr(response_message, "tool_calls") and response_message.tool_calls:
        for tool_call in response_message.tool_calls:
            if tool_call.function.name == "update_cv_data":
                try:
                    cv_data = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    pass

                if not response_text:
                    response_text = (
                        "I've updated your CV with that information. What should we focus on next?"
                    )

    return response_text, cv_data
