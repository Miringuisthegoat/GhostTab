"""
GhostTab Report Routes
Three endpoints powering the daily and weekly report pages.

GET  /api/reports/daily?date=YYYY-MM-DD   → DailyReportResponse
GET  /api/reports/weekly?start=YYYY-MM-DD → WeeklyReportResponse
POST /api/reports/generate-insight         → DailyInsightResponse | WeeklyInsightResponse
"""

from __future__ import annotations

import datetime
import logging
from collections import defaultdict
from typing import Any
from datetime import datetime, timezone
import database as db

from fastapi import APIRouter, HTTPException, Query

from database import (
    get_domain_stats_for_date,
    get_domain_stats_for_range,
    get_scores_for_date,
    get_scores_for_date_range,
)
from groq_client import generate_daily_insight, generate_weekly_insight
from models import (
    DailyInsightResponse,
    DailyReportResponse,
    DayScore,
    DomainStat,
    HourlyScore,
    InsightRequest,
    WeeklyInsightResponse,
    WeeklyReportResponse,
)

router = APIRouter(prefix="/api/reports", tags=["reports"])
logger = logging.getLogger("ghosttab.reports")


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _today() -> str:
    return datetime.date.today().isoformat()


def _date_plus(base: str, days: int) -> str:
    d = datetime.date.fromisoformat(base)
    return (d + datetime.timedelta(days=days)).isoformat()


def _avg(values: list[float]) -> float:
    return round(sum(values) / len(values), 2) if values else 0.0


def _bucket_hourly(score_rows: list[dict]) -> list[HourlyScore]:
    """
    Collapse raw score snapshots into per-hour averages.
    Returns a list of HourlyScore objects (only for hours that have data).
    """
    buckets: dict[int, dict[str, list[float]]] = defaultdict(
        lambda: {"focus": [], "productivity": [], "distraction": [], "burnout": []}
    )

    for row in score_rows:
        h = int(row.get("hour", 0))
        buckets[h]["focus"].append(row.get("focus_score", 0))
        buckets[h]["productivity"].append(row.get("productivity_score", 0))
        buckets[h]["distraction"].append(row.get("distraction_score", 0))
        buckets[h]["burnout"].append(row.get("burnout_probability", 0))

    result: list[HourlyScore] = []
    for hour in sorted(buckets):
        b = buckets[hour]
        result.append(HourlyScore(
            hour=hour,
            focus_score=_avg(b["focus"]),
            productivity_score=_avg(b["productivity"]),
            distraction_score=_avg(b["distraction"]),
            burnout_probability=_avg(b["burnout"]),
            snapshot_count=len(b["focus"]),
        ))
    return result


# ─── GET /api/reports/daily ───────────────────────────────────────────────────

@router.get("/daily", response_model=DailyReportResponse)

