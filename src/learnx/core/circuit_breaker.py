import time
from enum import Enum
from typing import Optional, Callable, Any
from dataclasses import dataclass, field
from threading import Lock
import structlog

from learnx.core.exceptions import ModelDegradedError, ModelUnavailableError

logger = structlog.get_logger(__name__)


class CircuitState(str, Enum):
    """Circuit breaker states."""
    CLOSED = "closed"          # Normal operation
    OPEN = "open"              # Failing, rejecting requests
    HALF_OPEN = "half_open"    # Testing if service recovered


@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration."""
    failure_threshold: int = 5           # Failures before opening
    success_threshold: int = 2           # Successes to close from half-open
    timeout: int = 60                    # Seconds before trying half-open
    recovery_timeout: int = 30           # Seconds to stay in half-open
    expected_exception: type = Exception # Exception type to catch


@dataclass
class CircuitBreakerMetrics:
    """Circuit breaker metrics."""
    failure_count: int = 0
    success_count: int = 0
    last_failure_time: Optional[float] = None
    last_state_change: float = field(default_factory=time.time)
    total_failures: int = 0
    total_successes: int = 0


class CircuitBreaker:
    """
    Circuit breaker for protecting against cascading failures.
    
    States:
    - CLOSED: Normal operation, counting failures
    - OPEN: Rejecting requests, waiting for timeout
    - HALF_OPEN: Allowing test requests to check recovery
    """
    
    def __init__(self, name: str, config: CircuitBreakerConfig):
        self.name = name
        self.config = config
        self.state = CircuitState.CLOSED
        self.metrics = CircuitBreakerMetrics()
        self._lock = Lock()
        
        logger.info(
            "circuit_breaker_initialized",
            name=name,
            failure_threshold=config.failure_threshold,
            timeout=config.timeout
        )
    
    def call(self, func: Callable, *args: Any, **kwargs: Any) -> Any:
        """
        Execute function with circuit breaker protection.
        
        Args:
            func: Function to execute
            *args: Positional arguments
            **kwargs: Keyword arguments
            
        Returns:
            Function result
            
        Raises:
            ModelDegradedError: When circuit is open
            Original exception: When function fails
        """
        with self._lock:
            if self.state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    self._transition_to_half_open()
                else:
                    retry_after = self._get_retry_after()
                    logger.warning(
                        "circuit_breaker_open",
                        name=self.name,
                        retry_after=retry_after
                    )
                    raise ModelDegradedError(self.name, retry_after)
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except self.config.expected_exception as e:
            self._on_failure()
            raise
    
    def _on_success(self) -> None:
        """Handle successful call."""
        with self._lock:
            self.metrics.success_count += 1
            self.metrics.total_successes += 1
            
            if self.state == CircuitState.HALF_OPEN:
                if self.metrics.success_count >= self.config.success_threshold:
                    self._transition_to_closed()
                    logger.info(
                        "circuit_breaker_recovered",
                        name=self.name,
                        successes=self.metrics.success_count
                    )
    
    def _on_failure(self) -> None:
        """Handle failed call."""
        with self._lock:
            self.metrics.failure_count += 1
            self.metrics.total_failures += 1
            self.metrics.last_failure_time = time.time()
            
            if self.state == CircuitState.HALF_OPEN:
                self._transition_to_open()
                logger.warning(
                    "circuit_breaker_reopened",
                    name=self.name,
                    reason="failure_during_recovery"
                )
            elif self.metrics.failure_count >= self.config.failure_threshold:
                self._transition_to_open()
                logger.error(
                    "circuit_breaker_opened",
                    name=self.name,
                    failures=self.metrics.failure_count,
                    threshold=self.config.failure_threshold
                )
    
    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt reset."""
        if self.metrics.last_failure_time is None:
            return False
        
        elapsed = time.time() - self.metrics.last_failure_time
        return elapsed >= self.config.timeout
    
    def _get_retry_after(self) -> int:
        """Calculate seconds until retry is allowed."""
        if self.metrics.last_failure_time is None:
            return self.config.timeout
        
        elapsed = time.time() - self.metrics.last_failure_time
        remaining = max(0, self.config.timeout - elapsed)
        return int(remaining)
    
    def _transition_to_open(self) -> None:
        """Transition to OPEN state."""
        self.state = CircuitState.OPEN
        self.metrics.success_count = 0
        self.metrics.last_state_change = time.time()
    
    def _transition_to_half_open(self) -> None:
        """Transition to HALF_OPEN state."""
        self.state = CircuitState.HALF_OPEN
        self.metrics.failure_count = 0
        self.metrics.success_count = 0
        self.metrics.last_state_change = time.time()
        logger.info("circuit_breaker_half_open", name=self.name)
    
    def _transition_to_closed(self) -> None:
        """Transition to CLOSED state."""
        self.state = CircuitState.CLOSED
        self.metrics.failure_count = 0
        self.metrics.success_count = 0
        self.metrics.last_state_change = time.time()
    
    def get_state(self) -> dict:
        """Get current circuit breaker state."""
        with self._lock:
            return {
                "name": self.name,
                "state": self.state.value,
                "failure_count": self.metrics.failure_count,
                "success_count": self.metrics.success_count,
                "total_failures": self.metrics.total_failures,
                "total_successes": self.metrics.total_successes,
                "last_failure_time": self.metrics.last_failure_time,
                "retry_after": self._get_retry_after() if self.state == CircuitState.OPEN else 0
            }
    
    def reset(self) -> None:
        """Manually reset circuit breaker (for testing/admin)."""
        with self._lock:
            self._transition_to_closed()
            logger.info("circuit_breaker_reset", name=self.name)


print("✅ Core exceptions and circuit breaker complete")
print("   - Comprehensive exception hierarchy")
print("   - Circuit breaker with state management")
print("   - Proper error context and recovery hints")
print("\nNext: Event system for decoupled components")