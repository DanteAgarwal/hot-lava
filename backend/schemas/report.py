"""
Pydantic schemas for Report API.
These are the complete analysis results sent to frontend.
"""
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel, Field


# ============================================
# DETECTOR OUTPUT SCHEMAS
# ============================================

class TensionEvent(BaseModel):
    """A detected period of tension."""
    start_minute: float
    end_minute: float
    severity: float = Field(..., ge=0.0, le=1.0, description="0=mild, 1=severe")


class FatigueData(BaseModel):
    """Fatigue detection results."""
    detected: bool
    onset_minute: Optional[float] = None
    severity: Optional[float] = Field(None, ge=0.0, le=1.0)
    error_rate_growth: Optional[float] = None


class PanicData(BaseModel):
    """Panic/cognitive overload detection."""
    detected: bool
    trigger: Optional[str] = None  # e.g., "new_symbols", "speed_increase"
    severity: Optional[float] = Field(None, ge=0.0, le=1.0)


class WeakFinger(BaseModel):
    """Stats for a weak finger."""
    finger: str  # "left_ring", "right_pinky", etc.
    accuracy: float
    avg_delta_ms: float
    keystroke_count: int


class BadTransition(BaseModel):
    """Stats for a difficult key transition."""
    from_key: str
    to_key: str
    avg_delta_ms: float
    error_rate: float
    count: int


class TimeSeriesPoint(BaseModel):
    """Single data point for time-series charts."""
    minute: int
    accuracy: float
    avg_delta_ms: float
    error_count: int


# ============================================
# COMPLETE REPORT
# ============================================

class SessionReportResponse(BaseModel):
    """Complete session report with all analysis."""
    
    # Meta
    report_id: int
    session_id: int
    created_at: datetime
    
    # Basic stats
    total_keystrokes: int
    correct_keystrokes: int
    accuracy: float = Field(..., ge=0.0, le=1.0)
    error_rate: float
    backspace_rate: float
    
    # Timing
    mean_delta_ms: Optional[float]
    median_delta_ms: Optional[float]
    std_delta_ms: Optional[float]
    
    # Scores (0-100)
    calmness_score: float = Field(..., ge=0.0, le=100.0)
    rhythm_score: float = Field(..., ge=0.0, le=100.0)
    fatigue_score: float = Field(..., ge=0.0, le=100.0)
    
    # Detector findings
    tension_events: list[TensionEvent]
    fatigue_data: Optional[FatigueData]
    panic_data: Optional[PanicData]
    weak_fingers: list[WeakFinger]
    bad_transitions: list[BadTransition]
    
    # Insights (human-readable messages)
    insights: list[str]
    
    # Time-series data for charts
    time_series: Optional[list[TimeSeriesPoint]] = None
    
    class Config:
        from_attributes = True


class ReportNotFoundResponse(BaseModel):
    """Response when report doesn't exist yet."""
    session_id: int
    report_exists: bool = False
    message: str = "Report not yet generated. Session may still be in progress."