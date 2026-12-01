
import sqlite3
import bcrypt
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "dailyscope.db"


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():
    connection = get_connection()
    cursor = connection.cursor()

    # --------------------------------------
    # USERS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # --------------------------------------
    # USER PREFERENCES
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            interests TEXT DEFAULT '',
            digest_email TEXT DEFAULT '',
            digest_time TEXT DEFAULT '09:00',
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        )
    """)

    # --------------------------------------
    # SAVED ARTICLES
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saved_articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            article_title TEXT NOT NULL,
            article_url TEXT NOT NULL,
            article_category TEXT DEFAULT '',
            saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, article_url),
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE
        )
    """)

    # --------------------------------------
    # NEWS ARTICLES
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            url TEXT NOT NULL UNIQUE,
            source TEXT DEFAULT '',
            category TEXT DEFAULT 'Unclassified',
            published_at TEXT DEFAULT '',
            collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_articles_category
        ON articles(category)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_articles_published
        ON articles(published_at)
    """)

    # ======================================
    # BRANDPULSE TABLES
    # ======================================

    # --------------------------------------
    # TRACKED BRANDS AND COMPETITORS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tracked_brands (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            user_id INTEGER NOT NULL,

            brand_name TEXT NOT NULL COLLATE NOCASE,

            brand_type TEXT NOT NULL DEFAULT 'brand'
                CHECK (brand_type IN ('brand', 'competitor')),

            parent_brand_id INTEGER DEFAULT NULL,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            UNIQUE(user_id, brand_name),

            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE,

            FOREIGN KEY (parent_brand_id)
                REFERENCES tracked_brands(id)
                ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_tracked_brands_user
        ON tracked_brands(user_id)
    """)

    # --------------------------------------
    # BRAND NEWS MENTIONS
    # --------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS brand_mentions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            brand_id INTEGER NOT NULL,

            article_id INTEGER NOT NULL,

            sentiment TEXT NOT NULL DEFAULT 'neutral'
                CHECK (
                    sentiment IN ('positive', 'negative', 'neutral')
                ),

            sentiment_score REAL DEFAULT 0,

            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            UNIQUE(brand_id, article_id),

            FOREIGN KEY (brand_id) REFERENCES tracked_brands(id)
                ON DELETE CASCADE,

            FOREIGN KEY (article_id) REFERENCES articles(id)
                ON DELETE CASCADE,

            CHECK (
                sentiment_score >= -1.0
                AND sentiment_score <= 1.0
            )
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_brand_mentions_brand
        ON brand_mentions(brand_id)
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_brand_mentions_sentiment
        ON brand_mentions(sentiment)
    """)

    connection.commit()
    connection.close()


# ==========================================
# USER AUTHENTICATION
# ==========================================

def create_user(username, email, password):
    username = username.strip()
    email = email.strip().lower()

    if not username or not email or not password:
        return False, "All fields are required."

    if len(password) < 8:
        return False, "Password must contain at least 8 characters."

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO users (username, email, password_hash)
            VALUES (?, ?, ?)
        """, (username, email, password_hash))

        user_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO user_preferences (user_id, interests)
            VALUES (?, '')
        """, (user_id,))

        connection.commit()
        return True, "Account created successfully!"

    except sqlite3.IntegrityError:
        return False, "Username or email already exists."

    finally:
        connection.close()


def authenticate_user(email, password):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, username, email, password_hash
        FROM users
        WHERE email = ?
    """, (email.strip().lower(),))

    user = cursor.fetchone()
    connection.close()

    if user is None:
        return None

    stored_hash = user["password_hash"].encode("utf-8")

    if bcrypt.checkpw(password.encode("utf-8"), stored_hash):
        return {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"]
        }

    return None


# ==========================================
# USER PREFERENCES
# ==========================================

def get_user_preferences(user_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT interests, digest_email, digest_time
        FROM user_preferences
        WHERE user_id = ?
    """, (user_id,))

    result = cursor.fetchone()
    connection.close()

    if result is None:
        return {
            "interests": [],
            "digest_email": "",
            "digest_time": "09:00"
        }

    return {
        "interests": [
            item for item in result["interests"].split(",") if item
        ],
        "digest_email": result["digest_email"] or "",
        "digest_time": result["digest_time"] or "09:00"
    }


def save_user_preferences(
    user_id,
    interests,
    digest_email="",
    digest_time="09:00"
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO user_preferences (
            user_id, interests, digest_email, digest_time
        )
        VALUES (?, ?, ?, ?)
        ON CONFLICT(user_id)
        DO UPDATE SET
            interests = excluded.interests,
            digest_email = excluded.digest_email,
            digest_time = excluded.digest_time
    """, (
        user_id,
        ",".join(interests),
        digest_email,
        digest_time
    ))

    connection.commit()
    connection.close()


# ==========================================
# SAVED ARTICLES
# ==========================================

def save_article(user_id, title, url, category=""):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO saved_articles (
                user_id, article_title, article_url, article_category
            )
            VALUES (?, ?, ?, ?)
        """, (user_id, title, url, category))

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def get_saved_articles(user_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT id, article_title, article_url,
               article_category, saved_at
        FROM saved_articles
        WHERE user_id = ?
        ORDER BY saved_at DESC
    """, (user_id,))

    articles = [dict(row) for row in cursor.fetchall()]
    connection.close()

    return articles


