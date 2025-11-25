"""Inspect stored page content."""
import sqlite3

conn = sqlite3.connect('pipeline.db')
cursor = conn.cursor()

# Get the digital technology page (ID 6, score 100)
cursor.execute('SELECT url, raw_html, content_score FROM pages WHERE id = ?', (6,))
page = cursor.fetchone()

print(f"URL: {page[0]}")  # Index 0 is url
print(f"Score: {page[2]}")  # Index 2 is content_score
print(f"\nFirst 1000 characters of HTML:")
print("=" * 60)
print(page[1][:1000])  # Index 1 is raw_html
print("=" * 60)

conn.close()