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
