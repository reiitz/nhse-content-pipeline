# NHSE Content Pipeline

AI-powered content cleaning and evaluation pipeline for NHS England web content.

## Overview

This pipeline processes NHS England web pages through 7 stages to clean, categorize, and evaluate content quality using LLM-based tools.

## Pipeline Stages

```
1. Scrape      → Extract content from NHSE URLs with relevance scoring
2. Format      → Convert HTML to clean Markdown (Claude)
3. Categorize  → Assign NHSE taxonomy categories (Claude)
4. Embed       → Generate vector embeddings (Google text-embedding-004)
5. Deduplicate → Detect similar content using cosine similarity
6. Evaluate    → LLM-as-a-Judge scoring (Claude) on clarity, completeness, cohesiveness
7. Review      → Human-in-the-loop Flask dashboard
```

## Quick Start

```bash
# Install dependencies
pip install -e .

# Set API keys
export ANTHROPIC_API_KEY="your-key"
export GOOGLE_API_KEY="your-key"

# Run pipeline on URLs
python run_pipeline.py https://www.england.nhs.uk/example-page/

# Launch dashboard
python dashboard.py
# Open http://localhost:5000
```

## Project Structure

```
nhse-content-pipeline/
├── content_pipeline/          # Core modules
│   ├── models.py             # Database schema (SQLite)
│   ├── scraper.py            # Web scraping with filtering
│   ├── formatter.py          # HTML → Markdown conversion
│   ├── categoriser.py        # NHSE taxonomy classification
│   ├── embedder.py           # Vector embeddings & duplicate detection
│   ├── judge.py              # LLM-as-a-Judge evaluation
│   ├── anthropic_client.py   # Claude API wrapper
│   └── ai_client.py          # Google AI client
├── run_pipeline.py           # Main orchestration script
├── dashboard.py              # Flask review interface
├── templates/                # Dashboard HTML templates
├── pipeline.db               # SQLite database
├── taxonomy.txt              # NHSE category definitions
└── topic_categories.txt      # Category list
```

## Database Schema

| Table | Purpose |
|-------|---------|
| `pages` | Scraped URLs with raw HTML and content scores |
| `processed_content` | Formatted markdown with categories |
| `embeddings` | Vector embeddings for similarity search |
| `evaluations` | LLM judge scores and feedback |

## Configuration

- **Duplicate threshold**: 0.85 cosine similarity (embedder.py)
- **Evaluation criteria**: Clarity, Completeness, Cohesiveness (judge.py)
- **Database**: SQLite (pipeline.db)

## API Requirements

- **Anthropic Claude** - Content formatting, categorization, evaluation
- **Google AI** - Vector embeddings (text-embedding-004)

## Development

See `DAILY_LOG.md` for current progress and task tracking.
