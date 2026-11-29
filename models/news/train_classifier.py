
import json
import os
import joblib

from datasets import load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)


# -----------------------------------------
# CONFIGURATION
# -----------------------------------------

MODEL_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(
    MODEL_DIR,
    "news_classifier.joblib"
)

REPORT_PATH = os.path.join(
    MODEL_DIR,
    "evaluation_report.json"
)

# AG News label mapping
LABELS = [
    "World",
    "Sports",
    "Business",
    "Technology"
]


# -----------------------------------------
# LOAD DATASET
# -----------------------------------------

def load_news_dataset():

    print("\nDownloading AG News dataset...")

    dataset = load_dataset("fancyzhx/ag_news")

    train_data = dataset["train"]
    test_data = dataset["test"]

    X_train = train_data["text"]
    y_train = train_data["label"]

    X_test = test_data["text"]
    y_test = test_data["label"]

    print("Dataset downloaded successfully.")

    print(f"Training articles: {len(X_train)}")
    print(f"Testing articles: {len(X_test)}")

    return X_train, y_train, X_test, y_test


# -----------------------------------------
# TEXT VECTORIZATION
# -----------------------------------------

def vectorize_text(X_train, X_test):

    print("\nConverting text into numerical features...")

    vectorizer = TfidfVectorizer(
        lowercase=True,
        stop_words="english",
        ngram_range=(1, 2),
        max_features=100000,
        min_df=2,
        sublinear_tf=True
    )

    X_train_vectorized = vectorizer.fit_transform(X_train)
    X_test_vectorized = vectorizer.transform(X_test)

    print("Text vectorization completed.")

    print(
        "Number of features:",
        len(vectorizer.get_feature_names_out())
    )

    return vectorizer, X_train_vectorized, X_test_vectorized


# -----------------------------------------
# TRAIN MODEL
# -----------------------------------------

def train_model(X_train_vectorized, y_train):

    print("\nTraining Logistic Regression model...")

    classifier = LogisticRegression(
        max_iter=300,
        solver="lbfgs",
        random_state=42
    )

    classifier.fit(X_train_vectorized, y_train)

    print("Model training completed.")

    return classifier


# -----------------------------------------
# EVALUATE MODEL
# -----------------------------------------

def evaluate_model(classifier, X_test_vectorized, y_test):

    print("\nEvaluating model...")

    predictions = classifier.predict(X_test_vectorized)

    accuracy = accuracy_score(y_test, predictions)

    report = classification_report(
        y_test,
        predictions,
        target_names=LABELS,
        output_dict=True,
        zero_division=0
    )

    matrix = confusion_matrix(
        y_test,
        predictions
    )

    print("\nMODEL ACCURACY")
    print(f"{accuracy * 100:.2f}%")

    print("\nCLASSIFICATION REPORT")

    print(
        classification_report(
            y_test,
            predictions,
            target_names=LABELS,
            zero_division=0
        )
    )

    print("CONFUSION MATRIX")
    print(matrix)

    evaluation_data = {
        "accuracy": accuracy,
        "classification_report": report,
        "confusion_matrix": matrix.tolist(),
        "labels": LABELS
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as file:
        json.dump(evaluation_data, file, indent=4)

    return accuracy


# -----------------------------------------
# SAVE MODEL
# -----------------------------------------

def save_model(vectorizer, classifier):

    print("\nSaving trained model...")

    model_data = {
        "vectorizer": vectorizer,
        "classifier": classifier,
        "labels": LABELS
    }

    joblib.dump(model_data, MODEL_PATH)

    print(f"Model saved at: {MODEL_PATH}")


# -----------------------------------------
# TEST SAMPLE PREDICTIONS
# -----------------------------------------

def test_predictions():

    print("\nTesting sample predictions...")

    model_data = joblib.load(MODEL_PATH)

    vectorizer = model_data["vectorizer"]
    classifier = model_data["classifier"]

    sample_articles = [
        "Artificial intelligence companies are developing new language models.",
        "The stock market rises as business investors react to economic news.",
        "The national football team wins the championship.",
        "Scientists discover a new planet using advanced space technology."
    ]

    sample_vectors = vectorizer.transform(sample_articles)

    predictions = classifier.predict(sample_vectors)

    probabilities = classifier.predict_proba(sample_vectors)

    for article, prediction, probability in zip(
        sample_articles,
        predictions,
        probabilities
    ):

        predicted_category = LABELS[prediction]
        confidence = max(probability) * 100

        print("\nArticle:", article)
        print("Predicted category:", predicted_category)
        print(f"Confidence: {confidence:.2f}%")


# -----------------------------------------
# MAIN EXECUTION
# -----------------------------------------

def main():

    X_train, y_train, X_test, y_test = load_news_dataset()

    vectorizer, X_train_vectorized, X_test_vectorized = (
        vectorize_text(X_train, X_test)
    )

    classifier = train_model(
        X_train_vectorized,
        y_train
    )

    evaluate_model(
        classifier,
        X_test_vectorized,
        y_test
    )

    save_model(
        vectorizer,
        classifier
    )

    test_predictions()

    print("\n--------------------------------")
    print("DAILYSCOPE NEWS MODEL READY")
    print("--------------------------------")


if __name__ == "__main__":
    main()
