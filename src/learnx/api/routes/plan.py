# src/learnx/api/routes/plan.py
# THIS FILE MUST EXIST! The CLI calls /plan/{user_id} not /agent/planner/plan/{user_id}

from fastapi import APIRouter, Depends, HTTPException, status
import structlog

from learnx.api.deps import get_current_user
from learnx.domain.schemas import PlanGetResponse
from learnx.domain.models import UserProfile
from learnx.core.container import get_container

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/plan", tags=["Plan"])


@router.get("/{user_id}", response_model=PlanGetResponse)
async def get_user_plan(
    user_id: int,
    current_user: UserProfile = Depends(get_current_user)
):
    """Get user's active learning plan."""
    logger.info("get_plan_endpoint", user_id=user_id)
    
    # Verify user can only access their own plan
    if user_id != current_user.id:
        logger.warning("unauthorized_plan_access", requester=current_user.id, target=user_id)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot access another user's plan"
        )
    
    try:
        container = get_container()
        
        if not container._initialized:
            logger.info("initializing_container")
            await container.initialize()
        
        planner_service = container.get_service("planner")
        
        if not planner_service:
            logger.error("planner_service_not_found")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Planner service not available"
            )
        
        plan_summary = await planner_service.get_user_plan(user_id)
        
        if not plan_summary:
            logger.info("no_plan_found", user_id=user_id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active learning plan found"
            )
        
        logger.info("plan_retrieved_successfully", plan_id=plan_summary.id, nodes=len(plan_summary.nodes))
        
        return PlanGetResponse(
            ok=True,
            plan=plan_summary
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "get_plan_error",
            user_id=user_id,
            error=str(e),
            error_type=type(e).__name__
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve plan: {str(e)}"
        )