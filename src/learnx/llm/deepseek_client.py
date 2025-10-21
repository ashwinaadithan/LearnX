# src/learnx/llm/deepseek_client.py
from typing import Dict, Any, Optional
import httpx
import json
import structlog

from learnx.config.settings import settings
from learnx.core.exceptions import ModelUnavailableError, ModelTimeoutError, GenerationFailedError

logger = structlog.get_logger(__name__)


class DeepseekClient:
    """Client for Deepseek local LLM API."""
    
    def __init__(self):
        self.api_url = settings.DEEPSEEK_API_URL
        self.api_key = settings.DEEPSEEK_API_KEY
        self.model = settings.DEEPSEEK_MODEL
        self.timeout = getattr(settings, 'DEEPSEEK_TIMEOUT', 120.0)
        
        self._client = httpx.AsyncClient(
            timeout=self.timeout,
            headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        )
        
        logger.info(
            "deepseek_client_init",
            api_url=self.api_url,
            model=self.model
        )
    
    async def generate(
        self,
        prompt: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        response_format: Optional[str] = None
    ) -> tuple[str, int]:
        """Generate completion from Deepseek."""
        try:
            # Build payload for llama.cpp
            payload = {
                "prompt": prompt,
                "n_predict": max_tokens or settings.DEEPSEEK_MAX_TOKENS,
                "temperature": temperature or settings.DEEPSEEK_TEMPERATURE,
                "top_p": getattr(settings, 'DEEPSEEK_TOP_P', 0.9),
                "stop": ["</s>", "\n\nHuman:", "\n\nUser:", "###"],
            }
            
            logger.info(
                "deepseek_request",
                url=self.api_url,
                prompt_preview=prompt[:100],
                max_tokens=payload["n_predict"]
            )
            
            response = await self._client.post(
                self.api_url,
                json=payload,
                timeout=self.timeout
            )
            
            if response.status_code == 503:
                raise ModelUnavailableError(self.model, "Service unavailable")
            
            response.raise_for_status()
            data = response.json()
            
            # Extract content from response
            content = data.get("content", "")
            
            if not content:
                logger.error("deepseek_empty_response", data_keys=list(data.keys()), data=data)
                raise GenerationFailedError("deepseek", "Empty response from model")
            
            token_estimate = data.get("tokens_predicted", len(content) // 4)
            
            logger.info(
                "deepseek_success",
                model=self.model,
                tokens=token_estimate,
                response_length=len(content),
                response_preview=content[:100]
            )
            
            return content, token_estimate
            
        except httpx.TimeoutException as e:
            logger.error("deepseek_timeout", model=self.model, timeout=self.timeout)
            raise ModelTimeoutError(self.model, self.timeout)
        
        except httpx.HTTPStatusError as e:
            logger.error(
                "deepseek_http_error",
                status=e.response.status_code,
                response_text=e.response.text[:500]
            )
            if e.response.status_code >= 500:
                raise ModelUnavailableError(self.model, f"HTTP {e.response.status_code}")
            raise GenerationFailedError("deepseek", f"HTTP {e.response.status_code}")
        
        except Exception as e:
            logger.error("deepseek_error", error=str(e), error_type=type(e).__name__)
            raise GenerationFailedError("deepseek", str(e))
    
    async def close(self):
        """Close HTTP client."""
        await self._client.aclose()
        logger.info("deepseek_client_closed")