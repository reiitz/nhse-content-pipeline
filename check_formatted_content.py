"""Check the formatted markdown content."""
import sqlite3

conn = sqlite3.connect('pipeline.db')
cursor = conn.cursor()

cursor.execute('''
    SELECT c.id, p.url, c.markdown, c.processed_at
    FROM processed_content c
    JOIN pages p ON c.page_id = p.id
''')

results = cursor.fetchall()

print(f"📝 Formatted Content ({len(results)} pages):")
print("=" * 60)

for content_id, url, markdown, processed_at in results:
    print(f"\nID: {content_id}")
    print(f"URL: {url}")
    print(f"Processed: {processed_at}")
    print(f"\nMarkdown preview (first 300 chars):")
    print("-" * 60)
    print(markdown[:300])
    print("-" * 60)

conn.close()