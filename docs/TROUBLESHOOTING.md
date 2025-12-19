# Troubleshooting Guide

## Common Issues and Solutions

### 1. RiceDB Connection Issues

**Error**: `Failed to connect to RiceDB`

**Solutions**:

- Ensure RiceDB server is running:

  ```bash
  # Terminal 1: Start RiceDB
  cargo run --bin ricedb-server-grpc --features grpc-server

  # Terminal 2: Run the system
  python main_orchestrator.py
  ```

- Check if port 50051 (gRPC) or 3000 (HTTP) is already in use:
  ```bash
  lsof -i :50051
  lsof -i :3000
  ```
- Try changing the port in `config.py`

---

### 2. Google API Key Issues

**Error**: `GOOGLE_API_KEY environment variable not set`

**Solutions**:

- Set the environment variable:
  ```bash
  export GOOGLE_API_KEY="your_api_key_here"
  ```
- Or add to `.env` file:
  ```bash
  echo "GOOGLE_API_KEY=your_key" >> .env
  source .env
  ```
- Verify it's set:
  ```bash
  echo $GOOGLE_API_KEY
  ```

**Error**: `API key invalid` or `403 Forbidden`

**Solutions**:

- Check your API key is correct at https://aistudio.google.com/apikey
- Ensure Gemini API is enabled for your project
- Check API quotas and limits

---

### 3. Audio File Issues

**Error**: `No audio files found`

**Solutions**:

- Add audio files to `inputs/` directory
- Supported formats: WAV, MP3, FLAC, OGG
- Check file permissions:
  ```bash
  ls -la inputs/
  ```

**Error**: `Unsupported audio format`

**Solutions**:

- Convert to WAV using ffmpeg:
  ```bash
  ffmpeg -i input.mp3 -ar 44100 -ac 2 output.wav
  ```

**Error**: `Failed to read audio file`

**Solutions**:

- File might be corrupted, try another
- Check file size (very large files may cause issues)
- Ensure file is not write-protected

---

### 4. Demucs Issues

**Error**: `Demucs command not found`

**Solutions**:

- Install dependencies:
  ```bash
  uv sync
  ```
- Verify installation:
  ```bash
  python -c "import demucs; print(demucs.__version__)"
  ```

**Error**: `Model download timeout` or `Model download failed`

**Solutions**:

- Check internet connection
- First run downloads ~300MB of models
- Retry if download was interrupted
- Manually download models:
  ```bash
  python -m demucs.separate --help  # Triggers model download
  ```

**Error**: `Out of memory` or `CUDA out of memory`

**Solutions**:

- Process shorter audio clips
- Reduce `shifts` parameter in `config.py`:
  ```python
  DEMUCS_PARAM_VARIATIONS = [
      {"overlap": 0.25, "shifts": 1},  # Less memory
  ]
  ```
- Use CPU instead of GPU by setting:
  ```bash
  export CUDA_VISIBLE_DEVICES=""
  ```

---

### 5. Agent Issues

**Error**: `Failed to spawn agent`

**Solutions**:

- Check Python path in `coordinator_agent.py`
- Verify `sub_agent_worker.py` exists in `agents/` directory
- Check permissions:
  ```bash
  chmod +x agents/sub_agent_worker.py
  ```

**Error**: `Agent timeout`

**Solutions**:

- Increase timeout in `config.py`:
  ```python
  MCTS_SIMULATION_TIMEOUT = 600  # 10 minutes
  ```
- Use faster Demucs settings (fewer shifts)

**Error**: `Too many agents, system slow`

**Solutions**:

- Reduce max agents:
  ```bash
  python main_orchestrator.py --max-agents 3
  ```
- Reduce iterations:
  ```bash
  python main_orchestrator.py --max-iterations 10
  ```

---

### 6. Dependency Issues

**Error**: `ModuleNotFoundError: No module named 'XXX'`

**Solutions**:

- Reinstall dependencies:
  ```bash
  uv sync
  ```
- Check Python version:
  ```bash
  python --version  # Should be 3.12+
  ```