async def get_daily_report(
    date: str = Query(default=None, description="YYYY-MM-DD; defaults to today")
) -> DailyReportResponse:
    """
    Return all stats needed to render the daily report page.
    Includes hourly score breakdown (best/worst focus hours),
    top-5 domains, category distribution, and aggregate scores.
    """
    if date is None:
        date = _today()

    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise HTTPException(status_code=400, detail="date must be YYYY-MM-DD")

    # ── Scores ────────────────────────────────────────────────────────────────
    score_rows    = get_scores_for_date(date)
    hourly_scores = _bucket_hourly(score_rows)

    all_focus        = [r.get("focus_score", 0)         for r in score_rows]
    all_productivity = [r.get("productivity_score", 0)  for r in score_rows]
    all_distraction  = [r.get("distraction_score", 0)   for r in score_rows]
    all_burnout      = [r.get("burnout_probability", 0) for r in score_rows]

    avg_focus        = _avg(all_focus)
    avg_productivity = _avg(all_productivity)
    avg_distraction  = _avg(all_distraction)
    avg_burnout      = _avg(all_burnout)

    # Best / worst focus hour (only when hourly data exists)
    best_focus_hour  = max(hourly_scores, key=lambda h: h.focus_score).hour if hourly_scores else None
    worst_focus_hour = min(hourly_scores, key=lambda h: h.focus_score).hour if hourly_scores else None

    # ── Domains ───────────────────────────────────────────────────────────────
    domain_rows = get_domain_stats_for_date(date)
    top_domains = [
        DomainStat(
            domain=r["domain"],
            category=r.get("category") or "uncategorized",
            total_seconds=r.get("total_seconds", 0),
            visit_count=r.get("visit_count", 0),
        )
        for r in domain_rows[:5]
    ]

    # ── Category breakdown ────────────────────────────────────────────────────
    category_breakdown: dict[str, int] = defaultdict(int)
    total_tracked_seconds = 0
    for r in domain_rows:
        cat  = r.get("category") or "uncategorized"
        secs = r.get("total_seconds", 0)
        category_breakdown[cat] += secs
        total_tracked_seconds   += secs

    return DailyReportResponse(
        date=date,
        avg_focus=avg_focus,
        avg_productivity=avg_productivity,
        avg_distraction=avg_distraction,
        avg_burnout=avg_burnout,
        hourly_scores=hourly_scores,
        best_focus_hour=best_focus_hour,
        worst_focus_hour=worst_focus_hour,
        top_domains=top_domains,
        category_breakdown=dict(category_breakdown),
        total_tracked_seconds=total_tracked_seconds,
        snapshot_count=len(score_rows),
    )


# ─── GET /api/reports/weekly ──────────────────────────────────────────────────

@router.get("/weekly", response_model=WeeklyReportResponse)
async def get_weekly_report(
    start: str = Query(default=None, description="YYYY-MM-DD start date; defaults to 7 days ago")
) -> WeeklyReportResponse:
    """
    Return 7-day aggregated stats for the weekly report page.
    Includes per-day score averages, category trend, top domains,
    and best/worst day identification.
    """
    if start is None:
        start = _date_plus(_today(), -6)

    try:
        datetime.date.fromisoformat(start)
    except ValueError:
        raise HTTPException(status_code=400, detail="start must be YYYY-MM-DD")

    end = _date_plus(start, 6)

    # ── Per-day scores ────────────────────────────────────────────────────────
    score_rows     = get_scores_for_date_range(start, end)
    score_by_date: dict[str, dict] = {r["date"]: r for r in score_rows}

    # Build a full 7-day list — fill missing days with zeros so the chart
    # always has exactly 7 bars regardless of sparse data
    days: list[DayScore] = []
    for i in range(7):
        d   = _date_plus(start, i)
        row = score_by_date.get(d, {})
        days.append(DayScore(
            date=d,
            avg_focus=round(row.get("avg_focus") or 0, 2),
            avg_productivity=round(row.get("avg_productivity") or 0, 2),
            avg_distraction=round(row.get("avg_distraction") or 0, 2),
            avg_burnout=round(row.get("avg_burnout") or 0, 2),
            total_tab_switches=row.get("total_tab_switches") or 0,
            snapshot_count=row.get("snapshot_count") or 0,
        ))

    active_days = [d for d in days if d.snapshot_count > 0]
    best_day  = max(active_days, key=lambda d: d.avg_focus).date if active_days else None
    worst_day = min(active_days, key=lambda d: d.avg_focus).date if active_days else None

    # ── Weekly averages ───────────────────────────────────────────────────────
    avg_focus        = _avg([d.avg_focus        for d in active_days])
    avg_productivity = _avg([d.avg_productivity for d in active_days])
    avg_distraction  = _avg([d.avg_distraction  for d in active_days])
    avg_burnout      = _avg([d.avg_burnout       for d in active_days])

    # ── Domain totals (whole week) ────────────────────────────────────────────
    domain_rows = get_domain_stats_for_range(start, end)
    top_domains = [
        DomainStat(
            domain=r["domain"],
            category=r.get("category") or "uncategorized",
            total_seconds=r.get("total_seconds", 0),
            visit_count=r.get("visit_count", 0),
        )
        for r in domain_rows[:10]
    ]

    # ── Category trend (per-day breakdown) ───────────────────────────────────
    # { "YYYY-MM-DD": { "work": 3600, "social": 900, ... }, ... }
    category_trend: dict[str, dict[str, int]] = {}
    for i in range(7):
        d           = _date_plus(start, i)
        day_domains = get_domain_stats_for_date(d)
        day_cats: dict[str, int] = defaultdict(int)
        for row in day_domains:
            cat  = row.get("category") or "uncategorized"
            secs = row.get("total_seconds", 0)
            day_cats[cat] += secs
        category_trend[d] = dict(day_cats)

    return WeeklyReportResponse(
        week_start=start,
        week_end=end,
        days=days,
        best_day=best_day,
        worst_day=worst_day,
        avg_focus=avg_focus,
        avg_productivity=avg_productivity,
        avg_distraction=avg_distraction,
        avg_burnout=avg_burnout,
        top_domains=top_domains,
        category_trend=category_trend,
    )


