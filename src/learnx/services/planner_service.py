from typing import List, Optional
from datetime import datetime
import structlog

from learnx.repositories.plan_repository import PlanRepository
from learnx.repositories.user_repository import UserRepository
from learnx.agents.planner_agent import PlannerAgent
from learnx.domain.models import PlanSummary, PlanNodeSummary
from learnx.core.exceptions import ResourceConflictError, ResourceNotFoundError

logger = structlog.get_logger(__name__)


class PlannerService:
    """Service for learning plan operations."""
    
    def __init__(
        self,
        plan_repo: PlanRepository,
        user_repo: UserRepository,
        planner_agent: PlannerAgent
    ):
        self.plan_repo = plan_repo
        self.user_repo = user_repo
        self.planner_agent = planner_agent
    
    async def create_plan(self, user_id: int, force: bool = False) -> PlanSummary:
        """
        Create learning plan for user.
        
        Args:
            user_id: User ID
            force: Force recreation of plan
        
        Returns:
            Plan summary
        """
        logger.info("create_plan_start", user_id=user_id, force=force)
        
        # Get user
        user = self.user_repo.get_or_fail(user_id)
        
        # Check for existing active plan
        existing_plan = self.plan_repo.get_active_plan(user_id)
        if existing_plan and not force:
            raise ResourceConflictError(
                "Active plan already exists",
                "active",
                "create_new_plan"
            )
        
        # Deactivate existing plan if forcing
        if existing_plan and force:
            self.plan_repo.update(existing_plan.id, is_active=False)
        
        # Generate plan using agent
        plan_nodes_data = await self.planner_agent.execute(
            topic=user.topic,
            days=user.days,
            minutes_per_day=user.minutes_per_day,
            skill_level=user.skill_level
        )
        
        # Create plan in database
        plan = self.plan_repo.create(
            user_id=user_id,
            topic=user.topic,
            total_days=user.days,
            daily_minutes=user.minutes_per_day
        )
        
        # Create plan nodes
        nodes = self.plan_repo.create_nodes(plan.id, plan_nodes_data)
        
        logger.info("plan_created", user_id=user_id, plan_id=plan.id, nodes=len(nodes))
        
        # Build response
        return self._build_plan_summary(plan, nodes)
    
    async def get_user_plan(self, user_id: int) -> Optional[PlanSummary]:
        """Get user's active learning plan."""
        plan = self.plan_repo.get_active_plan(user_id)
        if not plan:
            return None
        
        return self._build_plan_summary(plan, plan.nodes)
    
    def _build_plan_summary(self, plan, nodes) -> PlanSummary:
        """Build plan summary from plan and nodes."""
        node_summaries = [
            PlanNodeSummary.model_validate(node)
            for node in sorted(nodes, key=lambda n: n.order_index)
        ]
        
        return PlanSummary(
            id=plan.id,
            topic=plan.topic,
            total_days=plan.total_days,
            daily_minutes=plan.daily_minutes,
            is_active=plan.is_active,
            nodes=node_summaries
        )