- Activate virtual environment:
  ```bash
  source .venv/bin/activate
  ```

**Error**: `torch` or `torchaudio` issues

**Solutions**:

- Install PyTorch separately:
  ```bash
  pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
  ```
- For GPU support:
  ```bash
  pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
  ```

---

### 7. Performance Issues

**Issue**: System is too slow

**Solutions**:

1. **Reduce solution space**:

   ```python
   # config.py
   DEMUCS_MODELS = ["htdemucs"]  # Just one model
   DEMUCS_PARAM_VARIATIONS = [
       {"overlap": 0.25, "shifts": 1},  # Fast settings
   ]
   ```

2. **Increase parallelism**:

   ```bash
   python main_orchestrator.py --max-agents 10
   ```

3. **Use GPU** (if available):

   - Demucs automatically uses CUDA if available
   - Check with: `nvidia-smi`

4. **Process shorter clips**:
   - Split long audio files
   - Process 30-60 second segments

**Issue**: Too much disk space used

**Solutions**:

- Clean temp files:
  ```bash
  rm -rf temp/*
  ```
- Clean old outputs:
  ```bash
  rm -rf outputs/*
  ```
- Reduce number of models to try

---

### 8. Quality Issues

**Issue**: Drums not removed well

**Solutions**:

1. **Try different models**:

   - `htdemucs_ft` often better than `htdemucs`
   - `htdemucs_6s` has finer control

2. **Increase quality settings**:

   ```python
   # config.py
   DEMUCS_PARAM_VARIATIONS = [
       {"overlap": 0.5, "shifts": 10},  # Highest quality
   ]
   ```

3. **Adjust reward function**:
   ```python
   # config.py
   REWARD_SDR_WEIGHT = 0.8  # Focus more on SDR
   MIN_SDR_THRESHOLD = 8.0  # Higher quality bar
   ```

**Issue**: Too many artifacts

**Solutions**:

- Increase overlap: `{"overlap": 0.5, ...}`
- Increase shifts: `{"shifts": 10, ...}`
- Try different models

---

### 9. Logging and Debugging

**Enable detailed logging**:

```bash
python main_orchestrator.py --debug
```

**Check logs**:

- All output goes to console
- Redirect to file:
  ```bash
  python main_orchestrator.py 2>&1 | tee output.log
  ```

**Inspect RiceDB state**:

- Use RiceDB client to query nodes
- Check MCTS tree structure
- Review agent progress

**Python debugging**:

```python
# Add to any file
import pdb; pdb.set_trace()
```

---

### 10. System Requirements

**Minimum**:

- Python 3.12+
- 4GB RAM
- 2GB disk space (for models)
- Internet connection (first run)

**Recommended**:

- Python 3.12+
- 16GB RAM
- 10GB disk space
- GPU with 4GB+ VRAM (optional, for speed)
- Fast CPU (multi-core)

---

## Getting Help

1. **Check logs**: Run with `--debug` flag
2. **Review architecture**: See `ARCHITECTURE.md`
3. **Check RiceDB docs**: See `RiceDB-doc.md`
4. **Simplify**: Start with one file, one model
5. **Test components individually**:
   ```python
   # Test audio processor
   from audio_processor import AudioProcessor
   ap = AudioProcessor()
   result = ap.separate_drums(Path("test.wav"))
   ```

## Known Limitations

1. **First run is slow**: Model download takes time
2. **Memory intensive**: Large files need lots of RAM
3. **No real-time processing**: Batch processing only
4. **No progress bar**: For individual Demucs runs
5. **Limited to stereo**: Mono/multi-channel may have issues

## Quick Fixes Checklist

- [ ] RiceDB server is running
- [ ] GOOGLE_API_KEY is set
- [ ] Audio files are in `inputs/`
- [ ] Dependencies installed (`uv sync`)
- [ ] Python 3.12+ active
- [ ] Sufficient disk space
- [ ] Internet connection available (first run)

If all else fails, try the minimal test:

```bash
# Simplest possible run
python main_orchestrator.py --input-file inputs/test.wav --max-agents 1 --max-iterations 1
```