def delete_saved_article(user_id, article_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM saved_articles
        WHERE id = ? AND user_id = ?
    """, (article_id, user_id))

    connection.commit()
    connection.close()


# ==========================================
# NEWS COLLECTION
# ==========================================

def insert_article(
    title,
    description,
    url,
    source,
    category,
    published_at
):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO articles (
                title,
                description,
                url,
                source,
                category,
                published_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            title,
            description,
            url,
            source,
            category,
            published_at
        ))

        connection.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def get_articles(category=None, search=None, limit=200):
    connection = get_connection()
    cursor = connection.cursor()

    query = "SELECT * FROM articles WHERE 1=1"
    parameters = []

    if category and category != "All":
        query += " AND category = ?"
        parameters.append(category)

    if search:
        query += " AND (title LIKE ? OR description LIKE ?)"
        search_term = f"%{search}%"
        parameters.extend([search_term, search_term])

    query += """
        ORDER BY
            CASE WHEN published_at = '' THEN 1 ELSE 0 END,
            published_at DESC,
            id DESC
        LIMIT ?
    """

    parameters.append(limit)

    cursor.execute(query, parameters)
    results = [dict(row) for row in cursor.fetchall()]

    connection.close()
    return results


def get_article_count():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM articles")
    count = cursor.fetchone()[0]

    connection.close()
    return count


# ==========================================
# BRANDPULSE - BRAND MANAGEMENT
# ==========================================

def add_tracked_brand(
    user_id,
    brand_name,
    brand_type="brand",
    parent_brand_id=None
):
    """
    Add a brand or competitor to a user's monitoring list.

    Returns:
        (True, brand_id) on success.
        (False, error_message) on failure.
    """

    brand_name = brand_name.strip()

    if not brand_name:
        return False, "Brand name cannot be empty."

    if brand_type not in ("brand", "competitor"):
        return False, "Invalid brand type."

    connection = get_connection()
    cursor = connection.cursor()

    try:

        if brand_type == "brand" and parent_brand_id is not None:
            return False, "A primary brand cannot have a parent brand."

        if brand_type == "competitor":

            if parent_brand_id is None:
                return False, "A competitor must belong to a primary brand."

            cursor.execute("""
                SELECT id
                FROM tracked_brands
                WHERE id = ?
                AND user_id = ?
                AND brand_type = 'brand'
            """, (parent_brand_id, user_id))

            if cursor.fetchone() is None:
                return False, "Primary brand not found."

        cursor.execute("""
            INSERT INTO tracked_brands (
                user_id,
                brand_name,
                brand_type,
                parent_brand_id
            )
            VALUES (?, ?, ?, ?)
        """, (
            user_id,
            brand_name,
            brand_type,
            parent_brand_id
        ))

        brand_id = cursor.lastrowid
        connection.commit()

        return True, brand_id

    except sqlite3.IntegrityError:
        return False, "This brand is already being monitored."

    finally:
        connection.close()


def get_tracked_brands(user_id):
    """
    Retrieve all brands and competitors belonging to a user.
    """

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            b.id,
            b.brand_name,
            b.brand_type,
            b.parent_brand_id,
            p.brand_name AS parent_brand_name,
            b.created_at
        FROM tracked_brands b
        LEFT JOIN tracked_brands p
            ON b.parent_brand_id = p.id
        WHERE b.user_id = ?
        ORDER BY b.created_at DESC, b.id DESC
    """, (user_id,))

    brands = [dict(row) for row in cursor.fetchall()]

    connection.close()

    return brands


def delete_tracked_brand(user_id, brand_id):
    """
    Delete a monitored brand.

    Associated competitors and their brand mentions are also
    removed through database foreign-key cascading.
    """

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        DELETE FROM tracked_brands
        WHERE id = ? AND user_id = ?
    """, (brand_id, user_id))

    deleted = cursor.rowcount > 0

    connection.commit()
    connection.close()

    return deleted


# ==========================================
# BRANDPULSE - BRAND MENTIONS
# ==========================================

def save_brand_mention(
    brand_id,
    article_id,
    sentiment="neutral",
    sentiment_score=0.0
):
    """
    Associate a collected article with a monitored brand.

    Sentiment score:
        -1.0 = negative polarity
         0.0 = neutral polarity
        +1.0 = positive polarity

    Returns True if inserted, False if duplicate or invalid.
    """

    if sentiment not in ("positive", "negative", "neutral"):
        return False

    try:
        sentiment_score = float(sentiment_score)
    except (TypeError, ValueError):
        return False

    if not -1.0 <= sentiment_score <= 1.0:
        return False

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            INSERT INTO brand_mentions (
                brand_id,
                article_id,
                sentiment,
                sentiment_score
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(brand_id, article_id) DO NOTHING
        """, (
            brand_id,
            article_id,
            sentiment,
            sentiment_score
        ))

        inserted = cursor.rowcount > 0

        connection.commit()

        return inserted

    except sqlite3.IntegrityError:
        return False

    finally:
        connection.close()


def get_brand_mentions(brand_id, limit=500):
    """
    Retrieve news articles and sentiment results
    associated with a particular monitored brand.
    """

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            bm.id AS mention_id,
            bm.brand_id,
            bm.sentiment,
            bm.sentiment_score,
            bm.analyzed_at,

            a.id AS article_id,
            a.title,
            a.description,
            a.url,
            a.source,
            a.category,
            a.published_at

        FROM brand_mentions bm

        JOIN articles a
            ON bm.article_id = a.id

        WHERE bm.brand_id = ?

        ORDER BY
            CASE WHEN a.published_at = '' THEN 1 ELSE 0 END,
            a.published_at DESC,
            bm.id DESC

        LIMIT ?
    """, (brand_id, limit))

    mentions = [dict(row) for row in cursor.fetchall()]

    connection.close()

    return mentions


def get_brand_mention_count(brand_id):
    """
    Return the total number of articles associated with a brand.
    """

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM brand_mentions
        WHERE brand_id = ?
    """, (brand_id,))

    count = cursor.fetchone()[0]

    connection.close()

    return count
