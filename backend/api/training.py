"""
Training Planner API endpoint.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session as DBSession

from app.db.base import get_db
from app.services.training_planner import TrainingPlannerService
from app.schemas.training import TrainingPlanRequest, TrainingPlanResponse

router = APIRouter(prefix="/training", tags=["training"])


@router.get("/next-plan", response_model=TrainingPlanResponse)
def get_next_training_plan(
    user_id: int = None,
    db: DBSession = Depends(get_db)
):
    """
    Get adaptive training plan for next session.
    
    This endpoint analyzes recent performance and returns:
    - Session length
    - Key set to practice
    - Focus areas
    - Difficulty adjustments
    - Reasoning for the plan
    
    The frontend uses this to configure the next typing session.
    """
    service = TrainingPlannerService(db)
    
    return service.generate_plan(user_id=user_id)