# Quick Start Guide

## Setup (5 minutes)

1. **Start RiceDB Server**:

   ```bash
   # In a separate terminal
   cargo run --bin ricedb-server-grpc --features grpc-server
   ```

2. **Set API Key**:

   ```bash
   export GOOGLE_API_KEY="your_key_here"
   ```

3. **Install Dependencies**:

   ```bash
   uv sync
   ```

4. **Add Audio Files**:

   - Place your WAV/MP3 files in `inputs/` directory

5. **Run**:
   ```bash
   python main_orchestrator.py
   ```

## Expected Output

```
╔═══════════════════════════════════════════════════════════════╗
║   🍚 AGENTIC MCTS AUDIO DRUM SEPARATION SYSTEM 🥁            ║
╚═══════════════════════════════════════════════════════════════╝

Validating environment...
Environment validation complete ✓

Initializing system components...
Connecting to RiceDB at localhost...
Connected to RiceDB via GRPC
Authenticating coordinator agent...
System initialization complete ✓

Found 1 audio file(s) to process:
  - my_song.wav

================================================================================
Processing: my_song.wav
Goal: Remove drums from the audio so I can drum along and practice
================================================================================

Analyzing goal: 'Remove drums...' for my_song.wav
Creating MCTS tree...
MCTS tree created with 9 action nodes
Starting MCTS exploration (max 50 iterations)...

Spawning agent agent_1234_0 for node mcts_action_abc123
Spawning agent agent_1234_1 for node mcts_action_def456
...

Iteration 5: 2 agents completed, 3 active
  Agent agent_1234_0 completed successfully
    Reward: 12.45
    SDR: 8.2 dB
    Output: outputs/agent_1234_0_mcts_action_abc123_no_drums.wav

...

All nodes explored!
Waiting for remaining agents to complete...

================================================================================
MCTS EXPLORATION COMPLETE
Best Solution: separate_drums_htdemucs
Reward: 15.23
Output: outputs/agent_1234_5_mcts_action_xyz789_no_drums.wav
Total nodes explored: 9
================================================================================

================================================================================
PROCESSING SUMMARY
================================================================================
Total files processed: 1
  ✓ Successful: 1
  ✗ Failed: 0

Successful outputs:
  my_song.wav → outputs/agent_1234_5_mcts_action_xyz789_no_drums.wav (reward: 15.23)
================================================================================
```

## Outputs

- Processed audio files in `outputs/` directory
- Best solution automatically selected
- All attempts preserved for comparison

## Adjusting Parameters

**Faster (fewer agents, less exploration)**:

```bash
python main_orchestrator.py --max-agents 3 --max-iterations 10
```

**More thorough (more agents, more exploration)**:

```bash
python main_orchestrator.py --max-agents 15 --max-iterations 100
```

## Troubleshooting

**Issue**: "Failed to connect to RiceDB"  
**Fix**: Make sure RiceDB server is running in a separate terminal

**Issue**: "No audio files found"  
**Fix**: Add audio files to the `inputs/` directory

**Issue**: Demucs downloading models  
**Fix**: First run downloads ~300MB of models, this is normal

## Next Steps

1. Listen to the output files in `outputs/`
2. Compare different solution attempts
3. Adjust reward weights in `config.py`
4. Try with different audio files
