"""
Coordinator Agent (Agent 1) for MCTS-based audio processing.
Analyzes goals, generates solution space, manages MCTS tree, and spawns sub-agents.
"""
import json
import time
import logging
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import multiprocessing as mp

from ricedb_state_manager import RiceDBStateManager, MCTSNode
from audio_processor import AudioProcessor
from llm_handler import LLMHandler
import config

logger = logging.getLogger(__name__)


class CoordinatorAgent:
    """
    Main coordinator agent that orchestrates MCTS exploration.
    Agent 1 in the system hierarchy.
    """
    
    def __init__(
        self,
        state_manager: RiceDBStateManager,
        audio_processor: AudioProcessor,
        llm_handler: LLMHandler
    ):
        """
        Initialize coordinator agent.
        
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
        self.active_agents = []
        self.completed_nodes = []
        
        logger.info("Coordinator Agent initialized")
    
    def authenticate(self) -> bool:
        """Authenticate coordinator with RiceDB."""
        return self.state_manager.authenticate(
            username=config.COORDINATOR_USERNAME,
            password=config.COORDINATOR_PASSWORD,
            register=True
        )
    
    def analyze_goal(self, audio_file: Path, user_goal: str) -> str:
        """
        Analyze user's goal using LLM.
        
        Args:
            audio_file: Path to audio file
            user_goal: User's stated objective
            
        Returns:
            Detailed goal analysis
        """
        logger.info(f"Analyzing goal: '{user_goal}' for {audio_file.name}")
        
        analysis = self.llm.analyze_audio_goal(
            audio_filename=audio_file.name,
            user_goal=user_goal
        )
        
        logger.info(f"Goal analysis completed: {len(analysis)} chars")
        return analysis
    
    def generate_solution_space(self, analysis: str) -> Dict:
        """
        Generate comprehensive solution space using LLM.
        
        Args:
            analysis: Goal analysis from LLM
            
        Returns:
            Solution space dictionary
        """
        logger.info("Generating solution space...")
        
        solution_json = self.llm.generate_solution_space(analysis)
        
        try:
            # Parse JSON response
            solution_space = json.loads(solution_json)
            logger.info(f"Solution space generated with {len(solution_space.get('models', []))} models "
                       f"and {len(solution_space.get('parameter_variations', []))} parameter sets")
            return solution_space
        
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse solution space JSON: {e}")
            # Fallback to predefined solution space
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
                    "params": params,
                    "rationale": f"overlap={params['overlap']}, shifts={params['shifts']}",
                    "expected_outcome": "balanced quality/speed"
                }
                for params in config.DEMUCS_PARAM_VARIATIONS
            ],
            "quality_metrics": ["sdr", "energy_reduction", "spectral_quality"],
            "expected_challenges": ["drum bleed", "artifact introduction"]
        }
    
    def create_mcts_tree(
        self,
        audio_file: Path,
        user_goal: str,
        analysis: str
    ) -> Optional[MCTSNode]:
        """
        Create MCTS tree with root and initial action nodes.
        
        Args:
            audio_file: Path to audio file
            user_goal: User's objective
            analysis: Goal analysis
            
        Returns:
            Root node or None if failed
        """
        logger.info("Creating MCTS tree...")
        
        # Create root node
        self.root_node = self.state_manager.create_root_node(
            audio_filename=audio_file.name,
            user_goal=user_goal,
            analysis=analysis
        )
        
        if not self.root_node:
            logger.error("Failed to create root node")
            return None
        
        # Generate solution space
        self.solution_space = self.generate_solution_space(analysis)
        
        # Create action nodes for all model/parameter combinations
        action_nodes_created = 0
        
        for model_info in self.solution_space.get('models', []):
            model = model_info['name']
            
            for param_set in self.solution_space.get('parameter_variations', []):
                params = param_set['params']
                
                # Create action description
                action = f"separate_drums_{model}"
                
                # Full parameters for this action
                action_params = {
                    'model': model,
                    'overlap': params['overlap'],
                    'shifts': params['shifts'],
                    'expected_quality': model_info.get('expected_quality', 'medium')
                }
                
                # Create action node
                action_node = self.state_manager.create_action_node(
                    parent_id=self.root_node.node_id,
                    action=action,
                    action_params=action_params
                )
                
                if action_node:
                    self.root_node.children.append(action_node.node_id)
                    action_nodes_created += 1
        
        # Update root node with children
        self.state_manager.update_node(
            self.root_node.node_id,
            {'children': self.root_node.children}
        )
        
        logger.info(f"MCTS tree created with {action_nodes_created} action nodes")
        
        return self.root_node
    
    def select_best_node(self) -> Optional[Dict]:
        """
        Select the best node to explore using UCT algorithm.
        
        Returns:
            Node metadata dictionary or None
        """
        # Get all pending action nodes
        pending_nodes = self.state_manager.get_pending_actions(k=20)
        
        if not pending_nodes:
            logger.info("No pending nodes to explore")
            return None
        
        # Get root node visits for UCT calculation
        root_metadata = self.state_manager.get_node(self.root_node.node_id)
        root_visits = root_metadata.get('visits', 1)
        
        # Calculate UCT scores for all pending nodes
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
    
    def spawn_agent(
        self,
        agent_id: str,
        node_id: str,
        input_audio_path: Path
    ) -> Optional[subprocess.Popen]:
        """
        Spawn a sub-agent to process a node.
        
        Args:
            agent_id: Unique agent identifier
            node_id: MCTS node ID to process
            input_audio_path: Path to input audio
            
        Returns:
            Subprocess handle or None
        """
        try:
            # Build command to run sub-agent
            cmd = [
                sys.executable,
                str(Path(__file__).parent / "agents" / "sub_agent_worker.py"),
                "--agent-id", agent_id,
                "--node-id", node_id,
                "--input-audio", str(input_audio_path)
            ]
            
            logger.info(f"Spawning agent {agent_id} for node {node_id}")
            
            # Start subprocess
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            self.active_agents.append({
                'agent_id': agent_id,
                'node_id': node_id,
                'process': process,
                'start_time': time.time()
            })
            
            logger.info(f"Agent {agent_id} spawned successfully (PID: {process.pid})")
            
            return process
        
        except Exception as e:
            logger.error(f"Failed to spawn agent: {e}")
            return None
    
    def monitor_agents(self) -> Tuple[List[str], List[str]]:
        """
        Monitor active agents and check for completion.
        
        Returns:
            Tuple of (completed_agent_ids, failed_agent_ids)
        """
        completed = []
        failed = []
        
        for agent_info in self.active_agents[:]:  # Copy list to allow modification
            process = agent_info['process']
            agent_id = agent_info['agent_id']
            node_id = agent_info['node_id']
            
            # Check if process has finished
            returncode = process.poll()
            
            if returncode is not None:
                # Process finished
                self.active_agents.remove(agent_info)
                
                if returncode == 0:
                    completed.append(agent_id)
                    logger.info(f"Agent {agent_id} completed successfully")
                else:
                    failed.append(agent_id)
                    logger.warning(f"Agent {agent_id} failed with code {returncode}")
                
                # Get node status from RiceDB
                node = self.state_manager.get_node(node_id)
                if node and node.get('status') == 'completed':
                    self.completed_nodes.append(node)
            
            # Check for timeout
            elif time.time() - agent_info['start_time'] > config.MCTS_SIMULATION_TIMEOUT:
                logger.warning(f"Agent {agent_id} timed out, terminating...")
                process.terminate()
                process.wait(timeout=5)
                self.active_agents.remove(agent_info)
                failed.append(agent_id)
        
        return completed, failed
    
    def run_mcts_iteration(self, audio_file: Path) -> bool:
        """
        Run one iteration of MCTS: selection, expansion (spawn agent), simulation (agent work).
        
        Args:
            audio_file: Path to audio file
            
        Returns:
            True if iteration successful
        """
        # Check if we've hit agent limit
        if len(self.active_agents) >= config.MCTS_MAX_AGENTS:
            logger.debug(f"Max agents ({config.MCTS_MAX_AGENTS}) already active, waiting...")
            time.sleep(1)
            return True
        
        # Select best node to explore
        node = self.select_best_node()
        
        if not node:
            return False
        
        # Generate unique agent ID
        agent_id = f"agent_{int(time.time()*1000)}_{len(self.active_agents)}"
        
        # Spawn agent for this node
        process = self.spawn_agent(
            agent_id=agent_id,
            node_id=node['node_id'],
            input_audio_path=audio_file
        )
        
        return process is not None
    
    def get_best_solution(self) -> Optional[Dict]:
        """
        Get the best solution from all completed nodes.
        
        Returns:
            Best solution metadata or None
        """
        if not self.completed_nodes:
            logger.warning("No completed solutions found")
            return None
        
        # Find node with highest reward
        best_node = max(self.completed_nodes, key=lambda n: n.get('reward', float('-inf')))
        
        logger.info(f"Best solution: node {best_node['node_id']} with reward {best_node.get('reward', 0):.2f}")
        
        return best_node
    
    def run(
        self,
        audio_file: Path,
        user_goal: str,
        max_iterations: int = config.MCTS_MAX_ITERATIONS
    ) -> Optional[Dict]:
        """
        Main execution loop for coordinator agent.
        
        Args:
            audio_file: Path to audio file to process
            user_goal: User's stated objective
            max_iterations: Maximum MCTS iterations
            
        Returns:
            Best solution dictionary or None
        """
        logger.info("=" * 80)
        logger.info("COORDINATOR AGENT STARTING")
        logger.info("=" * 80)
        
        try:
            # Step 1: Analyze goal
            analysis = self.analyze_goal(audio_file, user_goal)
            
            # Step 2: Create MCTS tree
            root = self.create_mcts_tree(audio_file, user_goal, analysis)
            if not root:
                logger.error("Failed to create MCTS tree")
                return None
            
            # Step 3: MCTS exploration loop
            logger.info(f"Starting MCTS exploration (max {max_iterations} iterations)...")
            
            iteration = 0
            while iteration < max_iterations:
                iteration += 1
                
                # Run one MCTS iteration
                success = self.run_mcts_iteration(audio_file)
                
                # Monitor agents
                completed, failed = self.monitor_agents()
                
                if completed:
                    logger.info(f"Iteration {iteration}: {len(completed)} agents completed, "
                               f"{len(self.active_agents)} active")
                
                # Check if all nodes explored
                pending = self.state_manager.get_pending_actions(k=1)
                if not pending and len(self.active_agents) == 0:
                    logger.info("All nodes explored!")
                    break
                
                # Sleep briefly
                time.sleep(0.5)
            
            # Wait for remaining agents to finish
            logger.info("Waiting for remaining agents to complete...")
            while self.active_agents:
                self.monitor_agents()
                time.sleep(1)
            
            # Step 4: Get best solution
            best_solution = self.get_best_solution()
            
            if best_solution:
                logger.info("=" * 80)
                logger.info("MCTS EXPLORATION COMPLETE")
                logger.info(f"Best Solution: {best_solution.get('action')}")
                logger.info(f"Reward: {best_solution.get('reward', 0):.2f}")
                logger.info(f"Output: {best_solution.get('output_file')}")
                logger.info(f"Total nodes explored: {len(self.completed_nodes)}")
                logger.info("=" * 80)
            
            return best_solution
        
        except Exception as e:
            logger.error(f"Coordinator agent failed: {e}")
            return None
