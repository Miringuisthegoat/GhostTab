"""
GhostTab Sync Route
Receives browsing telemetry payload from the Chrome extension
"""

from fastapi import APIRouter, BackgroundTasks
from datetime import datetime, timezone

from models import SyncPayload
import database as db

router = APIRouter()


def _process_payload(payload: SyncPayload):
    """
    Background task: persist activity log + scores to SQLite.
    Runs off the request-response cycle to keep latency low.
    """
    session_key  = str(payload.sessionStart)
    today        = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # 1. Persist individual session entries
    for entry in payload.activityLog:
        try:
            db.insert_session(
                session_key = session_key,
                domain      = entry.domain,
                url         = entry.url,
                category    = entry.category,
                start_time  = entry.startTime,
                end_time    = entry.endTime or (entry.startTime + entry.duration * 1000),
                duration_sec= entry.duration
            )
        except Exception:
            pass   # Duplicate entries — ignore

    # 2. Upsert domain-level daily stats
    for site in payload.topDomains:
        try:
            db.upsert_domain_stats(
                date     = today,
                domain   = site.domain,
                category = site.category,
                seconds  = site.duration,
                visits   = site.visits
            )
        except Exception:
            pass

    # 3. Save scored snapshot
    try:
        db.insert_score_snapshot(
            session_key = session_key,
            timestamp   = payload.timestamp,
            scores      = payload.scores.model_dump(by_alias=False)
        )
    except Exception:
        pass


@router.post("/sync")
async def sync(payload: SyncPayload, background: BackgroundTasks):
    """
    Endpoint called every 30s by the extension service worker.
    Immediately returns 202 and processes data in the background.
    """
    background.add_task(_process_payload, payload)

    return {
        "status": "accepted",
        "timestamp": payload.timestamp,
        "sessions_received": len(payload.activityLog)
    }
