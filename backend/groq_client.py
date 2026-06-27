"""
GhostTab Groq Client
Async wrapper around the Groq API (LLaMA 3.1 70B) for generating
behavioral insight narratives in daily and weekly reports.

All LLM calls go through this module — never directly from the extension.
Falls back gracefully if the API is unavailable or the key is missing.
"""

import os
import json
import logging
from typing import Any

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("ghosttab.groq")

# ─── Config ───────────────────────────────────────────────────────────────────

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL   = "llama-3.1-70b-versatile"
GROQ_TIMEOUT = 20  # seconds — reports can tolerate a slight wait

_API_KEY: str | None = os.getenv("GROQ_API_KEY")


# ─── Prompt Templates ─────────────────────────────────────────────────────────

def _build_daily_prompt(stats: dict) -> str:
    """
    Constructs the daily insight prompt.
    Stats expected keys: scores, topDomains, categoryBreakdown, date
    """
    return (
        "You are a behavioral productivity analyst. "
        "Based on this data: "
        f"{json.dumps(stats, indent=2)}, "
        "write a 3-4 sentence insight about the user's browsing behavior today. "
        "Be direct, specific, and non-judgmental. "
        "Focus on patterns, not just scores. "
        "End with exactly one specific, actionable recommendation on a new line "
        "prefixed with 'RECOMMENDATION:'"
    )


def _build_weekly_prompt(stats: dict) -> str:
    """
    Constructs the weekly insight prompt.
    Stats expected keys: days (list of daily summaries), topDomains,
    categoryTrend, bestDay, worstDay, weekStart
    """
    return (
        "You are a behavioral productivity analyst. "
        "Based on this 7-day data: "
        f"{json.dumps(stats, indent=2)}, "
        "write a 5-6 sentence weekly behavioral summary. "
        "Identify trends, highlight wins, flag risks. "
        "End with exactly 3 specific, actionable recommendations "
        "numbered 1-3, each on its own line, "
        "prefixed with 'RECOMMENDATION:'"
    )


# ─── Fallback Text ────────────────────────────────────────────────────────────

_DAILY_FALLBACK = (
    "Your browsing data has been recorded for today. "
    "Behavioral analysis is temporarily unavailable — check your Groq API connection. "
    "Review your scores and domain breakdown above for a manual assessment.",
    "Review your top domains and consider whether your time allocation "
    "matches your priorities for the day."
)

_WEEKLY_FALLBACK = (
    "Your 7-day browsing data has been recorded. "
    "Behavioral analysis is temporarily unavailable — check your Groq API connection. "
    "Review your daily score trends and category breakdown for a manual assessment.",
    [
        "Compare your focus scores day-by-day to identify your peak performance days.",
        "Review which categories consumed the most time and assess whether that aligns with your goals.",
        "Set a specific intention for the domain you want to reduce next week."
    ]
)


# ─── Core API Call ────────────────────────────────────────────────────────────

async def _call_groq(prompt: str) -> str:
    """
    Make a single async call to the Groq chat completions endpoint.
    Returns the raw assistant message text.
    Raises GroqClientError on any failure.
    """
    if not _API_KEY:
        raise GroqClientError("GROQ_API_KEY is not set in environment")

    headers = {
        "Authorization": f"Bearer {_API_KEY}",
        "Content-Type":  "application/json",
    }

    body = {
        "model":       GROQ_MODEL,
        "max_tokens":  1000,
        "temperature": 0.65,   # Slightly creative but grounded
        "messages": [
            {
                "role":    "user",
                "content": prompt,
            }
        ],
    }

    async with httpx.AsyncClient(timeout=GROQ_TIMEOUT) as client:
        response = await client.post(GROQ_API_URL, headers=headers, json=body)

    if response.status_code != 200:
        raise GroqClientError(
            f"Groq API returned {response.status_code}: {response.text[:200]}"
        )

    data = response.json()

    try:
        return data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError) as exc:
        raise GroqClientError(f"Unexpected Groq response shape: {exc}") from exc


# ─── Response Parsers ─────────────────────────────────────────────────────────

