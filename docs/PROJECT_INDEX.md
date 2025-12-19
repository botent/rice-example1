# 🍚 Agentic MCTS Audio Drum Separation System

## Complete File Index

Last Updated: 19 December 2025

---

## 📂 Project Structure

```
rice-example1/
│
├── 🎯 ENTRY POINT
│   └── main_orchestrator.py          # Main entry point - run this!
│
├── 🤖 CORE AGENT SYSTEM
│   ├── coordinator_agent.py          # Agent 1 - MCTS coordinator
│   ├── agents/
│   │   ├── __init__.py               # Package init
│   │   └── sub_agent_worker.py      # Worker agents
│   └── config.py                     # System configuration
│
├── 🔧 INFRASTRUCTURE
│   ├── ricedb_state_manager.py       # RiceDB interface & MCTS logic
│   ├── audio_processor.py            # Demucs integration & metrics
│   └── llm_handler.py                # Google Gemini integration
│
├── 📚 DOCUMENTATION
│   ├── README.md                     # Main project documentation
│   ├── QUICKSTART.md                 # 5-minute quick start
│   ├── ARCHITECTURE.md               # Deep dive into design
│   ├── IMPLEMENTATION_SUMMARY.md     # This implementation summary
│   ├── TROUBLESHOOTING.md            # Common issues & solutions
│   ├── RiceDB-doc.md                 # RiceDB client docs (reference)
│   └── RiceDB-Working-Example.md     # RiceDB usage examples (reference)
│
├── 🛠️ SETUP & CONFIG
│   ├── setup.sh                      # Installation script
│   ├── pyproject.toml                # Python dependencies
│   ├── uv.lock                       # Dependency lock file
│   ├── .env                          # Environment variables (API keys)
│   ├── .python-version               # Python version specification
│   └── .gitignore                    # Git ignore rules
│
├── 📁 DATA DIRECTORIES
│   ├── inputs/                       # Place audio files here (WAV, MP3, FLAC, OGG)
│   ├── outputs/                      # Processed audio outputs
│   ├── temp/                         # Temporary processing files
│   └── cache/                        # Model cache (Demucs weights)
│
└── 🗑️ LEGACY/EXAMPLES
    └── hello.py                      # Original hello world (ignore)
```

---

## 📝 File Descriptions

### Main Entry Point

| File                     | Lines | Purpose                                                   | Run It?              |
| ------------------------ | ----- | --------------------------------------------------------- | -------------------- |
| **main_orchestrator.py** | ~250  | System entry point, CLI interface, workflow orchestration | ✅ YES - Start here! |

### Core Agent System

| File                           | Lines | Purpose                                                                              | Modify?                         |
| ------------------------------ | ----- | ------------------------------------------------------------------------------------ | ------------------------------- |
| **coordinator_agent.py**       | ~380  | Agent 1: Analyzes goals, creates MCTS tree, spawns sub-agents, selects best solution | 🔧 Extend for custom strategies |
| **agents/sub_agent_worker.py** | ~280  | Worker agents: Execute tasks, learn from siblings, report to RiceDB                  | 🔧 Extend for custom learning   |
| **config.py**                  | ~80   | All configuration: MCTS params, models, paths, rewards                               | ⚙️ Configure here!              |

### Infrastructure

| File                        | Lines | Purpose                                                                 | Modify?                      |
| --------------------------- | ----- | ----------------------------------------------------------------------- | ---------------------------- |
| **ricedb_state_manager.py** | ~380  | RiceDB interface: CRUD for MCTS nodes, UCT calculation, backpropagation | 🔧 Extend for custom metrics |
| **audio_processor.py**      | ~320  | Demucs wrapper: Separation, quality metrics, reward calculation         | 🔧 Add custom metrics        |
| **llm_handler.py**          | ~180  | Gemini wrapper: Goal analysis, solution generation, quality evaluation  | 🔧 Extend prompts            |

### Documentation

| File                          | Lines | Purpose                                    | Read First?           |
| ----------------------------- | ----- | ------------------------------------------ | --------------------- |
| **README.md**                 | ~350  | Complete project overview, features, usage | ⭐ Start here         |
| **QUICKSTART.md**             | ~120  | Get running in 5 minutes                   | ⚡ If in a hurry      |
| **ARCHITECTURE.md**           | ~400  | Deep technical explanation                 | 🧠 For understanding  |
| **IMPLEMENTATION_SUMMARY.md** | ~350  | What was built, how to use it              | 📊 Overview           |
| **TROUBLESHOOTING.md**        | ~350  | Common problems and fixes                  | 🐛 When stuck         |
| **RiceDB-doc.md**             | ~550  | RiceDB client documentation (reference)    | 📖 For RiceDB details |
| **RiceDB-Working-Example.md** | ~450  | RiceDB usage patterns (reference)          | 💡 For examples       |

