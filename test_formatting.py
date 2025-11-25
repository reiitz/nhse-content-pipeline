"""Test HTML to Markdown conversion with Gemini."""
import sqlite3
from content_pipeline.ai_client import GoogleAIClient

# Get a page from database
conn = sqlite3.connect('pipeline.db')
cursor = conn.cursor()
cursor.execute('SELECT id, url, raw_html FROM pages WHERE id = 1')  # About page
page = cursor.fetchone()
conn.close()

page_id, url, html = page

print(f"Converting page: {url}")
print(f"HTML length: {len(html)} characters")
print("=" * 60)

# Create prompt
prompt = f"""You are an expert content editor. Convert this HTML to clean, readable Markdown.

RULES:
1. Use # for main headings, ## for subheadings
2. Use * for unordered lists
3. Preserve links as [text](url)
4. Remove navigation, footers, scripts, styles
5. Keep only the main content
6. Output ONLY markdown, no explanations

HTML:
{html[:3000]}

MARKDOWN:"""

# Call Gemini
client = GoogleAIClient()
markdown = client.generate(prompt, temperature=0.0)

print("\nGenerated Markdown:")
print("=" * 60)
print(markdown)
print("=" * 60)