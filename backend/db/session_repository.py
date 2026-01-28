"""
Session Repository.
Pure data access layer for Session and KeystrokeEvent models.
No business logic. No analysis. Just CRUD.
"""
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import desc

from models.session import Session, KeystrokeEvent


class SessionRepository:
    """Handles all database operations for sessions and keystrokes."""
    
    def __init__(self, db: DBSession):
        self.db = db
    
    # ============================================
    # SESSION OPERATIONS
    # ============================================
    
    def create_session(
        self,
        user_id: Optional[int] = None,
        config: Optional[dict] = None
    ) -> Session:
        """Create a new session."""
        session = Session(
            user_id=user_id,
            started_at=datetime.utcnow(),
            config_json=config
        )
        self.db.add(session)
        self.db.commit()
        self.db.refresh(session)
        return session
    
    def get_session(self, session_id: int) -> Optional[Session]:
        """Get session by ID."""
        return self.db.query(Session).filter(Session.id == session_id).first()
    
    def end_session(self, session_id: int) -> Optional[Session]:
        """Mark session as ended."""
        session = self.get_session(session_id)
        if session and not session.is_ended:
            session.ended_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(session)
        return session
    
    def get_user_sessions(
        self,
        user_id: int,
        limit: int = 20,
        offset: int = 0
    ) -> list[Session]:
        """Get recent sessions for a user."""
        return (
            self.db.query(Session)
            .filter(Session.user_id == user_id)
            .order_by(desc(Session.started_at))
            .limit(limit)
            .offset(offset)
            .all()
        )
    
    def get_recent_sessions(
        self,
        limit: int = 20,
        offset: int = 0
    ) -> list[Session]:
        """Get recent sessions (for MVP without user auth)."""
        return (
            self.db.query(Session)
            .order_by(desc(Session.started_at))
            .limit(limit)
            .offset(offset)
            .all()
        )
    
    def count_user_sessions(self, user_id: int) -> int:
        """Count total sessions for a user."""
        return self.db.query(Session).filter(Session.user_id == user_id).count()
    
    def count_all_sessions(self) -> int:
        """Count all sessions."""
        return self.db.query(Session).count()
    
    # ============================================
    # KEYSTROKE OPERATIONS
    # ============================================
    
    def add_keystroke(
        self,
        session_id: int,
        timestamp: datetime,
        expected_key: str,
        actual_key: str,
        correct: bool,
        is_backspace: bool,
        delta_time_ms: Optional[float],
        position_in_sequence: int
    ) -> KeystrokeEvent:
        """Add a single keystroke."""
        keystroke = KeystrokeEvent(
            session_id=session_id,
            timestamp=timestamp,
            expected_key=expected_key,
            actual_key=actual_key,
            correct=correct,
            is_backspace=is_backspace,
            delta_time_ms=delta_time_ms,
            position_in_sequence=position_in_sequence
        )
        self.db.add(keystroke)
        self.db.commit()
        self.db.refresh(keystroke)
        return keystroke
    
    def bulk_add_keystrokes(
        self,
        session_id: int,
        keystrokes: list[dict]
    ) -> int:
        """
        Bulk insert keystrokes.
        Returns number of keystrokes added.
        
        Each dict must contain:
        - timestamp
        - expected_key
        - actual_key
        - correct
        - is_backspace
        - delta_time_ms (optional)
        - position_in_sequence
        """
        keystroke_objects = [
            KeystrokeEvent(
                session_id=session_id,
                **ks
            )
            for ks in keystrokes
        ]
        self.db.bulk_save_objects(keystroke_objects)
        self.db.commit()
        return len(keystroke_objects)
    
    def get_session_keystrokes(self, session_id: int) -> list[KeystrokeEvent]:
        """Get all keystrokes for a session, ordered by position."""
        return (
            self.db.query(KeystrokeEvent)
            .filter(KeystrokeEvent.session_id == session_id)
            .order_by(KeystrokeEvent.position_in_sequence)
            .all()
        )
    
    def count_session_keystrokes(self, session_id: int) -> int:
        """Count keystrokes in a session."""
        return (
            self.db.query(KeystrokeEvent)
            .filter(KeystrokeEvent.session_id == session_id)
            .count()
        )