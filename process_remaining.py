"""Format and categorize remaining pages."""
from content_pipeline.ai_client import GoogleAIClient
from content_pipeline.formatter import ContentFormatter
from content_pipeline.categoriser import ContentCategorizer

client = GoogleAIClient()
formatter = ContentFormatter(client)
categorizer = ContentCategorizer(client)

# Format and categorize pages 4, 5, 6
for page_id in [4, 5, 6]:
    print(f'\n--- Processing Page {page_id} ---')
    content_id = formatter.format_page(page_id)
    if content_id:
        categorizer.categorize_content(content_id)

print("\n✅ All pages processed!")