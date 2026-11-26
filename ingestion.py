"""
ingestion.py
Fetches live financial news via RSS and performs deduplication for micro-batch polling.
"""

import feedparser
from datetime import datetime
from config import RSS_FEED_URL

class NewsIngestionService:
    def __init__(self, rss_url=RSS_FEED_URL):
        self.rss_url = rss_url
        self.seen_headlines = set()

    def fetch_micro_batch(self, limit=10):
        """
        Fetches the latest batch of financial headlines.
        Returns a list of newly discovered articles, filtering out duplicates.
        """
        feed = feedparser.parse(self.rss_url)
        new_records = []
        fetch_time = datetime.now().strftime("%H:%M:%S")

        # Parse through incoming feed entries
        for entry in feed.entries[:limit]:
            title = entry.get("title", "").strip()
            summary = entry.get("summary", "").strip()

            # Deduplication check
            if not title or title in self.seen_headlines:
                continue

            self.seen_headlines.add(title)
            
            new_records.append({
                "headline": title,
                "summary": summary,
                "timestamp": fetch_time,
                "source": "Yahoo Finance RSS"
            })

        return new_records