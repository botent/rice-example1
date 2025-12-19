# Agentic MCTS Audio Drum Separation System

An intelligent multi-agent system that uses Monte Carlo Tree Search (MCTS) to explore and find optimal drum separation solutions for audio files. Powered by RiceDB for state management, Google Gemini for agent intelligence, and Demucs for audio processing.

## 🎯 Overview

This system implements an agentic approach to audio drum separation where:

1. **Agent 1 (Coordinator)**: Analyzes your goal and generates all possible solution combinations
2. **RiceDB**: Acts as a state machine where agents store and retrieve their progress
3. **Sub-Agents**: Work in a swarm-like environment, learning from each other's attempts
4. **MCTS Algorithm**: Intelligently explores the solution space to find the best approach

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Main Orchestrator                        │
│                  (main_orchestrator.py)                      │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│                  Coordinator Agent (Agent 1)                 │
│                  (coordinator_agent.py)                      │
│  • Analyzes user goal with Gemini                           │
│  • Generates solution space (models + params)                │
│  • Creates MCTS tree in RiceDB                               │
│  • Spawns sub-agents                                         │
│  • Monitors progress & selects best solution                 │
└──────────────┬──────────────────────────────────────────────┘
               │
               ├───► RiceDB State Manager ◄───┐
               │    (ricedb_state_manager.py)  │
               │    • MCTS node CRUD            │
               │    • UCT score calculation     │
               │    • Backpropagation           │
               │                                │
               ▼                                │
┌──────────────────────────────┐              │
│     Sub-Agent Workers        │              │
│  (sub_agent_worker.py)       │              │
│  • Retrieve assigned node ───┼──────────────┘
│  • Learn from sibling agents │
│  • Process audio with Demucs │
│  • Update progress to RiceDB │
│  • Backpropagate rewards     │
└──────────┬───────────────────┘
           │
           ▼
┌──────────────────────────────┐
│      Audio Processor          │
│   (audio_processor.py)        │
│   • Demucs drum separation    │
│   • Quality metrics (SDR)     │
│   • Reward calculation        │
└───────────────────────────────┘
```

## 📁 Project Structure

```
rice-example1/
├── main_orchestrator.py          # Entry point
├── coordinator_agent.py           # Agent 1 - MCTS coordinator
├── ricedb_state_manager.py       # RiceDB interface for MCTS
├── audio_processor.py             # Demucs integration
├── llm_handler.py                 # Google Gemini integration
├── config.py                      # Configuration settings
├── agents/
│   └── sub_agent_worker.py       # Sub-agent implementation
├── inputs/                        # Place your audio files here
├── outputs/                       # Processed audio outputs
├── temp/                          # Temporary processing files
├── cache/                         # Model cache
├── pyproject.toml                 # Dependencies
└── README.md                      # This file
```

## 🚀 Getting Started

### Prerequisites

1. **Python 3.12+** with `uv` package manager
2. **RiceDB Server** running locally:

   ```bash
   # gRPC (recommended)
   cargo run --bin ricedb-server-grpc --features grpc-server

   # Or HTTP
   cargo run --example http_server --features http-server
   ```

3. **Google API Key** for Gemini

### Installation

1. Clone and navigate to the project:

   ```bash
   cd /Users/anilp/Code/rice-example1
   ```

2. Set up your Google API key:

   ```bash
   echo "GOOGLE_API_KEY=your_api_key_here" > .env
   export GOOGLE_API_KEY=your_api_key_here
   ```

3. Install dependencies:

   ```bash
   uv sync
   ```

4. Place your audio files (WAV, MP3, FLAC, OGG) in the `inputs/` directory

### Usage

#### 🚀 Async Version (Recommended - True Agentic Swarm)

The async version provides **real-time event-driven agent coordination** with pub/sub learning:

```bash
# Basic usage (recommended for Docker RiceDB)
python async_main_orchestrator.py

# Process specific file
python async_main_orchestrator.py --input-file inputs/song.wav

# Custom goal
python async_main_orchestrator.py --goal "Remove all percussive elements for remixing"

# Adjust concurrent agents
python async_main_orchestrator.py --max-agents 10

# Debug mode
python async_main_orchestrator.py --debug
```

**Requires RiceDB in Docker:**

```bash
docker run -p 50051:50051 ricedb-server-grpc
```

> **✨ Key Benefits**: Real-time learning, event-driven coordination, 10x less memory, true async parallelism. See [ASYNC_ARCHITECTURE.md](ASYNC_ARCHITECTURE.md) for details.

---

#### 🔄 Original Version (Batch Processing)

The original version uses process-based agents with polling:

```bash
# Basic usage (process all files in inputs/)
python main_orchestrator.py

