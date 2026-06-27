"""
GhostTab Analytics Routes
Aggregates and returns browsing analytics for dashboard consumption
"""

from fastapi import APIRouter, Query
from datetime import datetime, timedelta, timezone

import database as db
from analytics import compute_analytics

router = APIRouter()


@router.get("/analytics/summary")
async def analytics_summary(days: int = Query(default=7, ge=1, le=90)):
    """
    Return aggregated analytics for the last N days.
    Includes category breakdowns, top domains, score trends.
    """
    today = datetime.now(timezone.utc)
    start = (today - timedelta(days=days)).strftime("%Y-%m-%d")
    end   = today.strftime("%Y-%m-%d")

    domain_stats  = db.get_domain_stats_for_range(start, end)
    score_history = db.get_score_history(hours=days * 24)

    return compute_analytics(domain_stats, score_history, days)


@router.get("/analytics/scores")
async def score_history(hours: int = Query(default=24, ge=1, le=168)):
    """Return raw score history for trend charts"""
    rows = db.get_score_history(hours=hours)
    return {"hours": hours, "count": len(rows), "data": rows}


@router.get("/analytics/domains")
async def top_domains(days: int = Query(default=7, ge=1, le=30)):
    """Return top domains for a date range"""
    today = datetime.now(timezone.utc)
    start = (today - timedelta(days=days)).strftime("%Y-%m-%d")
    end   = today.strftime("%Y-%m-%d")

    rows = db.get_domain_stats_for_range(start, end)
    return {"days": days, "count": len(rows), "domains": rows}
def _burnout_label(probability: float) -> str:
    """Map a 0-100 burnout probability into a coarse risk label."""
    if probability >= 67:
        return "HIGH"
    if probability >= 34:
        return "MODERATE"
    return "LOW"


@router.get("/analytics/current")
async def current_state():
    """Live dashboard snapshot — powers the popup's main view."""
    latest   = db.get_latest_score()
    active   = db.get_active_session()
    top_doms = db.get_today_domain_stats(limit=5)
    cats     = db.get_today_category_breakdown()

    return {
        "focus_score":        latest["focus_score"]          if latest else 0,
        "productivity_score": latest["productivity_score"]   if latest else 0,
        "distraction_score":  latest["distraction_score"]    if latest else 0,
        "burnout_risk":       _burnout_label(latest["burnout_probability"]) if latest else "LOW",
        "session_minutes":    latest["session_duration_min"] if latest else 0,
        "tab_switches":       latest["tab_switch_count"]      if latest else 0,
        "current_domain":     active["domain"]   if active else None,
        "current_category":   active["category"] if active else None,
        "top_domains": [
            {"domain": d["domain"], "time_seconds": d["total_seconds"]}
            for d in top_doms
        ],
        "categories": cats,
    }


@router.post("/analytics/reset")
async def reset_session():
    """Clear the live/active session only — today's totals and history are untouched."""
    cleared = db.reset_current_session()
    return {"reset": cleared}
