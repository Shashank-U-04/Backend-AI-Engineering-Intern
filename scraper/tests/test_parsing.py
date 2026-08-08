"""Parser tests, run entirely against saved fixtures.

Not one of these touches the network. That is the point of a fixture: the
parser can be exercised a thousand times, including on shapes the live site
does not currently serve, without asking books.toscrape.com for anything.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from crawl import parse_page
from extract import extract_raw_record
from schema import PriceFormatError, to_price_gbp
from store import validate_records

FIXTURES = Path(__file__).parent / "fixtures"

PAGE_URL = "https://books.toscrape.com/catalogue/page-1.html"
FETCHED_AT = datetime(2026, 8, 8, 10, 0, 0, tzinfo=timezone.utc)


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def record_from(fixture: str, product_url: str = "https://books.toscrape.com/catalogue/x_1/index.html"):
    return extract_raw_record(
        load(fixture),
        product_url=product_url,
        source_page=PAGE_URL,
        fetched_at=FETCHED_AT,
    )


# --- price normalization --------------------------------------------------


@pytest.mark.parametrize(
    ("price_text", "expected"),
    [
        ("£51.77", 51.77),
        ("£7.50", 7.50),
        ("£0.00", 0.0),
        ("  £22.60  ", 22.60),
        ("£1234", 1234.0),
    ],
)
def test_turns_a_price_string_into_a_number(price_text: str, expected: float) -> None:
    assert to_price_gbp(price_text) == pytest.approx(expected)


@pytest.mark.parametrize("price_text", ["", "free", "£", "In stock (22 available)"])
def test_rejects_a_price_it_cannot_read(price_text: str) -> None:
    # Anchored rather than a loose search: a permissive pattern would happily
    # return 22.0 for the availability string.
    with pytest.raises(PriceFormatError):
        to_price_gbp(price_text)


# --- relative -> absolute URLs --------------------------------------------


def test_resolves_relative_links_against_the_page_they_were_found_on() -> None:
    book_urls, next_url = parse_page(load("catalogue-tiny.html"), PAGE_URL)

    assert book_urls == [
        "https://books.toscrape.com/catalogue/the-first-book_1/index.html",
        "https://books.toscrape.com/catalogue/the-second-book_2/index.html",
    ]
    assert next_url == "https://books.toscrape.com/catalogue/page-2.html"


def test_collects_only_links_inside_the_product_area() -> None:
    book_urls, _ = parse_page(load("catalogue-tiny.html"), PAGE_URL)

    assert not any("should-not-be-collected" in url for url in book_urls)


# --- a missing description ------------------------------------------------


def test_stores_null_when_a_book_has_no_description() -> None:
    record = record_from("book-no-description.html")

    assert record.description is None
    # The rest of the record is unaffected: a missing optional value is not a
    # broken page.
    assert record.title == "A Book With No Description"
    assert record.price_text == "£19.99"
    assert record.rating_text == "Four"


def test_a_record_without_a_description_still_validates() -> None:
    outcome = validate_records([record_from("book-no-description.html")])

    assert len(outcome.books) == 1
    assert outcome.errors == ()
    assert outcome.books[0].description is None


# --- extra whitespace -----------------------------------------------------


def test_collapses_whitespace_the_template_left_behind() -> None:
    record = record_from("book-messy-whitespace.html")

    assert record.title == "The Whitespace Problem"
    assert record.price_text == "£7.50"
    assert record.availability_text == "In stock (3 available)"
    assert record.description == "A description split across lines."


# --- duplicate URLs -------------------------------------------------------


def test_the_same_book_twice_counts_once() -> None:
    same_url = "https://books.toscrape.com/catalogue/the-same-book_1/index.html"
    records = [
        record_from("book-messy-whitespace.html", product_url=same_url),
        record_from("book-messy-whitespace.html", product_url=same_url),
    ]

    outcome = validate_records(records)

    assert len(outcome.books) == 1
    assert outcome.duplicates_dropped == 1


def test_two_different_books_are_both_kept() -> None:
    records = [
        record_from("book-messy-whitespace.html", product_url="https://books.toscrape.com/catalogue/a_1/index.html"),
        record_from("book-messy-whitespace.html", product_url="https://books.toscrape.com/catalogue/b_2/index.html"),
    ]

    outcome = validate_records(records)

    assert len(outcome.books) == 2
    assert outcome.duplicates_dropped == 0


# --- a malformed page -----------------------------------------------------


def test_a_malformed_page_lands_in_errors_with_a_reason() -> None:
    outcome = validate_records([record_from("book-malformed.html")])

    assert outcome.books == ()
    assert len(outcome.errors) == 1

    failure = outcome.errors[0]
    assert "price" in failure.reason.lower()


def test_a_malformed_page_never_reaches_the_good_records() -> None:
    good = record_from("book-no-description.html", product_url="https://books.toscrape.com/catalogue/good_1/index.html")
    bad = record_from("book-malformed.html", product_url="https://books.toscrape.com/catalogue/bad_2/index.html")

    outcome = validate_records([good, bad, good])

    # One good record survives its bad neighbour, and the duplicate of the
    # good one is still deduplicated rather than counted twice.
    assert len(outcome.books) == 1
    assert len(outcome.errors) == 1
    assert outcome.books[0].product_url.endswith("good_1/index.html")


def test_an_unknown_rating_is_rejected_rather_than_stored() -> None:
    # The malformed fixture also claims a rating of "Eleven". Even once the
    # price is supplied, that must not become a stored value.
    record = record_from("book-malformed.html")
    patched = type(record)(**{**record.as_dict(), "price_text": "£10.00"})

    outcome = validate_records([patched])

    assert outcome.books == ()
    assert "rating_text" in outcome.errors[0].reason