# Process a specific file
python main_orchestrator.py --input-file inputs/song.wav

# Custom goal
python main_orchestrator.py --goal "Remove all percussive elements for remixing"

# Adjust MCTS parameters
python main_orchestrator.py --max-iterations 20 --max-agents 5

# Debug mode
python main_orchestrator.py --debug
```

## 🧠 How It Works

### 1. Goal Analysis

The coordinator agent uses Gemini to analyze your audio processing goal and understand what needs to be done.

### 2. Solution Space Generation

Gemini generates all possible combinations of:

- **Models**: htdemucs, htdemucs_ft, htdemucs_6s
- **Parameters**: overlap (0.25, 0.5), shifts (1, 5, 10)

### 3. MCTS Tree Creation

The coordinator creates a tree in RiceDB:

```
Root (User Goal)
├── Action: htdemucs + overlap=0.25 + shifts=1
├── Action: htdemucs + overlap=0.25 + shifts=5
├── Action: htdemucs_ft + overlap=0.5 + shifts=10
└── ... (more combinations)
```

### 4. Agent Swarm Execution

- Coordinator uses **UCT (Upper Confidence Bound for Trees)** to select promising nodes
- Spawns sub-agents to process each selected action
- Sub-agents:
  - Search RiceDB for similar attempts
  - Learn from other agents' successes/failures
  - Execute Demucs with assigned parameters
  - Compute quality metrics (SDR, energy reduction, etc.)
  - Report progress and results back to RiceDB

### 5. Reward Calculation

```python
reward = (0.7 × SDR_estimate) + (0.3 × energy_reduction) - time_penalty
```

### 6. Backpropagation

Rewards propagate up the MCTS tree, updating visit counts and scores for better future selection.

### 7. Best Solution Selection

After exploration, the coordinator selects the solution with the highest reward.

## 🎛️ Configuration

Edit `config.py` to customize:

```python
# MCTS Parameters
MCTS_EXPLORATION_CONSTANT = math.sqrt(2)  # UCT exploration
MCTS_MAX_AGENTS = 10                       # Parallel agents
MCTS_MAX_ITERATIONS = 50                   # Max iterations

# Demucs Models
DEMUCS_MODELS = ["htdemucs", "htdemucs_ft", "htdemucs_6s"]

# Reward Weights
REWARD_SDR_WEIGHT = 0.7
REWARD_CLARITY_WEIGHT = 0.3
```

## 📊 Quality Metrics

The system computes several metrics:

1. **SDR (Signal-to-Distortion Ratio)**: How well drums were removed
2. **Energy Reduction**: Percentage of energy removed (drums are high-energy)
3. **Spectral Centroid Shift**: Frequency characteristic changes
4. **Zero Crossing Rate Reduction**: Percussive content indicator

## 🔍 Monitoring

During execution, you'll see:

- Agent spawning and completion logs
- MCTS iteration progress
- Quality metrics for each attempt
- Best solution selection

Example output:

```
Agent agent_1234_0 completed successfully
  Reward: 12.45
  SDR: 8.2 dB
  Energy reduction: 35%
  Processing time: 23.4s
```

## 🎵 Example Use Case

**Goal**: Remove drums to practice drumming along to your favorite songs

1. Place `my_song.wav` in `inputs/`
2. Run: `python main_orchestrator.py`
3. System will:
   - Analyze the audio
   - Explore 9+ solution combinations
   - Sub-agents learn from each other
   - Select the best drum-removed version
4. Find result in `outputs/best_result_no_drums.wav`

## 🛠️ Troubleshooting

**"Failed to connect to RiceDB"**

- Ensure RiceDB server is running on localhost:50051 (gRPC) or :3000 (HTTP)

**"GOOGLE_API_KEY not set"**

- Export the environment variable or add to .env file

**"No audio files found"**

- Add WAV, MP3, FLAC, or OGG files to the `inputs/` directory

**Demucs errors**

- First run downloads models (~300MB), be patient
- Check internet connection for model download

## 📝 Advanced Features

### Custom Agent Strategies

Modify `sub_agent_worker.py` to implement custom learning strategies.

### Quality Metrics

Add your own metrics in `audio_processor.py`:

```python
def compute_custom_metric(self, audio):
    # Your metric here
    pass
```

### Solution Space

Extend the solution space in `coordinator_agent.py` to explore more models or parameters.

## 🤝 Contributing

This is an experimental system. Contributions welcome!

## 📄 License

See LICENSE file for details.

## 🙏 Acknowledgments

- **RiceDB**: Vector-graph database for state management
- **Google Gemini**: LLM intelligence for agents
- **Demucs**: State-of-the-art music source separation
- **MCTS**: Classic algorithm adapted for agent swarms
