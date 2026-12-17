# PDF report generator — FlyRank BE-08 (W4 · A8)

A small FastAPI service that turns a SQLite database into a real, multi-page **PDF report**:
**query → render → store → serve**. The client asks for a report, then downloads it by link — JSON responses never
carry the file's bytes.

**Dataset — Option B, the bookstore:** the 60 validated books my
[A9 polite scraper](https://github.com/SH-data-221/flyrank-be05-polite-scraper) collected from books.toscrape.com
(`data/books.json`).

## Run it

Requires Python 3.10+.

```bash
pip install -r requirements.txt
playwright install chromium        # headless browser used to print the PDF
python seed.py                     # creates report.db and loads the 60 books (safe to run twice)
uvicorn app:app --port 8000
```

Then:

```bash
curl -i -X POST http://localhost:8000/reports                 # 201 + {"id": 1, "file": "/reports/1/file"}
curl -o my-report.pdf http://localhost:8000/reports/1/file      # the PDF
```

Swagger UI: <http://localhost:8000/docs>. Want just the PDF without the API? `python report.py` writes
`reports/test.pdf`.

## Endpoints

| Method | Path | Returns |
|---|---|---|
| GET | `/health` | `{"status": "ok"}` |
| POST | `/reports` | `201 {"id", "file"}` for a new report · `200` + the same id if one was already made today · body `{"force": true}` forces a new one |
| GET | `/reports/{id}` | the report record (id, path, created_at, file link) · `404` if unknown |
| GET | `/reports/{id}/file` | the PDF, served from disk (`FileResponse`) · `404` if unknown |

## The aggregation SQL (`report.py → get_report_data()`)

```sql
-- total number of books
SELECT COUNT(*) AS total_books FROM books;
-- average price
SELECT ROUND(AVG(price), 2) AS average_price FROM books;
-- top 5 most expensive books
SELECT title, price, rating FROM books ORDER BY price DESC LIMIT 5;
-- number of books per star rating
SELECT rating, COUNT(*) AS books FROM books GROUP BY rating ORDER BY rating DESC;
```

Result on the A9 data: 60 books, average £35.00, most expensive *Slow States of Collapse: Poems* (£57.31),
ratings 5★ 14 · 4★ 10 · 3★ 13 · 2★ 8 · 1★ 15 (sums to 60 ✔).

## How the PDF is made

`render_html()` pours the report into an HTML template (title + date, two total cards, top-5 table, rating breakdown,
and a long table of all 60 books). Playwright opens it in headless Chromium and calls `page.pdf(format="A4",
print_background=True)`. The long table produces a 4-page PDF; print CSS keeps it clean:

```css
thead { display: table-header-group; }  /* the header row repeats on every page */
tr    { break-inside: avoid; }          /* no row is ever sliced across a page break */
```

A footer adds "page X of Y" on every page.

![Page 1 of a generated report](docs/page-1.png)

## Proof: POST → download

```text
$ time curl -i -X POST http://localhost:8000/reports
HTTP/1.1 201 Created
{"id":1,"file":"/reports/1/file"}
real    0m1.189s

$ curl -o my-report.pdf http://localhost:8000/reports/1/file
download -> 200 application/pdf 72898 bytes        (file starts with %PDF-)

$ curl http://localhost:8000/reports/1
{"id":1,"path":"reports\\1.pdf","created_at":"2026-12-17T03:38:04","file":"/reports/1/file"}

$ curl -i http://localhost:8000/reports/99
HTTP/1.1 404 Not Found
```

**Feeling the wait (Stage 4):** the POST holds the request for about 1–2 s while Chromium starts and prints. That's
fine for one person clicking one button. I would move the work out of the request into a background job (respond
`202` + id, then poll the status) once a report takes more than a couple of seconds, or once several users can
trigger reports at the same time, because each in-flight request ties up a worker and breaks if the connection drops.

## Ask twice, get one (Stage 5)

Before generating, `POST /reports` checks whether a report was already made today and returns that one (`200`, same id)
instead of producing another file. A lock makes a double-click that arrives mid-render wait and then reuse the same
report.

```text
two simultaneous POSTs on an empty reports table:
{"id":1,"file":"/reports/1/file"} 201
{"id":1,"file":"/reports/1/file","reused":true} 200
reports/ -> 1.pdf           (exactly one file)

POST {"force": true} -> 201 {"id":2,"file":"/reports/2/file"}   (a new report on purpose)
```

The check protects against duplicate work and duplicate side effects from double-clicks, retries and impatient
refreshes. Without it, a real system can cost money: for example, a nightly job that emails each customer their
invoice PDF could send it twice (or bill twice) after one retry, and every extra render also burns server time.

## Project layout

| File | Job |
|---|---|
| `seed.py` | schema (`books`, `reports`) + loads `data/books.json`; deletes rows first, so seeding twice still gives 60 |
| `report.py` | `get_report_data()` (SQL aggregation), `render_html()`, `render_pdf()` (Playwright) |
| `app.py` | the FastAPI endpoints, the once-a-day check and the file serving |

`reports/` and `report.db` are git-ignored: they are generated artifacts, and the seed script is their recipe.

**Extras:** a "page X of Y" footer and brand colours, star ratings in the tables, nice download filenames
(`bookstore-report-<id>.pdf`) and `force: true` to regenerate.
