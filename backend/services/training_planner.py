"""
Training Planner Service - Adaptive training plan generator.

This is the "wisdom" of Hot Lava.
It looks at recent performance and decides:
- Session length
- Key set
- Difficulty
- Focus areas

Rules-based AI, not ML. Deterministic and explainable.
"""
from typing import Optional
from sqlalchemy.orm import Session as DBSession

from db.report_repository import ReportRepository
from schemas.training import TrainingPlanResponse


# Home row keys (baseline)
HOME_ROW = list("asdfghjkl;")

# Progressive key sets
KEY_SETS = {
    'home_row': list("asdfghjkl;"),
    'home_row_extended': list("asdfghjkl;qwertyuiop"),
    'letters': list("abcdefghijklmnopqrstuvwxyz"),
    'letters_numbers': list("abcdefghijklmnopqrstuvwxyz0123456789"),
    'symbols_basic': list("abcdefghijklmnopqrstuvwxyz0123456789.,;'"),
    'symbols_full': list("abcdefghijklmnopqrstuvwxyz0123456789.,;'\"!?-_()[]{}"),
}


class TrainingPlannerService:
    """
    Generates adaptive training plans based on recent performance.
    
    Philosophy:
    - Protect users from overtraining
    - Progress gradually
    - Focus on weak areas
    - Optimize for long-term learning, not short-term ego
    """
    
    def __init__(self, db: DBSession):
        self.db = db
        self.report_repo = ReportRepository(db)
    
    def generate_plan(
        self,
        user_id: Optional[int] = None,
        history_limit: int = 5
    ) -> TrainingPlanResponse:
        """
        Generate next training plan based on recent history.
        
        Args:
            user_id: Optional user ID
            history_limit: How many recent reports to analyze
        
        Returns:
            Training plan with configuration and reasoning
        """
        # Get recent reports
        reports = self.report_repo.get_recent_reports(user_id, limit=history_limit)
        
        if not reports:
            return self._first_session_plan()
        
        # Analyze recent performance
        avg_accuracy = sum(r.accuracy for r in reports) / len(reports)
        avg_calmness = sum(r.calmness_score for r in reports) / len(reports)
        avg_fatigue = sum(r.fatigue_score for r in reports) / len(reports)
        
        latest_report = reports[0]
        
        # Decision tree for next plan
        reasoning = []
        
        # RULE 1: Fatigue management
        session_length = self._decide_session_length(reports, reasoning)
        
        # RULE 2: Key set progression
        key_set = self._decide_key_set(reports, avg_accuracy, reasoning)
        
        # RULE 3: Slow mode
        slow_mode = self._decide_slow_mode(avg_accuracy, avg_calmness, reasoning)
        
        # RULE 4: Focus area
        focus_type, focus_targets = self._decide_focus(latest_report, reasoning)
        
        # RULE 5: Difficulty
        difficulty = self._decide_difficulty(avg_accuracy, len(key_set))
        
        return TrainingPlanResponse(
            session_length_minutes=session_length,
            key_set=key_set,
            slow_mode_enabled=slow_mode,
            focus_type=focus_type,
            focus_targets=focus_targets,
            reasoning=reasoning,
            difficulty_level=difficulty
        )
    
    def _first_session_plan(self) -> TrainingPlanResponse:
        """Plan for users with no history."""
        return TrainingPlanResponse(
            session_length_minutes=5,
            key_set=KEY_SETS['home_row'],
            slow_mode_enabled=False,
            difficulty_level="easy",
            reasoning=[
                "Starting with home row keys to establish baseline",
                "Short 5-minute session to avoid early fatigue",
                "Focus on accuracy over speed"
            ]
        )
    
    def _decide_session_length(
        self,
        reports: list,
        reasoning: list[str]
    ) -> int:
        """Decide optimal session length based on fatigue patterns."""
        if len(reports) < 2:
            return 8  # Default
        
        # Check for fatigue in recent sessions
        fatigue_count = sum(
            1 for r in reports
            if r.fatigue_data_json and r.fatigue_data_json.get('detected')
        )
        
        if fatigue_count >= len(reports) * 0.5:
            # Frequent fatigue
            avg_onset = []
            for r in reports:
                if r.fatigue_data_json and r.fatigue_data_json.get('onset_minute'):
                    avg_onset.append(r.fatigue_data_json['onset_minute'])
            
            if avg_onset:
                target_length = max(5, int(sum(avg_onset) / len(avg_onset) * 0.8))
                reasoning.append(
                    f"Fatigue detected in recent sessions. "
                    f"Reducing session length to {target_length} minutes."
                )
                return target_length
        
        # Check latest fatigue score
        latest_fatigue = reports[0].fatigue_score
        if latest_fatigue < 70:
            reasoning.append("Recent session showed fatigue. Keeping session moderate length.")
            return 8
        elif latest_fatigue >= 90:
            reasoning.append("You're maintaining energy well. Can sustain longer sessions.")
            return 12
        
        return 10  # Default
    
    def _decide_key_set(
        self,
        reports: list,
        avg_accuracy: float,
        reasoning: list[str]
    ) -> list[str]:
        """Decide which keys to include based on mastery."""
        latest_report = reports[0]
        
        # Get current session's config to know what was practiced
        # (In real implementation, we'd look at session.config_json)
        
        # Simple progression rules:
        if avg_accuracy < 0.94:
            reasoning.append(
                f"Accuracy at {avg_accuracy*100:.0f}%. "
                "Sticking with home row until accuracy improves."
            )
            return KEY_SETS['home_row']
        
        elif avg_accuracy < 0.96:
            reasoning.append("Good progress. Expanding to include top row.")
            return KEY_SETS['home_row_extended']
        
        elif avg_accuracy < 0.97:
            reasoning.append("Solid accuracy. Ready for all letters.")
            return KEY_SETS['letters']
        
        else:
            # Check if ready for symbols
            if latest_report.calmness_score >= 75:
                reasoning.append("Excellent control. Adding numbers and basic symbols.")
                return KEY_SETS['symbols_basic']
            else:
                reasoning.append("High accuracy, but work on staying calm with letters first.")
                return KEY_SETS['letters']
    
    def _decide_slow_mode(
        self,
        avg_accuracy: float,
        avg_calmness: float,
        reasoning: list[str]
    ) -> bool:
        """Decide if slow mode should be enabled."""
        # Slow mode = force minimum delay between keys
        if avg_accuracy < 0.93 or avg_calmness < 60:
            reasoning.append(
                "Enabling slow mode to encourage deliberate practice."
            )
            return True
        
        return False
    
    def _decide_focus(
        self,
        latest_report,
        reasoning: list[str]
    ) -> tuple[Optional[str], Optional[list[str]]]:
        """Decide what to focus on."""
        focus_type = None
        focus_targets = []
        
        # Check for weak fingers
        if latest_report.weak_fingers_json:
            weakest = latest_report.weak_fingers_json[0]
            if weakest['accuracy'] < 0.90:
                focus_type = "finger"
                focus_targets = [weakest['finger']]
                finger_name = weakest['finger'].replace('_', ' ')
                reasoning.append(
                    f"Focusing on {finger_name} finger improvement."
                )
                return focus_type, focus_targets
        
        # Check for bad transitions
        if latest_report.bad_transitions_json:
            worst = latest_report.bad_transitions_json[0]
            if worst['error_rate'] > 0.15:
                focus_type = "transitions"
                focus_targets = [f"{worst['from_key']}{worst['to_key']}"]
                reasoning.append(
                    f"Practicing difficult transition: {worst['from_key']} → {worst['to_key']}"
                )
                return focus_type, focus_targets
        
        # Default: no specific focus
        if latest_report.accuracy >= 0.96:
            focus_type = "accuracy"
            reasoning.append("Maintaining high accuracy across all keys.")
        else:
            focus_type = "rhythm"
            reasoning.append("Building consistent typing rhythm.")
        
        return focus_type, focus_targets
    
    def _decide_difficulty(
        self,
        avg_accuracy: float,
        key_set_size: int
    ) -> str:
        """Determine difficulty level."""
        if avg_accuracy < 0.93 or key_set_size <= 10:
            return "easy"
        elif avg_accuracy < 0.97 or key_set_size <= 26:
            return "medium"
        else:
            return "hard"