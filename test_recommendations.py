
from database.db import (
    initialize_database,
    get_articles,
    get_saved_articles,
    get_user_preferences
)

from services.recommendations.recommendation_service import (
    recommend_articles
)


# Initialize database
initialize_database()


# Get existing articles
articles = get_articles(limit=10000)


# Get the first existing user for testing
# This uses your current database account.
from database.db import get_connection

connection = get_connection()

cursor = connection.cursor()

cursor.execute(
    "SELECT id FROM users ORDER BY id LIMIT 1"
)

user = cursor.fetchone()

connection.close()


if not user:

    print("No registered users found.")

else:

    user_id = user["id"]

    saved_articles = get_saved_articles(user_id)

    preferences = get_user_preferences(user_id)

    interests = preferences["interests"]

    recommendations = recommend_articles(
        articles=articles,
        saved_articles=saved_articles,
        interests=interests,
        limit=10
    )

    print("\n")
    print("=" * 60)
    print("DAILYSCOPE PERSONALIZED RECOMMENDATIONS")
    print("=" * 60)

    print("Total articles:", len(articles))
    print("Saved articles:", len(saved_articles))
    print("Selected interests:", interests)

    print("\nTOP RECOMMENDATIONS")
    print("-" * 60)

    for index, article in enumerate(
        recommendations,
        start=1
    ):

        print(f"\n{index}. {article['title']}")

        print("Category:", article["category"])

        print(
            "Recommendation Match:",
            article["recommendation_score"],
            "%"
        )

        print(
            "Reason:",
            article["recommendation_reason"]
        )

    print("\n")
    print("=" * 60)
    print("RECOMMENDATION TEST COMPLETED")
    print("=" * 60)
