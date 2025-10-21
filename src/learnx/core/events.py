from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio
from collections import defaultdict
import structlog

logger = structlog.get_logger(__name__)


class EventType(str, Enum):
    """System event types."""
    # Lesson lifecycle
    LESSON_GENERATION_STARTED = "lesson.generation.started"
    LESSON_GENERATION_COMPLETED = "lesson.generation.completed"
    LESSON_GENERATION_FAILED = "lesson.generation.failed"
    LESSON_INDEXED = "lesson.indexed"
    LESSON_VALIDATED = "lesson.validated"
    LESSON_PUBLISHED = "lesson.published"
    
    # Assessment events
    ASSESSMENT_GENERATED = "assessment.generated"
    ASSESSMENT_SUBMITTED = "assessment.submitted"
    ASSESSMENT_SCORED = "assessment.scored"
    
    # User progress
    USER_PROGRESS_UPDATED = "user.progress.updated"
    USER_MASTERY_ACHIEVED = "user.mastery.achieved"
    USER_STRUGGLING = "user.struggling"
    
    # System events
    MODEL_DEGRADED = "model.degraded"
    MODEL_RECOVERED = "model.recovered"
    RATE_LIMIT_EXCEEDED = "rate_limit.exceeded"
    
    # Analytics
    ANALYTICS_TRACKED = "analytics.tracked"


@dataclass
class Event:
    """Base event class."""
    event_type: EventType
    payload: Dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    event_id: Optional[str] = None
    source: Optional[str] = None
    correlation_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary."""
        return {
            "event_type": self.event_type.value,
            "payload": self.payload,
            "timestamp": self.timestamp.isoformat(),
            "event_id": self.event_id,
            "source": self.source,
            "correlation_id": self.correlation_id
        }


EventHandler = Callable[[Event], Any]


class EventBus:
    """
    Central event bus for publish-subscribe pattern.
    Supports both sync and async handlers.
    """
    
    def __init__(self):
        self._handlers: Dict[EventType, List[EventHandler]] = defaultdict(list)
        self._async_handlers: Dict[EventType, List[EventHandler]] = defaultdict(list)
        self._event_history: List[Event] = []
        self._max_history = 1000
        
    def subscribe(self, event_type: EventType, handler: EventHandler, async_handler: bool = False) -> None:
        """
        Subscribe to an event type.
        
        Args:
            event_type: Type of event to subscribe to
            handler: Handler function
            async_handler: Whether handler is async
        """
        if async_handler:
            self._async_handlers[event_type].append(handler)
        else:
            self._handlers[event_type].append(handler)
        
        logger.debug(
            "event_handler_subscribed",
            event_type=event_type.value,
            handler=handler.__name__,
            async_handler=async_handler
        )
    
    def unsubscribe(self, event_type: EventType, handler: EventHandler) -> None:
        """Unsubscribe from an event type."""
        if handler in self._handlers[event_type]:
            self._handlers[event_type].remove(handler)
        if handler in self._async_handlers[event_type]:
            self._async_handlers[event_type].remove(handler)
    
    def publish(self, event: Event) -> None:
        """
        Publish event to all subscribers (sync).
        
        Args:
            event: Event to publish
        """
        self._add_to_history(event)
        
        logger.info(
            "event_published",
            event_type=event.event_type.value,
            source=event.source,
            correlation_id=event.correlation_id
        )
        
        handlers = self._handlers.get(event.event_type, [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                logger.error(
                    "event_handler_failed",
                    event_type=event.event_type.value,
                    handler=handler.__name__,
                    error=str(e),
                    exc_info=True
                )
    
    async def publish_async(self, event: Event) -> None:
        """
        Publish event to all subscribers (async).
        
        Args:
            event: Event to publish
        """
        self._add_to_history(event)
        
        logger.info(
            "event_published_async",
            event_type=event.event_type.value,
            source=event.source
        )
        
        # Handle sync handlers in executor
        handlers = self._handlers.get(event.event_type, [])
        for handler in handlers:
            try:
                await asyncio.get_event_loop().run_in_executor(None, handler, event)
            except Exception as e:
                logger.error(
                    "event_handler_failed",
                    event_type=event.event_type.value,
                    handler=handler.__name__,
                    error=str(e)
                )
        
        # Handle async handlers
        async_handlers = self._async_handlers.get(event.event_type, [])
        await asyncio.gather(
            *[self._handle_async(handler, event) for handler in async_handlers],
            return_exceptions=True
        )
    
    async def _handle_async(self, handler: EventHandler, event: Event) -> None:
        """Handle async event with error catching."""
        try:
            await handler(event)
        except Exception as e:
            logger.error(
                "async_event_handler_failed",
                event_type=event.event_type.value,
                handler=handler.__name__,
                error=str(e)
            )
    
    def _add_to_history(self, event: Event) -> None:
        """Add event to history with size limit."""
        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history.pop(0)
    
    def get_history(
        self,
        event_type: Optional[EventType] = None,
        limit: int = 100
    ) -> List[Event]:
        """Get event history, optionally filtered by type."""
        events = self._event_history
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        return events[-limit:]
    
    def clear_history(self) -> None:
        """Clear event history."""
        self._event_history.clear()


# Global event bus instance
event_bus = EventBus()