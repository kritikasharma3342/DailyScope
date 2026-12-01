
import re


# ==========================================
# SENTIMENT WORD LISTS
# ==========================================

POSITIVE_WORDS = {
    "good", "great", "excellent", "amazing", "best",
    "positive", "success", "successful", "improve",
    "improved", "improvement", "growth", "growing",
    "innovative", "innovation", "reliable", "quality",
    "satisfied", "satisfaction", "supportive", "efficient",
    "affordable", "popular", "strong", "leading",
    "breakthrough", "award", "win", "won", "profit",
    "profitable", "launch", "launched", "impressive",
    "recommend", "recommended", "trusted", "trust",
    "fast", "powerful", "effective", "benefit",
    "beneficial", "record", "record-breaking"
}

NEGATIVE_WORDS = {
    "bad", "poor", "worst", "terrible", "awful",
    "negative", "failure", "failed", "failing",
    "problem", "problems", "issue", "issues",
    "complaint", "complaints", "crash", "crashed",
    "defect", "defective", "broken", "damage",
    "damaged", "delay", "delayed", "slow",
    "expensive", "overpriced", "scam", "fraud",
    "lawsuit", "investigation", "controversy",
    "controversial", "recall", "recalled",
    "decline", "declining", "loss", "losses",
    "drop", "dropped", "risk", "risks",
    "unsafe", "unreliable", "angry", "disappointed",
    "disappointing", "disappointment", "shortage",
    "outage", "breach", "leak", "leaked",
    "unhappy", "unacceptable", "misleading"
}


# ==========================================
# COMPLAINT KEYWORDS
# ==========================================

COMPLAINT_ASPECTS = {
    "Product Quality": {
        "quality", "defect", "defective", "broken",
        "damaged", "faulty", "product", "malfunction"
    },

    "Customer Service": {
        "customer", "support", "service", "response",
        "staff", "representative", "helpline"
    },

    "Pricing": {
        "price", "pricing", "expensive", "overpriced",
        "cost", "refund", "payment", "charged"
    },

    "Delivery": {
        "delivery", "shipping", "shipment", "delayed",
        "delay", "late", "order", "package"
    },

    "Security and Privacy": {
        "security", "privacy", "breach", "leak",
        "hacked", "data", "fraud", "scam"
    },

    "Performance": {
        "performance", "slow", "crash", "crashed",
        "outage", "failure", "downtime", "unstable"
    }
}


# ==========================================
# TEXT PREPROCESSING
# ==========================================

def clean_text(text):

    if not text:
        return ""

    text = str(text).lower()

    text = re.sub(
        r"<[^>]+>",
        " ",
        text
    )

    text = re.sub(
        r"[^a-z0-9\s'-]",
        " ",
        text
    )

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


# ==========================================
# SENTIMENT ANALYSIS
# ==========================================

def analyze_sentiment(text):

    cleaned = clean_text(text)

    if not cleaned:
        return {
            "sentiment": "neutral",
            "score": 0.0,
            "positive_words": 0,
            "negative_words": 0
        }

    words = set(cleaned.split())

    positive_count = len(
        words.intersection(POSITIVE_WORDS)
    )

    negative_count = len(
        words.intersection(NEGATIVE_WORDS)
    )

    total = positive_count + negative_count

    if total == 0:
        score = 0.0
        sentiment = "neutral"

    else:
        score = (
            positive_count - negative_count
        ) / total

        if score > 0.10:
            sentiment = "positive"

        elif score < -0.10:
            sentiment = "negative"

        else:
            sentiment = "neutral"

    return {
        "sentiment": sentiment,
        "score": round(score, 3),
        "positive_words": positive_count,
        "negative_words": negative_count
    }


# ==========================================
# COMPLAINT ASPECT EXTRACTION
# ==========================================

def extract_complaint_aspects(text):

    cleaned = clean_text(text)

    words = set(cleaned.split())

    detected_aspects = []

    for aspect, keywords in COMPLAINT_ASPECTS.items():

        if words.intersection(keywords):

            detected_aspects.append(aspect)

    return detected_aspects


# ==========================================
# COMPLETE ARTICLE ANALYSIS
# ==========================================

def analyze_brand_mention(title, description=""):

    combined_text = (
        str(title or "") + " " +
        str(description or "")
    )

    sentiment_result = analyze_sentiment(
        combined_text
    )

    aspects = extract_complaint_aspects(
        combined_text
    )

    return {
        "sentiment": sentiment_result["sentiment"],
        "score": sentiment_result["score"],
        "positive_words": sentiment_result["positive_words"],
        "negative_words": sentiment_result["negative_words"],
        "complaint_aspects": aspects
    }
