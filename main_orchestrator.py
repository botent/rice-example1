#!/usr/bin/env python3
"""
Main Orchestrator for Agentic MCTS Audio Drum Separation System.
Entry point for the entire system.
"""
import sys
import time
import logging
from pathlib import Path
from typing import Optional
import argparse

from ricedb_state_manager import RiceDBStateManager
from audio_processor import AudioProcessor
from llm_handler import LLMHandler
from coordinator_agent import CoordinatorAgent
import config

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT
)
logger = logging.getLogger(__name__)


def print_banner():
    """Print welcome banner."""
    banner = """
    ╔═══════════════════════════════════════════════════════════════╗
    ║                                                               ║
    ║   🍚 AGENTIC MCTS AUDIO DRUM SEPARATION SYSTEM 🥁            ║
    ║                                                               ║
    ║   Powered by: RiceDB + Google Gemini + Demucs                ║
    ║                                                               ║
    ╚═══════════════════════════════════════════════════════════════╝
    """
    print(banner)


def validate_environment() -> bool:
    """Validate that the environment is properly configured."""
    logger.info("Validating environment...")
    
    # Check for Google API key
    if not config.GEMINI_API_KEY:
        logger.error("GOOGLE_API_KEY environment variable not set")
        logger.error("Please set it in your .env file or export it")
        return False
    
    # Check directories
    for dir_name, dir_path in [
        ("Inputs", config.INPUTS_DIR),
        ("Outputs", config.OUTPUTS_DIR),
        ("Temp", config.TEMP_DIR),
        ("Cache", config.CACHE_DIR)
    ]:
        if not dir_path.exists():
            logger.warning(f"{dir_name} directory not found, creating: {dir_path}")
            dir_path.mkdir(parents=True, exist_ok=True)
    
    logger.info("Environment validation complete ✓")
    return True


def find_audio_files(input_dir: Path) -> list:
    """
    Find all audio files in the input directory.
    
    Args:
        input_dir: Directory to search
        
    Returns:
        List of audio file paths
    """
    audio_extensions = ['.wav', '.mp3', '.flac', '.ogg']
    audio_files = []
    
    for ext in audio_extensions:
        audio_files.extend(input_dir.glob(f"*{ext}"))
    
    return sorted(audio_files)


def process_audio_file(
    audio_file: Path,
    user_goal: str,
    coordinator: CoordinatorAgent
) -> Optional[dict]:
    """
    Process a single audio file.
    
    Args:
        audio_file: Path to audio file
        user_goal: User's processing goal
        coordinator: Coordinator agent instance
        
    Returns:
        Results dictionary or None
    """
    logger.info("=" * 80)
    logger.info(f"Processing: {audio_file.name}")
    logger.info(f"Goal: {user_goal}")
    logger.info("=" * 80)
    
    start_time = time.time()
    
    # Run coordinator agent
    result = coordinator.run(
        audio_file=audio_file,
        user_goal=user_goal
    )
    
    elapsed = time.time() - start_time
    
    if result:
        logger.info(f"✓ Processing completed in {elapsed:.2f}s")
        logger.info(f"  Best reward: {result.get('reward', 0):.2f}")
        logger.info(f"  Output file: {result.get('output_file')}")
        return result
    else:
        logger.error(f"✗ Processing failed after {elapsed:.2f}s")
        return None


