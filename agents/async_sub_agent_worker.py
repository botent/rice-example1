"""
Async Sub-Agent Worker for real-time swarm coordination.
Agents run asynchronously and learn in real-time via event bus.
"""
import asyncio
import time
import logging
from pathlib import Path
from typing import Dict, Optional
import uuid

from ricedb_state_manager import RiceDBStateManager
from audio_processor import AudioProcessor
from llm_handler import LLMHandler
from event_bus import get_event_bus, publish_agent_complete, publish_learning_event
import config

logger = logging.getLogger(__name__)


class AsyncSubAgentWorker:
    """
    Async worker agent that processes audio and learns in real-time.
    Runs as an async task in the agent swarm.
    """
    
    def __init__(
        self,
        agent_id: str,
        node_id: str,
        state_manager: RiceDBStateManager,
        audio_processor: AudioProcessor,
        input_audio_path: Path,
        llm_handler: Optional[LLMHandler] = None
    ):
        """
        Initialize async sub-agent worker.
        
        Args:
            agent_id: Unique identifier for this agent
            node_id: MCTS node ID this agent will process
            state_manager: RiceDB state manager instance
            audio_processor: Audio processor instance
            input_audio_path: Path to input audio file
            llm_handler: Optional LLM handler for analysis
        """
        self.agent_id = agent_id
        self.node_id = node_id
        self.state_manager = state_manager
        self.audio_processor = audio_processor
        self.input_audio_path = input_audio_path
        self.llm_handler = llm_handler
        self.retry_count = 0
        
        # Event bus for real-time communication
        self.event_bus = get_event_bus()
        self.learning_queue = None
        self.stop_event = asyncio.Event()
        
        # Learning state
        self.learned_insights = []
        
        logger.info(f"Async Sub-agent {agent_id} initialized for node {node_id}")
    
    async def authenticate(self) -> bool:
        """Authenticate this agent with RiceDB."""
        username = f"sub_agent_{self.agent_id}"
        password = f"{config.SUB_AGENT_PASSWORD_PREFIX}{self.agent_id}"
        
        # Run sync operation in executor
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, 
            self.state_manager.authenticate, 
            username, 
            password, 
            True
        )
        return result
    
    async def subscribe_to_learning_events(self):
        """Subscribe to real-time learning events from other agents."""
        self.learning_queue = await self.event_bus.subscribe("mcts.learning")
        logger.info(f"Agent {self.agent_id} subscribed to learning events")
    
    async def listen_for_learnings(self):
        """
        Background task that listens for learning events in real-time.
        This runs concurrently with the main agent task.
        """
        try:
            while not self.stop_event.is_set():
                try:
                    # Wait for learning event with timeout
                    event = await asyncio.wait_for(
                        self.learning_queue.get(), 
                        timeout=1.0
                    )
                    
                    # Skip events from ourselves
                    if event.source_agent_id == self.agent_id:
                        continue
                    
                    # Process learning event in real-time
                    learning_data = event.data
                    self.learned_insights.append({
                        'from_agent': event.source_agent_id,
                        'timestamp': event.timestamp,
                        'data': learning_data
                    })
                    
                    logger.info(f"Agent {self.agent_id} learned from {event.source_agent_id}: "
                               f"{learning_data.get('insight', 'unknown')}")
                    
                except asyncio.TimeoutError:
                    continue  # No events, keep listening
                except Exception as e:
                    logger.error(f"Error processing learning event: {e}")
        
        except asyncio.CancelledError:
            logger.info(f"Agent {self.agent_id} stopped listening for learnings")
    
    async def learn_from_ricedb(self) -> Dict:
        """
        Query RiceDB for similar attempts (initial learning).
        This provides historical context at startup.
        
        Returns:
            Dictionary with learnings from RiceDB
        """
        try:
            # Get our node to understand what we're trying to do
            loop = asyncio.get_event_loop()
            our_node = await loop.run_in_executor(
                None, 
                self.state_manager.get_node, 
                self.node_id
            )
            
            if not our_node:
                return {}
            
            action = our_node.get('action', '')
            
            # Search for similar action nodes
            similar_nodes = await loop.run_in_executor(
                None,
                self.state_manager.search_nodes,
                f"action {action}",
                "action",
                None,
                5
            )
            
            learnings = {
                'similar_attempts': len(similar_nodes),
                'successful_attempts': 0,
                'failed_attempts': 0,
                'avg_reward': 0.0,
                'best_params': None,
                'common_issues': []
            }
            
            if not similar_nodes:
                logger.info(f"Agent {self.agent_id}: No similar attempts found - pioneering!")
                return learnings
            
            total_reward = 0.0
            best_reward = float('-inf')
            
            for node in similar_nodes:
                status = node.get('status')
                reward = node.get('reward', 0.0)
                
                if status == 'completed':
                    learnings['successful_attempts'] += 1
                    total_reward += reward
                    
                    if reward > best_reward:
                        best_reward = reward
                        learnings['best_params'] = node.get('action_params')
                
                elif status == 'failed':
                    learnings['failed_attempts'] += 1
                    error = node.get('metadata', {}).get('error')
                    if error:
                        learnings['common_issues'].append(error)
            
            if learnings['successful_attempts'] > 0:
                learnings['avg_reward'] = total_reward / learnings['successful_attempts']
            
            logger.info(f"Agent {self.agent_id} learned from RiceDB: "
                       f"{learnings['successful_attempts']} successes, "
                       f"avg reward: {learnings['avg_reward']:.2f}")
            
            return learnings
            
        except Exception as e:
            logger.error(f"Failed to learn from RiceDB: {e}")
            return {}
    
    async def execute_task(self) -> Optional[Dict]:
        """
        Execute the audio processing task.
        Runs asynchronously with real-time learning updates.
        
        Returns:
            Results dictionary or None if failed
        """
        try:
            # Get node details
            loop = asyncio.get_event_loop()
            node = await loop.run_in_executor(
                None,
                self.state_manager.get_node,
                self.node_id
            )
            
            if not node:
                logger.error(f"Node {self.node_id} not found")
                return None
            
            # Update status to processing
            await loop.run_in_executor(
                None,
                self.state_manager.update_node,
                self.node_id,
                {
                    'status': 'processing',
                    'agent_id': self.agent_id,
                    'start_time': time.time()
                }
            )
            
            # Extract action parameters
            action_params = node.get('action_params', {})
            model = action_params.get('model', 'htdemucs')
            overlap = action_params.get('overlap', 0.25)
            shifts = action_params.get('shifts', 1)
            
            logger.info(f"Agent {self.agent_id} processing: model={model}, overlap={overlap}, shifts={shifts}")
            
            # Share insight about what we're trying
            await publish_learning_event(self.agent_id, {
                'insight': f'Attempting {model} with overlap={overlap}, shifts={shifts}',
                'node_id': self.node_id,
                'phase': 'starting'
            })
            
            # Perform audio separation (CPU-intensive, run in executor)
            output_name = f"{self.agent_id}_{self.node_id}"
            separation_result = await loop.run_in_executor(
                None,
                self.audio_processor.separate_drums,
                self.input_audio_path,
                model,
                overlap,
                shifts,
                output_name
            )
            
            if not separation_result:
                logger.error("Audio separation failed")
                
                # Share failure insight
                await publish_learning_event(self.agent_id, {
                    'insight': f'{model} failed with overlap={overlap}, shifts={shifts}',
                    'node_id': self.node_id,
                    'phase': 'failed',
                    'reason': 'separation_failed'
                })
                
                return None
            
            # Compute quality metrics
            metrics = await loop.run_in_executor(
                None,
                self.audio_processor.compute_quality_metrics,
                self.input_audio_path,
                separation_result['no_drums']
            )
            
            # Calculate reward
            processing_time = separation_result['processing_time']
            reward = await loop.run_in_executor(
                None,
                self.audio_processor.calculate_reward,
                metrics,
                processing_time
            )
            
            # Share success insight in real-time
            await publish_learning_event(self.agent_id, {
                'insight': f'{model} achieved reward={reward:.2f}, SDR={metrics.get("sdr_estimate", 0):.2f}dB',
                'node_id': self.node_id,
                'phase': 'completed',
                'reward': reward,
                'metrics': metrics,
                'params': action_params
            })
            
            # Prepare results
            results = {
                'status': 'completed',
                'reward': reward,
                'metrics': metrics,
                'processing_time': processing_time,
                'output_file': str(separation_result['final_output']),
                'real_time_learnings': self.learned_insights,
                'completion_time': time.time()
            }
            
            logger.info(f"Agent {self.agent_id} completed with reward: {reward:.2f}")
            
            # Publish completion event
            await publish_agent_complete(
                self.agent_id,
                self.node_id,
                reward,
                metrics
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Task execution failed: {e}")
            
            # Share failure insight
            await publish_learning_event(self.agent_id, {
                'insight': f'Task failed: {str(e)}',
                'node_id': self.node_id,
                'phase': 'error',
                'error': str(e)
            })
            
            return None
    
    async def run(self) -> bool:
        """
        Main async execution loop for the sub-agent.
        Runs task while listening for real-time learning events.
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Agent {self.agent_id} starting async work on node {self.node_id}")
            
            # Subscribe to learning events
            await self.subscribe_to_learning_events()
            
            # Start listening task in background
            listen_task = asyncio.create_task(self.listen_for_learnings())
            
            # Learn from historical data in RiceDB
            historical_learnings = await self.learn_from_ricedb()
            
            # Execute the main task
            results = await self.execute_task()
            
            if results:
                # Update node with results (async)
                loop = asyncio.get_event_loop()
                await loop.run_in_executor(
                    None,
                    self.state_manager.update_node,
                    self.node_id,
                    results
                )
                
                # Backpropagate reward
                reward = results['reward']
                await loop.run_in_executor(
                    None,
                    self.state_manager.backpropagate,
                    self.node_id,
                    reward
                )
                
                logger.info(f"Agent {self.agent_id} completed successfully")
                success = True
            else:
                # Task failed
                self.retry_count += 1
                
                if self.retry_count < config.AGENT_MAX_RETRIES:
                    logger.warning(f"Task failed, retrying ({self.retry_count}/{config.AGENT_MAX_RETRIES})...")
                    await asyncio.sleep(config.AGENT_RETRY_DELAY)
                    success = await self.run()
                else:
                    # Max retries reached
                    loop = asyncio.get_event_loop()
                    await loop.run_in_executor(
                        None,
                        self.state_manager.update_node,
                        self.node_id,
                        {
                            'status': 'failed',
                            'error': 'Max retries exceeded',
                            'retry_count': self.retry_count,
                            'completion_time': time.time()
                        }
                    )
                    
                    logger.error(f"Agent {self.agent_id} failed after {self.retry_count} retries")
                    success = False
            
            # Stop listening task
            self.stop_event.set()
            await listen_task
            
            return success
        
        except Exception as e:
            logger.error(f"Agent {self.agent_id} encountered fatal error: {e}")
            
            # Mark node as failed
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                self.state_manager.update_node,
                self.node_id,
                {
                    'status': 'failed',
                    'error': str(e),
                    'completion_time': time.time()
                }
            )
            
            # Stop listening
            self.stop_event.set()
            
            return False
