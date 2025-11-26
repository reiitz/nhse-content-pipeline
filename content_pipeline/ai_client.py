"""
Google AI Studio client for LLM operations.
Week 2: AI-powered content formatting
"""
import google.generativeai as genai
from typing import Optional
import time

# Temporary hardcoded key (same as test_gemini.py)
API_KEY = "AIzaSyAss9XpaI9qNfIt4ijezmGTb9nzGChtzrM"

class GoogleAIClient:
    """Client for Google AI Studio (Gemini) API calls."""
    
    def __init__(self):
        """Initialize client with API key."""
        genai.configure(api_key=API_KEY)
        self.model = genai.GenerativeModel('gemini-2.0-flash')
    
    def generate(self, 
                 prompt: str, 
                 temperature: float = 0.0,
                 max_retries: int = 3) -> Optional[str]:
        """Generate text using Gemini."""
        for attempt in range(max_retries):
            try:
                response = self.model.generate_content(
                    prompt,
                    generation_config=genai.types.GenerationConfig(
                        temperature=temperature,
                        max_output_tokens=2048,
                    )
                )
                return response.text
            except Exception as e:
                print(f"  ⚠ API error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
        return None
    
    def embed(self, text: str, max_retries: int = 3) -> Optional[list]:
        """
        Generate embedding vector for text using Google text-embedding-004.
        
        Returns:
            List of floats (768 dimensions) or None on failure
        """
        text = text[:8000] if len(text) > 8000 else text
        
        for attempt in range(max_retries):
            try:
                result = genai.embed_content(
                    model="models/text-embedding-004",
                    content=text,
                    task_type="retrieval_document"
                )
                return result['embedding']
            except Exception as e:
                print(f"  ⚠ Embed error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
        return None
    
    def test_connection(self) -> bool:
        """Test connection to Gemini."""
        response = self.generate("Say 'connected'")
        return response is not None


if __name__ == "__main__":
    client = GoogleAIClient()
    if client.test_connection():
        print("✅ GoogleAIClient working!")
    else:
        print("❌ Connection failed")
