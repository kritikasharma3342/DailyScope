
import sqlite3
import bcrypt
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "dailyscope.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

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

    # Live news articles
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

    connection.commit()
    connection.close()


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
