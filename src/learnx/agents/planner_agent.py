
from typing import Dict, Any, List
import structlog

from learnx.agents.base_agent import BaseAgent
from learnx.config.constants import AgentType
from learnx.llm.prompt_templates import PromptTemplates
from learnx.llm.model_router import ModelRouter
from learnx.core.exceptions import ValidationError

logger = structlog.get_logger(__name__)


class PlannerAgent(BaseAgent):
    """Agent responsible for creating personalized learning plans."""
    
    def __init__(self, model_router: ModelRouter):
        super().__init__(AgentType.PLANNER, model_router)
    
    async def execute(
        self,
        topic: str,
        days: int,
        minutes_per_day: int,
        skill_level: str = "beginner"
    ) -> List[Dict[str, Any]]:
        """Generate a learning plan."""
        logger.info(
            "planner_executing",
            topic=topic,
            days=days,
            minutes_per_day=minutes_per_day,
            skill_level=skill_level
        )
        
        # Build prompt
        prompt = PromptTemplates.get_planner_prompt(
            topic=topic,
            days=days,
            minutes_per_day=minutes_per_day,
            skill_level=skill_level
        )
        
        try:
            # Try LLM generation
            content, metadata = await self._generate_with_retry(
                prompt=prompt,
                response_format="json",
                temperature=0.7,
                max_retries=1  # Only try once
            )
            
            # Parse response
            parsed = self._parse_json_response(content)
            
            if "plan" not in parsed:
                raise ValidationError("Missing 'plan' key in planner response")
            
            plan_nodes = parsed["plan"]
            logger.info("planner_used_llm", node_count=len(plan_nodes))
            
        except Exception as e:
            # Fallback to template-based generation
            logger.warning("llm_generation_failed_using_fallback", error=str(e))
            plan_nodes = self._generate_fallback_plan(topic, days, minutes_per_day)
        
        # Validate plan structure
        self._validate_plan_structure(plan_nodes, days)
        
        logger.info("planner_success", node_count=len(plan_nodes))
        return plan_nodes
    
    def _generate_fallback_plan(
        self,
        topic: str,
        days: int,
        minutes_per_day: int
    ) -> List[Dict[str, Any]]:
        """Generate fallback plan when LLM unavailable."""
        plan_nodes = []
        
        # Progressive lesson templates
        templates = [
            f"Introduction to {topic}",
            f"Fundamentals of {topic}",
            f"Core Concepts in {topic}",
            f"Practical Applications of {topic}",
            f"Advanced Techniques in {topic}",
            f"Real-World Projects with {topic}",
            f"Best Practices and Patterns",
            f"Troubleshooting and Debugging",
            f"Performance Optimization",
            f"Production and Deployment",
        ]
        
        for day in range(1, days + 1):
            # Cycle through templates
            template_idx = (day - 1) % len(templates)
            title = templates[template_idx]
            
            # Add day number if we're cycling
            if day > len(templates):
                cycle = (day - 1) // len(templates) + 1
                title = f"{title} - Part {cycle}"
            
            plan_nodes.append({
                "node_id": f"node-{day}-{topic.lower().replace(' ', '-')[:20]}",
                "title": title,
                "description": f"Learn {title.lower()} through hands-on examples and exercises",
                "scheduled_day": day,
                "eta_minutes": minutes_per_day,
                "order_index": day - 1,
                "prerequisites": [] if day == 1 else [f"node-{day-1}-{topic.lower().replace(' ', '-')[:20]}"]
            })
        
        return plan_nodes
    
    def _validate_plan_structure(self, plan_nodes: List[Dict], expected_days: int) -> None:
        """Validate plan structure."""
        if len(plan_nodes) != expected_days:
            logger.warning(
                "plan_day_mismatch",
                expected=expected_days,
                actual=len(plan_nodes)
            )
        
        required_fields = ["node_id", "title", "scheduled_day", "eta_minutes", "order_index"]
        
        for idx, node in enumerate(plan_nodes):
            for field in required_fields:
                if field not in node:
                    raise ValidationError(f"Node {idx} missing required field: {field}")
