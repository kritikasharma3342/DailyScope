
import sqlite3
import requests
import feedparser

from pathlib import Path
from urllib.parse import quote
from bs4 import BeautifulSoup
from email.utils import parsedate_to_datetime

from database.db import insert_article
from services.news.classification_service import classify_article


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_ROOT / "dailyscope.db"

NEWS_CATEGORIES = [
    "World",
    "Sports",
    "Business",
    "Technology",
    "Artificial Intelligence",
    "Science",
    "Finance"
]


def build_rss_url(topic):
    query = quote(topic)

    return (
        "https://news.google.com/rss/search"
        f"?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
    )


def clean_description(description):
    soup = BeautifulSoup(
        description or "",
        "html.parser"
    )

    return soup.get_text(" ", strip=True)


def format_published_date(entry):
    published = entry.get("published", "")

    if not published:
        return ""

    try:
        date = parsedate_to_datetime(published)
        return date.isoformat()

    except (TypeError, ValueError, OverflowError):
        return published


def save_prediction_confidence(url, confidence):
    """Save the ML confidence score for an inserted article."""

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        cursor = connection.cursor()

        cursor.execute("""
            UPDATE articles
            SET prediction_confidence = ?
            WHERE url = ?
        """, (confidence, url))

        connection.commit()

    finally:
        connection.close()


def fetch_feed(feed_category, topic):

    url = build_rss_url(topic)

    headers = {
        "User-Agent": "DailyScope/1.0 News Reader"
    }

    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=30
        )

        response.raise_for_status()

        feed = feedparser.parse(response.content)

        collected = 0
        duplicates = 0
        classification_errors = 0

        for entry in feed.entries:

            title = clean_description(
                entry.get("title", "")
            )

            link = entry.get("link", "").strip()

            description = clean_description(
                entry.get("summary", "")
            )

            source_data = entry.get("source") or {}

            source = source_data.get(
                "title",
                "Unknown Source"
            )

            published_at = format_published_date(entry)

            if not title or not link:
                continue

            # ML classification
            try:
                prediction = classify_article(
                    title,
                    description
                )

                predicted_category = prediction["category"]
                confidence = prediction["confidence"]

            except Exception as error:

                print(
                    f"Classification failed for '{title}': {error}"
                )

                classification_errors += 1

                predicted_category = feed_category
                confidence = 0.0

            # Insert article
            inserted = insert_article(
                title=title,
                description=description,
                url=link,
                source=source,
                category=predicted_category,
                published_at=published_at
            )

            if inserted:

                save_prediction_confidence(
                    link,
                    confidence
                )

                collected += 1

            else:
                duplicates += 1

        return {
            "category": feed_category,
            "collected": collected,
            "duplicates": duplicates,
            "classification_errors": classification_errors,
            "error": None
        }

    except requests.RequestException as error:

        return {
            "category": feed_category,
            "collected": 0,
            "duplicates": 0,
            "classification_errors": 0,
            "error": str(error)
        }

    except Exception as error:

        return {
            "category": feed_category,
            "collected": 0,
            "duplicates": 0,
            "classification_errors": 0,
            "error": str(error)
        }


def collect_all_news():

    topics = {
        "Artificial Intelligence":
            "artificial intelligence OR machine learning",

        "Technology":
            "technology innovation",

        "Business":
            "business and economy",

        "Science":
            "science research discoveries",

        "Finance":
            "finance stock market economy",

        "Sports":
            "sports news",

        "World":
            "world news international"
    }

    results = []

    for category, topic in topics.items():

        result = fetch_feed(category, topic)
        results.append(result)

    total_collected = sum(
        result["collected"]
        for result in results
    )

    total_duplicates = sum(
        result["duplicates"]
        for result in results
    )

    total_classification_errors = sum(
        result["classification_errors"]
        for result in results
    )

    return {
        "results": results,
        "total_collected": total_collected,
        "total_duplicates": total_duplicates,
        "total_classification_errors":
            total_classification_errors
    }


# ==========================================
# BRANDPULSE - TARGETED NEWS COLLECTION
# ==========================================

def collect_brand_news(brand_name):
    """
    Fetch Google News articles for one tracked brand.

    The collected articles are inserted into the same
    articles table used by the rest of DailyScope.
    """

    brand_name = str(brand_name or "").strip()

    if not brand_name:
        return {
            "brand": "",
            "collected": 0,
            "duplicates": 0,
            "classification_errors": 0,
            "error": "Brand name cannot be empty."
        }

    # Quoted search phrase helps focus results on the brand name.
    topic = f'"{brand_name}"'

    result = fetch_feed(
        feed_category="BrandPulse",
        topic=topic
    )

    return {
        "brand": brand_name,
        "collected": result["collected"],
        "duplicates": result["duplicates"],
        "classification_errors": result["classification_errors"],
        "error": result["error"]
    }
