"""Walking the catalogue: which pages exist, and which books are on them.

The catalogue is asked what its pages are rather than told. Page 1 links to
page 2, page 2 to page 3, and the crawl stops when the scope limit is reached
or the site runs out of "next" links - whichever comes first.

Generating page-2.html, page-3.html ourselves would work today and would be a
guess: it assumes the pagination scheme, the page size, and that every page in
between exists. Following the site's own links assumes none of those.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from fetch import FetchResult, PoliteFetcher

# Every book on a catalogue page sits in its own <article class="product_pod">,
# with the link to its detail page in an <h3>. Aimed at the product area rather
# than at "every <a> on the page", which would also collect the navigation, the
# breadcrumb and the pager.
BOOK_LINK_SELECTOR = "article.product_pod h3 a"

# The pager's "next" button. Absent on the last page, which is how the crawl
# knows it has reached the end without being told how many pages there are.
NEXT_LINK_SELECTOR = "li.next a"


@dataclass(frozen=True)
class BookLink:
    """A book's detail URL, and the catalogue page it was found on.

    The second half is provenance: three weeks from now, "where did this
    record come from?" has an answer that does not depend on anyone's memory.
    """

    url: str
    source_page: str


@dataclass(frozen=True)
class Catalogue:
    """What the crawl found: the pages visited, and the books they pointed to."""

    page_urls: tuple[str, ...]
    books: tuple[BookLink, ...]
    discovered_count: int

    @property
    def unique_count(self) -> int:
        return len(self.books)


def parse_page(html: str, page_url: str) -> tuple[list[str], str | None]:
    """Return (absolute book URLs on this page, absolute next-page URL or None).

    Both are resolved with urljoin against the page they were found on. The
    hrefs are relative - "a-light-in-the-attic_1000/index.html" - and gluing
    strings together is how a scraper ends up requesting
    "…/catalogue/catalogue/…" the first time a path shape changes.
    """
    soup = BeautifulSoup(html, "lxml")

    book_urls = [
        urljoin(page_url, anchor["href"])
        for anchor in soup.select(BOOK_LINK_SELECTOR)
        if anchor.get("href")
    ]

    next_anchor = soup.select_one(NEXT_LINK_SELECTOR)
    next_url = urljoin(page_url, next_anchor["href"]) if next_anchor else None

    return book_urls, next_url


def crawl_catalogue(
    fetcher: PoliteFetcher,
    start_url: str,
    page_limit: int,
    on_page: "callable[[FetchResult], None] | None" = None,
) -> Catalogue:
    """Follow the catalogue from `start_url` for at most `page_limit` pages."""
    page_urls: list[str] = []
    discovered_count = 0
    seen: set[str] = set()
    unique: list[BookLink] = []

    next_url: str | None = start_url

    while next_url and len(page_urls) < page_limit:
        result = fetcher.fetch(next_url)
        if on_page is not None:
            on_page(result)

        source_page = result.url
        page_urls.append(source_page)
        book_urls, next_url = parse_page(result.html, source_page)

        discovered_count += len(book_urls)
        for url in book_urls:
            # Deduplicated here rather than with set(), because a set would
            # also throw away the catalogue's ordering - and an unstable order
            # makes every later diff of books.json unreadable.
            if url not in seen:
                seen.add(url)
                unique.append(BookLink(url=url, source_page=source_page))

    return Catalogue(
        page_urls=tuple(page_urls),
        books=tuple(unique),
        discovered_count=discovered_count,
    )
