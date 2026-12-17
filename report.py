"""Query -> render: the report pipeline (no web server needed)."""
from __future__ import annotations

import html
import json
from datetime import date
from pathlib import Path

from seed import connect

QUERIES = {
    "total_books": "SELECT COUNT(*) AS total_books FROM books",
    "average_price": "SELECT ROUND(AVG(price), 2) AS average_price FROM books",
    "top5_expensive": "SELECT title, price, rating FROM books ORDER BY price DESC LIMIT 5",
    "books_per_rating": "SELECT rating, COUNT(*) AS books FROM books GROUP BY rating ORDER BY rating DESC",
}


def get_report_data() -> dict:
    """Four aggregation queries -> one dict."""
    with connect() as conn:
        return {
            "total_books": conn.execute(QUERIES["total_books"]).fetchone()[0],
            "average_price": conn.execute(QUERIES["average_price"]).fetchone()[0],
            "top5_expensive": [dict(r) for r in conn.execute(QUERIES["top5_expensive"])],
            "books_per_rating": [dict(r) for r in conn.execute(QUERIES["books_per_rating"])],
        }


def all_books() -> list[dict]:
    with connect() as conn:
        return [dict(r) for r in conn.execute("SELECT title, price, rating FROM books ORDER BY title")]


if __name__ == "__main__":
    print(json.dumps(get_report_data(), indent=2, ensure_ascii=False))
