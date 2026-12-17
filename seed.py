"""Seed report.db with the 60 books from the A9 polite scraper (data/books.json).

Safe to run twice: it deletes all rows first, so there is always exactly one clean copy.
Run:  python seed.py
"""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
DB_PATH = ROOT / "report.db"
BOOKS_JSON = ROOT / "data" / "books.json"

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    title  TEXT    NOT NULL,
    price  REAL    NOT NULL,
    rating INTEGER NOT NULL,
    url    TEXT    NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS reports (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    path       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def seed() -> int:
    books = json.loads(BOOKS_JSON.read_text(encoding="utf-8"))
    with connect() as conn:
        conn.execute("DELETE FROM books")
        conn.executemany(
            "INSERT INTO books (title, price, rating, url) VALUES (?, ?, ?, ?)",
            [(b["title"], b["price_gbp"], b["rating"], b["product_url"]) for b in books],
        )
        (count,) = conn.execute("SELECT COUNT(*) FROM books").fetchone()
    return count


if __name__ == "__main__":
    print(f"SELECT COUNT(*) FROM books -> {seed()}")
