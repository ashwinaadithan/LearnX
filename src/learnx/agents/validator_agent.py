from typing import Dict, Any, List, Optional  # <- FIXED: Added Optional
import structlog

from learnx.agents.base_agent import BaseAgent
from learnx.config.constants import AgentType
from learnx.llm.model_router import ModelRouter

logger = structlog.get_logger(__name__)


class ValidatorAgent(BaseAgent):
    """Agent responsible for validating generated content."""
    
    def __init__(self, model_router: ModelRouter):
        super().__init__(AgentType.VALIDATOR, model_router)
    
    async def execute(
        self,
        content: Dict[str, Any],
        content_type: str,
        context: Optional[str] = None  # <- This line now works
    ) -> Dict[str, Any]:
        """
        Validate content through multiple checks.
        
        Args:
            content: Content to validate
            content_type: Type of content (lesson, assessment, etc.)
            context: Optional context for validation
        
        Returns:
            Validation result with corrections if needed
        """
        logger.info("validator_executing", content_type=content_type)
        
        validation_results = {
            "schema": await self._validate_schema(content, content_type),
            "content_quality": await self._validate_content_quality(content, context),
            "safety": await self._validate_safety(content)
        }
        
        # Aggregate results
        all_ok = all(result["ok"] for result in validation_results.values())
        avg_score = sum(result["score"] for result in validation_results.values()) / len(validation_results)
        
        all_reasons = []
        for check_type, result in validation_results.items():
            all_reasons.extend([f"{check_type}: {r}" for r in result.get("reasons", [])])
        
        final_result = {
            "ok": all_ok and avg_score >= 70,
            "score": int(avg_score),
            "reasons": all_reasons,
            "details": validation_results,
            "corrected_candidate": None
        }
        
        logger.info(
            "validator_complete",
            ok=final_result["ok"],
            score=final_result["score"]
        )
        
        return final_result
    
    async def _validate_schema(self, content: Dict[str, Any], content_type: str) -> Dict[str, Any]:
        """Validate content schema."""
        return await self.model_router.route_validation(content)
    
    async def _validate_content_quality(
        self,
        content: Dict[str, Any],
        context: Optional[str]
    ) -> Dict[str, Any]:
        """Validate content quality and coherence."""
        return await self.model_router.route_validation(content, context)
    
    async def _validate_safety(self, content: Dict[str, Any]) -> Dict[str, Any]:
        """Validate content safety (PII, inappropriate content)."""
        reasons = []
        content_str = str(content).lower()
        
        # Simple PII checks
        pii_patterns = ["@", ".com", "phone", "email", "ssn"]
        for pattern in pii_patterns:
            if pattern in content_str:
                reasons.append(f"Potential PII detected: {pattern}")
        
        return {
            "ok": len(reasons) == 0,
            "score": 100 if len(reasons) == 0 else 50,
            "reasons": reasons
        }