---

## 🎯 Quick Reference Guide

### To Run the System

```bash
# Basic
python main_orchestrator.py

# With options
python main_orchestrator.py --input-file inputs/song.wav --max-agents 5
```

### To Configure

Edit `config.py`:

- MCTS parameters
- Demucs models to try
- Reward function weights
- Timeouts and limits

### To Extend

**Add new model**:

```python
# config.py
DEMUCS_MODELS.append("new_model")
```

**Add custom metric**:

```python
# audio_processor.py
def compute_custom_metric(self, audio):
    return score
```

**Change learning strategy**:

```python
# agents/sub_agent_worker.py
def learn_from_siblings(self):
    # Your logic
    pass
```

---

## 📊 File Statistics

| Category      | Files  | Total Lines |
| ------------- | ------ | ----------- |
| Core System   | 8      | ~2,000      |
| Documentation | 7      | ~2,500      |
| Configuration | 5      | ~200        |
| **Total**     | **20** | **~4,700**  |

---

## 🔗 File Dependencies

```
main_orchestrator.py
├── coordinator_agent.py
│   ├── ricedb_state_manager.py
│   │   └── config.py
│   ├── audio_processor.py
│   │   └── config.py
│   ├── llm_handler.py
│   │   └── config.py
│   └── agents/sub_agent_worker.py
│       ├── ricedb_state_manager.py
│       ├── audio_processor.py
│       ├── llm_handler.py
│       └── config.py
└── config.py
```

---

## 🎓 Learning Path

**If you're new, read in this order:**

1. **QUICKSTART.md** - Get it running (5 min)
2. **README.md** - Understand what it does (15 min)
3. **ARCHITECTURE.md** - Learn how it works (30 min)
4. **main_orchestrator.py** - See the entry point (10 min)
5. **coordinator_agent.py** - Understand Agent 1 (20 min)
6. **agents/sub_agent_worker.py** - Understand workers (15 min)
7. **ricedb_state_manager.py** - Learn state management (20 min)

**Total learning time**: ~2 hours to full understanding

---

## 🚀 Quick Start Commands

```bash
# Setup
./setup.sh
export GOOGLE_API_KEY="your_key"

# Start RiceDB (separate terminal)
cargo run --bin ricedb-server-grpc --features grpc-server

# Run
python main_orchestrator.py

# Debug
python main_orchestrator.py --debug

# Custom
python main_orchestrator.py --input-file inputs/song.wav --max-agents 3
```

---

## 🔍 Find What You Need

| I want to...                | Look at...                                |
| --------------------------- | ----------------------------------------- |
| Run the system              | main_orchestrator.py or QUICKSTART.md     |
| Change MCTS settings        | config.py                                 |
| Understand the architecture | ARCHITECTURE.md                           |
| Fix a problem               | TROUBLESHOOTING.md                        |
| Add a new model             | config.py + README.md                     |
| Understand MCTS logic       | ricedb_state_manager.py + ARCHITECTURE.md |
| Change reward function      | audio_processor.py::calculate_reward()    |
| Modify agent behavior       | agents/sub_agent_worker.py                |
| Use RiceDB directly         | RiceDB-doc.md + RiceDB-Working-Example.md |

---

## 💡 Pro Tips

1. **Start simple**: Run with 1 agent, 1 model first
2. **Read the architecture**: Understanding design helps debugging
3. **Use debug mode**: `--debug` shows everything
4. **Check RiceDB**: Query the database to see MCTS tree
5. **Compare outputs**: Listen to different solution attempts
6. **Tune rewards**: Adjust weights for your use case

---

## 📦 Dependencies

Core dependencies (in pyproject.toml):

- **ricedb[grpc,embeddings]** - State machine
- **google-genai** - LLM intelligence
- **demucs** - Audio separation
- **librosa** - Audio analysis
- **soundfile** - Audio I/O
- **numpy** - Numerical computing
- **torch** - Deep learning backend

---

## 🎉 You're Ready!

Everything you need is here. The system is:

- ✅ Fully implemented
- ✅ Well documented
- ✅ Ready to run
- ✅ Easy to extend

**Start with**: `./setup.sh` then `python main_orchestrator.py`

**Happy drumming! 🥁🎵🍚**

---

_For questions or issues, see TROUBLESHOOTING.md_
