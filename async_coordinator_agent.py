"""
Async Coordinator Agent (Agent 1) for MCTS-based audio processing.
Manages async agent swarm with real-time event-driven coordination.
"""
import asyncio
import json
import time
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ricedb_state_manager import RiceDBStateManager, MCTSNode
from audio_processor import AudioProcessor
from llm_handler import LLMHandler
from agents.async_sub_agent_worker import AsyncSubAgentWorker
from event_bus import get_event_bus, publish_node_update, publish_solution_found
import config

logger = logging.getLogger(__name__)


class AsyncCoordinatorAgent:
    """
    Async coordinator agent that orchestrates MCTS exploration.
    Manages agent swarm with real-time event-driven coordination.
    """
    
    def __init__(
        self,
        state_manager: RiceDBStateManager,
        audio_processor: AudioProcessor,
        llm_handler: LLMHandler
    ):
        """
        Initialize async coordinator agent.
        
        Args:
            state_manager: RiceDB state manager instance
            audio_processor: Audio processor instance
            llm_handler: LLM handler for intelligence
        """
        self.state_manager = state_manager
        self.audio_processor = audio_processor
        self.llm = llm_handler
        
        self.root_node = None
        self.solution_space = None
        self.active_agents: Dict[str, asyncio.Task] = {}
        self.completed_nodes = []
        
        # Event bus for real-time coordination
        self.event_bus = get_event_bus()
        self.completion_queue = None
        
        logger.info("Async Coordinator Agent initialized")
    
    async def authenticate(self) -> bool:
        """Authenticate coordinator with RiceDB."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self.state_manager.authenticate,
            config.COORDINATOR_USERNAME,
            config.COORDINATOR_PASSWORD,
            True
        )
    
    async def analyze_goal(self, audio_file: Path, user_goal: str) -> str:
        """
        Analyze user's goal using LLM (async).
        
        Args:
            audio_file: Path to audio file
            user_goal: User's stated objective
            
        Returns:
            Detailed goal analysis
        """
        logger.info(f"Analyzing goal: '{user_goal}' for {audio_file.name}")
        
        loop = asyncio.get_event_loop()
        analysis = await loop.run_in_executor(
            None,
            self.llm.analyze_audio_goal,
            audio_file.name,
            user_goal
        )
        
        logger.info(f"Goal analysis completed: {len(analysis)} chars")
        return analysis
    
    async def generate_solution_space(self, analysis: str) -> Dict:
        """
        Generate comprehensive solution space using LLM (async).
        
        Args:
            analysis: Goal analysis from LLM
            
        Returns:
            Solution space dictionary
        """
        logger.info("Generating solution space...")
        
        loop = asyncio.get_event_loop()
        solution_json = await loop.run_in_executor(
            None,
            self.llm.generate_solution_space,
            analysis
        )
        
        logger.debug(f"Raw LLM response: {solution_json[:500]}...")  # First 500 chars
        
        try:
            # Strip markdown code blocks if present
            cleaned = solution_json.strip()
            if cleaned.startswith('```json'):
                cleaned = cleaned[7:]  # Remove ```json
            if cleaned.startswith('```'):
                cleaned = cleaned[3:]  # Remove ```
            if cleaned.endswith('```'):
                cleaned = cleaned[:-3]  # Remove trailing ```
            cleaned = cleaned.strip()
            
            solution_space = json.loads(cleaned)
            logger.info(f"Solution space generated with {len(solution_space.get('models', []))} models "
                       f"and {len(solution_space.get('parameter_variations', []))} parameter sets")
            return solution_space
        
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse solution space JSON: {e}")
            logger.error(f"Problematic JSON (first 1000 chars): {solution_json[:1000]}")
            return self._create_fallback_solution_space()
    
    def _create_fallback_solution_space(self) -> Dict:
        """Create a fallback solution space if LLM generation fails."""
        logger.info("Using fallback solution space")
        
        return {
            "primary_technique": "drum_separation",
            "models": [
                {
                    "name": model,
                    "description": f"Demucs {model} model",
                    "expected_quality": "high" if "ft" in model else "medium",
                    "processing_time": "slow" if "6s" in model else "medium"
                }
                for model in config.DEMUCS_MODELS
            ],
            "parameter_variations": [
                {
                    "params": {
                        "overlap": params.get('overlap', 0.25),
                        "shifts": params.get('shifts', 1)
                    },
                    "rationale": f"overlap={params.get('overlap', 0.25)}, shifts={params.get('shifts', 1)}",
                    "expected_outcome": "balanced quality/speed"
                }
                for params in config.DEMUCS_PARAM_VARIATIONS
            ],
            "quality_metrics": ["sdr", "energy_reduction", "spectral_quality"],
            "expected_challenges": ["drum bleed", "artifact introduction"]
        }
    
    async def create_mcts_tree(
        self,
        audio_file: Path,
        user_goal: str,
        analysis: str
    ) -> Optional[MCTSNode]:
        """
        Create MCTS tree with root and initial action nodes (async).
        
        Args:
            audio_file: Path to audio file
            user_goal: User's objective
            analysis: Goal analysis
            
        Returns:
            Root node or None if failed
        """
        logger.info("Creating MCTS tree...")
        
        # Create root node
        loop = asyncio.get_event_loop()
        self.root_node = await loop.run_in_executor(
            None,
            self.state_manager.create_root_node,
            audio_file.name,
            user_goal,
            analysis
        )
        
        if not self.root_node:
            logger.error("Failed to create root node")
            return None
        
        # Generate solution space
        self.solution_space = await self.generate_solution_space(analysis)
        
        # Create action nodes for all model/parameter combinations
        action_nodes_created = 0
        
        for model_info in self.solution_space.get('models', []):
            model = model_info['name']
            
            for param_set in self.solution_space.get('parameter_variations', []):
                params = param_set.get('params', {})
                
                logger.debug(f"Creating action for model={model}, params={params}")
                
                action = f"separate_drums_{model}"
                action_params = {
                    'model': model,
                    'overlap': params.get('overlap', 0.25),  # Default fallback
                    'shifts': params.get('shifts', 1),  # Default fallback
                    'expected_quality': model_info.get('expected_quality', 'medium')
                }
                
                # Create action node
                action_node = await loop.run_in_executor(
                    None,
                    self.state_manager.create_action_node,
                    self.root_node.node_id,
                    action,
                    action_params
                )
                
                if action_node:
                    self.root_node.children.append(action_node.node_id)
                    action_nodes_created += 1
        
        # Update root node with children
        await loop.run_in_executor(
            None,
            self.state_manager.update_node,
            self.root_node.node_id,
            {'children': self.root_node.children}
        )
        
        logger.info(f"MCTS tree created with {action_nodes_created} action nodes")
        
        # Give RiceDB a moment to index all the new nodes
        logger.debug("Waiting for RiceDB to index nodes...")
        await asyncio.sleep(0.5)
        
        return self.root_node
    
    async def select_best_node(self) -> Optional[Dict]:
        """
        Select the best node to explore using UCT algorithm (async).
        
        Returns:
            Node metadata dictionary or None
        """
        loop = asyncio.get_event_loop()
        
        # Get pending nodes from root node's children
        logger.debug(f"Root node has {len(self.root_node.children)} children: {self.root_node.children}")
        pending_nodes = []
        for child_id in self.root_node.children:
            node_metadata = await loop.run_in_executor(
                None,
                self.state_manager.get_node,
                child_id
            )
            logger.debug(f"Node {child_id}: {node_metadata.get('status') if node_metadata else 'NOT_FOUND'}")
            if node_metadata and node_metadata.get('status') == 'pending':
                pending_nodes.append(node_metadata)
        
        logger.info(f"Found {len(pending_nodes)} pending nodes out of {len(self.root_node.children)} children")
        
        if not pending_nodes:
            logger.info("No pending nodes to explore")
            return None
        
        # Use cached root node visits instead of searching RiceDB
        # (searching may fail if node isn't indexed yet)
        root_visits = self.root_node.visits if self.root_node.visits > 0 else 1
        
        # Calculate UCT scores
        best_node = None
        best_score = float('-inf')
        
        for node in pending_nodes:
            uct_score = self.state_manager.calculate_uct_score(node, root_visits)
            
            if uct_score > best_score:
                best_score = uct_score
                best_node = node
        
        if best_node:
            logger.info(f"Selected node {best_node['node_id']} with UCT score: {best_score:.4f}")
        
        return best_node
    
    async def spawn_agent(
        self,
        agent_id: str,
        node_id: str,
        input_audio_path: Path
    ) -> Optional[asyncio.Task]:
        """
        Spawn an async sub-agent to process a node.
        
        Args:
            agent_id: Unique agent identifier
            node_id: MCTS node ID to process
            input_audio_path: Path to input audio
            
        Returns:
            Async task handle or None
        """
        try:
            logger.info(f"Spawning async agent {agent_id} for node {node_id}")
            
            # Create agent
            agent = AsyncSubAgentWorker(
                agent_id=agent_id,
                node_id=node_id,
                state_manager=self.state_manager,
                audio_processor=self.audio_processor,
                input_audio_path=input_audio_path,
                llm_handler=self.llm
            )
            
            # Authenticate agent
            if not await agent.authenticate():
                logger.error(f"Failed to authenticate agent {agent_id}")
                return None
            
            # Start agent as async task
            task = asyncio.create_task(agent.run())
            self.active_agents[agent_id] = task
            
            logger.info(f"Agent {agent_id} spawned successfully as async task")
            
            return task
        
        except Exception as e:
            logger.error(f"Failed to spawn agent: {e}")
            return None
    
    async def subscribe_to_completions(self):
        """Subscribe to agent completion events."""
        self.completion_queue = await self.event_bus.subscribe("mcts.agent.complete")
        logger.info("Coordinator subscribed to agent completion events")
    
    async def monitor_completions(self):
        """
        Monitor agent completions in real-time via event bus.
        This runs as a background task.
        """
        try:
            while True:
                try:
                    event = await asyncio.wait_for(
                        self.completion_queue.get(),
                        timeout=1.0
                    )
                    
                    agent_id = event.data['agent_id']
                    node_id = event.data['node_id']
                    reward = event.data['reward']
                    
                    logger.info(f"Agent {agent_id} completed node {node_id} with reward {reward:.2f}")
                    
                    # Get node details and add to completed list
                    loop = asyncio.get_event_loop()
                    node = await loop.run_in_executor(
                        None,
                        self.state_manager.get_node,
                        node_id
                    )
                    
                    if node:
                        self.completed_nodes.append(node)
                    
                    # Remove from active agents
                    if agent_id in self.active_agents:
                        del self.active_agents[agent_id]
                    
                except asyncio.TimeoutError:
                    continue
                except Exception as e:
                    logger.error(f"Error monitoring completions: {e}")
        
        except asyncio.CancelledError:
            logger.info("Stopped monitoring completions")
    
    async def run_mcts_exploration(
        self,
        audio_file: Path,
        max_concurrent: int = config.MAX_CONCURRENT_AGENTS
    ) -> bool:
        """
        Run MCTS exploration with async agent swarm.
        
        Args:
            audio_file: Path to audio file
            max_concurrent: Maximum concurrent agents
            
        Returns:
            True if successful
        """
        agent_counter = 0
        
        while True:
            # Check if we can spawn more agents
            if len(self.active_agents) >= max_concurrent:
                await asyncio.sleep(0.5)
                continue
            
            # Select best node to explore
            node = await self.select_best_node()
            
            if not node:
                # No more pending nodes
                if len(self.active_agents) == 0:
                    # All done!
                    logger.info("All nodes explored and all agents completed!")
                    return True
                else:
                    # Wait for active agents to finish
                    await asyncio.sleep(1.0)
                    continue
            
            # Spawn agent for this node
            agent_id = f"agent_{int(time.time()*1000)}_{agent_counter}"
            agent_counter += 1
            
            task = await self.spawn_agent(
                agent_id=agent_id,
                node_id=node['node_id'],
                input_audio_path=audio_file
            )
            
            if not task:
                logger.warning(f"Failed to spawn agent for node {node['node_id']}")
            
            # Small delay to avoid overwhelming the system
            await asyncio.sleep(0.1)
    
    async def get_best_solution(self) -> Optional[Dict]:
        """
        Get the best solution from all completed nodes.
        
        Returns:
            Best solution metadata or None
        """
        if not self.completed_nodes:
            logger.warning("No completed solutions found")
            return None
        
        best_node = max(self.completed_nodes, key=lambda n: n.get('reward', float('-inf')))
        
        logger.info(f"Best solution: node {best_node['node_id']} with reward {best_node.get('reward', 0):.2f}")
        
        # Publish solution found event
        await publish_solution_found(
            best_node['node_id'],
            best_node.get('reward', 0),
            best_node.get('output_file', ''),
            'coordinator'
        )
        
        return best_node
    
    async def run(
        self,
        audio_file: Path,
        user_goal: str
    ) -> Optional[Dict]:
        """
        Main async execution loop for coordinator agent.
        
        Args:
            audio_file: Path to audio file to process
            user_goal: User's stated objective
            
        Returns:
            Best solution dictionary or None
        """
        logger.info("=" * 80)
        logger.info("ASYNC COORDINATOR AGENT STARTING")
        logger.info("=" * 80)
        
        try:
            # Subscribe to completion events
            await self.subscribe_to_completions()
            
            # Start monitoring completions in background
            monitor_task = asyncio.create_task(self.monitor_completions())
            
            # Step 1: Analyze goal
            analysis = await self.analyze_goal(audio_file, user_goal)
            
            # Step 2: Create MCTS tree
            root = await self.create_mcts_tree(audio_file, user_goal, analysis)
            if not root:
                logger.error("Failed to create MCTS tree")
                monitor_task.cancel()
                return None
            
            # Step 3: MCTS exploration with async agent swarm
            logger.info("Starting async MCTS exploration with agent swarm...")
            
            success = await self.run_mcts_exploration(audio_file)
            
            if not success:
                logger.error("MCTS exploration failed")
                monitor_task.cancel()
                return None
            
            # Step 4: Get best solution
            best_solution = await self.get_best_solution()
            
            # Stop monitoring
            monitor_task.cancel()
            
            if best_solution:
                logger.info("=" * 80)
                logger.info("ASYNC MCTS EXPLORATION COMPLETE")
                logger.info(f"Best Solution: {best_solution.get('action')}")
                logger.info(f"Reward: {best_solution.get('reward', 0):.2f}")
                logger.info(f"Output: {best_solution.get('output_file')}")
                logger.info(f"Total nodes explored: {len(self.completed_nodes)}")
                logger.info("=" * 80)
            
            return best_solution
        
        except Exception as e:
            logger.error(f"Coordinator agent failed: {e}")
            return None
