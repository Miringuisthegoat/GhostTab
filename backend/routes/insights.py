"""
GhostTab Insights Route
Rule-based behavioral insight engine — generates human-readable intelligence
"""

from fastapi import APIRouter
import database as db
from analytics import compute_analytics

router = APIRouter()

INSIGHTS_RULES = [
    # Rule: (condition_fn, insight_text, severity, category, confidence)
    (
        lambda s, d: s.get("avg_focus", 50) < 40,
        "Sustained low focus detected across your recent sessions. Consider restructuring your workflow with Pomodoro intervals.",
        "warning", "focus", 0.82
    ),
    (
        lambda s, d: s.get("avg_focus", 50) >= 80,
        "Exceptional focus maintained. Your cognitive sessions are in peak performance territory.",
        "info", "focus", 0.90
    ),
    (
        lambda s, d: s.get("avg_distraction", 0) > 60,
        "High distraction ratio detected. Your most visited distraction sources should be blocked during work hours.",
        "danger", "distraction", 0.87
    ),
    (
        lambda s, d: any(x["category"] == "social_media" for x in d[:3]),
        "Social media platforms dominate your top visited sites. This pattern is correlated with reduced deep work output.",
        "warning", "distraction", 0.78
    ),
    (
        lambda s, d: s.get("avg_burnout", 0) >= 65,
        "Elevated burnout probability in recent sessions. Your session lengths and late activity patterns suggest cognitive fatigue accumulation.",
        "danger", "burnout", 0.85
    ),
    (
        lambda s, d: s.get("avg_productivity", 50) >= 70 and s.get("avg_distraction", 0) < 30,
        "Outstanding productivity ratio. You are effectively channeling browsing time toward high-value domains.",
        "info", "pattern", 0.88
    ),
    (
        lambda s, d: any(x["category"] in ("productive", "educational") for x in d[:2]),
        "Productive and educational domains lead your usage. This behavioral profile is associated with accelerated skill development.",
        "info", "pattern", 0.75
    ),
    (
        lambda s, d: s.get("avg_tab_switches", 0) > 8,
        "High tab-switching frequency detected. Cognitive switching costs are reducing your effective focus time by an estimated 20-40%.",
        "warning", "focus", 0.80
    ),
]


@router.get("/insights")
async def get_insights(days: int = 7, limit: int = 3):
    """
    Generate behavioral insights based on recent browsing patterns.
    Returns the most relevant insights sorted by confidence.
    """
    from datetime import datetime, timedelta, timezone
    today = datetime.now(timezone.utc)
    start = (today - timedelta(days=days)).strftime("%Y-%m-%d")
    end   = today.strftime("%Y-%m-%d")

    domain_stats  = db.get_domain_stats_for_range(start, end)
    score_history = db.get_score_history(hours=days * 24)
    analytics     = compute_analytics(domain_stats, score_history, days)

    avg_scores = analytics.get("averageScores", {})
    top_domains = analytics.get("topDomains", [])

    fired = []
    for condition, text, severity, category, confidence in INSIGHTS_RULES:
        try:
            if condition(avg_scores, top_domains):
                fired.append({
                    "insight":    text,
                    "severity":   severity,
                    "category":   category,
                    "confidence": confidence
                })
        except Exception:
            continue

    # Sort by confidence descending, return top N
    fired.sort(key=lambda x: x["confidence"], reverse=True)

    if not fired:
        fired = [{
            "insight": "Insufficient data for behavioral analysis. Continue browsing to unlock insights.",
            "severity": "info",
            "category": "pattern",
            "confidence": 1.0
        }]

    return {
        "days":     days,
        "count":    len(fired[:limit]),
        "insights": fired[:limit]
    }
