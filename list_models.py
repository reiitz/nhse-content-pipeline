"""List available Gemini models."""
import google.generativeai as genai

api_key = "AIzaSyAss9XpaI9qNfIt4ijezmGTb9nzGChtzrM"  # Your actual key

genai.configure(api_key=api_key)

print("Available models:")
print("=" * 60)

for model in genai.list_models():
    if 'generateContent' in model.supported_generation_methods:
        print(f"✓ {model.name}") 