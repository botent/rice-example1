# System Architecture Summary

## What You Built

An intelligent multi-agent system that uses MCTS (Monte Carlo Tree Search) to find the optimal way to remove drums from audio files. Think of it as having a smart coordinator that spawns worker agents who try different approaches, learn from each other, and report their findings to a central knowledge base (RiceDB).

## Key Components

### 1. Main Orchestrator (`main_orchestrator.py`)

- **Role**: Entry point that ties everything together
- **Responsibilities**:
  - Validates environment
  - Finds audio files in `inputs/`
  - Initializes all components
  - Runs the coordinator agent
  - Displays results

### 2. Coordinator Agent (`coordinator_agent.py`)

- **Role**: "Agent 1" - The smart coordinator
- **Responsibilities**:
  - Uses Gemini AI to understand your goal
  - Generates all possible solution approaches
  - Creates MCTS tree in RiceDB
  - Calculates UCT scores to pick best nodes to explore
  - Spawns sub-agents as separate processes
  - Monitors sub-agent progress
  - Selects final best solution
- **MCTS Algorithm**:
  ```
  1. SELECTION: Pick node with highest UCT score
  2. EXPANSION: Spawn sub-agent to try that solution
  3. SIMULATION: Sub-agent processes audio
  4. BACKPROPAGATION: Update tree with results
  ```

### 3. Sub-Agent Worker (`agents/sub_agent_worker.py`)

- **Role**: Worker bee that processes audio
- **Responsibilities**:

  - Authenticates with RiceDB (each agent gets unique credentials)
  - Retrieves assigned MCTS node
  - **Learns from siblings**: Searches RiceDB for similar attempts
  - Processes audio with Demucs
  - Computes quality metrics
  - Updates progress in RiceDB
  - Backpropagates reward up the tree

- **Learning Mechanism**:
  ```python
  # Before processing, agent searches:
  "Have other agents tried htdemucs with overlap=0.25?"
  # Gets back:
  - 3 successful attempts, avg reward: 12.5
  - 1 failed attempt, error: "timeout"
  - Best params found: {"shifts": 5}
  ```

### 4. RiceDB State Manager (`ricedb_state_manager.py`)

- **Role**: Interface to RiceDB as state machine
- **Responsibilities**:

  - Connect/authenticate with RiceDB
  - CRUD operations for MCTS nodes
  - UCT score calculation
  - Backpropagation logic
  - Search for similar attempts

- **Node Structure**:
  ```python
  {
    'node_id': 'mcts_action_abc123',
    'node_type': 'action',  # root/action/solution/failure
    'parent_id': 'mcts_root_xyz',
    'action': 'separate_drums_htdemucs',
    'action_params': {
      'model': 'htdemucs',
      'overlap': 0.25,
      'shifts': 5
    },
    'visits': 3,
    'reward': 12.5,
    'status': 'completed',
    'metrics': {...},
    'agent_id': 'agent_1234_0'
  }
  ```

### 5. Audio Processor (`audio_processor.py`)

- **Role**: Demucs integration and quality metrics
- **Responsibilities**:
  - Validate audio files
  - Run Demucs drum separation
  - Compute quality metrics (SDR, energy reduction, etc.)
  - Calculate reward for MCTS
- **Quality Metrics**:
  - **SDR**: Signal-to-Distortion Ratio (higher = better separation)
  - **Energy Reduction**: How much "loudness" was removed
  - **Spectral Changes**: Frequency characteristic shifts
  - **ZCR**: Zero-crossing rate (percussive indicator)

### 6. LLM Handler (`llm_handler.py`)

- **Role**: Google Gemini integration
- **Responsibilities**:
  - Analyze user goals
  - Generate solution space
  - Evaluate solution quality (optional)

### 7. Configuration (`config.py`)

- All settings in one place:
  - RiceDB connection
  - MCTS parameters
  - Demucs models to try
  - Reward function weights
  - Agent behavior

