from .deepseek_client import DeepseekClient
from .validator_client import ValidatorClient
from .embedding_client import EmbeddingClient
from .model_router import ModelRouter
from .prompt_templates import PromptTemplates

__all__ = [
    "DeepseekClient",
    "ValidatorClient",
    "EmbeddingClient",
    "ModelRouter",
    "PromptTemplates"
]


print("✅ LLM layer complete")
print("   - Deepseek client for generation")
print("   - Validator client for content validation")
print("   - Embedding client for vector generation")
print("   - Model router with circuit breakers")
print("   - Centralized prompt templates")
print("\nNext: Agent implementations (Planner, Teacher, Assessment, etc.)")