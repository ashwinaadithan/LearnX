from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.orm import joinedload
import structlog

from learnx.domain.entities import Plan, PlanNode
from learnx.repositories.base import BaseRepository
from learnx.core.exceptions import ResourceNotFoundError

logger = structlog.get_logger(__name__)


class PlanRepository(BaseRepository[Plan]):
    """Repository for Plan entities."""
    
    def __init__(self, session_factory: callable):
        super().__init__(Plan, session_factory)
    
    def get_active_plan(self, user_id: int) -> Optional[Plan]:
        """Get user's active learning plan."""
        session = self._get_session()
        try:
            stmt = (
                select(Plan)
                .where(Plan.user_id == user_id, Plan.is_active == True)
                .options(joinedload(Plan.nodes))
            )
            result = session.execute(stmt).unique()
            return result.scalar_one_or_none()
        finally:
            session.close()
    
    def get_with_nodes(self, plan_id: int) -> Optional[Plan]:
        """Get plan with all nodes loaded."""
        session = self._get_session()
        try:
            stmt = select(Plan).where(Plan.id == plan_id).options(joinedload(Plan.nodes))
            result = session.execute(stmt).unique()
            return result.scalar_one_or_none()
        finally:
            session.close()
    
    def get_node_by_id(self, node_id: str) -> Optional[PlanNode]:
        """Get plan node by node_id."""
        session = self._get_session()
        try:
            stmt = select(PlanNode).where(PlanNode.node_id == node_id)
            result = session.execute(stmt)
            return result.scalar_one_or_none()
        finally:
            session.close()
    
    def get_nodes_by_state(self, plan_id: int, state: str) -> List[PlanNode]:
        """Get all nodes in a specific state."""
        session = self._get_session()
        try:
            stmt = (
                select(PlanNode)
                .where(PlanNode.plan_id == plan_id, PlanNode.state == state)
                .order_by(PlanNode.order_index)
            )
            result = session.execute(stmt)
            return list(result.scalars().all())
        finally:
            session.close()
    
    def update_node_state(self, node_id: str, state: str, **kwargs) -> PlanNode:
        """Update plan node state and optional fields."""
        session = self._get_session()
        try:
            stmt = select(PlanNode).where(PlanNode.node_id == node_id)
            result = session.execute(stmt)
            node = result.scalar_one_or_none()
            
            if node is None:
                raise ResourceNotFoundError("PlanNode", node_id)
            
            node.state = state
            for key, value in kwargs.items():
                setattr(node, key, value)
            
            session.commit()
            session.refresh(node)
            logger.info("plan_node_state_updated", node_id=node_id, state=state)
            return node
        finally:
            session.close()
    
    def create_nodes(self, plan_id: int, nodes_data: List[dict]) -> List[PlanNode]:
        """Create multiple plan nodes."""
        session = self._get_session()
        try:
            nodes = [PlanNode(plan_id=plan_id, **data) for data in nodes_data]
            session.add_all(nodes)
            session.commit()
            for node in nodes:
                session.refresh(node)
            logger.info("plan_nodes_created", plan_id=plan_id, count=len(nodes))
            return nodes
        except Exception as e:
            session.rollback()
            logger.error("plan_nodes_creation_failed", plan_id=plan_id, error=str(e))
            raise
        finally:
            session.close()