"""Check complete pipeline results."""
import sqlite3

conn = sqlite3.connect('pipeline.db')
cursor = conn.cursor()

cursor.execute('''
    SELECT 
        p.id as page_id,
        p.url,
        p.content_score,
        c.id as content_id,
        c.nhse_category,
        c.processed_at
    FROM pages p
    LEFT JOIN processed_content c ON p.id = c.page_id
    ORDER BY p.id
''')

results = cursor.fetchall()

print("📊 Complete Pipeline Status:")
print("=" * 80)

for page_id, url, score, content_id, category, processed in results:
    print(f"\nPage {page_id}: {url}")
    print(f"  Score: {score}")
    if content_id:
        print(f"  ✅ Formatted (Content ID: {content_id})")
        print(f"  📁 Category: {category or 'Not categorized'}")
    else:
        print(f"  ⚠️  Not yet formatted")

conn.close()