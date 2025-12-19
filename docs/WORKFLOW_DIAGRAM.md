# System Workflow Visualization

## 🔄 Complete System Flow

```
┌───────────────────────────────────────────────────────────────────────┐
│                          USER ACTION                                   │
│  1. Places audio file in inputs/ directory                            │
│  2. Runs: python main_orchestrator.py                                 │
└─────────────────────────────┬─────────────────────────────────────────┘
                              │
                              ▼
┌───────────────────────────────────────────────────────────────────────┐
│                    MAIN ORCHESTRATOR (Entry Point)                     │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ 1. Validate Environment                                          │  │
│  │    ├── Check GOOGLE_API_KEY                                      │  │
│  │    ├── Check directories exist                                   │  │
│  │    └── Find audio files                                          │  │
│  │                                                                   │  │
│  │ 2. Initialize Components                                         │  │
│  │    ├── RiceDBStateManager                                        │  │
│  │    ├── AudioProcessor                                            │  │
│  │    └── LLMHandler                                                │  │
│  │                                                                   │  │
│  │ 3. Connect to RiceDB                                             │  │
│  │    └── Authenticate coordinator                                  │  │
│  │                                                                   │  │
│  │ 4. Create CoordinatorAgent                                       │  │
│  │    └── Pass components to coordinator                            │  │
│  └─────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────┬─────────────────────────────────────────┘
                              │
                              ▼
┌───────────────────────────────────────────────────────────────────────┐
│                   COORDINATOR AGENT (Agent 1)                          │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ PHASE 1: ANALYZE GOAL                                            │  │
│  │  ┌────────────────────────────────┐                              │  │
│  │  │  Send to Gemini:               │                              │  │
│  │  │  "Remove drums from song.wav"  │                              │  │
│  │  │  "so I can drum along"         │                              │  │
│  │  └───────────┬────────────────────┘                              │  │
│  │              │                                                    │  │
│  │              ▼                                                    │  │
│  │  ┌────────────────────────────────┐                              │  │
│  │  │  Gemini Response:              │                              │  │
│  │  │  "User wants drum separation   │                              │  │
│  │  │   for practice. Use Demucs     │                              │  │
│  │  │   with --two-stems=drums"      │                              │  │
│  │  └────────────────────────────────┘                              │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ PHASE 2: GENERATE SOLUTION SPACE                                 │  │
│  │  ┌────────────────────────────────┐                              │  │
│  │  │  Send to Gemini:               │                              │  │
│  │  │  "Generate all possible model  │                              │  │
│  │  │   and parameter combinations"  │                              │  │
│  │  └───────────┬────────────────────┘                              │  │
│  │              │                                                    │  │
│  │              ▼                                                    │  │
│  │  ┌────────────────────────────────┐                              │  │
│  │  │  Solution Space JSON:          │                              │  │
│  │  │  {                             │                              │  │
│  │  │    models: [htdemucs,          │                              │  │
│  │  │             htdemucs_ft,       │                              │  │
│  │  │             htdemucs_6s],      │                              │  │
│  │  │    params: [                   │                              │  │
│  │  │      {overlap:0.25, shifts:1}, │                              │  │
│  │  │      {overlap:0.25, shifts:5}, │                              │  │
│  │  │      {overlap:0.5, shifts:10}  │                              │  │
│  │  │    ]                           │                              │  │
│  │  │  }                             │                              │  │
│  │  └────────────────────────────────┘                              │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ PHASE 3: CREATE MCTS TREE in RiceDB                              │  │
│  │                                                                   │  │
│  │  Root Node: "Remove drums from song.wav"                         │  │
│  │    ├── Action Node 1: htdemucs + overlap=0.25 + shifts=1        │  │
│  │    ├── Action Node 2: htdemucs + overlap=0.25 + shifts=5        │  │
│  │    ├── Action Node 3: htdemucs + overlap=0.5 + shifts=10        │  │
│  │    ├── Action Node 4: htdemucs_ft + overlap=0.25 + shifts=1     │  │
│  │    ├── Action Node 5: htdemucs_ft + overlap=0.25 + shifts=5     │  │
│  │    ├── Action Node 6: htdemucs_ft + overlap=0.5 + shifts=10     │  │
│  │    ├── Action Node 7: htdemucs_6s + overlap=0.25 + shifts=1     │  │
│  │    ├── Action Node 8: htdemucs_6s + overlap=0.25 + shifts=5     │  │
│  │    └── Action Node 9: htdemucs_6s + overlap=0.5 + shifts=10     │  │
│  │                                                                   │  │
│  │  All nodes stored in RiceDB with metadata:                       │  │
│  │  - node_id, parent_id, action, params                            │  │
│  │  - visits=0, reward=0, status='pending'                          │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ PHASE 4: MCTS EXPLORATION LOOP                                   │  │
│  │                                                                   │  │
│  │  FOR iteration 1 to MAX_ITERATIONS:                              │  │
│  │                                                                   │  │
│  │    ┌─ SELECTION ──────────────────────────────────────────────┐  │  │
│  │    │ 1. Query RiceDB for pending nodes                         │  │  │
│  │    │ 2. Calculate UCT score for each:                          │  │  │
│  │    │    UCT = (reward/visits) + c*sqrt(log(parent_visits)/v)   │  │  │
│  │    │ 3. Select node with highest UCT                           │  │  │
│  │    │    (Unexplored nodes get infinite UCT → tried first)      │  │  │
│  │    └───────────────────────────────────────────────────────────┘  │  │
│  │              │                                                    │  │
│  │              ▼                                                    │  │
│  │    ┌─ EXPANSION ────────────────────────────────────────────────┐  │
│  │    │ Selected: Action Node 2                                    │  │
│  │    │ Model: htdemucs, overlap=0.25, shifts=5                    │  │
│  │    │                                                             │  │
│  │    │ Spawn Sub-Agent:                                           │  │
│  │    │   python agents/sub_agent_worker.py \                      │  │
│  │    │     --agent-id agent_1234_0 \                              │  │
│  │    │     --node-id mcts_action_abc123 \                         │  │
│  │    │     --input-audio inputs/song.wav                          │  │
│  │    └───────────────────────────────────────────────────────────┘  │  │
│  │              │                                                    │  │
│  │              ▼                                                    │  │
│  │    (Spawn up to MAX_AGENTS in parallel)                          │  │
│  │    (Monitor agents for completion)                               │  │
│  │    (Loop until all nodes explored)                               │  │
│  └─────────────────────────────────────────────────────────────────┘  │
└───────────────────────────┬───────────────────────────────────────────┘
                            │
          ┌─────────────────┴──────────────────┐
          │                                    │
          ▼                                    ▼
┌─────────────────────┐              ┌─────────────────────┐
│   SUB-AGENT 1       │              │   SUB-AGENT 2       │  ...
│   (Process)         │              │   (Process)         │
└──────┬──────────────┘              └──────┬──────────────┘
       │                                    │
       └─────────────────┬──────────────────┘
                         │
                         ▼
┌───────────────────────────────────────────────────────────────────────┐
│                        SUB-AGENT WORKER                                │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ STEP 1: AUTHENTICATE                                             │  │
│  │  ├── Register as sub_agent_{id}                                  │  │
│  │  └── Login to RiceDB                                             │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ STEP 2: GET ASSIGNED NODE                                        │  │
│  │  ├── Query RiceDB for node_id                                    │  │
│  │  ├── Extract: model, overlap, shifts                             │  │
│  │  └── Update status: 'processing'                                 │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ STEP 3: LEARN FROM SIBLINGS                                      │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Search RiceDB:                                              │  │  │
│  │  │ "action similar to htdemucs + overlap=0.25"                 │  │  │
│  │  └───────────┬────────────────────────────────────────────────┘  │  │
│  │              │                                                    │  │
│  │              ▼                                                    │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Found 3 similar attempts:                                   │  │  │
│  │  │ - Agent_999: reward=10.2, SDR=7.8dB                         │  │  │
│  │  │ - Agent_888: reward=9.5, SDR=7.2dB                          │  │  │
│  │  │ - Agent_777: FAILED (timeout)                               │  │  │
│  │  │                                                              │  │  │
│  │  │ Learning: This approach tends to give ~10 reward            │  │  │
│  │  │           Watch out for timeouts                            │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ STEP 4: PROCESS AUDIO                                            │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Run Demucs:                                                 │  │  │
│  │  │ $ demucs --two-stems=drums \                                │  │  │
│  │  │          -n htdemucs \                                       │  │  │
│  │  │          --overlap 0.25 \                                    │  │  │
│  │  │          --shifts 5 \                                        │  │  │
│  │  │          inputs/song.wav                                     │  │  │
│  │  │                                                              │  │  │
│  │  │ Output:                                                      │  │  │
│  │  │ - temp/htdemucs/song/drums.wav                              │  │  │
│  │  │ - temp/htdemucs/song/no_drums.wav                           │  │  │
│  │  │                                                              │  │  │
│  │  │ Copy to: outputs/agent_1234_0_no_drums.wav                  │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ STEP 5: COMPUTE QUALITY METRICS                                  │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Load audio files:                                           │  │  │
│  │  │ - original = inputs/song.wav                                │  │  │
│  │  │ - separated = outputs/...no_drums.wav                       │  │  │
│  │  │                                                              │  │  │
│  │  │ Compute:                                                     │  │  │
│  │  │ ✓ SDR (Signal-to-Distortion Ratio): 8.2 dB                 │  │  │
│  │  │ ✓ Energy Reduction: 35%                                     │  │  │
│  │  │ ✓ Spectral Centroid Shift: 450 Hz                          │  │  │
│  │  │ ✓ Zero Crossing Rate Reduction: 28%                        │  │  │
│  │  │ ✓ Processing Time: 23.4 seconds                            │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ STEP 6: CALCULATE REWARD                                         │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Reward Formula:                                             │  │  │
│  │  │ reward = (0.7 × SDR) + (0.3 × energy_bonus) - time_penalty │  │  │
│  │  │        = (0.7 × 8.2) + (0.3 × 3.5) - 0.39                   │  │  │
│  │  │        = 5.74 + 1.05 - 0.39                                 │  │  │
│  │  │        = 6.4                                                 │  │  │
│  │  │                                                              │  │  │
│  │  │ Final Reward: 6.4                                           │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ STEP 7: UPDATE RICEDB                                            │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Update node metadata:                                       │  │  │
│  │  │ {                                                            │  │  │
│  │  │   status: 'completed',                                      │  │  │
│  │  │   reward: 6.4,                                              │  │  │
│  │  │   metrics: {sdr: 8.2, energy: 0.35, ...},                  │  │  │
│  │  │   processing_time: 23.4,                                    │  │  │
│  │  │   output_file: 'outputs/...',                               │  │  │
│  │  │   completion_time: timestamp                                │  │  │
│  │  │ }                                                            │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ STEP 8: BACKPROPAGATE REWARD                                     │  │
│  │                                                                   │  │
│  │  Current Node (Action 2):                                        │  │
│  │    visits: 0 → 1                                                 │  │
│  │    reward: 0 → 6.4                                               │  │
│  │                                                                   │  │
│  │  Parent Node (Root):                                             │  │
│  │    visits: 0 → 1                                                 │  │
│  │    reward: 0 → 6.4                                               │  │
│  │                                                                   │  │
│  │  (Reward propagates up the tree)                                 │  │
│  └─────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────┬───────────────────────────────────────────┘
                              │
                              ▼
                      ┌───────────────────┐
                      │  AGENT COMPLETES  │
                      │  Exit code: 0     │
                      └─────────┬─────────┘
                                │
                                │ (Coordinator monitors)
                                │
┌───────────────────────────────┴───────────────────────────────────────┐
│              COORDINATOR: MONITOR & SELECT                             │
│                                                                         │
│  All agents complete!                                                  │
│                                                                         │
│  Results from RiceDB:                                                  │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ Node 1 (htdemucs, 0.25, 1):  reward=5.2, SDR=7.1dB            │  │
│  │ Node 2 (htdemucs, 0.25, 5):  reward=6.4, SDR=8.2dB  ← BEST!   │  │
│  │ Node 3 (htdemucs, 0.5, 10):  reward=5.8, SDR=7.8dB            │  │
│  │ Node 4 (htdemucs_ft, ...):   reward=5.9, SDR=7.9dB            │  │
│  │ ...                                                              │  │
│  └─────────────────────────────────────────────────────────────────┘  │
│                                                                         │
│  ✓ Best Solution Selected: Node 2                                     │
│    Model: htdemucs                                                     │
│    Params: overlap=0.25, shifts=5                                     │
│    Reward: 6.4                                                         │
│    Output: outputs/agent_1234_0_no_drums.wav                          │
└─────────────────────────────┬───────────────────────────────────────────┘
                              │
                              ▼
┌───────────────────────────────────────────────────────────────────────┐
│                        FINAL OUTPUT                                    │
│                                                                         │
│  📊 PROCESSING SUMMARY:                                                │
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━  │
│  Total files: 1                                                        │
│  Successful: 1                                                         │
│  Failed: 0                                                             │
│                                                                         │
│  🎵 Best Result:                                                       │
│  File: song.wav                                                        │
│  Output: outputs/agent_1234_0_no_drums.wav                            │
│  Quality: SDR=8.2dB, Energy reduction=35%                             │
│  Reward: 6.4                                                           │
│                                                                         │
│  🎯 Achievement: Drums successfully removed!                           │
│  🥁 Ready to drum along!                                               │
└───────────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Agent Learning Flow

```
Time →