def _parse_daily_response(raw: str) -> dict[str, str]:
    """
    Split the raw LLM response into narrative + recommendation.
    The model is prompted to prefix the recommendation line with 'RECOMMENDATION:'.
    If parsing fails we return the full text as the narrative.
    """
    narrative_lines = []
    recommendation  = ""

    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("RECOMMENDATION:"):
            recommendation = stripped[len("RECOMMENDATION:"):].strip()
        elif stripped:
            narrative_lines.append(stripped)

    narrative = " ".join(narrative_lines).strip()

    # Fallback: if model didn't follow the prefix convention
    if not recommendation and narrative:
        parts = narrative.rsplit(". ", 1)
        if len(parts) == 2:
            narrative, recommendation = parts[0] + ".", parts[1]

    return {
        "narrative":       narrative or raw,
        "recommendation":  recommendation or "Review your top domains and refocus on high-value work.",
    }


def _parse_weekly_response(raw: str) -> dict[str, Any]:
    """
    Split the raw LLM response into narrative + list of 3 recommendations.
    """
    narrative_lines:      list[str] = []
    recommendations:      list[str] = []

    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("RECOMMENDATION:"):
            recommendations.append(stripped[len("RECOMMENDATION:"):].strip())
        elif stripped:
            narrative_lines.append(stripped)

    narrative = " ".join(narrative_lines).strip()

    # Ensure we always have 3 recommendations
    while len(recommendations) < 3:
        recommendations.append(
            "Continue tracking your browsing patterns to surface deeper insights."
        )

    return {
        "narrative":        narrative or raw,
        "recommendations":  recommendations[:3],
    }


# ─── Public Interface ─────────────────────────────────────────────────────────

async def generate_daily_insight(stats: dict) -> dict[str, str]:
    """
    Generate a daily behavioral insight narrative from aggregated stats.

    Args:
        stats: Dictionary containing scores, topDomains, categoryBreakdown, date.

    Returns:
        {
            "narrative":      "3-4 sentence behavioral insight.",
            "recommendation": "One specific actionable recommendation.",
            "source":         "groq" | "fallback"
        }
    """
    try:
        prompt  = _build_daily_prompt(stats)
        raw     = await _call_groq(prompt)
        parsed  = _parse_daily_response(raw)
        parsed["source"] = "groq"
        logger.info("[Groq] Daily insight generated successfully")
        return parsed

    except GroqClientError as exc:
        logger.warning("[Groq] Daily insight failed — using fallback. Reason: %s", exc)
        return {
            "narrative":      _DAILY_FALLBACK[0],
            "recommendation": _DAILY_FALLBACK[1],
            "source":         "fallback",
        }

    except Exception as exc:  # noqa: BLE001
        logger.error("[Groq] Unexpected error in daily insight: %s", exc)
        return {
            "narrative":      _DAILY_FALLBACK[0],
            "recommendation": _DAILY_FALLBACK[1],
            "source":         "fallback",
        }


async def generate_weekly_insight(stats: dict) -> dict[str, Any]:
    """
    Generate a weekly behavioral narrative with 3 recommendations.

    Args:
        stats: Dictionary containing days[], topDomains, categoryTrend,
               bestDay, worstDay, weekStart.

    Returns:
        {
            "narrative":       "5-6 sentence weekly summary.",
            "recommendations": ["rec 1", "rec 2", "rec 3"],
            "source":          "groq" | "fallback"
        }
    """
    try:
        prompt  = _build_weekly_prompt(stats)
        raw     = await _call_groq(prompt)
        parsed  = _parse_weekly_response(raw)
        parsed["source"] = "groq"
        logger.info("[Groq] Weekly insight generated successfully")
        return parsed

    except GroqClientError as exc:
        logger.warning("[Groq] Weekly insight failed — using fallback. Reason: %s", exc)
        return {
            "narrative":      _WEEKLY_FALLBACK[0],
            "recommendations": list(_WEEKLY_FALLBACK[1]),
            "source":         "fallback",
        }

    except Exception as exc:  # noqa: BLE001
        logger.error("[Groq] Unexpected error in weekly insight: %s", exc)
        return {
            "narrative":      _WEEKLY_FALLBACK[0],
            "recommendations": list(_WEEKLY_FALLBACK[1]),
            "source":         "fallback",
        }


# ─── Health Check ─────────────────────────────────────────────────────────────

async def check_groq_connection() -> dict[str, Any]:
    """
    Lightweight connectivity test — sends a minimal prompt to verify
    the API key and model are reachable.  Used by the /health endpoint.
    """
    try:
        await _call_groq("Reply with the single word: OK")
        return {"status": "ok", "model": GROQ_MODEL}
    except GroqClientError as exc:
        return {"status": "error", "reason": str(exc)}


# ─── Exception ────────────────────────────────────────────────────────────────

class GroqClientError(Exception):
    """Raised when the Groq API call fails for any reason."""