
import sys
import sqlite3
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from services.news.classification_service import classify_article

DATABASE_PATH = PROJECT_ROOT / "dailyscope.db"


def reclassify_articles():

    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT id, title, description
            FROM articles
        """)

        articles = cursor.fetchall()

        if not articles:
            print("No articles found.")
            return

        print(f"\nFound {len(articles)} articles.")
        print("Updating categories and confidence scores...\n")

        category_counts = Counter()
        updates = []
        failed = 0

        for index, (article_id, title, description) in enumerate(
            articles, start=1
        ):

            try:
                prediction = classify_article(
                    title or "",
                    description or ""
                )

                category = prediction["category"]
                confidence = prediction["confidence"]

                updates.append((
                    category,
                    confidence,
                    article_id
                ))

                category_counts[category] += 1

                print(
                    f"[{index}/{len(articles)}] "
                    f"{category} | {confidence}% | {title}"
                )

            except Exception as error:
                failed += 1
                print(f"Failed: {title} | {error}")

        cursor.executemany("""
            UPDATE articles
            SET category = ?,
                prediction_confidence = ?
            WHERE id = ?
        """, updates)

        connection.commit()

        print("\n--------------------------------")
        print("RECLASSIFICATION COMPLETED")
        print("--------------------------------")
        print("Total articles:", len(articles))
        print("Successfully updated:", len(updates))
        print("Failed:", failed)

        print("\nCategory distribution:")

        for category, count in category_counts.most_common():
            print(f"{category}: {count}")

        print("\nConfidence scores have been saved.")

    except sqlite3.Error as error:
        connection.rollback()
        print("Database error:", error)

    finally:
        connection.close()


if __name__ == "__main__":
    reclassify_articles()
