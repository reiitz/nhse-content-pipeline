#!/usr/bin/env python3
"""
Bridge script: Load pre-scraped JSON sample into pipeline DB and run stages.

Stages:
  load       - JSON -> pages + processed_content tables
  embed      - Generate 768-dim embeddings (Google text-embedding-004)
  categorize - Cosine similarity against 34 NHSE categories
  dedup      - Pairwise cosine similarity, threshold 0.85
  judge      - Claude Sonnet scores (clarity/completeness/cohesiveness)
  export     - Extract results + compute dedup precision/recall/F1

Usage:
  python3 run_from_sample.py load
  python3 run_from_sample.py embed       # exit 1 = more work, 0 = done
  python3 run_from_sample.py categorize
  python3 run_from_sample.py dedup
  python3 run_from_sample.py judge       # exit 1 = more work, 0 = done
  python3 run_from_sample.py export
"""

import sys
import json
import sqlite3
from pathlib import Path
from datetime import datetime
from collections import Counter

# Paths
SCRIPT_DIR = Path(__file__).parent
SAMPLE_FILE = Path('/home/admo2/ai-knowledge-graph/data/nhs-500-sample.json')
DB_PATH = str(SCRIPT_DIR / 'sample_pipeline.db')
MAPPING_FILE = SCRIPT_DIR / 'sample_pipeline.mapping.json'
DUPLICATES_FILE = SCRIPT_DIR / 'sample_pipeline.duplicates.json'
RESULTS_FILE = SCRIPT_DIR / 'sample_pipeline_results.json'
TAXONOMY_FILE = str(SCRIPT_DIR / 'topic_categories.txt')
CACHE_FILE = str(SCRIPT_DIR / 'category_embeddings.json')

BATCH_SIZE = 50


def load_sample():
    """Load JSON sample into pipeline DB."""
    from content_pipeline.models import init_database

    # Init fresh DB
    init_database(DB_PATH)

    with open(SAMPLE_FILE, 'r') as f:
        sample = json.load(f)

    pages = sample['pages']

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    mapping = {}

    for page in pages:
        sample_id = page['id']
        content = page['content']

        # Strip [NEEDS_PARAPHRASE] prefix from seeded duplicates
        if content.startswith('[NEEDS_PARAPHRASE]'):
            content = content[len('[NEEDS_PARAPHRASE]'):].strip()

        # Insert into pages (raw_html = content since we skip the formatter)
        cursor.execute(
            'INSERT INTO pages (url, raw_html, scraped_at, content_score) VALUES (?, ?, ?, ?)',
            (page['url'], content, page['scraped_at'], 0)
        )
        page_db_id = cursor.lastrowid

        # Insert into processed_content (markdown = content, already clean text)
        cursor.execute(
            'INSERT INTO processed_content (page_id, markdown, category, nhse_category, processed_at) VALUES (?, ?, ?, ?, ?)',
            (page_db_id, content, page.get('category', ''), '', datetime.now().isoformat())
        )
        content_db_id = cursor.lastrowid

        mapping[sample_id] = {
            'page_db_id': page_db_id,
            'content_db_id': content_db_id,
            'title': page.get('title', ''),
            'url': page['url'],
            'is_duplicate_of': page.get('is_duplicate_of')
        }

    conn.commit()
    conn.close()

    # Save mapping + ground truth
    with open(MAPPING_FILE, 'w') as f:
        json.dump({
            'mapping': mapping,
            'ground_truth_pairs': sample.get('duplicate_pairs', []),
            'loaded_at': datetime.now().isoformat(),
            'total_pages': len(pages)
        }, f, indent=2)

    print(f"Loaded {len(pages)} pages into {DB_PATH}")
    print(f"Mapping saved to {MAPPING_FILE}")


def embed_batch():
    """Embed a batch of unembedded content. Exit 1 = more work, 0 = done."""
    from content_pipeline.embedder import ContentEmbedder

    embedder = ContentEmbedder(db_path=DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT pc.id FROM processed_content pc
        LEFT JOIN embeddings e ON pc.id = e.content_id
        WHERE e.id IS NULL
        LIMIT ?
    """, (BATCH_SIZE,))
    content_ids = [row[0] for row in cursor.fetchall()]
    conn.close()

    if not content_ids:
        print("All content embedded.")
        sys.exit(0)

    print(f"Embedding batch of {len(content_ids)}...")
    success = 0
    for cid in content_ids:
        if embedder.embed_content(cid):
            success += 1

    print(f"Embedded {success}/{len(content_ids)} in this batch.")

    # Check remaining
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT COUNT(*) FROM processed_content pc
        LEFT JOIN embeddings e ON pc.id = e.content_id
        WHERE e.id IS NULL
    """)
    remaining = cursor.fetchone()[0]
    conn.close()

    if remaining > 0:
        print(f"{remaining} items remaining.")
        sys.exit(1)
    else:
        print("All content embedded.")
        sys.exit(0)


