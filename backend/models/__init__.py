"""
GhostTab Request/Response Models
Pydantic schemas for API validation and serialization
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class ActivityEntry(BaseModel):
    """Single browsing session entry sent from extension"""
    url:        str
    domain:     str
    category:   str = "uncategorized"
    startTime:  int   # epoch ms
    endTime:    Optional[int] = None
    duration:   int   # seconds
    tabId:      Optional[int] = None


class ScorePayload(BaseModel):
    """Computed scores from the extension's intelligence engine"""
    focusScore:         float = Field(ge=0, le=100)
    productivityScore:  float = Field(ge=0, le=100)
    distractionScore:   float = Field(ge=0, le=100)
    burnoutProbability: float = Field(ge=0, le=100)
    tabSwitchCount:     int   = 0
    totalTrackedSeconds: int  = 0
    sessionDurationMin:  float = 0
    categoryTotals:      dict  = {}


class DomainSummary(BaseModel):
    """Aggregated domain usage"""
    domain:   str
    category: str
    duration: int    # seconds
    visits:   int


class SyncPayload(BaseModel):
    """Full sync payload sent from extension to backend"""
    timestamp:    int                       # epoch ms
    scores:       ScorePayload
    topDomains:   list[DomainSummary] = []
    activityLog:  list[ActivityEntry] = []
    sessionStart: int                       # epoch ms


class AnalyticsResponse(BaseModel):
    """Analytics summary response"""
    period:           str
    totalTimeSeconds: int
    topDomains:       list[dict]
    categoryBreakdown: dict
    averageScores:    dict
    scoreHistory:     list[dict]


class InsightResponse(BaseModel):
    """AI behavioral insight"""
    insight:    str
    severity:   str   # info | warning | danger
    category:   str   # focus | distraction | burnout | pattern
    confidence: float = Field(ge=0.0, le=1.0)