def main():
    """Main orchestrator entry point."""
    parser = argparse.ArgumentParser(
        description="Agentic MCTS Audio Drum Separation System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process all audio files in inputs directory
  python main_orchestrator.py
  
  # Process specific audio file
  python main_orchestrator.py --input-file inputs/song.wav
  
  # Custom goal
  python main_orchestrator.py --goal "Remove all percussive elements"
  
  # Adjust MCTS iterations
  python main_orchestrator.py --max-iterations 20
        """
    )
    
    parser.add_argument(
        "--input-file",
        type=str,
        help="Specific audio file to process (default: process all in inputs/)"
    )
    
    parser.add_argument(
        "--goal",
        type=str,
        default="Remove drums from the audio so I can drum along and practice",
        help="User's audio processing goal"
    )
    
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=config.MCTS_MAX_ITERATIONS,
        help=f"Maximum MCTS iterations (default: {config.MCTS_MAX_ITERATIONS})"
    )
    
    parser.add_argument(
        "--max-agents",
        type=int,
        default=config.MCTS_MAX_AGENTS,
        help=f"Maximum parallel agents (default: {config.MCTS_MAX_AGENTS})"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging"
    )
    
    args = parser.parse_args()
    
    # Adjust logging level if debug
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug("Debug mode enabled")
    
    # Print banner
    print_banner()
    
    # Validate environment
    if not validate_environment():
        logger.error("Environment validation failed")
        sys.exit(1)
    
    # Update config with command-line args
    if args.max_iterations:
        config.MCTS_MAX_ITERATIONS = args.max_iterations
    if args.max_agents:
        config.MCTS_MAX_AGENTS = args.max_agents
    
    try:
        # Initialize components
        logger.info("Initializing system components...")
        
        state_manager = RiceDBStateManager()
        audio_processor = AudioProcessor()
        llm_handler = LLMHandler()
        
        # Connect to RiceDB
        logger.info(f"Connecting to RiceDB at {config.RICEDB_HOST}...")
        if not state_manager.connect():
            logger.error("Failed to connect to RiceDB")
            logger.error("Please ensure RiceDB server is running:")
            logger.error("  gRPC: cargo run --bin ricedb-server-grpc --features grpc-server")
            logger.error("  HTTP: cargo run --example http_server --features http-server")
            sys.exit(1)
        
        # Authenticate coordinator
        logger.info("Authenticating coordinator agent...")
        coordinator = CoordinatorAgent(state_manager, audio_processor, llm_handler)
        if not coordinator.authenticate():
            logger.error("Failed to authenticate coordinator")
            sys.exit(1)
        
        logger.info("System initialization complete ✓\n")
        
        # Determine which files to process
        if args.input_file:
            # Process specific file
            audio_file = Path(args.input_file)
            if not audio_file.exists():
                logger.error(f"Input file not found: {audio_file}")
                sys.exit(1)
            audio_files = [audio_file]
        else:
            # Process all files in inputs directory
            audio_files = find_audio_files(config.INPUTS_DIR)
            
            if not audio_files:
                logger.error(f"No audio files found in {config.INPUTS_DIR}")
                logger.info("Please add WAV, MP3, FLAC, or OGG files to the inputs directory")
                sys.exit(1)
            
            logger.info(f"Found {len(audio_files)} audio file(s) to process:")
            for f in audio_files:
                logger.info(f"  - {f.name}")
            print()
        
        # Process each audio file
        results = []
        for audio_file in audio_files:
            result = process_audio_file(
                audio_file=audio_file,
                user_goal=args.goal,
                coordinator=coordinator
            )
            results.append({
                'file': audio_file.name,
                'result': result,
                'success': result is not None
            })
            print()  # Blank line between files
        
        # Print summary
        logger.info("=" * 80)
        logger.info("PROCESSING SUMMARY")
        logger.info("=" * 80)
        
        successful = sum(1 for r in results if r['success'])
        failed = len(results) - successful
        
        logger.info(f"Total files processed: {len(results)}")
        logger.info(f"  ✓ Successful: {successful}")
        logger.info(f"  ✗ Failed: {failed}")
        
        if successful > 0:
            logger.info("\nSuccessful outputs:")
            for r in results:
                if r['success']:
                    output_file = r['result'].get('output_file', 'N/A')
                    reward = r['result'].get('reward', 0)
                    logger.info(f"  {r['file']} → {output_file} (reward: {reward:.2f})")
        
        logger.info("=" * 80)
        
        # Cleanup
        state_manager.disconnect()
        
        # Exit with appropriate code
        sys.exit(0 if failed == 0 else 1)
    
    except KeyboardInterrupt:
        logger.info("\n\nInterrupted by user")
        sys.exit(130)
    
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
