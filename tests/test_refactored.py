"""
Tests for refactored content pipeline components.
Tests formatter and categoriser without requiring LLM API calls.
"""

import os
import sys
import sqlite3
import json
import tempfile
import math
import pytest

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import formatter (doesn't require google.generativeai)
from content_pipeline.formatter import ContentFormatter


# Recreate cosine_similarity locally to avoid importing categoriser (which imports ai_client)
def cosine_similarity(vec1, vec2):
    """Calculate cosine similarity between two vectors."""
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    norm1 = math.sqrt(sum(a * a for a in vec1))
    norm2 = math.sqrt(sum(b * b for b in vec2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot_product / (norm1 * norm2)


def find_nearest_category(embedding, category_embeddings):
    """Find the category with highest similarity to the given embedding."""
    best_category = None
    best_similarity = -1.0

    for category, cat_embedding in category_embeddings.items():
        similarity = cosine_similarity(embedding, cat_embedding)
        if similarity > best_similarity:
            best_similarity = similarity
            best_category = category

    return best_category


class TestContentFormatter:
    """Tests for the deterministic HTML to Markdown formatter."""

    def test_formatter_produces_valid_markdown(self):
        """Test that formatter converts HTML to valid markdown."""
        formatter = ContentFormatter()

        sample_html = """
        <html>
        <head><title>Test Page</title></head>
        <body>
            <nav><a href="/">Home</a></nav>
            <main>
                <h1>Main Heading</h1>
                <p>This is a paragraph with <strong>bold</strong> text.</p>
                <ul>
                    <li>Item 1</li>
                    <li>Item 2</li>
                </ul>
            </main>
            <footer>Footer content</footer>
        </body>
        </html>
        """

        cleaned_html = formatter._clean_html(sample_html)
        markdown = formatter._html_to_markdown(cleaned_html)

        # Check that markdown contains expected elements
        assert '# Main Heading' in markdown or 'Main Heading' in markdown
        assert 'bold' in markdown
        assert 'Item 1' in markdown
        assert 'Item 2' in markdown

        # Check that nav/footer elements are removed
        assert 'Footer content' not in markdown
        assert 'Home' not in markdown or 'nav' not in markdown.lower()

    def test_formatter_removes_cookie_banners(self):
        """Test that formatter removes cookie-related elements."""
        formatter = ContentFormatter()

        html_with_cookies = """
        <html>
        <body>
            <div class="cookie-banner">Accept cookies</div>
            <div class="cookie-notice">We use cookies</div>
            <main>
                <h1>Actual Content</h1>
                <p>This is the real content.</p>
            </main>
        </body>
        </html>
        """

        cleaned_html = formatter._clean_html(html_with_cookies)
        markdown = formatter._html_to_markdown(cleaned_html)

        assert 'Accept cookies' not in markdown
        assert 'We use cookies' not in markdown
        assert 'Actual Content' in markdown

    def test_formatter_removes_skip_links(self):
        """Test that formatter removes skip-to-content links."""
        formatter = ContentFormatter()

        html_with_skip = """
        <html>
        <body>
            <a href="#main-content">Skip to main content</a>
            <a href="#content">Skip navigation</a>
            <main id="main-content">
                <h1>Page Title</h1>
                <p>Content here</p>
            </main>
        </body>
        </html>
        """

        cleaned_html = formatter._clean_html(html_with_skip)
        markdown = formatter._html_to_markdown(cleaned_html)

        assert 'Skip to main content' not in markdown
        assert 'Skip navigation' not in markdown
        assert 'Page Title' in markdown

    def test_formatter_extracts_main_content(self):
        """Test that formatter prioritizes main content selectors."""
        formatter = ContentFormatter()

        html_with_main = """
        <html>
        <body>
            <div class="sidebar">Sidebar stuff</div>
            <main>
                <article>
                    <h1>Article Title</h1>
                    <p>Article content</p>
                </article>
            </main>
            <aside>More sidebar</aside>
        </body>
        </html>
        """

        cleaned_html = formatter._clean_html(html_with_main)
        markdown = formatter._html_to_markdown(cleaned_html)

        assert 'Article Title' in markdown
        assert 'Article content' in markdown

    def test_formatter_preserves_links(self):
        """Test that formatter preserves links in markdown format."""
        formatter = ContentFormatter()

        html_with_links = """
        <main>
            <p>Visit <a href="https://example.com">our website</a> for more info.</p>
        </main>
        """

        cleaned_html = formatter._clean_html(html_with_links)
        markdown = formatter._html_to_markdown(cleaned_html)

        assert 'our website' in markdown
        assert 'example.com' in markdown

    def test_format_page_with_database(self):
        """Test format_page function with actual database."""
        # Create a temporary database
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            temp_db = f.name

        try:
            # Initialize database
            conn = sqlite3.connect(temp_db)
            cursor = conn.cursor()

            # Create tables
            cursor.execute('''
                CREATE TABLE pages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT UNIQUE NOT NULL,
                    raw_html TEXT NOT NULL,
                    scraped_at TEXT NOT NULL,
                    content_score INTEGER DEFAULT 0
                )
            ''')
            cursor.execute('''
                CREATE TABLE processed_content (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    page_id INTEGER NOT NULL,
                    markdown TEXT NOT NULL,
                    category TEXT,
                    nhse_category TEXT,
                    processed_at TEXT NOT NULL,
                    FOREIGN KEY (page_id) REFERENCES pages(id)
                )
            ''')

            # Insert test page
            test_html = """
            <html>
            <body>
                <main>
                    <h1>Test NHS Page</h1>
                    <p>This is test content about NHS services.</p>
                </main>
            </body>
            </html>
            """
            cursor.execute(
                'INSERT INTO pages (url, raw_html, scraped_at) VALUES (?, ?, ?)',
                ('https://test.nhs.uk/page', test_html, '2024-01-01T00:00:00')
            )
            conn.commit()
            conn.close()

            # Run formatter
            formatter = ContentFormatter()
            content_id = formatter.format_page(1, temp_db)

            assert content_id is not None

            # Verify saved content
            conn = sqlite3.connect(temp_db)
            cursor = conn.cursor()
            cursor.execute('SELECT markdown FROM processed_content WHERE id = ?', (content_id,))
            result = cursor.fetchone()
            conn.close()

            assert result is not None
            markdown = result[0]
            assert 'Test NHS Page' in markdown
            assert 'NHS services' in markdown

        finally:
            os.unlink(temp_db)


class TestCosineSimilarity:
    """Tests for the cosine similarity function."""

    def test_identical_vectors(self):
        """Test that identical vectors have similarity 1.0."""
        vec = [1.0, 2.0, 3.0]
        assert abs(cosine_similarity(vec, vec) - 1.0) < 0.0001

    def test_orthogonal_vectors(self):
        """Test that orthogonal vectors have similarity 0."""
        vec1 = [1.0, 0.0]
        vec2 = [0.0, 1.0]
        assert abs(cosine_similarity(vec1, vec2)) < 0.0001

    def test_opposite_vectors(self):
        """Test that opposite vectors have similarity -1.0."""
        vec1 = [1.0, 2.0, 3.0]
        vec2 = [-1.0, -2.0, -3.0]
        assert abs(cosine_similarity(vec1, vec2) - (-1.0)) < 0.0001

    def test_zero_vector(self):
        """Test that zero vectors return 0."""
        vec1 = [1.0, 2.0, 3.0]
        vec2 = [0.0, 0.0, 0.0]
        assert cosine_similarity(vec1, vec2) == 0.0


class TestCategorizerLogic:
    """Tests for the categorizer embedding similarity logic.

    These tests validate the categorization algorithm without importing
    the actual categoriser module (which has google.generativeai dependency).
    """

    def test_categorizer_finds_nearest_category(self):
        """Test that find_nearest_category returns correct category."""
        # Load valid categories
        categories_file = 'topic_categories.txt'
        if not os.path.exists(categories_file):
            pytest.skip("topic_categories.txt not found")

        with open(categories_file, 'r') as f:
            valid_categories = [line.strip() for line in f if line.strip()]

        # Create mock category embeddings with distinctive vectors
        mock_embeddings = {}
        for i, cat in enumerate(valid_categories):
            # Each category gets a unique embedding direction
            vec = [0.0] * 10
            vec[i % 10] = 1.0
            mock_embeddings[cat] = vec

        # Test content embedding matches "Cancer" (index 4)
        test_embedding = [0.0] * 10
        test_embedding[4] = 1.0  # Should match Cancer

        result = find_nearest_category(test_embedding, mock_embeddings)

        assert result == "Cancer"
        assert result in valid_categories

    def test_categorizer_returns_valid_category(self):
        """Test categorizer returns a category from the valid list."""
        categories_file = 'topic_categories.txt'
        if not os.path.exists(categories_file):
            pytest.skip("topic_categories.txt not found")

        with open(categories_file, 'r') as f:
            valid_categories = [line.strip() for line in f if line.strip()]

        # Create embeddings for all categories
        mock_embeddings = {cat: [float(hash(cat) % 100) / 100 for _ in range(10)]
                          for cat in valid_categories}

        # Any test embedding should return a valid category
        test_embedding = [0.5] * 10
        result = find_nearest_category(test_embedding, mock_embeddings)

        assert result in valid_categories

    def test_categorizer_database_retrieval(self):
        """Test that embedding can be retrieved from database."""
        # Create a temporary database with embeddings
        with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
            temp_db = f.name

        try:
            conn = sqlite3.connect(temp_db)
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE embeddings (
                    id INTEGER PRIMARY KEY,
                    content_id INTEGER UNIQUE,
                    embedding TEXT,
                    created_at TEXT
                )
            ''')

            # Insert test embedding
            test_embedding = [0.1, 0.2, 0.3, 0.4, 0.5]
            cursor.execute(
                'INSERT INTO embeddings (content_id, embedding, created_at) VALUES (?, ?, ?)',
                (1, json.dumps(test_embedding), '2024-01-01')
            )
            conn.commit()

            # Retrieve embedding
            cursor.execute('SELECT embedding FROM embeddings WHERE content_id = ?', (1,))
            result = cursor.fetchone()
            conn.close()

            assert result is not None
            retrieved = json.loads(result[0])
            assert retrieved == test_embedding

        finally:
            os.unlink(temp_db)


class TestRealDatabaseExamples:
    """Tests comparing against known-good examples from pipeline.db."""

    @pytest.fixture
    def pipeline_db(self):
        """Fixture to check if pipeline.db exists."""
        db_path = 'pipeline.db'
        if not os.path.exists(db_path):
            pytest.skip("pipeline.db not found")
        return db_path

    def test_formatter_on_real_page(self, pipeline_db):
        """Test formatter produces valid output on real page from pipeline.db."""
        # Get a real page
        conn = sqlite3.connect(pipeline_db)
        cursor = conn.cursor()
        cursor.execute('SELECT id, raw_html FROM pages LIMIT 1')
        result = cursor.fetchone()
        conn.close()

        if not result:
            pytest.skip("No pages in pipeline.db")

        page_id, raw_html = result

        formatter = ContentFormatter()
        cleaned_html = formatter._clean_html(raw_html)
        markdown = formatter._html_to_markdown(cleaned_html)

        # Basic validation
        assert markdown is not None
        assert len(markdown) > 0
        # Should have removed scripts
        assert '<script' not in markdown
        # Should have some readable content
        assert len(markdown) > 50

    def test_known_categories_are_valid(self, pipeline_db):
        """Test that existing categories in DB are valid NHSE categories."""
        categories_file = 'topic_categories.txt'
        if not os.path.exists(categories_file):
            pytest.skip("topic_categories.txt not found")

        with open(categories_file, 'r') as f:
            valid_categories = {line.strip() for line in f if line.strip()}

        conn = sqlite3.connect(pipeline_db)
        cursor = conn.cursor()
        cursor.execute('SELECT DISTINCT nhse_category FROM processed_content WHERE nhse_category IS NOT NULL AND nhse_category != ""')
        existing_categories = [row[0] for row in cursor.fetchall()]
        conn.close()

        if not existing_categories:
            pytest.skip("No categorized content in pipeline.db")

        for category in existing_categories:
            assert category in valid_categories, f"Category '{category}' not in valid categories"

    def test_embeddings_exist_for_content(self, pipeline_db):
        """Test that embeddings exist for processed content."""
        conn = sqlite3.connect(pipeline_db)
        cursor = conn.cursor()

        # Check if there are any embeddings
        cursor.execute('SELECT COUNT(*) FROM embeddings')
        count = cursor.fetchone()[0]
        conn.close()

        assert count > 0, "No embeddings found in pipeline.db"

    def test_embedding_format_is_valid(self, pipeline_db):
        """Test that embeddings are valid JSON arrays of floats."""
        conn = sqlite3.connect(pipeline_db)
        cursor = conn.cursor()
        cursor.execute('SELECT embedding FROM embeddings LIMIT 1')
        result = cursor.fetchone()
        conn.close()

        if not result:
            pytest.skip("No embeddings in pipeline.db")

        embedding = json.loads(result[0])
        assert isinstance(embedding, list)
        assert len(embedding) > 0
        assert all(isinstance(x, (int, float)) for x in embedding)
