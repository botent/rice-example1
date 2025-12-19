"""
Configuration settings for the agentic MCTS audio drum separation system.
"""
import os
import math
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Project directories
PROJECT_ROOT = Path(__file__).parent
INPUTS_DIR = PROJECT_ROOT / "inputs"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
TEMP_DIR = PROJECT_ROOT / "temp"
CACHE_DIR = PROJECT_ROOT / "cache"

# Ensure directories exist
for dir_path in [INPUTS_DIR, OUTPUTS_DIR, TEMP_DIR, CACHE_DIR]:
    dir_path.mkdir(exist_ok=True)

# RiceDB Configuration (Docker)
RICEDB_HOST = "localhost"  # Docker container on localhost
RICEDB_HTTP_PORT = 3000
RICEDB_GRPC_PORT = 50051  # gRPC port exposed by Docker
RICEDB_TRANSPORT = "grpc"  # Use gRPC for Docker

# RiceDB Authentication
COORDINATOR_USERNAME = "coordinator_main"
COORDINATOR_PASSWORD = "secure_coordinator_pw_2024"
SUB_AGENT_PASSWORD_PREFIX = "agent_secure_pw_"

# Google Gemini Configuration
GEMINI_MODEL = "gemini-2.0-flash-exp"  # Updated to available model
GEMINI_API_KEY = os.environ.get("GOOGLE_API_KEY")

# MCTS Parameters
MCTS_EXPLORATION_CONSTANT = math.sqrt(2)  # UCT exploration parameter (√2)
MCTS_MAX_AGENTS = 10  # Maximum number of parallel sub-agents
MCTS_MAX_ITERATIONS = 50  # Maximum MCTS iterations
MCTS_SIMULATION_TIMEOUT = 300  # 5 minutes per audio processing task

# Audio Processing Configuration
AUDIO_SAMPLE_RATE = 44100
AUDIO_FORMAT = "wav"

# Demucs Models to explore
DEMUCS_MODELS = [
    "htdemucs",      # Hybrid Transformer Demucs (4 stems)
    "htdemucs_ft",   # Fine-tuned version
    "htdemucs_6s",   # 6-stem version for finer control
]

# Parameter variations for exploration
DEMUCS_PARAM_VARIATIONS = [
    {"overlap": 0.25, "shifts": 1},   # Fast, lower quality
    {"overlap": 0.25, "shifts": 5},   # Balanced
    {"overlap": 0.5, "shifts": 10},   # Slow, higher quality
]

# Reward function weights
REWARD_SDR_WEIGHT = 0.7      # Signal-to-Distortion Ratio weight
REWARD_CLARITY_WEIGHT = 0.3  # Perceptual clarity weight

# Quality thresholds
MIN_SDR_THRESHOLD = 5.0  # dB - minimum acceptable SDR for drum removal
PRUNING_THRESHOLD = 3.0  # dB - prune branches below this SDR

# Agent behavior (Async Swarm)
AGENT_HEARTBEAT_INTERVAL = 1.0    # seconds - agent heartbeat
AGENT_MAX_RETRIES = 3             # number of retries on failure
AGENT_RETRY_DELAY = 5.0           # seconds - delay between retries
AGENT_EVENT_BUFFER_SIZE = 100     # max events in queue
AGENT_LEARNING_REALTIME = True    # real-time learning vs checkpoint

# Event Bus Configuration
EVENT_BUS_TYPE = "memory"         # memory, redis, or kafka
EVENT_TOPICS = {
    'node_update': 'mcts.node.update',
    'agent_complete': 'mcts.agent.complete',
    'solution_found': 'mcts.solution.found',
    'learning_event': 'mcts.learning',
}

# Async Configuration
MAX_CONCURRENT_AGENTS = 10        # Max async agents running
AGENT_TIMEOUT = 300               # seconds - agent execution timeout

# Logging
LOG_LEVEL = "DEBUG"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
