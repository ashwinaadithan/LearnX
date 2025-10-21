from fastapi import APIRouter, Depends, Path, status
from typing import Optional
import structlog

from learnx.api.deps import get_current_user, check_rate_limit
from learnx.domain.schemas import (
    LessonStartRequest,
    LessonStartResponse,
    LessonStatusResponse
)
from learnx.domain.models import UserProfile
from learnx.core.container import get_container

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/lesson", tags=["Lessons"])


@router.post(
    "/{user_id}/{node_id}/start",
    response_model=LessonStartResponse,
    dependencies=[Depends(check_rate_limit)]
)
async def start_lesson(
    user_id: int = Path(...),
    node_id: str = Path(...),
    request: LessonStartRequest = LessonStartRequest(),
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Start a lesson.
    
    Returns existing lesson if published, or queues generation.
    """
    logger.info("start_lesson", user_id=user_id, node_id=node_id)
    
    # Verify ownership
    if user_id != current_user.id:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot access another user's lesson"
        )
    
    container = get_container()
    lesson_service = container.get_service("lesson")
    
    result = await lesson_service.start_lesson(
        user_id=user_id,
        node_id=node_id,
        request_id=request.request_id,
        mode=request.mode
    )
    
    response_data = {
        "ok": True,
        "status": result["status"],
        "state": result.get("state")
    }
    
    if result["status"] in ["published", "generated"]:
        response_data["lesson"] = result.get("lesson")
        # Get assessment items if available
        assessment_repo = container.get_repository("assessment")
        node = container.get_repository("plan").get_node_by_id(node_id)
        if node:
            items = assessment_repo.get_user_items(user_id, node.id)
            from learnx.domain.models import AssessmentItem
            response_data["items"] = [
                AssessmentItem(
                    id=item.id,
                    item_type=item.item_type,
                    question=item.question,
                    choices=item.choices
                )
                for item in items if not item.submitted_at
            ]
    elif result["status"] == "queued":
        response_data["request_id"] = result.get("request_id")
        response_data["status_url"] = f"/lesson/requests/{result.get('request_id')}"
    
    return LessonStartResponse(**response_data)


@router.get("/requests/{request_id}", response_model=LessonStatusResponse)
async def get_lesson_status(
    request_id: str = Path(...),
    current_user: UserProfile = Depends(get_current_user)
):
    """Get lesson generation status."""
    logger.info("get_lesson_status", request_id=request_id)
    
    container = get_container()
    lesson_service = container.get_service("lesson")
    
    status_data = await lesson_service.get_generation_status(request_id)
    
    return LessonStatusResponse(**status_data)

