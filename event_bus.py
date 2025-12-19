"""
Event Bus for real-time agent communication.
Implements pub/sub pattern for swarm coordination.
"""
import asyncio
import logging
from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass
from datetime import datetime
import json

logger = logging.getLogger(__name__)


@dataclass
class Event:
    """Event structure for pub/sub."""
    topic: str
    data: Dict[str, Any]
    source_agent_id: str
    timestamp: float
    event_id: str


class AsyncEventBus:
    """
    In-memory async event bus for real-time agent communication.
    Implements pub/sub pattern where agents can subscribe to topics.
    """
    
    def __init__(self):
        """Initialize event bus."""
        self.subscribers: Dict[str, List[asyncio.Queue]] = {}
        self.event_history: List[Event] = []
        self._lock = asyncio.Lock()
        
        logger.info("Async Event Bus initialized")
    
    async def subscribe(self, topic: str) -> asyncio.Queue:
        """
        Subscribe to a topic and get a queue for receiving events.
        
        Args:
            topic: Topic to subscribe to
            
        Returns:
            Queue that will receive events for this topic
        """
        async with self._lock:
            if topic not in self.subscribers:
                self.subscribers[topic] = []
            
            queue = asyncio.Queue(maxsize=100)
            self.subscribers[topic].append(queue)
            
            logger.debug(f"New subscriber to topic '{topic}' (total: {len(self.subscribers[topic])})")
            
            return queue
    
    async def publish(self, topic: str, data: Dict[str, Any], source_agent_id: str = "system"):
        """
        Publish an event to a topic.
        All subscribers will receive this event asynchronously.
        
        Args:
            topic: Topic to publish to
            data: Event data
            source_agent_id: ID of the agent publishing the event
        """
        import uuid
        import time
        
        event = Event(
            topic=topic,
            data=data,
            source_agent_id=source_agent_id,
            timestamp=time.time(),
            event_id=f"evt_{uuid.uuid4().hex[:8]}"
        )
        
        # Store in history
        self.event_history.append(event)
        if len(self.event_history) > 1000:
            self.event_history = self.event_history[-1000:]  # Keep last 1000
        
        # Notify all subscribers
        async with self._lock:
            if topic in self.subscribers:
                dead_queues = []
                
                for i, queue in enumerate(self.subscribers[topic]):
                    try:
                        # Non-blocking put
                        queue.put_nowait(event)
                    except asyncio.QueueFull:
                        logger.warning(f"Queue full for subscriber {i} on topic '{topic}'")
                    except Exception as e:
                        logger.error(f"Failed to deliver event to subscriber {i}: {e}")
                        dead_queues.append(queue)
                
                # Clean up dead queues
                for queue in dead_queues:
                    self.subscribers[topic].remove(queue)
                
                logger.debug(f"Published event to topic '{topic}': {len(self.subscribers[topic])} subscribers notified")
    
    async def get_recent_events(self, topic: str, count: int = 10) -> List[Event]:
        """
        Get recent events for a topic from history.
        
        Args:
            topic: Topic to get events for
            count: Number of recent events to return
            
        Returns:
            List of recent events
        """
        async with self._lock:
            filtered = [e for e in self.event_history if e.topic == topic]
            return filtered[-count:] if filtered else []
    
    async def unsubscribe(self, topic: str, queue: asyncio.Queue):
        """
        Unsubscribe a queue from a topic.
        
        Args:
            topic: Topic to unsubscribe from
            queue: Queue to remove
        """
        async with self._lock:
            if topic in self.subscribers and queue in self.subscribers[topic]:
                self.subscribers[topic].remove(queue)
                logger.debug(f"Unsubscribed from topic '{topic}'")
    
    def get_subscriber_count(self, topic: str) -> int:
        """Get number of subscribers for a topic."""
        return len(self.subscribers.get(topic, []))
    
    def get_stats(self) -> Dict[str, Any]:
        """Get event bus statistics."""
        return {
            'total_topics': len(self.subscribers),
            'total_subscribers': sum(len(subs) for subs in self.subscribers.values()),
            'event_history_size': len(self.event_history),
            'topics': {
                topic: len(subs) 
                for topic, subs in self.subscribers.items()
            }
        }


# Global event bus instance
_event_bus: Optional[AsyncEventBus] = None


def get_event_bus() -> AsyncEventBus:
    """Get or create the global event bus instance."""
    global _event_bus
    if _event_bus is None:
        _event_bus = AsyncEventBus()
    return _event_bus


async def publish_node_update(node_id: str, updates: Dict, agent_id: str = "system"):
    """Publish a node update event."""
    bus = get_event_bus()
    await bus.publish(
        topic="mcts.node.update",
        data={"node_id": node_id, "updates": updates},
        source_agent_id=agent_id
    )


async def publish_agent_complete(agent_id: str, node_id: str, reward: float, metrics: Dict):
    """Publish an agent completion event."""
    bus = get_event_bus()
    await bus.publish(
        topic="mcts.agent.complete",
        data={
            "agent_id": agent_id,
            "node_id": node_id,
            "reward": reward,
            "metrics": metrics
        },
        source_agent_id=agent_id
    )


async def publish_learning_event(agent_id: str, learning_data: Dict):
    """Publish a learning event for other agents."""
    bus = get_event_bus()
    await bus.publish(
        topic="mcts.learning",
        data=learning_data,
        source_agent_id=agent_id
    )


async def publish_solution_found(node_id: str, reward: float, output_file: str, agent_id: str):
    """Publish a solution found event."""
    bus = get_event_bus()
    await bus.publish(
        topic="mcts.solution.found",
        data={
            "node_id": node_id,
            "reward": reward,
            "output_file": output_file
        },
        source_agent_id=agent_id
    )
