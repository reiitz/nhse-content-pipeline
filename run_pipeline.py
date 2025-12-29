"""
Complete pipeline orchestration script.
NHSE Content Cleaning Pipeline with LLM-as-a-Judge
"""

import argparse
from content_pipeline.scraper import ContentScraper
from content_pipeline.formatter import ContentFormatter
from content_pipeline.categoriser import ContentCategorizer
from content_pipeline.embedder import ContentEmbedder, DuplicateDetector
from content_pipeline.judge import ContentJudge
from content_pipeline.anthropic_client import AnthropicClient
from content_pipeline.models import init_database


def run_complete_pipeline(urls: list, db_path: str = 'pipeline.db'):
    """
    Run the complete NHSE content cleaning pipeline.

    Stages:
    1. Scrape URLs with filtering
    2. Format to markdown (Gemini)
    3. Categorise using NHSE taxonomy (Gemini)
    4. Generate embeddings (Google text-embedding-004)
    5. Detect duplicates
    6. Evaluate with LLM-as-a-judge (Claude)
    """
    print("=" * 60)
    print("NHSE CONTENT CLEANING PIPELINE")
    print("=" * 60)

    # Initialize database
    print("\n[1/7] Initialising database...")
    init_database(db_path)

    # Initialize AI client for formatting
    ai_client = AnthropicClient()

    # Stage 1: Scrape
    print("\n[2/7] Scraping URLs...")
    scraper = ContentScraper("https://www.england.nhs.uk")
    page_ids = scraper.scrape_urls(urls, db_path)

    if not page_ids:
        print("✗ No pages scraped. Exiting.")
        return

    print(f"  ✓ Scraped {len(page_ids)} pages")

    # Stage 2: Format
    print("\n[3/7] Formatting content...")
    formatter = ContentFormatter(ai_client)
    content_ids = []
    for page_id in page_ids:
        content_id = formatter.format_page(page_id, db_path)
        if content_id:
            content_ids.append(content_id)

    print(f"  ✓ Formatted {len(content_ids)} pages")

    # Stage 3: Categorise
    print("\n[4/7] Categorising content...")
    categoriser = ContentCategorizer(ai_client)
    for content_id in content_ids:
        categoriser.categorize_content(content_id, db_path)

    print(f"  ✓ Categorised {len(content_ids)} pages")

    # Stage 4: Embeddings
    print("\n[5/7] Generating embeddings...")
    embedder = ContentEmbedder(db_path)
    count = embedder.embed_all()
    print(f"  ✓ Generated {count} embeddings")

    # Stage 5: Detect duplicates
    print("\n[6/7] Detecting duplicates...")
    detector = DuplicateDetector(db_path)
    duplicates = detector.find_all_duplicates()
    if duplicates:
        print(f"  ⚠ Found {len(duplicates)} duplicate pairs:")
        for id1, id2, score in duplicates[:5]:
            print(f"    Content {id1} ↔ {id2}: {score:.1%} similar")
    else:
        print("  ✓ No duplicates found")

    # Stage 6: Evaluate
    print("\n[7/7] Evaluating content quality (LLM-as-a-judge)...")
    judge = ContentJudge(db_path)
    for content_id in content_ids:
        print(f"\n  Content {content_id}:")
        judge.evaluate_content(content_id)

    print("\n" + "=" * 60)
    print("✅ PIPELINE COMPLETE")
    print("=" * 60)
    print(f"\nProcessed {len(content_ids)} pages")
    print(f"Database: {db_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description='NHSE Content Cleaning Pipeline with LLM-as-a-Judge'
    )
    parser.add_argument(
        'urls',
        nargs='+',
        help='URLs to process'
    )
    parser.add_argument(
        '--db',
        default='pipeline.db',
        help='Database path (default: pipeline.db)'
    )

    args = parser.parse_args()

    run_complete_pipeline(args.urls, args.db)