# ─── POST /api/reports/generate-insight ──────────────────────────────────────

@router.post("/generate-insight")
async def generate_report_insight(body: InsightRequest) -> dict[str, Any]:
    """
    Accept a pre-assembled stats blob, call Groq, and return the
    structured narrative/recommendation object.

    body.mode  "daily"  → calls generate_daily_insight  → DailyInsightResponse
    body.mode  "weekly" → calls generate_weekly_insight → WeeklyInsightResponse
    """
    if body.mode == "daily":
        result = await generate_daily_insight(body.stats)
        return DailyInsightResponse(**result).model_dump()

    elif body.mode == "weekly":
        result = await generate_weekly_insight(body.stats)
        return WeeklyInsightResponse(**result).model_dump()

    else:
        raise HTTPException(
            status_code=400,
            detail=f"mode must be 'daily' or 'weekly', got '{body.mode}'"
        )
    
@router.get("/analytics/current")
async def get_current_analytics():
    """Live session data — called every 10s by the popup dashboard"""
    try:
        # Get latest scores from storage
        scores = db.get_score_history(hours=1)
        latest = scores[-1] if scores else {}

        # Get today's top domains
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        domains = db.get_domain_stats_for_range(today, today)

        # Category totals
        categories = {}
        for d in domains:
            cat = d.get("category", "uncategorized")
            categories[cat] = categories.get(cat, 0) + d.get("total_seconds", 0)

        # Generate a quick insight
        focus = latest.get("focus_score", 0)
        if focus >= 75:
            insight = "Strong focus detected. You're in a productive flow state."
        elif focus >= 50:
            insight = "Moderate focus. Consider reducing tab switching."
        elif focus > 0:
            insight = "Low focus detected. A short break may help reset."
        else:
            insight = "Analyzing your browsing patterns..."

        return {
            "focus_score":        latest.get("focus_score", 0),
            "productivity_score": latest.get("productivity_score", 0),
            "distraction_score":  latest.get("distraction_score", 0),
            "burnout_risk":       latest.get("burnout_probability", 0),
            "session_minutes":    latest.get("session_duration_min", 0),
            "tab_switches":       latest.get("tab_switch_count", 0),
            "current_domain":     domains[0].get("domain", "–") if domains else "–",
            "current_category":   domains[0].get("category", "–") if domains else "–",
            "top_domains":        [{"domain": d["domain"], "time_seconds": d["total_seconds"], "category": d["category"]} for d in domains[:5]],
            "categories":         categories,
            "insight":            insight
        }
    except Exception as e:
        return {
            "focus_score": 0, "productivity_score": 0, "distraction_score": 0,
            "burnout_risk": 0, "session_minutes": 0, "tab_switches": 0,
            "current_domain": "–", "current_category": "–",
            "top_domains": [], "categories": {}, "insight": "Backend initializing..."
        }