"""
Report Service - Orchestrates the analysis pipeline.

This is where it all comes together:
1. Load keystrokes from DB
2. Aggregate stats
3. Run detectors
4. Calculate scores
5. Generate insights
6. Save report

PURE ORCHESTRATION. NO BUSINESS LOGIC HERE.
"""
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session as DBSession

from db.session_repository import SessionRepository
from db.report_repository import ReportRepository
from models.report import SessionReport

# Analysis engine imports
from analysis.aggregator import StatsAggregator, KeystrokeData
from analysis.detectors import (
    TensionDetector,
    FatigueDetector,
    PanicDetector,
    WeakFingersDetector,
    BadTransitionsDetector
)
from analysis.scorers import Scorer
from analysis.insights import InsightGenerator


class ReportService:
    """Service for generating and retrieving session reports."""
    
    def __init__(self, db: DBSession):
        self.db = db
        self.session_repo = SessionRepository(db)
        self.report_repo = ReportRepository(db)
    
    def generate_report(self, session_id: int) -> SessionReport:
        """
        Generate a complete analysis report for a session.
        
        This is THE PIPELINE:
        Raw keystrokes → Stats → Detectors → Scorers → Insights → Report
        """
        # Step 1: Load session and keystrokes
        session = self.session_repo.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        if not session.is_ended:
            raise ValueError(f"Session {session_id} is still in progress")
        
        keystroke_models = self.session_repo.get_session_keystrokes(session_id)
        
        if not keystroke_models:
            raise ValueError(f"No keystrokes found for session {session_id}")
        
        # Step 2: Convert to analysis format
        keystrokes = [
            KeystrokeData(
                timestamp_ms=ks.timestamp.timestamp() * 1000,
                expected_key=ks.expected_key,
                actual_key=ks.actual_key,
                correct=ks.correct,
                is_backspace=ks.is_backspace,
                delta_time_ms=ks.delta_time_ms,
                position=ks.position_in_sequence
            )
            for ks in keystroke_models
        ]
        
        # Step 3: AGGREGATION
        stats = StatsAggregator.aggregate(keystrokes)
        
        # Step 4: DETECTION
        tension_events = TensionDetector.detect(stats)
        fatigue_data = FatigueDetector.detect(stats)
        panic_data = PanicDetector.detect(stats)
        weak_fingers = WeakFingersDetector.detect(stats)
        bad_transitions = BadTransitionsDetector.detect(stats, top_n=10)
        
        # Step 5: SCORING
        scores = Scorer.score_session(stats, tension_events, fatigue_data)
        
        # Step 6: INSIGHTS
        insights = InsightGenerator.generate(
            stats=stats,
            scores=scores,
            tension_events=tension_events,
            fatigue_data=fatigue_data,
            panic_data=panic_data,
            weak_fingers=weak_fingers,
            bad_transitions=bad_transitions
        )
        
        # Step 7: SAVE REPORT
        report = self.report_repo.create_report(
            session_id=session_id,
            total_keystrokes=stats.basic.total_keystrokes,
            correct_keystrokes=stats.basic.correct_keystrokes,
            accuracy=stats.basic.accuracy,
            error_rate=stats.basic.error_rate,
            backspace_rate=stats.basic.backspace_rate,
            mean_delta_ms=stats.timing.mean_delta_ms,
            median_delta_ms=stats.timing.median_delta_ms,
            std_delta_ms=stats.timing.std_delta_ms,
            calmness_score=scores.calmness,
            rhythm_score=scores.rhythm,
            fatigue_score=scores.fatigue,
            tension_events_json=[
                {
                    'start_minute': e.start_minute,
                    'end_minute': e.end_minute,
                    'severity': e.severity
                }
                for e in tension_events
            ] if tension_events else None,
            fatigue_data_json={
                'detected': fatigue_data.detected,
                'onset_minute': fatigue_data.onset_minute,
                'severity': fatigue_data.severity,
                'error_rate_growth': fatigue_data.error_rate_growth
            } if fatigue_data.detected else None,
            panic_data_json={
                'detected': panic_data.detected,
                'trigger': panic_data.trigger,
                'severity': panic_data.severity
            } if panic_data.detected else None,
            weak_fingers_json=[
                {
                    'finger': f.finger,
                    'accuracy': f.accuracy,
                    'avg_delta_ms': f.avg_delta_ms,
                    'keystroke_count': f.keystroke_count
                }
                for f in weak_fingers
            ] if weak_fingers else None,
            bad_transitions_json=[
                {
                    'from_key': t.from_key,
                    'to_key': t.to_key,
                    'avg_delta_ms': t.avg_delta_ms,
                    'error_rate': t.error_rate,
                    'count': t.count
                }
                for t in bad_transitions
            ] if bad_transitions else None,
            insights_json=insights,
            time_series_json=[
                {
                    'minute': w.window_number,
                    'accuracy': w.accuracy,
                    'avg_delta_ms': w.avg_delta_ms,
                    'error_count': w.error_keystrokes
                }
                for w in stats.time_windows
            ] if stats.time_windows else None
        )
        
        return report
    
    def get_report(self, session_id: int) -> Optional[SessionReport]:
        """Get an existing report for a session."""
        return self.report_repo.get_report_by_session(session_id)
    
    def report_exists(self, session_id: int) -> bool:
        """Check if a report exists."""
        return self.report_repo.report_exists(session_id)