## Data Flow

```
User places audio in inputs/
         ↓
Main Orchestrator starts
         ↓
Coordinator analyzes goal with Gemini
         ↓
Coordinator creates MCTS tree in RiceDB
         ↓
    [MCTS LOOP]
         ↓
Coordinator selects best node (UCT)
         ↓
Coordinator spawns Sub-Agent
         ↓
Sub-Agent searches RiceDB for learnings
         ↓
Sub-Agent processes audio with Demucs
         ↓
Sub-Agent computes quality & reward
         ↓
Sub-Agent updates RiceDB
         ↓
Sub-Agent backpropagates reward
         ↓
Coordinator monitors completion
         ↓
    [LOOP until all explored]
         ↓
Coordinator selects best solution
         ↓
Result saved to outputs/
```

## MCTS in Action

Traditional MCTS is for games (chess, Go). Here's how we adapted it:

| Traditional MCTS | Our Agent System           |
| ---------------- | -------------------------- |
| Game state       | Audio processing state     |
| Legal moves      | Model + parameter combos   |
| Simulation       | Sub-agent processing       |
| Win/Loss         | Quality metrics / reward   |
| Backprop scores  | Update node visits/rewards |
| Select best move | Select best audio output   |

**UCT Formula**:

```python
UCT = (reward / visits) + c * sqrt(log(parent_visits) / visits)
       └─ exploitation ─┘   └────────── exploration ──────────┘
```

- High reward → prefer this approach
- Low visits → explore this option
- Balances trying new things vs exploiting known good solutions

## Agent Communication

Agents don't directly talk to each other. They communicate through RiceDB:

```
Sub-Agent A: "I tried htdemucs+overlap=0.25, got reward 10.2"
              [writes to RiceDB]

Sub-Agent B: [reads from RiceDB]
             "Oh, Agent A got 10.2 with those params"
             "I'll try htdemucs_ft with same params"
             [learns and adapts]
```

This is **stigmergy** - indirect coordination through environment.

## Extending the System

### Add New Models

```python
# config.py
DEMUCS_MODELS = [
    "htdemucs",
    "htdemucs_ft",
    "htdemucs_6s",
    "your_custom_model"  # Add here
]
```

### Custom Reward Function

```python
# audio_processor.py
def calculate_reward(self, metrics, processing_time):
    # Your custom logic
    return custom_score
```

### More Agent Intelligence

```python
# sub_agent_worker.py
def learn_from_siblings(self):
    # Enhance learning strategy
    # Maybe use LLM to analyze patterns
    pass
```

### Different Audio Tasks

Adapt for:

- Vocal isolation
- Bass removal
- Instrument extraction
- Noise reduction

Just change the goal and Demucs parameters!

## Performance Tuning

**Fast iteration (for testing)**:

```python
MCTS_MAX_AGENTS = 3
MCTS_MAX_ITERATIONS = 5
DEMUCS_MODELS = ["htdemucs"]  # Just one model
```

**Thorough exploration (production)**:

```python
MCTS_MAX_AGENTS = 10
MCTS_MAX_ITERATIONS = 50
DEMUCS_MODELS = ["htdemucs", "htdemucs_ft", "htdemucs_6s"]
```

## Why This Design?

1. **Scalable**: Add more agents for parallel processing
2. **Fault-tolerant**: If one agent fails, others continue
3. **Learning**: Agents improve by learning from each other
4. **Explainable**: Full MCTS tree shows why decisions were made
5. **Flexible**: Easy to add new models or change objectives
6. **State-persistent**: RiceDB keeps all history for analysis

## Next Steps

1. **Run it**: Process your first audio file
2. **Analyze**: Look at the MCTS tree in RiceDB
3. **Compare**: Listen to different solution outputs
4. **Tune**: Adjust weights and parameters
5. **Extend**: Add your own models or metrics
6. **Scale**: Increase agents for faster exploration

Happy drum separating! 🥁🍚
