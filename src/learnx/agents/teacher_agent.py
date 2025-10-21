from typing import Dict, Any, Optional
import structlog

from learnx.agents.base_agent import BaseAgent
from learnx.config.constants import AgentType
from learnx.llm.prompt_templates import PromptTemplates
from learnx.llm.model_router import ModelRouter
from learnx.domain.models import Lesson

logger = structlog.get_logger(__name__)


class TeacherAgent(BaseAgent):
    """Agent responsible for creating lesson content."""
    
    def __init__(self, model_router: ModelRouter):
        super().__init__(AgentType.TEACHER, model_router)
    
    async def execute(
        self,
        node_id: str,
        user_profile: Dict[str, Any],
        context: str,
        request_id: Optional[str] = None
    ) -> tuple[Dict[str, Any], Dict[str, Any]]:
        """
        Generate lesson content.
        
        Args:
            node_id: Plan node identifier
            user_profile: User profile data
            context: Condensed context for lesson
            request_id: Optional request identifier
        
        Returns:
            (lesson_data, metadata)
        """
        logger.info(
            "teacher_executing",
            node_id=node_id,
            request_id=request_id,
            context_length=len(context)
        )
        
        # Build prompt
        prompt = PromptTemplates.get_teacher_prompt(
            node_id=node_id,
            user_profile=user_profile,
            context=context
        )
        
        # Generate lesson
        content, metadata = await self._generate_with_retry(
            prompt=prompt,
            response_format="json",
            temperature=0.7,
            max_tokens=3000
        )
        
        # Parse response
        lesson_data = self._parse_json_response(content)
        
        # Validate lesson structure
        self._validate_lesson_structure(lesson_data)
        
        # Validate with validator model
        validation_result = await self._validate_output(lesson_data, context)
        
        # Use corrected candidate if available
        if not validation_result["ok"] and validation_result.get("corrected_candidate"):
            logger.info("using_corrected_candidate", node_id=node_id)
            lesson_data = validation_result["corrected_candidate"]
        
        metadata["validation"] = validation_result
        
        logger.info(
            "teacher_success",
            node_id=node_id,
            sections=len(lesson_data.get("sections", [])),
            validation_score=validation_result.get("score")
        )
        
        return lesson_data, metadata
    
    def _validate_lesson_structure(self, lesson_data: Dict[str, Any]) -> None:
        """Validate lesson has required structure."""
        required_fields = ["lesson_id", "title", "summary", "sections", "estimated_minutes", "metadata"]
        
        for field in required_fields:
            if field not in lesson_data:
                raise ValidationError(f"Lesson missing required field: {field}")
        
        if not lesson_data["sections"]:
            raise ValidationError("Lesson must have at least one section")
        
        # Validate sections
        for idx, section in enumerate(lesson_data["sections"]):
            section_fields = ["title", "content"]
            for field in section_fields:
                if field not in section:
                    raise ValidationError(f"Section {idx} missing field: {field}")
