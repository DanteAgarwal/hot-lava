"""
SessionReport model.
Stores the complete analysis output for a session.
This is the source of truth for all stats, scores, and insights.
"""
from datetime import datetime
from sqlalchemy import Column, Integer, Float, ForeignKey, DateTime, JSON, Text
from sqlalchemy.orm import relationship
from db.base import Base


class SessionReport(Base):
    __tablename__ = "session_reports"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    
    # ============================================
    # RAW STATISTICS (from Aggregator)
    # ============================================
    total_keystrokes = Column(Integer, nullable=False)
    correct_keystrokes = Column(Integer, nullable=False)
    accuracy = Column(Float, nullable=False)  # 0.0 to 1.0
    error_rate = Column(Float, nullable=False)
    backspace_rate = Column(Float, nullable=False)
    
    # Timing stats (milliseconds)
    mean_delta_ms = Column(Float, nullable=True)
    median_delta_ms = Column(Float, nullable=True)
    std_delta_ms = Column(Float, nullable=True)
    
    # ============================================
    # SCORES (from Scorers)
    # ============================================
    calmness_score = Column(Float, nullable=False)  # 0-100
    rhythm_score = Column(Float, nullable=False)    # 0-100
    fatigue_score = Column(Float, nullable=False)   # 0-100
    
    # ============================================
    # DETECTOR FINDINGS (JSON)
    # ============================================
    # Tension: [{"start_minute": 3.2, "end_minute": 4.1, "severity": 0.7}, ...]
    tension_events_json = Column(JSON, nullable=True)
    
    # Fatigue: {"onset_minute": 8.5, "severity": 0.6, "error_rate_growth": 0.15}
    fatigue_data_json = Column(JSON, nullable=True)
    
    # Panic: {"detected": true, "trigger": "new_symbols", "severity": 0.8}
    panic_data_json = Column(JSON, nullable=True)
    
    # Weak fingers: [{"finger": "left_ring", "accuracy": 0.89, "avg_delta_ms": 245}, ...]
    weak_fingers_json = Column(JSON, nullable=True)
    
    # Bad transitions: [{"from": "a", "to": "s", "avg_delta_ms": 320, "error_rate": 0.12}, ...]
    bad_transitions_json = Column(JSON, nullable=True)
    
    # ============================================
    # INSIGHTS (Human-readable messages)
    # ============================================
    # ["You started rushing after minute 6.", "Left ring finger is your weakest today.", ...]
    insights_json = Column(JSON, nullable=False)
    
    # ============================================
    # TIME-SERIES DATA (for frontend charts)
    # ============================================
    # [{"minute": 1, "accuracy": 0.97, "avg_delta_ms": 180}, ...]
    time_series_json = Column(JSON, nullable=True)
    
    # Relationship
    session = relationship("Session", back_populates="report")