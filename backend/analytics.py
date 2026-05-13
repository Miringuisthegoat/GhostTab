"""
GhostTab Analytics Engine
Transforms raw domain stats and score history into structured analytics
"""

from collections import defaultdict
import statistics


CATEGORY_COLORS = {
    "productive":    "#00ff88",
    "educational":   "#00d4ff",
    "social_media":  "#ff6b35",
    "entertainment": "#ff3366",
    "distracting":   "#ffcc00",
    "news":          "#aa88ff",
    "uncategorized": "#555566",
}


def compute_analytics(domain_stats: list[dict], score_history: list[dict], days: int) -> dict:
    """
    Core analytics aggregation.
    
    Args:
        domain_stats:  List of {domain, category, total_seconds, visit_count}
        score_history: List of scored session snapshots
        days:          Report period in days
    
    Returns:
        Structured analytics dictionary
    """

    # ── Category breakdown ────────────────────────────────────────────────────
    category_totals = defaultdict(int)
    total_time      = 0

    for row in domain_stats:
        cat = row.get("category", "uncategorized")
        sec = row.get("total_seconds", 0)
        category_totals[cat] += sec
        total_time += sec

    category_breakdown = {
        cat: {
            "seconds":    sec,
            "minutes":    round(sec / 60, 1),
            "percentage": round((sec / max(total_time, 1)) * 100, 1),
            "color":      CATEGORY_COLORS.get(cat, "#555566")
        }
        for cat, sec in sorted(category_totals.items(), key=lambda x: -x[1])
    }

    # ── Average scores ────────────────────────────────────────────────────────
    avg_scores = {}
    if score_history:
        avg_scores = {
            "avg_focus":         round(statistics.mean(r["focus_score"]        for r in score_history), 1),
            "avg_productivity":  round(statistics.mean(r["productivity_score"] for r in score_history), 1),
            "avg_distraction":   round(statistics.mean(r["distraction_score"]  for r in score_history), 1),
            "avg_burnout":       round(statistics.mean(r["burnout_probability"] for r in score_history), 1),
            "avg_tab_switches":  round(statistics.mean(r["tab_switch_count"]   for r in score_history), 1),
            "peak_focus":        max(r["focus_score"] for r in score_history),
            "min_focus":         min(r["focus_score"] for r in score_history),
        }
    else:
        avg_scores = {
            "avg_focus": 0, "avg_productivity": 0, "avg_distraction": 0,
            "avg_burnout": 0, "avg_tab_switches": 0, "peak_focus": 0, "min_focus": 0
        }

    # ── Score trend (downsample to max 50 points) ─────────────────────────────
    history_trimmed = score_history
    if len(score_history) > 50:
        step = len(score_history) // 50
        history_trimmed = score_history[::step]

    score_trend = [
        {
            "t":           r["timestamp"],
            "focus":       r["focus_score"],
            "productivity":r["productivity_score"],
            "distraction": r["distraction_score"],
        }
        for r in history_trimmed
    ]

    return {
        "period":             f"{days}d",
        "totalTimeSeconds":   total_time,
        "totalTimeMinutes":   round(total_time / 60, 1),
        "topDomains":         domain_stats[:15],
        "categoryBreakdown":  category_breakdown,
        "averageScores":      avg_scores,
        "scoreHistory":       score_trend,
        "dataPoints":         len(score_history),
    }
