
import sqlite3
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_ROOT / "dailyscope.db"


def add_confidence_column():

    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()

    try:
        cursor.execute("PRAGMA table_info(articles)")
        columns = [
            column[1]
            for column in cursor.fetchall()
        ]

        if "prediction_confidence" not in columns:

            cursor.execute("""
                ALTER TABLE articles
                ADD COLUMN prediction_confidence REAL
            """)

            connection.commit()

            print("Confidence column added successfully.")

        else:
            print("Confidence column already exists.")

    except sqlite3.Error as error:

        connection.rollback()
        print("Database error:", error)

    finally:
        connection.close()


if __name__ == "__main__":
    add_confidence_column()
