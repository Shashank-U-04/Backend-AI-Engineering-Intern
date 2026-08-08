"""The polite scraper - a fetch -> extract -> normalize -> validate -> store -> report pipeline.

Target: https://books.toscrape.com, a public practice sandbox. The first three
catalogue pages only, which is 60 books at the site's own 20-per-page limit.

Run it with:

    python src/main.py

Add --break-one-url to prove that a broken page does not take the run down.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from config import (
    CACHE_DIR,
    CATALOGUE_PAGE_LIMIT,
    DELAY_BETWEEN_REQUESTS_SECONDS,
    OUTPUT_DIR,
    PROJECT_DIR,
    REQUEST_TIMEOUT_SECONDS,
    START_URL,
    USER_AGENT,
)
from crawl import BookLink, crawl_catalogue
from extract import RawRecord, extract_raw_record
from fetch import FetchError, FetchResult, PoliteFetcher
from report import PageFailure, RunReport
from store import validate_records, write_json, write_outputs

# A URL that is certain not to exist, used only to prove the run survives a
# page it cannot collect. Failure is tested on our own side, by asking for
# something the site will honestly answer 404 to - never by hammering the site
# or by pointing the scraper somewhere it does not belong.
BROKEN_URL = "https://books.toscrape.com/catalogue/this-book-does-not-exist_0/index.html"


def describe(result: FetchResult) -> str:
    """One line per page: what happened, how big it was, and where it lives.

    Deliberately never prints the HTML itself. A scraper that dumps 50 KB of
    markup into the terminal on every run is a scraper whose actual output
    nobody reads.
    """
    label = "CACHE HIT" if result.from_cache else "FETCH    "
    status = "   -" if result.status_code is None else str(result.status_code)
    location = result.cache_path.relative_to(PROJECT_DIR)
    arrow = "<-" if result.from_cache else "->"
    return (
        f"{label}  {status}  {result.size_bytes:>7,} bytes  "
        f"{result.url}  {arrow} {location}"
    )


def read_detail_pages(
    fetcher: PoliteFetcher,
    books: tuple[BookLink, ...],
    report: RunReport,
) -> list[RawRecord]:
    """Read every book page, surviving the ones that cannot be read.

    Each page is handled on its own. A page that fails is logged to the report
    and skipped, so fifty-nine good records outlive one bad one - the whole
    point of the stage. A single try/except around the loop would instead throw
    away every record collected before the failure.
    """
    records: list[RawRecord] = []

    for book in books:
        try:
            result = fetcher.fetch(book.url)
        except FetchError as error:
            print(f"SKIPPED    {error}")
            report.record_failure(
                PageFailure(
                    url=book.url,
                    reason=error.reason,
                    status_code=error.status_code,
                )
            )
            continue

        records.append(
            extract_raw_record(
                result.html,
                product_url=book.url,
                source_page=book.source_page,
                fetched_at=result.fetched_at,
            )
        )

    return records


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scrape 60 books, politely.")
    parser.add_argument(
        "--break-one-url",
        action="store_true",
        help="add one URL that does not exist, to prove the run survives it",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    report = RunReport()

    fetcher = PoliteFetcher(
        cache_dir=CACHE_DIR,
        user_agent=USER_AGENT,
        timeout_seconds=REQUEST_TIMEOUT_SECONDS,
        delay_seconds=DELAY_BETWEEN_REQUESTS_SECONDS,
    )

    print(f"target : {START_URL}")
    print(f"scope  : first {CATALOGUE_PAGE_LIMIT} catalogue pages")
    print()

    try:
        catalogue = crawl_catalogue(
            fetcher,
            start_url=START_URL,
            page_limit=CATALOGUE_PAGE_LIMIT,
            on_page=lambda result: print(describe(result)),
        )
    except FetchError as error:
        # The catalogue is the one thing a run cannot continue without: with
        # no page list there is nothing to iterate. It still fails with a
        # sentence and a report rather than a traceback.
        print(f"FAILED     {error}")
        report.record_failure(
            PageFailure(error.url, error.reason, error.status_code)
        )
        write_json(OUTPUT_DIR / "run-report.json", report.as_dict())
        raise SystemExit(1)

    books = catalogue.books
    if args.break_one_url:
        books = books + (BookLink(url=BROKEN_URL, source_page=START_URL),)
        print(f"\ninjected one broken URL: {BROKEN_URL}")

    print()
    print(f"catalogue_pages={len(catalogue.page_urls)}")
    print(f"discovered={catalogue.discovered_count}")
    print(f"unique_urls={catalogue.unique_count}")
    print()

    records = read_detail_pages(fetcher, books, report)
    print(f"detail_pages={len(records)}")

    outcome = validate_records(records)
    books_path, errors_path = write_outputs(OUTPUT_DIR, outcome)

    report.catalogue_pages = len(catalogue.page_urls)
    report.book_urls_discovered = catalogue.discovered_count
    report.unique_book_urls = catalogue.unique_count
    report.detail_pages_read = len(records)
    report.pages_fetched = fetcher.fetch_count
    report.cache_hits = fetcher.cache_hit_count
    report.retries = fetcher.retry_count
    report.valid_records = len(outcome.books)
    report.invalid_records = len(outcome.errors)
    report.duplicates_dropped = outcome.duplicates_dropped

    report_path = OUTPUT_DIR / "run-report.json"
    write_json(report_path, report.as_dict(datetime.now(timezone.utc)))

    print(f"valid={len(outcome.books)}  invalid={len(outcome.errors)}", end="")
    print(f"  failed_pages={report.failed_pages}")
    print()
    for path in (books_path, errors_path, report_path):
        print(f"wrote {path.relative_to(PROJECT_DIR)}")
    print()
    print(f"fetched: {fetcher.fetch_count}   cache hits: {fetcher.cache_hit_count}")


if __name__ == "__main__":
    main()
