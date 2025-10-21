from fastapi import APIRouter, Depends, Path, status
import structlog

from learnx.api.deps import get_current_user, check_rate_limit
from learnx.domain.schemas import (
    AssessmentSubmitRequest,
    AssessmentSubmitResponse
)
from learnx.domain.models import UserProfile, ProgressUpdate
from learnx.core.container import get_container

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/assessment", tags=["Assessments"])


@router.post(
    "/{user_id}/{node_id}/submit",
    response_model=AssessmentSubmitResponse,
    dependencies=[Depends(check_rate_limit)]
)
async def submit_assessment(
    user_id: int = Path(...),
    node_id: str = Path(...),
    request: AssessmentSubmitRequest = ...,
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Submit assessment answer.
    
    Scores the answer and updates user progress.
    """
    logger.info("submit_assessment", user_id=user_id, item_id=request.item_id)
    
    # Verify ownership
    if user_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot submit for another user"
        )
    
    container = get_container()
    assessment_service = container.get_service("assessment")
    
    result, progress_data = await assessment_service.submit_answer(
        user_id=user_id,
        item_id=request.item_id,
        answer=request.answer,
        time_spent_seconds=request.time_spent_seconds
    )
    
    # Get plan node ID
    item = container.get_repository("assessment").get_by_id(request.item_id)
    
    progress = ProgressUpdate(
        plan_node_id=item.plan_node_id,
        mastery_score=progress_data["mastery_score"],
        time_spent_minutes=0,  # Track separately
        xp_earned=progress_data["xp_earned"]
    )
    
    return AssessmentSubmitResponse(
        ok=True,
        result=result,
        progress=progress
    )
