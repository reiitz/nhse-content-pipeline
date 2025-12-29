"""
Anthropic Claude client for LLM operations.
"""
import anthropic
import os
from typing import Optional
import time


class AnthropicClient:
    """Client for Anthropic Claude API calls."""

    def __init__(self):
        self.client = anthropic.Anthropic()
        self.model = 'claude-sonnet-4-20250514'

    def generate(self, prompt: str, temperature: float = 0.0, max_retries: int = 3) -> Optional[str]:
        """Generate text using Claude."""
        for attempt in range(max_retries):
            try:
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=1024,
                    messages=[{'role': 'user', 'content': prompt}]
                )
                return response.content[0].text
            except Exception as e:
                print(f"  ⚠ API error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)
        return None


if __name__ == "__main__":
    client = AnthropicClient()
    result = client.generate("Say hello")
    print(result)