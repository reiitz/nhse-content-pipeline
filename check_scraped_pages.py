"""Check what pages were scraped."""
import sqlite3

conn = sqlite3.connect('pipeline.db')
cursor = conn.cursor()

cursor.execute('SELECT id, url, content_score, scraped_at FROM pages')
pages = cursor.fetchall()

print("📄 Scraped Pages:")
print("=" * 60)
for page in pages:
    print(f"ID: {page[0]}")
    print(f"URL: {page[1]}")
    print(f"Score: {page[2]}")
    print(f"Scraped: {page[3]}")
    print("-" * 60)

conn.close()