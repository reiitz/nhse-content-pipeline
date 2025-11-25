"""
Web scraping with intelligent content filtering.
Week 1: Scraping NHSE content with relevance scoring
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime
from typing import List, Optional
import re

from models import ContentPage

class ContentScraper:
    """Scrapes web pages with built-in filtering logic."""

    # URL patterns to exclude (from NHSE report)
    EXCLUDE_PATTERNS = [
        r'/events?/',
        r'/blog/',
        r'/news/',
        r'/cookie',
        r'/privacy',
        r'/404',
    ]
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'NHSE-Content-Pipeline/1.0 (Educational)'
            })
    
    def should_scrape(self, url: str) -> bool:
        """Pre-screen URL to determine if it should be scraped."""
        print(f"  🔍 Checking: {url}")  # ← Add this debug line

        # Check exclusion patterns
        for pattern in self.EXCLUDE_PATTERNS:
            if re.search(pattern, url, re.IGNORECASE):
                print(f"  ⊘ Excluding {url} (matched pattern: {pattern})")
                return False

        # Check robots.txt compliance
        if '/admin' in url or '/login' in url:
            print(f"  ⊘ Excluding {url} (admin/login page)")  # ← Add this
            return False

        print(f"  ✓ Will scrape: {url}")  # ← Add this debug line
        return True

    def calculate_content_score(self, soup: BeautifulSoup) -> int:
        """
        Calculate a relevance score for the page content.
        Based on content density and keyword presence
        """
        #Get main content text
        text = soup.get_text()
        word_count = len(text.split())

        #Simple heurestics
        if word_count < 100:
            return 20 # Too short

        #Check for NHSE-relevant keywords 
        nhse_keywords = ['nhs', 'health', 'medical', 'patient', 'clinical', 'care']
        keyword_count = sum(text.lower().count(kw) for kw in nhse_keywords)

        #score based on relevance
        base_score = min(50, word_count // 10) # Max 50 for length
        keyword_score = min(50, keyword_count * 2) # Max 50 for keywords
        
        return base_score + keyword_score

    def scrape_page(self,url: str) -> Optional[ContentPage]:
        """
        Scrape a single page and return a ContentPage object.
        """
        if not self.should_scrape(url):
            return None

        try:
            print(f"  ↓ Scraping: {url}")
            response = self.session.get(url, timeout=10)
            response.raise_for_status()

    
            soup = BeautifulSoup(response.text, 'html.parser')    

            #Remove navigation, footer, scripts
            for element in soup(['nav', 'footer', 'script', 'style']):
                element.decompose()

            content_score = self.calculate_content_score(soup)

            #Only proceed if content score is above threshold
            if content_score < 30:
                print(f" ⊘ Content score too low ({content_score}), skipping")
                return None

            page = ContentPage(
                url=url,
                raw_html=str(soup),
                scraped_at=datetime.now(),
                content_score=content_score
            )

            print (f"  ✓ Scraped {url} (score: {content_score})")
            return page

        except Exception as e:
            print(f"  ⚠️ Error scraping {url}: {e}")
            return None

    def scrape_urls(self, urls: List[str], db_path: str = 'pipeline.db') -> List[int]:
        """Scrape multiple URLs and save to database."""
        page_ids = []

        for url in urls:
            page = self.scrape_page(url)
            if page:
                page_id = page.save(db_path)
                page_ids.append(page_id)

        print(f"\n✅ Scraped {len(page_ids)} pages successfully")
        return page_ids
 

# Test the scraper
if __name__ == "__main__":
    from .models import init_database

    # Make sure database exists
    init_database()

    # Test URLs
    test_urls = [
   # Add these new ones:
    "https://www.england.nhs.uk/long-read/workforce-and-training/",
    "https://www.england.nhs.uk/commissioning/",
    "https://www.england.nhs.uk/improvement-hub/",
    "https://www.england.nhs.uk/quality-service-improvement-and-redesign/",
    "https://www.england.nhs.uk/digitaltechnology/",
]

    scraper = ContentScraper("https://www.england.nhs.uk")
    page_ids = scraper.scrape_urls(test_urls)

    print(f"\n📊 Stored page IDs: {page_ids}")