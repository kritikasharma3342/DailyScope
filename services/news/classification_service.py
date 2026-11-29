
import os
import joblib

MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "..",
    "models",
    "news",
    "news_classifier.joblib"
)

_model_data = None


def load_classifier():
    """Load the trained classifier once and reuse it."""

    global _model_data

    if _model_data is None:
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(
                "Trained news classifier not found. "
                "Run models/news/train_classifier.py first."
            )

        _model_data = joblib.load(MODEL_PATH)

    return _model_data


def classify_article(title, description=""):
    """Predict an article's category using its text."""

    model_data = load_classifier()

    vectorizer = model_data["vectorizer"]
    classifier = model_data["classifier"]
    labels = model_data["labels"]

    article_text = f"{title} {description}".strip()

    if not article_text:
        return {
            "category": "Technology",
            "confidence": 0.0
        }

    article_vector = vectorizer.transform([article_text])

    prediction = int(classifier.predict(article_vector)[0])
    probabilities = classifier.predict_proba(article_vector)[0]

    category = labels[prediction]
    confidence = float(max(probabilities)) * 100

    return {
        "category": category,
        "confidence": round(confidence, 2)
    }