def categorize_all():
    """Categorize all embedded content."""
    from content_pipeline.ai_client import GoogleAIClient
    from content_pipeline.categoriser import ContentCategorizer

    # Fix relative path issue
    ContentCategorizer.CACHE_FILE = CACHE_FILE

    client = GoogleAIClient()
    categorizer = ContentCategorizer(ai_client=client, taxonomy_file=TAXONOMY_FILE)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT pc.id FROM processed_content pc
        JOIN embeddings e ON pc.id = e.content_id
        WHERE pc.nhse_category IS NULL OR pc.nhse_category = ''
    """)
    content_ids = [row[0] for row in cursor.fetchall()]
    conn.close()

    print(f"Categorizing {len(content_ids)} items...")
    success = 0
    for cid in content_ids:
        if categorizer.categorize_content(cid, db_path=DB_PATH):
            success += 1

    print(f"Categorized {success}/{len(content_ids)} items.")


def detect_duplicates():
    """Find all duplicate pairs above threshold."""
    from content_pipeline.embedder import DuplicateDetector

    detector = DuplicateDetector(db_path=DB_PATH, threshold=0.85)
    duplicates = detector.find_all_duplicates()

    dup_data = {
        'threshold': 0.85,
        'detected_at': datetime.now().isoformat(),
        'total_pairs': len(duplicates),
        'pairs': [
            {'content_id_a': id1, 'content_id_b': id2, 'similarity': round(sim, 4)}
            for id1, id2, sim in duplicates
        ]
    }

    with open(DUPLICATES_FILE, 'w') as f:
        json.dump(dup_data, f, indent=2)

    print(f"Found {len(duplicates)} duplicate pairs (threshold: 0.85)")
    print(f"Saved to {DUPLICATES_FILE}")

    for id1, id2, sim in duplicates[:10]:
        print(f"  Content {id1} <-> Content {id2}: {sim:.1%}")


def judge_batch():
    """Judge a batch of unjudged content. Exit 1 = more work, 0 = done."""
    from content_pipeline.judge import ContentJudge

    judge = ContentJudge(db_path=DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT pc.id FROM processed_content pc
        WHERE pc.id NOT IN (
            SELECT content_id FROM evaluations
            GROUP BY content_id
            HAVING COUNT(DISTINCT criterion) >= 3
        )
        LIMIT ?
    """, (BATCH_SIZE,))
    content_ids = [row[0] for row in cursor.fetchall()]
    conn.close()

    if not content_ids:
        print("All content judged.")
        sys.exit(0)

    print(f"Judging batch of {len(content_ids)}...")
    success = 0
    for cid in content_ids:
        try:
            evals = judge.evaluate_content(cid)
            if evals:
                success += 1
        except Exception as e:
            print(f"  Error judging content {cid}: {e}")

    print(f"Judged {success}/{len(content_ids)} in this batch.")

    # Check remaining
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT COUNT(*) FROM processed_content pc
        WHERE pc.id NOT IN (
            SELECT content_id FROM evaluations
            GROUP BY content_id
            HAVING COUNT(DISTINCT criterion) >= 3
        )
    """)
    remaining = cursor.fetchone()[0]
    conn.close()

    if remaining > 0:
        print(f"{remaining} items remaining.")
        sys.exit(1)
    else:
        print("All content judged.")
        sys.exit(0)


def export_results():
    """Export all results and compute dedup precision/recall/F1."""
    with open(MAPPING_FILE, 'r') as f:
        mapping_data = json.load(f)

    mapping = mapping_data['mapping']

    # Build reverse lookup: content_db_id -> sample_id
    content_to_sample = {}
    for sample_id, info in mapping.items():
        content_to_sample[info['content_db_id']] = sample_id

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # --- Classifications ---
    cursor.execute('SELECT id, nhse_category FROM processed_content')
    classifications = {}
    for content_id, nhse_cat in cursor.fetchall():
        sample_id = content_to_sample.get(content_id, f"unknown_{content_id}")
        classifications[sample_id] = nhse_cat or ''

    # --- Duplicate detection evaluation ---
    detected_pairs = set()
    if DUPLICATES_FILE.exists():
        with open(DUPLICATES_FILE, 'r') as f:
            dup_data = json.load(f)
        for pair in dup_data['pairs']:
            id_a = content_to_sample.get(pair['content_id_a'])
            id_b = content_to_sample.get(pair['content_id_b'])
            if id_a and id_b:
                detected_pairs.add(tuple(sorted([id_a, id_b])))

    # Ground truth from is_duplicate_of field
    gt_pairs = set()
    for sample_id, info in mapping.items():
        dup_of = info.get('is_duplicate_of')
        if dup_of:
            gt_pairs.add(tuple(sorted([sample_id, dup_of])))

    # Precision / Recall / F1
    if detected_pairs and gt_pairs:
        true_positives = len(detected_pairs & gt_pairs)
        precision = true_positives / len(detected_pairs) if detected_pairs else 0
        recall = true_positives / len(gt_pairs) if gt_pairs else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    else:
        true_positives = 0
        precision = recall = f1 = 0.0

    dedup_eval = {
        'ground_truth_pairs': len(gt_pairs),
        'detected_pairs': len(detected_pairs),
        'true_positives': true_positives,
        'false_positives': len(detected_pairs) - true_positives,
        'false_negatives': len(gt_pairs) - true_positives,
        'precision': round(precision, 4),
        'recall': round(recall, 4),
        'f1': round(f1, 4)
    }

    # --- Judge scores ---
    cursor.execute('SELECT content_id, criterion, score, feedback FROM evaluations')
    judge_scores = {}
    for content_id, criterion, score, feedback in cursor.fetchall():
        sample_id = content_to_sample.get(content_id, f"unknown_{content_id}")
        if sample_id not in judge_scores:
            judge_scores[sample_id] = {}
        judge_scores[sample_id][criterion] = {'score': score, 'feedback': feedback}

    conn.close()

    results = {
        'exported_at': datetime.now().isoformat(),
        'total_pages': len(mapping),
        'classifications': classifications,
        'dedup_evaluation': dedup_eval,
        'judge_scores': judge_scores
    }

    with open(RESULTS_FILE, 'w') as f:
        json.dump(results, f, indent=2)

    # Print summary
    print(f"\nResults exported to {RESULTS_FILE}")
    print(f"\n--- Deduplication Evaluation ---")
    print(f"Ground truth pairs:  {dedup_eval['ground_truth_pairs']}")
    print(f"Detected pairs:      {dedup_eval['detected_pairs']}")
    print(f"True positives:      {dedup_eval['true_positives']}")
    print(f"Precision:           {dedup_eval['precision']:.1%}")
    print(f"Recall:              {dedup_eval['recall']:.1%}")
    print(f"F1:                  {dedup_eval['f1']:.1%}")

    cat_counts = Counter(classifications.values())
    print(f"\n--- Classification Distribution ---")
    for cat, count in cat_counts.most_common(10):
        print(f"  {cat or '(uncategorized)'}: {count}")

    if judge_scores:
        criteria_totals: dict[str, float] = {}
        criteria_counts: dict[str, int] = {}
        for page_scores in judge_scores.values():
            for criterion, data in page_scores.items():
                criteria_totals[criterion] = criteria_totals.get(criterion, 0) + data['score']
                criteria_counts[criterion] = criteria_counts.get(criterion, 0) + 1

        print(f"\n--- Judge Score Averages ({len(judge_scores)} pages) ---")
        for criterion in sorted(criteria_totals.keys()):
            avg = criteria_totals[criterion] / criteria_counts[criterion]
            print(f"  {criterion}: {avg:.1f}/10")


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 run_from_sample.py <stage>")
        print("Stages: load, embed, categorize, dedup, judge, export")
        sys.exit(1)

    stage = sys.argv[1].lower()

    stages = {
        'load': load_sample,
        'embed': embed_batch,
        'categorize': categorize_all,
        'dedup': detect_duplicates,
        'judge': judge_batch,
        'export': export_results,
    }

    if stage not in stages:
        print(f"Unknown stage: {stage}")
        print(f"Valid stages: {', '.join(stages.keys())}")
        sys.exit(1)

    print(f"\n{'='*50}")
    print(f"STAGE: {stage.upper()}")
    print(f"{'='*50}")
    stages[stage]()


if __name__ == '__main__':
    main()
