from typing import Dict, Any, List
import structlog

from learnx.agents.base_agent import BaseAgent
from learnx.config.constants import AgentType
from learnx.llm.prompt_templates import PromptTemplates
from learnx.llm.model_router import ModelRouter
from learnx.core.exceptions import ValidationError

logger = structlog.get_logger(__name__)


class AssessmentAgent(BaseAgent):
    """Agent responsible for creating assessment questions."""
    
    def __init__(self, model_router: ModelRouter):
        super().__init__(AgentType.ASSESSMENT, model_router)
    
    async def execute(
        self,
        lesson_content: Dict[str, Any],
        difficulty: str = "intermediate",
        count: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Generate assessment items.
        
        Args:
            lesson_content: Lesson content to assess
            difficulty: Difficulty level
            count: Number of items to generate
        
        Returns:
            List of assessment items
        """
        logger.info(
            "assessment_executing",
            difficulty=difficulty,
            count=count
        )
        
        # Build prompt
        prompt = PromptTemplates.get_assessment_prompt(
            lesson_content=lesson_content,
            difficulty=difficulty
        )
        
        # Generate assessments
        content, metadata = await self._generate_with_retry(
            prompt=prompt,
            response_format="json",
            temperature=0.6
        )
        
        # Parse response
        parsed = self._parse_json_response(content)
        
        if "items" not in parsed:
            raise ValidationError("Missing 'items' key in assessment response")
        
        items = parsed["items"][:count]  # Limit to requested count
        
        # Validate items
        self._validate_items(items)
        
        logger.info("assessment_success", item_count=len(items))
        
        return items
    
    def _validate_items(self, items: List[Dict[str, Any]]) -> None:
        """Validate assessment items structure."""
        required_fields = ["item_type", "question"]
        
        for idx, item in enumerate(items):
            for field in required_fields:
                if field not in item:
                    raise ValidationError(f"Item {idx} missing field: {field}")
            
            # Validate MCQ specific fields
            if item["item_type"] == "mcq":
                if "choices" not in item or "answer_index" not in item:
                    raise ValidationError(f"MCQ item {idx} missing choices or answer_index")
