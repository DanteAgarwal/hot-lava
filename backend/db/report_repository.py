"""
Report Repository.
Pure data access layer for SessionReport model.
"""
from typing import Optional
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import desc

from models.report import SessionReport


class ReportRepository:
    """Handles all database operations for session reports."""
    
    def __init__(self, db: DBSession):
        self.db = db
    
    def create_report(
        self,
        session_id: int,
        total_keystrokes: int,
        correct_keystrokes: int,
        accuracy: float,
        error_rate: float,
        backspace_rate: float,
        mean_delta_ms: Optional[float],
        median_delta_ms: Optional[float],
        std_delta_ms: Optional[float],
        calmness_score: float,
        rhythm_score: float,
        fatigue_score: float,
        tension_events_json: Optional[list],
        fatigue_data_json: Optional[dict],
        panic_data_json: Optional[dict],
        weak_fingers_json: Optional[list],
        bad_transitions_json: Optional[list],
        insights_json: list[str],
        time_series_json: Optional[list]
    ) -> SessionReport:
        """Create a new report."""
        report = SessionReport(
            session_id=session_id,
            total_keystrokes=total_keystrokes,
            correct_keystrokes=correct_keystrokes,
            accuracy=accuracy,
            error_rate=error_rate,
            backspace_rate=backspace_rate,
            mean_delta_ms=mean_delta_ms,
            median_delta_ms=median_delta_ms,
            std_delta_ms=std_delta_ms,
            calmness_score=calmness_score,
            rhythm_score=rhythm_score,
            fatigue_score=fatigue_score,
            tension_events_json=tension_events_json,
            fatigue_data_json=fatigue_data_json,
            panic_data_json=panic_data_json,
            weak_fingers_json=weak_fingers_json,
            bad_transitions_json=bad_transitions_json,
            insights_json=insights_json,
            time_series_json=time_series_json
        )
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        return report
    
    def get_report_by_session(self, session_id: int) -> Optional[SessionReport]:
        """Get report for a session."""
        return (
            self.db.query(SessionReport)
            .filter(SessionReport.session_id == session_id)
            .first()
        )
    
    def get_report(self, report_id: int) -> Optional[SessionReport]:
        """Get report by ID."""
        return self.db.query(SessionReport).filter(SessionReport.id == report_id).first()
    
    def get_recent_reports(
        self,
        user_id: Optional[int] = None,
        limit: int = 10
    ) -> list[SessionReport]:
        """
        Get recent reports.
        If user_id provided, filter by user.
        """
        query = self.db.query(SessionReport)
        
        if user_id is not None:
            # Join with sessions to filter by user
            from app.models.session import Session
            query = query.join(Session).filter(Session.user_id == user_id)
        
        return query.order_by(desc(SessionReport.created_at)).limit(limit).all()
    
    def report_exists(self, session_id: int) -> bool:
        """Check if a report exists for a session."""
        return (
            self.db.query(SessionReport.id)
            .filter(SessionReport.session_id == session_id)
            .first()
        ) is not None