"""
Pydantic schemas for Training Planner API.
Defines the adaptive training plan returned to frontend.
"""
from typing import Optional, Any
from pydantic import BaseModel, Field


class TrainingPlanRequest(BaseModel):
    """Request for next training plan."""
    user_id: Optional[int] = None  # Optional for MVP


class TrainingPlanResponse(BaseModel):
    """Adaptive training plan based on recent performance."""
    
    # Session configuration
    session_length_minutes: int = Field(..., ge=1, le=30)
    key_set: list[str] = Field(..., min_length=1)
    slow_mode_enabled: bool = False
    
    # Focus areas
    focus_type: Optional[str] = None  # "finger", "transitions", "accuracy", "rhythm"
    focus_targets: Optional[list[str]] = None  # Specific keys or fingers to focus on
    
    # Reasoning (for display to user)
    reasoning: list[str] = Field(
        default_factory=list,
        description="Human-readable explanations for the plan"
    )
    
    # Difficulty adjustment
    difficulty_level: str = Field(
        default="medium",
        description="easy, medium, hard"
    )
    
    # Additional config
    config: Optional[dict[str, Any]] = Field(
        default=None,
        description="Additional configuration parameters"
    )


class TrainingPlanFallbackResponse(BaseModel):
    """Fallback plan when no history exists."""
    session_length_minutes: int = 5
    key_set: list[str] = Field(default_factory=lambda: list("asdf"))
    slow_mode_enabled: bool = False
    difficulty_level: str = "easy"
    reasoning: list[str] = Field(
        default_factory=lambda: ["Starting with home row keys", "Short session to establish baseline"]
    )