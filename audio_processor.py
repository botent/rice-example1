"""
Audio Processor Module for drum separation using Demucs.
Handles audio file processing, quality metrics, and model management.
"""
import os
import subprocess
import logging
import time
import numpy as np
from pathlib import Path
from typing import Dict, Optional, Tuple, List
import soundfile as sf
import librosa

import config

logger = logging.getLogger(__name__)


class AudioProcessor:
    """Handles audio processing operations using Demucs."""
    
    def __init__(
        self,
        cache_dir: Path = config.CACHE_DIR,
        temp_dir: Path = config.TEMP_DIR,
        output_dir: Path = config.OUTPUTS_DIR
    ):
        """
        Initialize audio processor.
        
        Args:
            cache_dir: Directory for model cache
            temp_dir: Directory for temporary files
            output_dir: Directory for final outputs
        """
        self.cache_dir = cache_dir
        self.temp_dir = temp_dir
        self.output_dir = output_dir
        
        # Ensure directories exist
        for dir_path in [cache_dir, temp_dir, output_dir]:
            dir_path.mkdir(exist_ok=True)
        
        logger.info("Audio Processor initialized")
    
    def validate_audio_file(self, filepath: Path) -> bool:
        """
        Validate that the audio file exists and is readable.
        
        Args:
            filepath: Path to audio file
            
        Returns:
            True if valid
        """
        if not filepath.exists():
            logger.error(f"Audio file not found: {filepath}")
            return False
        
        if filepath.suffix.lower() not in ['.wav', '.mp3', '.flac', '.ogg']:
            logger.error(f"Unsupported audio format: {filepath.suffix}")
            return False
        
        try:
            # Try to read audio metadata
            info = sf.info(str(filepath))
            logger.info(f"Audio file valid: {info.samplerate}Hz, {info.channels}ch, {info.duration:.2f}s")
            return True
        except Exception as e:
            logger.error(f"Failed to read audio file: {e}")
            return False
    
    def separate_drums(
        self,
        input_file: Path,
        model: str = "htdemucs",
        overlap: float = 0.25,
        shifts: int = 1,
        output_name: Optional[str] = None
    ) -> Optional[Dict[str, Path]]:
        """
        Separate drums from audio using Demucs.
        
        Args:
            input_file: Path to input audio file
            model: Demucs model to use (htdemucs, htdemucs_ft, htdemucs_6s)
            overlap: Overlap between splits (0.0-1.0)
            shifts: Number of random shifts for prediction averaging
            output_name: Optional custom output name
            
        Returns:
            Dictionary with paths to separated stems, or None if failed
        """
        if not self.validate_audio_file(input_file):
            return None
        
        logger.info(f"Starting drum separation: model={model}, overlap={overlap}, shifts={shifts}")
        
        # Create unique output directory for this separation
        if output_name is None:
            output_name = f"{input_file.stem}_{model}_{int(time.time())}"
        
        output_subdir = self.temp_dir / output_name
        
        try:
            # Build demucs command
            # Using --two-stems=drums separates into drums and no_drums (everything else)
            cmd = [
                "demucs",
                "--two-stems=drums",  # Only separate drums vs everything else
                "-n", model,
                "--out", str(self.temp_dir),
                "--overlap", str(overlap),
                "--shifts", str(shifts),
                "--jobs", "1",  # Control parallelism
                str(input_file)
            ]
            
            logger.info(f"Running command: {' '.join(cmd)}")
            
            # Run demucs
            start_time = time.time()
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=config.MCTS_SIMULATION_TIMEOUT
            )
            
            processing_time = time.time() - start_time
            
            if result.returncode != 0:
                logger.error(f"Demucs failed: {result.stderr}")
                return None
            
            logger.info(f"Demucs completed in {processing_time:.2f}s")
            
            # Find output files
            # Demucs creates: temp_dir/model/input_filename/drums.wav and no_drums.wav
            expected_output_dir = self.temp_dir / model / input_file.stem
            
            if not expected_output_dir.exists():
                logger.error(f"Output directory not found: {expected_output_dir}")
                return None
            
            drums_path = expected_output_dir / "drums.wav"
            no_drums_path = expected_output_dir / "no_drums.wav"
            
            if not drums_path.exists() or not no_drums_path.exists():
                logger.error("Expected output files not found")
                return None
            
            # Copy no_drums (the desired output) to final output directory
            final_output = self.output_dir / f"{output_name}_no_drums.wav"
            import shutil
            shutil.copy2(no_drums_path, final_output)
            
            logger.info(f"Drum separation successful: {final_output}")
            
            return {
                'drums': drums_path,
                'no_drums': no_drums_path,
                'final_output': final_output,
                'processing_time': processing_time
            }
            
        except subprocess.TimeoutExpired:
            logger.error(f"Demucs timeout after {config.MCTS_SIMULATION_TIMEOUT}s")
            return None
        except Exception as e:
            logger.error(f"Drum separation failed: {e}")
            return None
    
    def compute_quality_metrics(
        self,
        original_file: Path,
        separated_file: Path,
        reference_drums: Optional[Path] = None
    ) -> Dict[str, float]:
        """
        Compute quality metrics for separated audio.
        
        Args:
            original_file: Original input audio
            separated_file: Separated audio (no drums)
            reference_drums: Optional ground truth drums for SDR calculation
            
        Returns:
            Dictionary of quality metrics
        """
        try:
            # Load audio files
            original, sr_orig = librosa.load(str(original_file), sr=None, mono=True)
            separated, sr_sep = librosa.load(str(separated_file), sr=None, mono=True)
            
            # Ensure same sample rate
            if sr_orig != sr_sep:
                separated = librosa.resample(separated, orig_sr=sr_sep, target_sr=sr_orig)
            
            # Ensure same length
            min_len = min(len(original), len(separated))
            original = original[:min_len]
            separated = separated[:min_len]
            
            metrics = {}
            
            # 1. Signal-to-Distortion Ratio (SDR) approximation
            # We estimate by comparing original to separated
            # Higher SDR = better separation (drums more removed)
            difference = original - separated  # This should be the drums
            signal_power = np.mean(separated ** 2)
            distortion_power = np.mean(difference ** 2)
            
            if distortion_power > 0:
                sdr_estimate = 10 * np.log10(signal_power / distortion_power)
                metrics['sdr_estimate'] = float(sdr_estimate)
            else:
                metrics['sdr_estimate'] = float('inf')
            
            # 2. Energy reduction (how much energy was removed)
            original_energy = np.sum(original ** 2)
            separated_energy = np.sum(separated ** 2)
            energy_reduction = (original_energy - separated_energy) / original_energy
            metrics['energy_reduction'] = float(energy_reduction)
            
            # 3. Spectral centroid shift (frequency characteristic change)
            orig_centroid = np.mean(librosa.feature.spectral_centroid(y=original, sr=sr_orig))
            sep_centroid = np.mean(librosa.feature.spectral_centroid(y=separated, sr=sr_orig))
            metrics['spectral_centroid_shift'] = float(abs(orig_centroid - sep_centroid))
            
            # 4. Zero crossing rate (percussive content indicator)
            orig_zcr = np.mean(librosa.feature.zero_crossing_rate(original))
            sep_zcr = np.mean(librosa.feature.zero_crossing_rate(separated))
            zcr_reduction = (orig_zcr - sep_zcr) / orig_zcr
            metrics['zcr_reduction'] = float(zcr_reduction)
            
            # 5. RMS energy
            orig_rms = np.sqrt(np.mean(original ** 2))
            sep_rms = np.sqrt(np.mean(separated ** 2))
            metrics['original_rms'] = float(orig_rms)
            metrics['separated_rms'] = float(sep_rms)
            
            logger.info(f"Quality metrics computed: SDR≈{metrics.get('sdr_estimate', 0):.2f}dB, "
                       f"Energy reduction={metrics.get('energy_reduction', 0):.2%}")
            
            return metrics
            
        except Exception as e:
            logger.error(f"Failed to compute quality metrics: {e}")
            return {
                'sdr_estimate': 0.0,
                'energy_reduction': 0.0,
                'error': str(e)
            }
    
    def calculate_reward(
        self,
        metrics: Dict[str, float],
        processing_time: float
    ) -> float:
        """
        Calculate reward score for MCTS based on quality metrics.
        
        Args:
            metrics: Quality metrics dictionary
            processing_time: Time taken for processing
            
        Returns:
            Reward score (higher is better)
        """
        # Base reward on SDR estimate
        sdr_reward = metrics.get('sdr_estimate', 0.0)
        
        # Bonus for high energy reduction (means drums were removed)
        energy_bonus = metrics.get('energy_reduction', 0.0) * 10
        
        # Penalty for very long processing times
        time_penalty = min(processing_time / 60, 5)  # Cap at 5 point penalty
        
        # Combined reward
        reward = (config.REWARD_SDR_WEIGHT * sdr_reward + 
                 config.REWARD_CLARITY_WEIGHT * energy_bonus -
                 time_penalty)
        
        # Ensure reward is bounded
        reward = max(-10, min(100, reward))
        
        logger.info(f"Calculated reward: {reward:.2f} "
                   f"(SDR: {sdr_reward:.2f}, Energy: {energy_bonus:.2f}, Time penalty: {time_penalty:.2f})")
        
        return float(reward)
    
    def get_audio_info(self, filepath: Path) -> Optional[Dict]:
        """
        Get metadata about an audio file.
        
        Args:
            filepath: Path to audio file
            
        Returns:
            Dictionary with audio information
        """
        try:
            info = sf.info(str(filepath))
            return {
                'filename': filepath.name,
                'samplerate': info.samplerate,
                'channels': info.channels,
                'duration': info.duration,
                'format': info.format,
                'subtype': info.subtype
            }
        except Exception as e:
            logger.error(f"Failed to get audio info: {e}")
            return None
    
    def cleanup_temp_files(self, output_name: str):
        """Clean up temporary files after processing."""
        try:
            temp_path = self.temp_dir / output_name
            if temp_path.exists():
                import shutil
                shutil.rmtree(temp_path)
                logger.info(f"Cleaned up temporary files: {temp_path}")
        except Exception as e:
            logger.warning(f"Failed to cleanup temp files: {e}")
