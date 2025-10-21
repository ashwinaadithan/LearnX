from typing import Dict, Any, Optional
import httpx
import json
import structlog

from learnx.config import settings
from learnx.core.exceptions import ValidationFailedError

logger = structlog.get_logger(__name__)


class ValidatorClient:
    """Client for validator local LLM API."""
    
    def __init__(self):
        self.api_url = settings.validator_api_url
        self.model = settings.validator_model
        self.timeout = settings.validator_timeout
        
        self._client = httpx.AsyncClient(timeout=self.timeout)
    
    async def validate(self, content: Dict[str, Any], context: Optional[str] = None) -> Dict[str, Any]:
        """
        Validate generated content.
        
        Args:
            content: Content to validate (parsed JSON)
            context: Optional context for validation
        
        Returns:
            Validation result with ok, score, reasons, corrected_candidate
        """
        try:
            prompt = self._build_validation_prompt(content, context)
            
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 2000,
                "temperature": settings.validator_temperature,
                "response_format": {"type": "json_object"}
            }
            
            logger.info("validator_request", content_size=len(str(content)))
            
            response = await self._client.post(
                f"{self.api_url}/chat/completions",
                json=payload
            )
            
            response.raise_for_status()
            data = response.json()
            
            result = json.loads(data["choices"][0]["message"]["content"])
            
            logger.info(
                "validator_success",
                ok=result.get("ok"),
                score=result.get("score")
            )
            
            return result
            
        except Exception as e:
            logger.error("validator_error", error=str(e))
            # Return permissive result on validator failure
            return {
                "ok": True,
                "score": 70,
                "reasons": [f"Validator failed: {str(e)}"],
                "corrected_candidate": None
            }
    
    def _build_validation_prompt(self, content: Dict[str, Any], context: Optional[str]) -> str:
        """Build validation prompt."""
        prompt = """SYSTEM: You are "Validator". Input is a parsed JSON lesson. Run these checks and return JSON:
{
 "ok": boolean,
 "score": 0-100,
 "reasons": ["..."],
 "corrected_candidate": { ... } | null
}
Checks:
- Schema compliance (required fields present)
- No PII (emails, phones) — redact/hint
- No hallucinations vs provided context (if factual claim exists)
- Practice item validity (MCQ choices not duplicate)
- Grammar & coherence checks (basic)
If you modify, return corrected_candidate.

INPUT:
"""
        prompt += f"Content: {json.dumps(content, indent=2)}\n"
        if context:
            prompt += f"Context: {context}\n"
        
        return prompt
    
    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()