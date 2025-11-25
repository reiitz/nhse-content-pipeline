"""Test Google AI Studio connection."""
import google.generativeai as genai

api_key = "AIzaSyAss9XpaI9qNfIt4ijezmGTb9nzGChtzrM"  # Your actual key

print("🔑 API key set")
print("🧪 Testing Gemini connection...")

genai.configure(api_key=api_key)
model = genai.GenerativeModel('gemini-2.0-flash')  # Use this model

response = model.generate_content("Say 'Hello from Gemini!' in one sentence.")

print("✅ Connection successful!")
print(f"\nGemini response: {response.text}")