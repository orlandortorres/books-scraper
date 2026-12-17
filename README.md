# books-scraper

A small Python tool that collects a public book catalog and turns it into clean, ready-to-use reports.

It reads all 50 pages of [books.toscrape.com](https://books.toscrape.com) (a sandbox site made for scraping practice), cleans the data, and saves:

| File | What it holds |
|---|---|
| `output/books.csv` | 1,000 books: title, price, star rating, stock, link |
| `output/books.xlsx` | The same data with formatted headers, filters and a frozen top row, plus a **Summary** sheet by star rating |
| `output/report.html` | A one-page report anyone can open in a browser |

![Report](screenshots/report.jpg)

## How it works

- **Polite crawling:** one page at a time with a pause between requests (`--delay`), and automatic retries with a growing wait when the site answers 429 or 5xx.
- **Clean data:** prices become numbers (stray characters such as `Â£` are stripped), star ratings become 1 to 5.
- **Tested:** unit tests cover the parsing and the summary, and run offline.

## Run it

```
python -m venv .venv
.venv\Scripts\activate          (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python scraper.py                (all pages)
python scraper.py --pages 5      (a quick test)
python -m unittest discover tests
```

Options: `--pages N`, `--delay SECONDS`, `--out FOLDER`.

## Adapting it

The same structure (fetch, parse, clean, export) fits most "collect this public data into a spreadsheet" jobs: change `parse_page` for the new site's HTML and the columns in `write_excel`.
