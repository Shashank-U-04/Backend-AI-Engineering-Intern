"""The polite scraper - a fetch -> extract -> normalize -> validate -> store -> report pipeline.

Target: https://books.toscrape.com, a public practice sandbox. The first three
catalogue pages only, which is 60 books at the site's own 20-per-page limit.

Run it with:

    python src/main.py
"""

from __future__ import annotations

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
import json

from crawl import crawl_catalogue
from extract import RawRecord, extract_raw_record
from fetch import FetchError, FetchResult, PoliteFetcher
from store import validate_records, write_outputs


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


def main() -> None:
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
        # Stage 5 turns this into "log it and carry on". Until then a failed
        # catalogue page is a failed run - but it fails with a sentence rather
        # than a traceback.
        print(f"FAILED     {error}")
        raise SystemExit(1)

    print()
    print(f"catalogue_pages={len(catalogue.page_urls)}")
    print(f"discovered={catalogue.discovered_count}")
    print(f"unique_urls={catalogue.unique_count}")
    print()

    records: list[RawRecord] = []
    for book in catalogue.books:
        result = fetcher.fetch(book.url)
        records.append(
            extract_raw_record(
                result.html,
                product_url=book.url,
                source_page=book.source_page,
                fetched_at=result.fetched_at,
            )
        )

    print(f"detail_pages={len(records)}")

    outcome = validate_records(records)
    books_path, errors_path = write_outputs(OUTPUT_DIR, outcome)

    print(f"valid={len(outcome.books)}  invalid={len(outcome.errors)}", end="")
    print(f"  duplicates_dropped={outcome.duplicates_dropped}")
    print()
    print(f"wrote {books_path.relative_to(PROJECT_DIR)}")
    print(f"wrote {errors_path.relative_to(PROJECT_DIR)}")
    print()
    print("one stored record:")
    print(json.dumps(outcome.books[0].model_dump(), indent=2, ensure_ascii=False)[:420] + " ...")
    print()
    print(f"fetched: {fetcher.fetch_count}   cache hits: {fetcher.cache_hit_count}")


if __name__ == "__main__":
    main()
