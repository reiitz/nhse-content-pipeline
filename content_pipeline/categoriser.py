"""
Content categorizer using LLMs to classify content.
Week 2: AI-powered taxonomy classification
"""

import sqlite3
from typing import Optional

from .ai_client import GoogleAIClient

class ContentCategorizer:
    """Categorizes content using LLMs and NHSE taxonomy."""

    CATEGORIZATION_PROMPT = """You are an expert in NHS England content classification.

Analyze this content and assign it to ONE of these categories:
{categories}

Content:
{markdown}

Return ONLY the category name (exact match from the list above), nothing else."""

    def __init__(self, ai_client: GoogleAIClient, taxonomy_file: str = 'topic_categories.txt'):
        """Initialize categorizer with AI client and taxonomy."""
        self.ai_client = ai_client

        # Load categories from file
        try:
            with open(taxonomy_file, 'r') as f:
                self.NHSE_CATEGORIES = [line.strip() for line in f if line.strip()]
            print(f"  ℹ️  Loaded {len(self.NHSE_CATEGORIES)} categories from {taxonomy_file}")
        except FileNotFoundError:
            print(f"  ⚠️  {taxonomy_file} not found, using default categories")
            self.NHSE_CATEGORIES = [
                "Services and products",
                "Teaching and guidance", 
                "Data and statistics",
            ]

    def categorize_content(self, content_id: int, db_path: str = 'pipeline.db') -> bool:
        """
        Categorize processed content.

        Args:
            content_id: ID of processed_content record
            db_path: Database path

        Returns:
            True if successful
        """
        # Get content from database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT markdown FROM processed_content WHERE id = ?', (content_id,))
        result = cursor.fetchone()

        if not result:
            conn.close()
            print(f"  ✗ Content {content_id} not found")
            return False

        markdown = result[0]
        print(f"  → Categorizing content {content_id}...")

        # Truncate if too long
        markdown_truncated = markdown[:1500]

        # Generate category
        categories_list = "\n".join([f"- {cat}" for cat in self.NHSE_CATEGORIES])
        prompt = self.CATEGORIZATION_PROMPT.format(
            categories=categories_list,
            markdown=markdown_truncated
        )

        category = self.ai_client.generate(prompt, temperature=0.0)

        if not category:
            conn.close()
            print(f"  ✗ Categorization failed for content {content_id}")
            return False

        # Clean up response (remove quotes, whitespace)
        category = category.strip().strip('"').strip("'")

        # Update database
        cursor.execute('''
            UPDATE processed_content 
            SET nhse_category = ?
            WHERE id = ?
        ''', (category, content_id))

        conn.commit()
        conn.close()

        print(f"  ✓ Categorized as: {category}")
        return True

# Test
if __name__ == "__main__":
    client = GoogleAIClient()
    categorizer = ContentCategorizer(client, taxonomy_file='topic_categories.txt')

    # Categorize the formatted content
    for content_id in [4, 5, 6]:
        categorizer.categorize_content(content_id)
        print()