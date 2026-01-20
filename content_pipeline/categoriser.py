"""
Content categorizer using embedding similarity.
Deterministic replacement for LLM-based classification.
"""

import sqlite3
import json
import os
from typing import Optional, List, Dict
import math

from .ai_client import GoogleAIClient


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    norm1 = math.sqrt(sum(a * a for a in vec1))
    norm2 = math.sqrt(sum(b * b for b in vec2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot_product / (norm1 * norm2)


class ContentCategorizer:
    """Categorizes content using embedding similarity with NHSE taxonomy."""

    CACHE_FILE = 'category_embeddings.json'

    def __init__(self, ai_client: GoogleAIClient = None, taxonomy_file: str = 'topic_categories.txt'):
        """
        Initialize categorizer with taxonomy and pre-computed category embeddings.

        Args:
            ai_client: GoogleAIClient for generating category embeddings (only needed for first run)
            taxonomy_file: Path to file containing category names (one per line)
        """
        self.ai_client = ai_client

        # Load categories from file
        try:
            with open(taxonomy_file, 'r') as f:
                self.NHSE_CATEGORIES = [line.strip() for line in f if line.strip()]
            print(f"  Loaded {len(self.NHSE_CATEGORIES)} categories from {taxonomy_file}")
        except FileNotFoundError:
            print(f"  {taxonomy_file} not found, using default categories")
            self.NHSE_CATEGORIES = [
                "Services and products",
                "Teaching and guidance",
                "Data and statistics",
            ]

        # Load or compute category embeddings
        self.category_embeddings = self._load_or_compute_embeddings()

    def _load_or_compute_embeddings(self) -> Dict[str, List[float]]:
        """Load category embeddings from cache or compute them."""
        # Try to load from cache
        if os.path.exists(self.CACHE_FILE):
            try:
                with open(self.CACHE_FILE, 'r') as f:
                    cached = json.load(f)
                # Verify all categories are present
                if all(cat in cached for cat in self.NHSE_CATEGORIES):
                    print(f"  Loaded {len(cached)} category embeddings from cache")
                    return cached
            except (json.JSONDecodeError, IOError):
                pass

        # Compute embeddings
        if not self.ai_client:
            raise ValueError("ai_client required to compute category embeddings (first run)")

        print(f"  Computing embeddings for {len(self.NHSE_CATEGORIES)} categories...")
        embeddings = {}
        for category in self.NHSE_CATEGORIES:
            embedding = self.ai_client.embed(category)
            if embedding:
                embeddings[category] = embedding
            else:
                print(f"  Warning: Failed to embed category '{category}'")

        # Save to cache
        with open(self.CACHE_FILE, 'w') as f:
            json.dump(embeddings, f)
        print(f"  Cached {len(embeddings)} category embeddings to {self.CACHE_FILE}")

        return embeddings

    def _get_content_embedding(self, content_id: int, db_path: str) -> Optional[List[float]]:
        """Retrieve content embedding from database."""
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT embedding FROM embeddings WHERE content_id = ?', (content_id,))
        result = cursor.fetchone()
        conn.close()

        if not result:
            return None
        return json.loads(result[0])

    def _find_nearest_category(self, embedding: List[float]) -> str:
        """Find the category with highest similarity to the given embedding."""
        best_category = None
        best_similarity = -1.0

        for category, cat_embedding in self.category_embeddings.items():
            similarity = cosine_similarity(embedding, cat_embedding)
            if similarity > best_similarity:
                best_similarity = similarity
                best_category = category

        return best_category

    def categorize_content(self, content_id: int, db_path: str = 'pipeline.db') -> bool:
        """
        Categorize processed content using embedding similarity.

        Args:
            content_id: ID of processed_content record
            db_path: Database path

        Returns:
            True if successful
        """
        print(f"  Categorizing content {content_id}...")

        # Get content embedding from database
        content_embedding = self._get_content_embedding(content_id, db_path)

        if not content_embedding:
            print(f"  No embedding found for content {content_id}")
            return False

        # Find nearest category
        category = self._find_nearest_category(content_embedding)

        if not category:
            print(f"  Categorization failed for content {content_id}")
            return False

        # Update database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE processed_content
            SET nhse_category = ?
            WHERE id = ?
        ''', (category, content_id))
        conn.commit()
        conn.close()

        print(f"  Categorized as: {category}")
        return True


# Test
if __name__ == "__main__":
    client = GoogleAIClient()
    categorizer = ContentCategorizer(client, taxonomy_file='topic_categories.txt')

    # Categorize the formatted content
    for content_id in [4, 5, 6]:
        categorizer.categorize_content(content_id)
        print()
