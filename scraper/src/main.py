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
    PROJECT_DIR,
    REQUEST_TIMEOUT_SECONDS,
    START_URL,
    USER_AGENT,
)
from fetch import FetchError, FetchResult, PoliteFetcher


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
        result = fetcher.fetch(START_URL)
    except FetchError as error:
        # Stage 5 turns this into "log it and carry on". For now, one page is
        # the whole run, so failing it is failing the run - but it fails with
        # a sentence rather than a traceback.
        print(f"FAILED     {error}")
        raise SystemExit(1)

    print(describe(result))
    print()
    print(f"fetched: {fetcher.fetch_count}   cache hits: {fetcher.cache_hit_count}")


if __name__ == "__main__":
    main()
