"""Quick test to verify database structure."""
import sqlite3

conn = sqlite3.connect('pipeline.db')
cursor = conn.cursor()

# Get all table names
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()

print("📊 Tables in database:")
for table in tables:
    print(f"  ✓ {table[0]}")

# Check pages table structure
cursor.execute("PRAGMA table_info(pages)")
print("\n📋 Pages table columns:")
for col in cursor.fetchall():
    print(f"  - {col[1]} ({col[2]})")

conn.close()