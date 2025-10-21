from fastapi import APIRouter, Depends
import structlog

from learnx.api.deps import get_current_user, check_rate_limit
from learnx.domain.schemas import PlannerInvokeRequest, PlannerInvokeResponse
from learnx.domain.models import UserProfile
from learnx.core.container import get_container

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/agent/planner", tags=["Planner"])


@router.post("/invoke", response_model=PlannerInvokeResponse, dependencies=[Depends(check_rate_limit)])
async def invoke_planner(
    request: PlannerInvokeRequest,
    current_user: UserProfile = Depends(get_current_user)
):
    """
    Invoke planner to create learning plan.
    
    Generates a personalized multi-day learning plan.
    """
    logger.info("invoke_planner", user_id=request.user_id, force=request.force)
    
    # Verify user can only create plan for themselves
    if request.user_id != current_user.id:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot create plan for another user"
        )
    
    container = get_container()
    planner_service = container.get_service("planner")
    
    plan_summary = await planner_service.create_plan(request.user_id, request.force)
    
    return PlannerInvokeResponse(
        ok=True,
        plan=plan_summary.nodes,
        message=f"Created {len(plan_summary.nodes)}-day learning plan"
    )
