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


CSS = """
@page { size: A4; margin: 18mm 14mm 20mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; color: #1d2a2a; font-size: 11pt; }
h1 { color: #0b4f45; margin: 0 0 2mm; } h2 { color: #0b4f45; margin-top: 8mm; }
.sub { color: #5b6b6b; margin-bottom: 6mm; }
.cards { display: flex; gap: 6mm; } .card { flex: 1; border: 1px solid #cfe3df; border-radius: 3mm;
  padding: 4mm 5mm; background: #f1f8f6; } .card b { display: block; font-size: 20pt; color: #0b4f45; }
table { width: 100%; border-collapse: collapse; margin-top: 3mm; }
th, td { border-bottom: 1px solid #dde7e5; padding: 2mm 3mm; text-align: left; vertical-align: top; }
th { background: #0b4f45; color: #fff; } td.num, th.num { text-align: right; white-space: nowrap; }
thead { display: table-header-group; }   /* header row repeats on every page */
tr { break-inside: avoid; }              /* never slice a row across a page break */
"""


def esc(v) -> str:
    return html.escape(str(v))


def stars(n: int) -> str:
    return "&#9733;" * n + "&#9734;" * (5 - n)


def render_html(data: dict, books: list[dict]) -> str:
    top = "".join(
        f"<tr><td>{i}</td><td>{esc(b['title'])}</td><td class='num'>&pound;{b['price']:.2f}</td><td>{stars(b['rating'])}</td></tr>"
        for i, b in enumerate(data["top5_expensive"], 1)
    )
    per_rating = "".join(f"<tr><td>{stars(r['rating'])}</td><td class='num'>{r['books']}</td></tr>" for r in data["books_per_rating"])
    rows = "".join(
        f"<tr><td>{i}</td><td>{esc(b['title'])}</td><td class='num'>&pound;{b['price']:.2f}</td><td>{stars(b['rating'])}</td></tr>"
        for i, b in enumerate(books, 1)
    )
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>Bookstore report</h1><div class="sub">Generated {date.today().isoformat()} &middot; source: books.toscrape.com (A9 scraper)</div>
<div class="cards"><div class="card">Total books<b>{data['total_books']}</b></div>
<div class="card">Average price<b>&pound;{data['average_price']:.2f}</b></div></div>
<h2>Top 5 most expensive</h2>
<table><thead><tr><th>#</th><th>Title</th><th class="num">Price</th><th>Rating</th></tr></thead><tbody>{top}</tbody></table>
<h2>Books per star rating</h2>
<table><thead><tr><th>Rating</th><th class="num">Books</th></tr></thead><tbody>{per_rating}</tbody></table>
<h2>All {len(books)} books</h2>
<table><thead><tr><th>#</th><th>Title</th><th class="num">Price</th><th>Rating</th></tr></thead><tbody>{rows}</tbody></table>
</body></html>"""


def render_pdf(path: Path) -> Path:
    """Query -> HTML -> headless Chromium -> PDF file on disk."""
    from playwright.sync_api import sync_playwright

    page_html = render_html(get_report_data(), all_books())
    path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(page_html, wait_until="load")
        page.pdf(
            path=str(path), format="A4", print_background=True, display_header_footer=True,
            header_template="<span></span>",
            footer_template="<div style='font-size:8pt;width:100%;text-align:center;color:#5b6b6b'>"
            "FlyRank BE-08 bookstore report &middot; page <span class='pageNumber'></span> of <span class='totalPages'></span></div>",
        )
        browser.close()
    return path


if __name__ == "__main__":
    print(json.dumps(get_report_data(), indent=2, ensure_ascii=False))
    print("wrote", render_pdf(Path("reports/test.pdf")))