Agent A (explores Node 1: htdemucs + overlap=0.25)
  │
  ├─→ Searches RiceDB: "No similar attempts found"
  │
  ├─→ Processes audio (blind exploration)
  │
  └─→ Writes to RiceDB: reward=5.2
      ↓

Agent B (explores Node 2: htdemucs + overlap=0.25 + shifts=5)
  │
  ├─→ Searches RiceDB: "Found Agent A's result!"
  │
  ├─→ Learns: "overlap=0.25 gave reward=5.2"
  │
  ├─→ Processes with shifts=5 (informed exploration)
  │
  └─→ Writes to RiceDB: reward=6.4 (improved!)
      ↓

Agent C (explores Node 3: htdemucs_ft + overlap=0.25)
  │
  ├─→ Searches RiceDB: "Found Agents A & B!"
  │
  ├─→ Learns: "overlap=0.25 is promising"
  │
  ├─→ Tries different model
  │
  └─→ Writes to RiceDB: reward=5.9
      ↓

(Agents continuously learn and improve)
```

---

## 📊 MCTS Tree Evolution

```
Initial State (all unexplored):
Root
├── Node1 [visits=0, reward=0, UCT=∞]
├── Node2 [visits=0, reward=0, UCT=∞]
└── Node3 [visits=0, reward=0, UCT=∞]

