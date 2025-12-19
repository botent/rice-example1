"""
RiceDB State Manager for MCTS node operations.
Handles all interactions with RiceDB for state persistence and retrieval.
"""
import time
import uuid
import math
import logging
from typing import Dict, List, Optional, Any
from ricedb import RiceDBClient
from ricedb.exceptions import RiceDBError, ConnectionError, AuthenticationError
import config

logger = logging.getLogger(__name__)


class MCTSNode:
    """Representation of an MCTS node."""
    
    def __init__(
        self,
        node_id: str,
        node_type: str,
        parent_id: Optional[str] = None,
        action: Optional[str] = None,
        metadata: Optional[Dict] = None
    ):
        self.node_id = node_id
        self.node_type = node_type  # root, action, solution, failure
        self.parent_id = parent_id
        self.action = action
        self.visits = 0
        self.reward = 0.0
        self.metadata = metadata or {}
        self.children = []
        
    def to_dict(self) -> Dict:
        """Convert node to dictionary for RiceDB storage."""
        return {
            'node_id': self.node_id,
            'node_type': self.node_type,
            'parent_id': self.parent_id,
            'action': self.action,
            'visits': self.visits,
            'reward': self.reward,
            'children': self.children,
            'metadata': self.metadata
        }


class RiceDBStateManager:
    """Manages MCTS state persistence in RiceDB."""
    
    def __init__(
        self,
        host: str = config.RICEDB_HOST,
        http_port: int = config.RICEDB_HTTP_PORT,
        grpc_port: int = config.RICEDB_GRPC_PORT,
        transport: str = config.RICEDB_TRANSPORT
    ):
        """Initialize RiceDB client and connection."""
        self.client = RiceDBClient(
            host=host,
            port=grpc_port if transport == "grpc" else http_port,
            transport=transport
        )
        self.user_id = None
        self.token = None
        self.connected = False
        
        logger.info(f"RiceDB State Manager initialized (transport={transport})")
    
    def connect(self) -> bool:
        """Connect to RiceDB server."""
        try:
            if self.client.connect():
                self.connected = True
                transport_info = self.client.get_transport_info()
                logger.info(f"Connected to RiceDB via {transport_info['type'].upper()}")
                return True
            return False
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False
    
    def authenticate(self, username: str, password: str, register: bool = True) -> bool:
        """
        Authenticate with RiceDB (register if needed, then login).
        
        Args:
            username: Username for authentication
            password: Password for authentication
            register: If True, attempt registration before login
            
        Returns:
            True if authentication successful
        """
        try:
            # Try to register (will fail if user exists, which is fine)
            if register:
                try:
                    self.user_id = self.client.register(username, password)
                    logger.info(f"User '{username}' registered (ID: {self.user_id})")
                except Exception as e:
                    if "already exists" in str(e).lower() or "already_exists" in str(e).lower():
                        logger.info(f"User '{username}' already exists")
                    else:
                        logger.warning(f"Registration warning: {e}")
            
            # Login to get token
            self.token = self.client.login(username, password)
            logger.info(f"User '{username}' logged in successfully")
            
            # Store user_id if not set during registration
            if self.user_id is None:
                self.user_id = 1  # Fallback, token contains actual user_id
            
            return True
            
        except Exception as e:
            logger.error(f"Authentication failed: {e}")
            return False
    
    def create_root_node(
        self,
        audio_filename: str,
        user_goal: str,
        analysis: str
    ) -> Optional[MCTSNode]:
        """
        Create the root MCTS node for a new problem.
        
        Args:
            audio_filename: Name of the audio file being processed
            user_goal: User's stated objective
            analysis: LLM analysis of the goal
            
        Returns:
            Created MCTSNode or None if failed
        """
        node_id = f"mcts_root_{uuid.uuid4().hex[:8]}"
        
        node = MCTSNode(
            node_id=node_id,
            node_type="root",
            parent_id=None,
            action=None,
            metadata={
                'audio_filename': audio_filename,
                'user_goal': user_goal,
                'analysis': analysis,
                'timestamp': time.time(),
                'status': 'initialized'
            }
        )
        
        try:
            # Insert root node into RiceDB
            text_content = f"MCTS Root: {user_goal} for {audio_filename}"
            
            # Flatten metadata structure
            node_dict = node.to_dict()
            storage_metadata = {
                **{k: v for k, v in node_dict.items() if k != 'metadata'},
                **node_dict.get('metadata', {}),  # Flatten inner metadata to top level
                'text': text_content,
                'mcts_role': 'root'
            }
            
            self.client.insert_text(
                node_id=hash(node_id) % (2**31),  # Convert to integer node_id
                text=text_content,
                metadata=storage_metadata,
                user_id=self.user_id
            )
            
            logger.info(f"Created root node: {node_id}")
            return node
            
        except Exception as e:
            logger.error(f"Failed to create root node: {e}")
            return None
    
    def create_action_node(
        self,
        parent_id: str,
        action: str,
        action_params: Dict
    ) -> Optional[MCTSNode]:
        """
        Create an action node representing a solution attempt.
        
        Args:
            parent_id: Parent node ID in the MCTS tree
            action: Description of the action (e.g., "apply_htdemucs")
            action_params: Parameters for the action
            
        Returns:
            Created MCTSNode or None if failed
        """
        node_id = f"mcts_action_{uuid.uuid4().hex[:8]}"
        
        node = MCTSNode(
            node_id=node_id,
            node_type="action",
            parent_id=parent_id,
            action=action,
            metadata={
                'action_params': action_params,
                'timestamp': time.time(),
                'status': 'pending',
                'agent_id': None  # Will be assigned when agent picks it up
            }
        )
        
        try:
            text_content = f"Action: {action} with params {action_params}"
            
            # Flatten metadata structure
            node_dict = node.to_dict()
            storage_metadata = {
                **{k: v for k, v in node_dict.items() if k != 'metadata'},
                **node_dict.get('metadata', {}),  # Flatten inner metadata to top level
                'text': text_content,
                'mcts_role': 'action'
            }
            
            self.client.insert_text(
                node_id=hash(node_id) % (2**31),
                text=text_content,
                metadata=storage_metadata,
                user_id=self.user_id
            )
            
            logger.info(f"Created action node: {node_id} for {action}")
            return node
            
        except Exception as e:
            logger.error(f"Failed to create action node: {e}")
            return None
    
    def update_node(
        self,
        node_id: str,
        updates: Dict
    ) -> bool:
        """
        Update an existing node's metadata.
        
        Args:
            node_id: ID of the node to update
            updates: Dictionary of fields to update
            
        Returns:
            True if successful
        """
        try:
            # In RiceDB, we update by re-inserting with same node_id
            # First, search for the node to get existing data
            results = self.client.search_text(
                query=node_id,
                k=1,
                user_id=self.user_id
            )
            
            if not results:
                logger.warning(f"Node {node_id} not found for update")
                return False
            
            existing_metadata = results[0].get('metadata', {})
            
            # Merge updates
            updated_metadata = {**existing_metadata, **updates}
            updated_metadata['last_updated'] = time.time()
            
            # Re-insert with updated metadata
            text_content = updated_metadata.get('text', f"Node {node_id}")
            
            self.client.insert_text(
                node_id=hash(node_id) % (2**31),
                text=text_content,
                metadata=updated_metadata,
                user_id=self.user_id
            )
            
            logger.debug(f"Updated node {node_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update node {node_id}: {e}")
            return False
    
    def get_node(self, node_id: str) -> Optional[Dict]:
        """
        Retrieve a node by its ID.
        
        Args:
            node_id: ID of the node to retrieve
            
        Returns:
            Node metadata dictionary or None
        """
        try:
            # Search with the node_id and get more results to filter
            # Use a more specific query by including action/root keywords
            results = self.client.search_text(
                query=f"mcts {node_id}",
                k=100,  # Get more results to filter through
                user_id=self.user_id
            )
            
            # Filter to find exact node_id match
            for result in results:
                metadata = result.get('metadata', {})
                if metadata.get('node_id') == node_id:
                    logger.debug(f"Found node {node_id} with status: {metadata.get('status')}")
                    return metadata
            
            # If not found, log available node_ids for debugging
            logger.warning(f"Node {node_id} not found in {len(results)} search results")
            if logger.isEnabledFor(logging.DEBUG) and results:
                found_ids = [r.get('metadata', {}).get('node_id', 'NO_ID') for r in results[:10]]
                logger.debug(f"Available node_ids in results: {found_ids}")
            return None
            
        except Exception as e:
            logger.error(f"Failed to get node {node_id}: {e}")
            return None
    
    def search_nodes(
        self,
        query: str,
        node_type: Optional[str] = None,
        status: Optional[str] = None,
        k: int = 10
    ) -> List[Dict]:
        """
        Search for nodes matching criteria.
        
        Args:
            query: Search query string
            node_type: Filter by node type (root/action/solution/failure)
            status: Filter by status (pending/processing/completed/failed)
            k: Number of results to return
            
        Returns:
            List of matching node metadata dictionaries
        """
        try:
            search_query = query
            if node_type:
                search_query += f" {node_type}"
            if status:
                search_query += f" {status}"
            
            results = self.client.search_text(
                query=search_query,
                k=k,
                user_id=self.user_id
            )
            
            # Filter results based on criteria
            filtered = []
            for result in results:
                metadata = result.get('metadata', {})
                
                if node_type and metadata.get('node_type') != node_type:
                    continue
                if status and metadata.get('status') != status:
                    continue
                    
                filtered.append(metadata)
            
            return filtered
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []
    
    def get_pending_actions(self, k: int = 10) -> List[Dict]:
        """
        Get all pending action nodes.
        
        This uses a broader search to find action nodes, then filters by status.
        """
        try:
            # Search for nodes with "action" or "separate_drums" in their text
            # Use a query that's likely to match the text content
            results = self.client.search_text(
                query="separate_drums action",
                k=k * 3,  # Get more results to filter
                user_id=self.user_id
            )
            
            # Filter for pending action nodes
            pending = []
            for result in results:
                metadata = result.get('metadata', {})
                if (metadata.get('node_type') == 'action' and 
                    metadata.get('status') == 'pending'):
                    pending.append(metadata)
                    if len(pending) >= k:
                        break
            
            logger.debug(f"Found {len(pending)} pending action nodes")
            return pending
            
        except Exception as e:
            logger.error(f"Failed to get pending actions: {e}")
            return []
    
    def calculate_uct_score(
        self,
        node_metadata: Dict,
        parent_visits: int
    ) -> float:
        """
        Calculate UCT (Upper Confidence Bound for Trees) score for node selection.
        
        Args:
            node_metadata: Node metadata containing visits and reward
            parent_visits: Number of visits to parent node
            
        Returns:
            UCT score (higher is better for selection)
        """
        visits = node_metadata.get('visits', 0)
        reward = node_metadata.get('reward', 0.0)
        
        if visits == 0:
            return float('inf')  # Prioritize unexplored nodes
        
        # UCT formula: exploitation + exploration
        exploitation = reward / visits
        exploration = config.MCTS_EXPLORATION_CONSTANT * math.sqrt(
            math.log(parent_visits) / visits
        )
        
        return exploitation + exploration
    
    def backpropagate(
        self,
        node_id: str,
        reward: float
    ) -> bool:
        """
        Backpropagate reward up the MCTS tree.
        
        Args:
            node_id: Starting node ID
            reward: Reward value to propagate
            
        Returns:
            True if successful
        """
        try:
            current_id = node_id
            
            while current_id:
                # Get current node
                node = self.get_node(current_id)
                if not node:
                    logger.warning(f"Node {current_id} not found during backpropagation")
                    break
                
                # Update visits and reward
                visits = node.get('visits', 0) + 1
                total_reward = node.get('reward', 0.0) + reward
                
                self.update_node(current_id, {
                    'visits': visits,
                    'reward': total_reward
                })
                
                logger.debug(f"Backpropagated to {current_id}: visits={visits}, reward={total_reward}")
                
                # Move to parent
                current_id = node.get('parent_id')
            
            return True
            
        except Exception as e:
            logger.error(f"Backpropagation failed: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from RiceDB."""
        try:
            self.client.disconnect()
            self.connected = False
            logger.info("Disconnected from RiceDB")
        except Exception as e:
            logger.warning(f"Disconnect warning: {e}")
