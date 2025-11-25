"""
Content formatter using LLMs to convert HTML to Markdown.
Week 2: AI-powered content processing
"""

import sqlite3
from datetime import datetime
from typing import Optional

from .ai_client import GoogleAIClient
from .models import ProcessedContent

class ContentFormatter:
    """Formats HTML content to clean Markdown using LLMs."""

    FORMATTING_PROMPT = """You are an expert content editor. Convert this HTML to clean, readable Markdown.

RULES:
1. Use # for main headings, ## for subheadings  
2. Use * for unordered lists
3. Preserve links as [text](url)
4. **IGNORE and REMOVE**: cookie banners, cookie notices, navigation menus, footers, "Skip to content" links, search boxes
5. Keep ONLY the main page content (the article/information the page is about)
6. Output ONLY markdown, no explanations
7. Do not include any cookie consent text

HTML:
{html}

MARKDOWN:"""

    def __init__(self, ai_client: GoogleAIClient):
        """Initialize formatter with AI client."""
        self.ai_client = ai_client

    def format_page(self, page_id: int, db_path: str = 'pipeline.db') -> Optional[int]:
        """
        Format a page from HTML to Markdown.

        Args:
            page_id: ID of page in database
            db_path: Database path

        Returns:
            ID of created processed_content record, or None
        """
        # Get page from database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT url, raw_html FROM pages WHERE id = ?', (page_id,))
        result = cursor.fetchone()
        conn.close()

        if not result:
            print(f"  ✗ Page {page_id} not found")
            return None

        url, html = result
        print(f"  → Formatting: {url}")

        # Truncate HTML if too long (Gemini has token limits)
        html_truncated = html[:5000]  # Keep first 5000 chars

        # Generate markdown
        prompt = self.FORMATTING_PROMPT.format(html=html_truncated)
        markdown = self.ai_client.generate(prompt, temperature=0.0)

        if not markdown:
            print(f"  ✗ Formatting failed for page {page_id}")
            return None

        # Save to database
        content = ProcessedContent(
            page_id=page_id,
            markdown=markdown,
            category="",  # Will be filled by categorizer
            nhse_category="",  # Will be filled by categorizer
            processed_at=datetime.now()
        )

        content_id = content.save(db_path)
        print(f"  ✓ Formatted (content_id: {content_id})")

        return content_id

# Test
if __name__ == "__main__":
    from models import init_database

    init_database()

    client = GoogleAIClient()
    formatter = ContentFormatter(client)

    # Format the first 3 pages
    for page_id in [1, 2, 3]:
        content_id = formatter.format_page(page_id)
        print(f"Page {page_id} → Content {content_id}\n")