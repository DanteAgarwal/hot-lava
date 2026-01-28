"""
Session Service - Manages session lifecycle.

Responsibilities:
- Starting sessions
- Recording keystrokes
- Ending sessions
- Fetching session history
"""
from typing import Optional
from datetime import datetime
from sqlalchemy.orm import Session as DBSession

from db.session_repository import SessionRepository
from models.session import Session
from schemas.session import KeystrokeEventCreate


class SessionService:
    """Service for managing typing sessions."""
    
    def __init__(self, db: DBSession):
        self.db = db
        self.session_repo = SessionRepository(db)
    
    def create_session(
        self,
        user_id: Optional[int] = None,
        config: Optional[dict] = None
    ) -> Session:
        """
        Start a new typing session.
        
        Args:
            user_id: Optional user ID
            config: Training configuration (key_set, session_length_mins, etc.)
        
        Returns:
            Created session
        """
        return self.session_repo.create_session(user_id=user_id, config=config)
    
    def add_keystrokes(
        self,
        session_id: int,
        keystrokes: list[KeystrokeEventCreate]
    ) -> int:
        """
        Add keystrokes to a session.
        
        Args:
            session_id: Session ID
            keystrokes: List of keystroke events
        
        Returns:
            Number of keystrokes added
        
        Raises:
            ValueError: If session doesn't exist or is already ended
        """
        session = self.session_repo.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        if session.is_ended:
            raise ValueError(f"Session {session_id} has already ended")
        
        # Convert to dict format for bulk insert
        keystroke_dicts = [
            {
                'timestamp': ks.timestamp,
                'expected_key': ks.expected_key,
                'actual_key': ks.actual_key,
                'correct': ks.correct,
                'is_backspace': ks.is_backspace,
                'delta_time_ms': ks.delta_time_ms,
                'position_in_sequence': ks.position_in_sequence
            }
            for ks in keystrokes
        ]
        
        return self.session_repo.bulk_add_keystrokes(session_id, keystroke_dicts)
    
    def end_session(self, session_id: int) -> Session:
        """
        End a typing session.
        
        Args:
            session_id: Session ID
        
        Returns:
            Updated session
        
        Raises:
            ValueError: If session doesn't exist or is already ended
        """
        session = self.session_repo.get_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        if session.is_ended:
            raise ValueError(f"Session {session_id} has already ended")
        
        return self.session_repo.end_session(session_id)
    
    def get_session(self, session_id: int) -> Optional[Session]:
        """Get a session by ID."""
        return self.session_repo.get_session(session_id)
    
    def get_keystroke_count(self, session_id: int) -> int:
        """Get total keystroke count for a session."""
        return self.session_repo.count_session_keystrokes(session_id)
    
    def get_recent_sessions(
        self,
        user_id: Optional[int] = None,
        limit: int = 20,
        offset: int = 0
    ) -> list[Session]:
        """
        Get recent sessions.
        
        Args:
            user_id: Optional user ID to filter by
            limit: Maximum number of sessions
            offset: Pagination offset
        
        Returns:
            List of sessions
        """
        if user_id is not None:
            return self.session_repo.get_user_sessions(user_id, limit, offset)
        else:
            return self.session_repo.get_recent_sessions(limit, offset)
    
    def count_sessions(self, user_id: Optional[int] = None) -> int:
        """Count total sessions."""
        if user_id is not None:
            return self.session_repo.count_user_sessions(user_id)
        else:
            return self.session_repo.count_all_sessions()