After Agent A completes Node1:
Root [visits=1, reward=5.2]
├── Node1 [visits=1, reward=5.2, UCT=0]
├── Node2 [visits=0, reward=0, UCT=∞]  ← Selected next (UCT=∞)
└── Node3 [visits=0, reward=0, UCT=∞]

After Agent B completes Node2:
Root [visits=2, reward=11.6]
├── Node1 [visits=1, reward=5.2, UCT=2.1]
├── Node2 [visits=1, reward=6.4, UCT=2.3]
└── Node3 [visits=0, reward=0, UCT=∞]  ← Selected next

Final State:
Root [visits=9, reward=53.7]
├── Node1 [visits=1, reward=5.2, UCT=2.5]
├── Node2 [visits=1, reward=6.4, UCT=2.8]  ← BEST (highest reward)
├── Node3 [visits=1, reward=5.8, UCT=2.7]
├── Node4 [visits=1, reward=5.9, UCT=2.7]
├── Node5 [visits=1, reward=5.5, UCT=2.6]
├── Node6 [visits=1, reward=5.1, UCT=2.4]
├── Node7 [visits=1, reward=6.0, UCT=2.7]
├── Node8 [visits=1, reward=5.6, UCT=2.6]
└── Node9 [visits=1, reward=5.2, UCT=2.5]
```

---

## 🧠 Key Insights

1. **Stigmergy**: Agents communicate indirectly through RiceDB
2. **Exploration**: UCT=∞ for unexplored nodes ensures all are tried
3. **Exploitation**: Higher rewards get higher UCT scores
4. **Learning**: Each agent benefits from previous attempts
5. **Parallelism**: Multiple agents work simultaneously
6. **Selection**: Best solution emerges naturally from MCTS

**This is collective intelligence in action! 🍚🤖**
