"""
Content formatter using BeautifulSoup and markdownify for HTML to Markdown conversion.
Deterministic replacement for LLM-based formatting.
"""

import sqlite3
from datetime import datetime
from typing import Optional

from bs4 import BeautifulSoup
from markdownify import markdownify as md

from .models import ProcessedContent


class ContentFormatter:
    """Formats HTML content to clean Markdown using BeautifulSoup and markdownify."""

    # Elements to remove from HTML before conversion
    ELEMENTS_TO_REMOVE = [
        'nav', 'footer', 'header', 'aside',
        'script', 'style', 'noscript', 'iframe',
        'form', 'button', 'input', 'select', 'textarea',
    ]

    # CSS selectors for elements to remove
    SELECTORS_TO_REMOVE = [
        '.cookie-banner', '.cookie-notice', '.cookie-consent',
        '.skip-link', '.skip-to-content', '[class*="cookie"]',
        '.navigation', '.nav-', '.site-header', '.site-footer',
        '.search-box', '.search-form', '#search',
        '.breadcrumb', '.breadcrumbs',
        '.social-share', '.share-buttons',
        '.sidebar', '.related-content',
    ]

    # CSS selectors for main content (in order of preference)
    MAIN_CONTENT_SELECTORS = [
        'main',
        'article',
        '.page-content',
        '.content',
        '.main-content',
        '#content',
        '#main',
        'body',
    ]

    def __init__(self, ai_client=None):
        """Initialize formatter. ai_client is accepted for interface compatibility but not used."""
        pass

    def _extract_main_content(self, soup: BeautifulSoup) -> BeautifulSoup:
        """Extract the main content area from the page."""
        for selector in self.MAIN_CONTENT_SELECTORS:
            content = soup.select_one(selector)
            if content:
                return content
        return soup

    def _clean_html(self, html: str) -> str:
        """Remove unwanted elements and return cleaned HTML."""
        soup = BeautifulSoup(html, 'html.parser')

        # Remove unwanted elements by tag name
        for tag in self.ELEMENTS_TO_REMOVE:
            for element in soup.find_all(tag):
                element.decompose()

        # Remove elements by CSS selector
        for selector in self.SELECTORS_TO_REMOVE:
            try:
                for element in soup.select(selector):
                    element.decompose()
            except Exception:
                # Some selectors may not be valid, skip them
                pass

        # Remove skip links (often have "skip" in text or href)
        for link in soup.find_all('a'):
            link_text = link.get_text().lower()
            link_href = (link.get('href') or '').lower()
            if 'skip' in link_text or '#main' in link_href or '#content' in link_href:
                link.decompose()

        # Extract main content
        main_content = self._extract_main_content(soup)

        return str(main_content)

    def _html_to_markdown(self, html: str) -> str:
        """Convert cleaned HTML to Markdown."""
        markdown = md(
            html,
            heading_style='ATX',  # Use # for headings
            bullets='*',  # Use * for lists
            strip=['script', 'style'],
        )

        # Clean up excessive whitespace
        lines = markdown.split('\n')
        cleaned_lines = []
        prev_empty = False

        for line in lines:
            line = line.rstrip()
            is_empty = not line.strip()

            # Skip multiple consecutive empty lines
            if is_empty and prev_empty:
                continue

            cleaned_lines.append(line)
            prev_empty = is_empty

        return '\n'.join(cleaned_lines).strip()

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

        # Clean HTML and convert to markdown
        cleaned_html = self._clean_html(html)
        markdown = self._html_to_markdown(cleaned_html)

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
    from .models import init_database

    init_database()

    formatter = ContentFormatter()

    # Format the first 3 pages
    for page_id in [1, 2, 3]:
        content_id = formatter.format_page(page_id)
        print(f"Page {page_id} → Content {content_id}\n")
