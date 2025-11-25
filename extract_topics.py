"""Extract Topic categories from taxonomy.txt"""
import json
import re

# Read the file
with open('taxonomy.txt', 'r') as f:
    content = f.read()

# Extract just the TAXONOMY array (remove the export const part)
json_str = re.search(r'TAXONOMY = (\[.*\])', content, re.DOTALL).group(1)
taxonomy = json.loads(json_str)

# Find the Topic category
topic_category = None
for cat in taxonomy:
    if cat['Category'] == 'Topic':
        topic_category = cat
        break

# Extract subcategory names
topics = []
for item in topic_category['Sub-category']:
    topic_name = list(item.keys())[0]  # Get the key (topic name)
    topics.append(topic_name)

# Write to simple text file
with open('topic_categories.txt', 'w') as f:
    for topic in topics:
        f.write(topic + '\n')

print(f"✅ Extracted {len(topics)} topic categories")
print("\nCategories:")
for topic in topics:
    print(f"  - {topic}")