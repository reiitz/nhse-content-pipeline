"""
Core data models for content cleaning pipeline.
Week 1: Database schema and OOP design
"""

import sqlite3
from datetime import datetime
from typing import Optional
from dataclasses import dataclass

@dataclass
class ContentPage:
    """Represents a scraped web page (raw HTML)."""
    url: str
    raw_html: str
    scraped_at: datetime
    content_score: int = 0  # 0-100 relevance score
    id: Optional[int] = None
    def save(self, db_path: str = 'pipeline.db') -> int:
        """Save page to database. Returns the assigned ID."""
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO pages (url, raw_html, scraped_at, content_score)
            VALUES (?, ?, ?, ?)
        ''', (self.url, self.raw_html, self.scraped_at.isoformat(), self.content_score))

        self.id = cursor.lastrowid  # Get the auto-generated ID
        conn.commit()
        conn.close()
        return self.id

@dataclass
class ProcessedContent:
    """Represents processed content from a page."""
    page_id: int
    markdown: str
    category: str
    nhse_category: str
    processed_at: datetime
    id: Optional[int] = None

    def save(self, db_path: str = 'pipeline.db') -> int:
        """Save processed content to database."""
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO processed_content (page_id, markdown, category, nhse_category, processed_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (self.page_id, self.markdown, self.category, self.nhse_category, self.processed_at.isoformat()))

        self.id = cursor.lastrowid
        conn.commit()
        conn.close()
        return self.id

@dataclass
class ContentEvaluation:
    """Represents LLM judge scores."""
    content_id: int
    criterion: str
    score: int  # ← You wrote semicolon (;) instead of colon (:)
    feedback: str  # ← You wrote "feeback", missing the 'd'
    evaluated_at: datetime
    id: Optional[int] = None

    def save(self, db_path: str = 'pipeline.db') -> int:
        """Save evaluation to database. Returns the assigned ID."""
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO evaluations (content_id, criterion, score, feedback, evaluated_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (self.content_id, self.criterion, self.score, self.feedback, self.evaluated_at.isoformat()))

        self.id = cursor.lastrowid
        conn.commit()
        conn.close()
        return self.id

def init_database(db_path: str = 'pipeline.db'):
    """Initialize database schema."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Pages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT UNIQUE NOT NULL,
            raw_html TEXT NOT NULL,
            scraped_at TEXT NOT NULL,
            content_score INTEGER DEFAULT 0
        )
    ''')

    # Processed content table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS processed_content (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            page_id INTEGER NOT NULL,
            markdown TEXT NOT NULL,
            category TEXT,
            nhse_category TEXT,
            processed_at TEXT NOT NULL,
            FOREIGN KEY (page_id) REFERENCES pages(id)
        )
    ''')

    # Evaluations table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content_id INTEGER NOT NULL,
            criterion TEXT NOT NULL,
            score INTEGER CHECK(score >= 0 AND score <= 10),
            feedback TEXT,
            evaluated_at TEXT NOT NULL,
            FOREIGN KEY (content_id) REFERENCES processed_content(id)
        )
         ''')  
    # Embeddings table
    cursor.execute('''
            CREATE TABLE IF NOT EXISTS embeddings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content_id INTEGER NOT NULL UNIQUE,
                embedding TEXT NOT NULL,
                model_name TEXT DEFAULT 'text-embedding-004',
                created_at TEXT NOT NULL,
                FOREIGN KEY (content_id) REFERENCES processed_content(id)
            )
    ''')
    conn.commit()
    conn.close()
    print(f"✅ Database initialized at {db_path}")

if __name__ == "__main__":
    init_database()