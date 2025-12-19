"""
LLM Handler for Google Gemini API integration.
Singleton pattern for efficient API client reuse.
"""
import os
from typing import Optional
from google import genai
from google.genai import types
import logging

logger = logging.getLogger(__name__)


class LLMHandler:
    """Singleton handler for Google Gemini API interactions."""
    
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LLMHandler, cls).__new__(cls)
            cls._instance._init_client()
        return cls._instance

    def _init_client(self):
        """Initialize the Gemini client with API key from environment."""
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY environment variable not set")
        
        self.client = genai.Client(api_key=api_key)
        self.model_name = "gemini-2.0-flash-exp"
        logger.info(f"LLM Handler initialized with model: {self.model_name}")

    def generate(
        self, 
        prompt: str, 
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_output_tokens: int = 8192
    ) -> str:
        """
        Generate text using the configured Gemini model.
        
        Args:
            prompt: The input prompt for generation
            system_instruction: Optional system instruction to guide the model
            temperature: Sampling temperature (0.0-1.0)
            max_output_tokens: Maximum tokens to generate
            
        Returns:
            Generated text response
        """
        config = types.GenerateContentConfig(
            temperature=temperature,
            top_p=0.95,
            top_k=40,
            max_output_tokens=max_output_tokens,
            system_instruction=system_instruction
        )
        
        try:
            logger.debug(f"Generating content with prompt length: {len(prompt)}")
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=config
            )
            
            result = response.text
            logger.debug(f"Generated response length: {len(result)}")
            return result
            
        except Exception as e:
            logger.error(f"LLM Generation Error: {e}")
            return f"Error generating response: {e}"

    def generate_json(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.3
    ) -> str:
        """
        Generate structured JSON output.
        Uses lower temperature for more deterministic results.
        
        Args:
            prompt: The input prompt (should request JSON format)
            system_instruction: Optional system instruction
            temperature: Sampling temperature (lower for JSON)
            
        Returns:
            JSON string response
        """
        if system_instruction is None:
            system_instruction = "You are a helpful assistant that outputs valid JSON only."
        
        return self.generate(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=4096
        )

    def analyze_audio_goal(self, audio_filename: str, user_goal: str) -> str:
        """
        Analyze user's audio processing goal and generate solution strategies.
        
        Args:
            audio_filename: Name of the audio file to process
            user_goal: User's stated objective
            
        Returns:
            Detailed analysis and solution strategies
        """
        prompt = f"""
You are an expert audio engineer specializing in source separation and music information retrieval.

User Goal: {user_goal}
Audio File: {audio_filename}

Task: Analyze this goal and provide:
1. A clear understanding of what the user wants to achieve
2. The specific audio processing challenge (e.g., drum removal, vocal isolation)
3. Potential approaches and techniques to solve this
4. Key quality metrics to evaluate success

Provide a detailed analysis in a structured format.
"""
        
        system_instruction = """You are an expert audio engineer with deep knowledge of:
- Source separation techniques (Demucs, Spleeter, MDX-Net)
- Music information retrieval
- Audio quality metrics (SDR, SIR, SAR)
- Signal processing and spectral analysis"""
        
        return self.generate(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.7
        )

    def generate_solution_space(self, audio_goal_analysis: str) -> str:
        """
        Generate comprehensive solution space for MCTS exploration.
        
        Args:
            audio_goal_analysis: Analysis of the audio processing goal
            
        Returns:
            JSON structure of solution combinations
        """
        prompt = f"""
Based on this audio processing goal analysis:

{audio_goal_analysis}

Generate a comprehensive solution space as JSON with the following structure:
{{
    "primary_technique": "description",
    "models": [
        {{
            "name": "model_name",
            "description": "what it does",
            "expected_quality": "high/medium/low",
            "processing_time": "fast/medium/slow"
        }}
    ],
    "parameter_variations": [
        {{
            "params": {{"overlap": 0.25, "shifts": 1}},
            "rationale": "why this combination",
            "expected_outcome": "description"
        }}
    ],
    "quality_metrics": ["metric1", "metric2"],
    "expected_challenges": ["challenge1", "challenge2"]
}}

For drum separation, consider diverse approaches:
- Deep learning models: htdemucs, htdemucs_ft, htdemucs_6s
- Parameter variations for "params" field MUST include "overlap" and "shifts" keys:
  - overlap: floating point values like 0.25, 0.5, 0.75 (controls audio overlap)
  - shifts: integer values like 1, 5, 10 (number of random shifts for better separation)
- You can add other parameters in "params" but "overlap" and "shifts" are REQUIRED

Be creative with parameter combinations. Output ONLY valid JSON, no markdown code blocks, no additional text.
"""
        
        return self.generate_json(
            prompt=prompt,
            temperature=0.3
        )

    def evaluate_solution_quality(
        self,
        solution_metadata: dict,
        metrics: dict
    ) -> str:
        """
        Evaluate the quality of a solution using LLM reasoning.
        
        Args:
            solution_metadata: Metadata about the solution attempt
            metrics: Computed quality metrics
            
        Returns:
            Qualitative evaluation and improvement suggestions
        """
        prompt = f"""
Evaluate this audio drum separation solution:

Solution Details:
{solution_metadata}

Computed Metrics:
{metrics}

Provide:
1. Quality assessment (excellent/good/acceptable/poor)
2. Strengths of this approach
3. Weaknesses or artifacts likely present
4. Suggestions for improvement
5. Whether this branch should be further explored (yes/no/maybe)

Be concise but thorough.
"""
        
        return self.generate(
            prompt=prompt,
            system_instruction="You are an expert audio quality evaluator.",
            temperature=0.5
        )
