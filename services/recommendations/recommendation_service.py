
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

import numpy as np


def article_text(article):
    title = article.get("title", "") or ""
    description = article.get("description", "") or ""
    return f"{title} {description}".strip()


def saved_article_text(article):
    title = article.get("article_title", "") or ""
    description = article.get("description", "") or ""
    return f"{title} {description}".strip()


def recommend_articles(
    articles,
    saved_articles=None,
    interests=None,
    limit=10
):
    saved_articles = saved_articles or []
    interests = interests or []

    if not articles:
        return []

    saved_urls = {
        article.get("article_url")
        for article in saved_articles
        if article.get("article_url")
    }

    candidates = [
        article for article in articles
        if article.get("url") not in saved_urls
    ]

    if not candidates:
        return []

    candidate_texts = [
        article_text(article) for article in candidates
    ]

    saved_texts = [
        saved_article_text(article)
        for article in saved_articles
    ]

    saved_texts = [
        text for text in saved_texts if text.strip()
    ]

    interest_text = " ".join(interests)

    documents = candidate_texts + saved_texts + [interest_text]

    try:
        vectorizer = TfidfVectorizer(
            stop_words="english",
            max_features=15000,
            ngram_range=(1, 2),
            sublinear_tf=True
        )

        matrix = vectorizer.fit_transform(documents)

    except ValueError:
        return []

    candidate_count = len(candidates)

    candidate_vectors = matrix[:candidate_count]

    saved_vectors = matrix[
        candidate_count:candidate_count + len(saved_texts)
    ]

    interest_vector = matrix[-1]

    similarity_scores = np.zeros(candidate_count)
    interest_scores = np.zeros(candidate_count)

    has_saved_history = len(saved_texts) > 0
    has_interests = bool(interests)

    if has_saved_history:
        saved_profile = saved_vectors.mean(axis=0)

        similarity_scores = cosine_similarity(
            candidate_vectors,
            np.asarray(saved_profile)
        ).flatten()

    if has_interests:
        interest_scores = cosine_similarity(
            candidate_vectors,
            interest_vector
        ).flatten()

    ranked_articles = []

    for index, article in enumerate(candidates):

        similarity = float(similarity_scores[index])
        interest_similarity = float(interest_scores[index])

        category = article.get("category", "")

        category_match = (
            category in interests if interests else False
        )

        if has_saved_history and has_interests:
            score = (
                0.65 * similarity
                + 0.25 * interest_similarity
                + 0.10 * float(category_match)
            )

        elif has_saved_history:
            score = similarity

        elif has_interests:
            score = (
                0.75 * float(category_match)
                + 0.25 * interest_similarity
            )

        else:
            score = 0.0

        if category_match:
            reason = f"Matches your interest in {category}"

        elif has_saved_history:
            reason = "Based on your saved reading history"

        elif has_interests:
            reason = "Related to your selected interests"

        else:
            reason = "Latest news"

        ranked_articles.append({
            **article,
            "recommendation_score": round(score * 100, 2),
            "recommendation_reason": reason
        })

    if has_saved_history or has_interests:
        ranked_articles.sort(
            key=lambda item: item["recommendation_score"],
            reverse=True
        )
    else:
        ranked_articles.sort(
            key=lambda item: item.get("published_at", "") or "",
            reverse=True
        )

    return ranked_articles[:limit]
