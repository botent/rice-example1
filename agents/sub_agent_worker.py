"""
Sub-Agent Worker for MCTS audio processing.
Each sub-agent executes a specific solution and reports progress to RiceDB.
"""
import sys
import time
import logging
import argparse
from pathlib import Path
from typing import Dict, Optional

from ricedb_state_manager import RiceDBStateManager
from audio_processor import AudioProcessor
from llm_handler import LLMHandler
import config

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT
)
logger = logging.getLogger(__name__)


class SubAgentWorker:
    """Worker agent that processes audio according to assigned MCTS node."""
    
    def __init__(
        self,
        agent_id: str,
        node_id: str,
        state_manager: RiceDBStateManager,
        audio_processor: AudioProcessor,
        llm_handler: Optional[LLMHandler] = None
    ):
        """
        Initialize sub-agent worker.
        
        Args:
            agent_id: Unique identifier for this agent
            node_id: MCTS node ID this agent will process
            state_manager: RiceDB state manager instance
            audio_processor: Audio processor instance
            llm_handler: Optional LLM handler for analysis
        """
        self.agent_id = agent_id
        self.node_id = node_id
        self.state_manager = state_manager
        self.audio_processor = audio_processor
        self.llm_handler = llm_handler
        self.retry_count = 0
        
        logger.info(f"Sub-agent {agent_id} initialized for node {node_id}")
    
    def authenticate(self) -> bool:
        """Authenticate this agent with RiceDB."""
        username = f"sub_agent_{self.agent_id}"
        password = f"{config.SUB_AGENT_PASSWORD_PREFIX}{self.agent_id}"
        
        return self.state_manager.authenticate(username, password, register=True)
    
    def learn_from_siblings(self) -> Dict:
        """
        Search RiceDB for similar attempts by other agents to learn from them.
        
        Returns:
            Dictionary with learnings from other agents
        """
        try:
            # Get our node to understand what we're trying to do
            our_node = self.state_manager.get_node(self.node_id)
            if not our_node:
                return {}
            
            action = our_node.get('action', '')
            
            # Search for similar action nodes
            similar_nodes = self.state_manager.search_nodes(
                query=f"action {action}",
                node_type="action",
                k=5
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
                logger.info("No similar attempts found - exploring new territory")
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
            
            logger.info(f"Learned from {len(similar_nodes)} similar attempts: "
                       f"{learnings['successful_attempts']} successful, "
                       f"avg reward: {learnings['avg_reward']:.2f}")
            
            return learnings
            
        except Exception as e:
            logger.error(f"Failed to learn from siblings: {e}")
            return {}
    
    def execute_task(self, input_audio_path: Path) -> Optional[Dict]:
        """
        Execute the audio processing task assigned to this node.
        
        Args:
            input_audio_path: Path to input audio file
            
        Returns:
            Results dictionary or None if failed
        """
        try:
            # Get node details
            node = self.state_manager.get_node(self.node_id)
            if not node:
                logger.error(f"Node {self.node_id} not found")
                return None
            
            # Update status to processing
            self.state_manager.update_node(self.node_id, {
                'status': 'processing',
                'agent_id': self.agent_id,
                'start_time': time.time()
            })
            
            # Extract action parameters
            action_params = node.get('action_params', {})
            model = action_params.get('model', 'htdemucs')
            overlap = action_params.get('overlap', 0.25)
            shifts = action_params.get('shifts', 1)
            
            logger.info(f"Processing with model={model}, overlap={overlap}, shifts={shifts}")
            
            # Learn from other agents
            learnings = self.learn_from_siblings()
            
            # Perform audio separation
            output_name = f"{self.agent_id}_{self.node_id}"
            separation_result = self.audio_processor.separate_drums(
                input_file=input_audio_path,
                model=model,
                overlap=overlap,
                shifts=shifts,
                output_name=output_name
            )
            
            if not separation_result:
                logger.error("Audio separation failed")
                return None
            
            # Compute quality metrics
            metrics = self.audio_processor.compute_quality_metrics(
                original_file=input_audio_path,
                separated_file=separation_result['no_drums']
            )
            
            # Calculate reward
            processing_time = separation_result['processing_time']
            reward = self.audio_processor.calculate_reward(metrics, processing_time)
            
            # Prepare results
            results = {
                'status': 'completed',
                'reward': reward,
                'metrics': metrics,
                'processing_time': processing_time,
                'output_file': str(separation_result['final_output']),
                'learnings': learnings,
                'completion_time': time.time()
            }
            
            logger.info(f"Task completed successfully with reward: {reward:.2f}")
            
            return results
            
        except Exception as e:
            logger.error(f"Task execution failed: {e}")
            return None
    
    def report_progress(self, completion: float, message: str):
        """
        Report progress to RiceDB.
        
        Args:
            completion: Completion percentage (0.0-1.0)
            message: Progress message
        """
        try:
            self.state_manager.update_node(self.node_id, {
                'completion': completion,
                'progress_message': message,
                'last_update': time.time()
            })
            logger.debug(f"Progress reported: {completion:.0%} - {message}")
        except Exception as e:
            logger.warning(f"Failed to report progress: {e}")
    
    def run(self, input_audio_path: Path) -> bool:
        """
        Main execution loop for the sub-agent.
        
        Args:
            input_audio_path: Path to input audio file
            
        Returns:
            True if successful
        """
        try:
            logger.info(f"Agent {self.agent_id} starting work on node {self.node_id}")
            
            # Execute the task
            results = self.execute_task(input_audio_path)
            
            if results:
                # Update node with results
                self.state_manager.update_node(self.node_id, results)
                
                # Backpropagate reward
                reward = results['reward']
                self.state_manager.backpropagate(self.node_id, reward)
                
                logger.info(f"Agent {self.agent_id} completed successfully")
                return True
            
            else:
                # Task failed
                self.retry_count += 1
                
                if self.retry_count < config.AGENT_MAX_RETRIES:
                    logger.warning(f"Task failed, retrying ({self.retry_count}/{config.AGENT_MAX_RETRIES})...")
                    time.sleep(config.AGENT_RETRY_DELAY)
                    return self.run(input_audio_path)
                
                else:
                    # Max retries reached, mark as failed
                    self.state_manager.update_node(self.node_id, {
                        'status': 'failed',
                        'error': 'Max retries exceeded',
                        'retry_count': self.retry_count,
                        'completion_time': time.time()
                    })
                    
                    logger.error(f"Agent {self.agent_id} failed after {self.retry_count} retries")
                    return False
        
        except Exception as e:
            logger.error(f"Agent {self.agent_id} encountered fatal error: {e}")
            
            # Mark node as failed
            self.state_manager.update_node(self.node_id, {
                'status': 'failed',
                'error': str(e),
                'completion_time': time.time()
            })
            
            return False


def main():
    """Main entry point for sub-agent worker."""
    parser = argparse.ArgumentParser(description="Sub-Agent Worker for MCTS Audio Processing")
    parser.add_argument("--agent-id", required=True, help="Unique agent identifier")
    parser.add_argument("--node-id", required=True, help="MCTS node ID to process")
    parser.add_argument("--input-audio", required=True, help="Path to input audio file")
    parser.add_argument("--coordinator-user", default=config.COORDINATOR_USERNAME,
                       help="Coordinator username for authentication")
    
    args = parser.parse_args()
    
    try:
        # Initialize components
        state_manager = RiceDBStateManager()
        audio_processor = AudioProcessor()
        
        # Connect to RiceDB
        if not state_manager.connect():
            logger.error("Failed to connect to RiceDB")
            sys.exit(1)
        
        # Create and authenticate agent
        agent = SubAgentWorker(
            agent_id=args.agent_id,
            node_id=args.node_id,
            state_manager=state_manager,
            audio_processor=audio_processor
        )
        
        if not agent.authenticate():
            logger.error("Failed to authenticate agent")
            sys.exit(1)
        
        # Run the agent
        input_path = Path(args.input_audio)
        success = agent.run(input_path)
        
        # Cleanup
        state_manager.disconnect()
        
        sys.exit(0 if success else 1)
    
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
