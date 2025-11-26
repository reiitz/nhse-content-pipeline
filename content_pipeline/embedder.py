"""
Embedding generation and duplicate detection.
Week 3: Vector embeddings for content similarity
"""
import sqlite3
import json
from datetime import datetime
from typing import List, Tuple, Optional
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


class ContentEmbedder:
    """Generate and store embeddings for processed content."""
    
    def __init__(self, db_path: str = 'pipeline.db'):
        self.db_path = db_path
        self.client = GoogleAIClient()
    
    def embed_content(self, content_id: int) -> bool:
        """Generate and store embedding for a single content item."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id FROM embeddings WHERE content_id = ?', (content_id,))
        if cursor.fetchone():
            print(f"  skip Content {content_id} already embedded")
            conn.close()
            return True
        
        cursor.execute('SELECT markdown FROM processed_content WHERE id = ?', (content_id,))
        result = cursor.fetchone()
        
        if not result:
            print(f"  x Content {content_id} not found")
            conn.close()
            return False
        
        markdown = result[0]
        embedding = self.client.embed(markdown)
        
        if not embedding:
            print(f"  x Failed to embed content {content_id}")
            conn.close()
            return False
        
        cursor.execute(
            "INSERT INTO embeddings (content_id, embedding, created_at) VALUES (?, ?, ?)",
            (content_id, json.dumps(embedding), datetime.now().isoformat())
        )
        conn.commit()
        conn.close()
        print(f"  ok Embedded content {content_id}")
        return True
    
    def embed_all(self) -> int:
        """Generate embeddings for all unembedded content."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT pc.id FROM processed_content pc
            LEFT JOIN embeddings e ON pc.id = e.content_id
            WHERE e.id IS NULL
        """)
        content_ids = [row[0] for row in cursor.fetchall()]
        conn.close()
        
        print(f"Found {len(content_ids)} items to embed")
        success_count = 0
        for content_id in content_ids:
            if self.embed_content(content_id):
                success_count += 1
        print(f"Done: Embedded {success_count}/{len(content_ids)} items")
        return success_count


class DuplicateDetector:
    """Find similar/duplicate content using embeddings."""
    
    def __init__(self, db_path: str = 'pipeline.db', threshold: float = 0.85):
        self.db_path = db_path
        self.threshold = threshold
    
    def find_similar(self, content_id: int) -> List[Tuple[int, float]]:
        """Find content similar to given content_id."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT embedding FROM embeddings WHERE content_id = ?', (content_id,))
        result = cursor.fetchone()
        if not result:
            conn.close()
            return []
        
        target_embedding = json.loads(result[0])
        cursor.execute('SELECT content_id, embedding FROM embeddings WHERE content_id != ?', (content_id,))
        
        similar = []
        for other_id, other_json in cursor.fetchall():
            other_emb = json.loads(other_json)
            sim = cosine_similarity(target_embedding, other_emb)
            if sim >= self.threshold:
                similar.append((other_id, sim))
        
        conn.close()
        similar.sort(key=lambda x: x[1], reverse=True)
        return similar
    
    def find_all_duplicates(self) -> List[Tuple[int, int, float]]:
        """Find all duplicate pairs above threshold."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT content_id, embedding FROM embeddings')
        all_emb = [(row[0], json.loads(row[1])) for row in cursor.fetchall()]
        conn.close()
        
        duplicates = []
        seen = set()
        for i, (id1, emb1) in enumerate(all_emb):
            for id2, emb2 in all_emb[i+1:]:
                sim = cosine_similarity(emb1, emb2)
                if sim >= self.threshold:
                    pair = tuple(sorted([id1, id2]))
                    if pair not in seen:
                        seen.add(pair)
                        duplicates.append((id1, id2, sim))
        
        duplicates.sort(key=lambda x: x[2], reverse=True)
        return duplicates


if __name__ == "__main__":
    embedder = ContentEmbedder()
    embedder.embed_all()
    
    print("\nChecking for duplicates (threshold: 0.85)...")
    detector = DuplicateDetector(threshold=0.85)
    duplicates = detector.find_all_duplicates()
    
    if duplicates:
        print(f"Found {len(duplicates)} potential duplicates:")
        for id1, id2, sim in duplicates:
            print(f"  Content {id1} <-> Content {id2}: {sim:.1%} similar")
    else:
        print("No duplicates found above threshold")
