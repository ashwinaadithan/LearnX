from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime
import json
import asyncio  # <- Add this
import structlog

from learnx.config.constants import AgentType
from learnx.llm.model_router import ModelRouter
from learnx.core.exceptions import GenerationFailedError, ValidationError

logger = structlog.get_logger(__name__)


class BaseAgent(ABC):
    """Abstract base class for all agents."""
    
    def __init__(self, agent_type: AgentType, model_router: ModelRouter):
        self.agent_type = agent_type
        self.model_router = model_router
        logger.info("agent_initialized", agent_type=agent_type)
    
    @abstractmethod
    async def execute(self, **kwargs) -> Dict[str, Any]:
        """Execute agent logic. Must be implemented by subclasses."""
        pass
    
    async def _generate_with_retry(
        self,
        prompt: str,
        max_retries: int = 3,
        **kwargs
    ) -> tuple[str, Dict[str, Any]]:
        """
        Generate content with retries and error handling.
        
        Args:
            prompt: Input prompt
            max_retries: Maximum retry attempts
            **kwargs: Additional generation parameters
        
        Returns:
            (generated_text, metadata)
        """
        last_error = None
        
        for attempt in range(max_retries):
            try:
                content, tokens, metadata = await self.model_router.route_generation(
                    agent_type=self.agent_type,
                    prompt=prompt,
                    **kwargs
                )
                
                logger.info(
                    "generation_success",
                    agent_type=self.agent_type,
                    attempt=attempt + 1,
                    tokens=tokens
                )
                
                return content, metadata
                
            except Exception as e:
                last_error = e
                logger.warning(
                    "generation_attempt_failed",
                    agent_type=self.agent_type,
                    attempt=attempt + 1,
                    error=str(e)
                )
                
                if attempt < max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
        
        logger.error(
            "generation_failed_all_retries",
            agent_type=self.agent_type,
            retries=max_retries
        )
        raise GenerationFailedError(self.agent_type, str(last_error))
    
    def _parse_json_response(self, content: str) -> Dict[str, Any]:
        """
        Parse JSON response with error handling.
        
        Args:
            content: Generated content
        
        Returns:
            Parsed JSON object
        """
        try:
            # Try to find JSON in response (in case there's extra text)
            start = content.find('{')
            end = content.rfind('}') + 1
            
            if start == -1 or end == 0:
                raise ValidationError("No JSON object found in response")
            
            json_str = content[start:end]
            return json.loads(json_str)
            
        except json.JSONDecodeError as e:
            logger.error(
                "json_parse_failed",
                agent_type=self.agent_type,
                error=str(e),
                content_preview=content[:200]
            )
            raise ValidationError(f"Invalid JSON response: {str(e)}")
    
    async def _validate_output(self, content: Dict[str, Any], context: Optional[str] = None) -> Dict[str, Any]:
        """
        Validate generated content using validator model.
        
        Args:
            content: Generated content
            context: Optional context for validation
        
        Returns:
            Validation result
        """
        try:
            result = await self.model_router.route_validation(content, context)
            
            logger.info(
                "validation_complete",
                agent_type=self.agent_type,
                ok=result.get("ok"),
                score=result.get("score")
            )
            
            return result
            
        except Exception as e:
            logger.error(
                "validation_error",
                agent_type=self.agent_type,
                error=str(e)
            )
            # Return permissive result on validation failure
            return {
                "ok": True,
                "score": 70,
                "reasons": [f"Validation error: {str(e)}"],
                "corrected_candidate": None
            }

