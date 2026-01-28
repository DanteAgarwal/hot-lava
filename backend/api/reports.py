"""
Report API endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session as DBSession

from db.base import get_db
from services.report_service import ReportService
from schemas.report import (
    SessionReportResponse,
    ReportNotFoundResponse,
    TensionEvent,
    FatigueData,
    PanicData,
    WeakFinger,
    BadTransition,
    TimeSeriesPoint
)

router = APIRouter(prefix="/sessions", tags=["reports"])


@router.get("/{session_id}/report", response_model=SessionReportResponse)
def get_session_report(
    session_id: int,
    db: DBSession = Depends(get_db)
):
    """
    Get the complete analysis report for a session.
    
    This is what the frontend displays to the user.
    """
    service = ReportService(db)
    
    report = service.get_report(session_id)
    
    if not report:
        raise HTTPException(
            status_code=404,
            detail=f"No report found for session {session_id}. Session may still be in progress."
        )
    
    # Convert JSON fields to typed objects
    tension_events = [
        TensionEvent(**e)
        for e in (report.tension_events_json or [])
    ]
    
    fatigue_data = FatigueData(**report.fatigue_data_json) if report.fatigue_data_json else None
    panic_data = PanicData(**report.panic_data_json) if report.panic_data_json else None
    
    weak_fingers = [
        WeakFinger(**f)
        for f in (report.weak_fingers_json or [])
    ]
    
    bad_transitions = [
        BadTransition(**t)
        for t in (report.bad_transitions_json or [])
    ]
    
    time_series = [
        TimeSeriesPoint(**p)
        for p in (report.time_series_json or [])
    ] if report.time_series_json else None
    
    return SessionReportResponse(
        report_id=report.id,
        session_id=report.session_id,
        created_at=report.created_at,
        total_keystrokes=report.total_keystrokes,
        correct_keystrokes=report.correct_keystrokes,
        accuracy=report.accuracy,
        error_rate=report.error_rate,
        backspace_rate=report.backspace_rate,
        mean_delta_ms=report.mean_delta_ms,
        median_delta_ms=report.median_delta_ms,
        std_delta_ms=report.std_delta_ms,
        calmness_score=report.calmness_score,
        rhythm_score=report.rhythm_score,
        fatigue_score=report.fatigue_score,
        tension_events=tension_events,
        fatigue_data=fatigue_data,
        panic_data=panic_data,
        weak_fingers=weak_fingers,
        bad_transitions=bad_transitions,
        insights=report.insights_json,
        time_series=time_series
    )