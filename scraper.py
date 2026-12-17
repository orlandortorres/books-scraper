"""Collect a public book catalog and turn it into clean CSV, Excel and HTML reports.

Source: https://books.toscrape.com, a sandbox site built for scraping practice.

Usage:
    python scraper.py                 # all 50 catalog pages
    python scraper.py --pages 5       # first 5 pages only
    python scraper.py --out results   # choose the output folder
"""

from __future__ import annotations

import argparse
import csv
import html
import logging
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://books.toscrape.com/catalogue/"
PAGE_URL = BASE_URL + "page-{}.html"
RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

log = logging.getLogger("scraper")


@dataclass
class Book:
    title: str
    price_gbp: float
    rating: int
    in_stock: bool
    url: str


def make_session() -> requests.Session:
    """A session that retries failed requests with a growing pause."""
    session = requests.Session()
    retry = Retry(total=4, backoff_factor=1.0, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "books-scraper portfolio sample (polite, 1 request per second)"
    return session


def parse_price(text: str) -> float:
    """'£51.77' -> 51.77 (ignores the currency sign and any stray characters)."""
    digits = "".join(ch for ch in text if ch.isdigit() or ch == ".")
    return round(float(digits), 2)


def parse_rating(classes: list[str]) -> int:
    """['star-rating', 'Three'] -> 3; 0 when the rating is missing."""
    for name in classes:
        if name in RATING_WORDS:
            return RATING_WORDS[name]
    return 0


def parse_page(page_html: str, page_url: str) -> list[Book]:
    """Read every book card on one catalog page."""
    soup = BeautifulSoup(page_html, "html.parser")
    books = []
    for card in soup.select("article.product_pod"):
        link = card.select_one("h3 a")
        books.append(
            Book(
                title=link["title"].strip(),
                price_gbp=parse_price(card.select_one("p.price_color").get_text()),
                rating=parse_rating(card.select_one("p.star-rating")["class"]),
                in_stock="In stock" in card.select_one("p.availability").get_text(),
                url=urljoin(page_url, link["href"]),
            )
        )
    return books


def scrape(pages: int, delay: float) -> list[Book]:
    session = make_session()
    books: list[Book] = []
    for number in range(1, pages + 1):
        url = PAGE_URL.format(number)
        response = session.get(url, timeout=20)
        if response.status_code == 404:
            log.info("No page %d; the catalog ends here.", number)
            break
        response.raise_for_status()
        response.encoding = "utf-8"
        found = parse_page(response.text, url)
        books.extend(found)
        log.info("Page %d: %d books (total %d)", number, len(found), len(books))
        time.sleep(delay)
    return books


def summarize(books: list[Book]) -> list[dict]:
    """Count and average price for each star rating."""
    rows = []
    for stars in range(5, 0, -1):
        group = [b for b in books if b.rating == stars]
        if group:
            rows.append(
                {
                    "rating": stars,
                    "books": len(group),
                    "avg_price_gbp": round(sum(b.price_gbp for b in group) / len(group), 2),
                    "cheapest_gbp": min(b.price_gbp for b in group),
                }
            )
    return rows


def write_csv(books: list[Book], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(asdict(books[0]).keys()))
        writer.writeheader()
        writer.writerows(asdict(b) for b in books)


def write_excel(books: list[Book], summary: list[dict], path: Path) -> None:
    workbook = Workbook()
    header_fill = PatternFill("solid", fgColor="1F3A5F")
    header_font = Font(bold=True, color="FFFFFF")

    def fill_sheet(sheet, headers, rows, widths):
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
        for cell in sheet[1]:
            cell.fill, cell.font = header_fill, header_font
            cell.alignment = Alignment(horizontal="center")
        for index, width in enumerate(widths, start=1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions

    books_sheet = workbook.active
    books_sheet.title = "Books"
    fill_sheet(
        books_sheet,
        ["Title", "Price (GBP)", "Rating", "In stock", "URL"],
        [[b.title, b.price_gbp, b.rating, "Yes" if b.in_stock else "No", b.url] for b in books],
        [60, 12, 8, 10, 70],
    )
    for cell in books_sheet["B"][1:]:
        cell.number_format = "£#,##0.00"

    summary_sheet = workbook.create_sheet("Summary")
    fill_sheet(
        summary_sheet,
        ["Stars", "Books", "Average price (GBP)", "Cheapest (GBP)"],
        [[r["rating"], r["books"], r["avg_price_gbp"], r["cheapest_gbp"]] for r in summary],
        [8, 10, 20, 16],
    )
    workbook.save(path)


def write_html(books: list[Book], summary: list[dict], path: Path) -> None:
    """A one-page report a client can open in any browser."""
    most = max(r["books"] for r in summary)
    bars = "".join(
        f'<tr><td>{"★" * r["rating"]}</td><td>{r["books"]}</td>'
        f'<td><div class="bar" style="width:{r["books"] / most * 100:.0f}%"></div></td>'
        f'<td>£{r["avg_price_gbp"]:.2f}</td><td>£{r["cheapest_gbp"]:.2f}</td></tr>'
        for r in summary
    )
    top = sorted((b for b in books if b.rating == 5), key=lambda b: b.price_gbp)[:8]
    picks = "".join(
        f'<tr><td><a href="{html.escape(b.url)}">{html.escape(b.title)}</a></td><td>£{b.price_gbp:.2f}</td></tr>'
        for b in top
    )
    in_stock = sum(b.in_stock for b in books)
    five_star = sum(b.rating == 5 for b in books)
    path.write_text(
        f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Book catalog report</title>
<style>
body {{ font-family: Segoe UI, Arial, sans-serif; background: #f3f5f9; color: #1d2733; margin: 0; }}
header {{ background: #1f3a5f; color: #fff; padding: 18px 32px; font-size: 20px; font-weight: 600; }}
main {{ max-width: 920px; margin: 24px auto; display: grid; gap: 18px; }}
section {{ background: #fff; border-radius: 8px; padding: 18px 22px; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
h2 {{ font-size: 17px; margin: 0 0 12px; }}
.stats {{ display: flex; gap: 14px; }}
.stat {{ flex: 1; background: #eef2f8; border-radius: 6px; padding: 12px; }}
.stat b {{ display: block; font-size: 24px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
td, th {{ text-align: left; padding: 7px 8px; border-bottom: 1px solid #e6e9ef; }}
th {{ background: #eef2f8; }}
.bar {{ height: 12px; background: #3a6ea5; border-radius: 3px; }}
a {{ color: #1f3a5f; }}
</style></head><body>
<header>Book catalog report</header>
<main>
<section class="stats">
  <div class="stat"><b>{len(books)}</b>books collected</div>
  <div class="stat"><b>{five_star}</b>five-star books</div>
  <div class="stat"><b>{in_stock}</b>in stock</div>
  <div class="stat"><b>£{sum(b.price_gbp for b in books) / len(books):.2f}</b>average price</div>
</section>
<section><h2>Books by star rating</h2>
<table><tr><th>Stars</th><th>Books</th><th style="width:40%"></th><th>Average price</th><th>Cheapest</th></tr>{bars}</table>
</section>
<section><h2>Cheapest five-star books</h2>
<table><tr><th>Title</th><th>Price</th></tr>{picks}</table>
</section>
</main></body></html>
""",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pages", type=int, default=50, help="how many catalog pages to read (default 50)")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds to wait between pages (default 1)")
    parser.add_argument("--out", type=Path, default=Path("output"), help="output folder (default ./output)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    books = scrape(args.pages, args.delay)
    if not books:
        raise SystemExit("No books found.")

    args.out.mkdir(parents=True, exist_ok=True)
    summary = summarize(books)
    write_csv(books, args.out / "books.csv")
    write_excel(books, summary, args.out / "books.xlsx")
    write_html(books, summary, args.out / "report.html")
    log.info("Saved %d books to %s (CSV, Excel, HTML).", len(books), args.out.resolve())


if __name__ == "__main__":
    main()
