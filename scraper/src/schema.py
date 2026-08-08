"""The shape of a finished record, written down once and enforced everywhere.

A scraped page is untrusted input. It can be missing fields, it can change
shape overnight, and it will do both without telling anyone. The schema is the
single place that decides what "a book we are willing to store" means - so a
record that does not meet it goes to errors.json with the reason instead of
quietly becoming a row that something downstream has to cope with.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# The site's rating vocabulary, confirmed across all 60 pages: One, Two, Three,
# Four, Five and nothing else. Constraining it means a page that starts saying
# something different fails loudly here rather than becoming a string nobody
# looks at until it breaks a sort three months from now.
Rating = Literal["One", "Two", "Three", "Four", "Five"]

# "£51.77" -> 51.77. Anchored so it matches the whole value: a permissive
# search would happily pull "22" out of "In stock (22 available)" if these two
# fields were ever passed in the wrong order.
PRICE_PATTERN = re.compile(r"^[^\d]*(\d+(?:[.,]\d+)?)\s*$")


class PriceFormatError(ValueError):
    """A price string that no amount of parsing will turn into a number."""


def to_price_gbp(price_text: str) -> float:
    """Turn the page's price string into a number a program can sort and compare.

    Raises rather than returning None on failure: a price that cannot be read
    is exactly the kind of thing that must reach errors.json, and a None here
    would instead sail into the schema and fail with a much vaguer message.
    """
    match = PRICE_PATTERN.match(price_text.strip())
    if match is None:
        raise PriceFormatError(f"cannot read a price from {price_text!r}")
    return float(match.group(1).replace(",", "."))


class Book(BaseModel):
    """One validated book.

    The raw string and the clean value live side by side on purpose. Keeping
    price_text next to price_gbp is what makes a suspicious number checkable
    three weeks later without re-fetching the page.
    """

    # Unknown fields are an error rather than something to ignore: if the
    # extractor starts producing a key this model has not heard of, that is a
    # change worth failing on.
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    product_url: str
    price_text: str = Field(min_length=1)
    price_gbp: float = Field(ge=0)
    availability_text: str = Field(min_length=1)
    rating_text: Rating
    # The only optional field. Some books genuinely have no description, and
    # that is a fact about the book rather than a failure to collect it.
    description: str | None = None
    source_page: str
    fetched_at: str

    @field_validator("product_url", "source_page")
    @classmethod
    def must_be_absolute_https(cls, value: str) -> str:
        """Reject anything that is not a fully-qualified https URL.

        product_url is the record's canonical identity - the one address that
        decides whether two records are the same book. A relative URL cannot
        serve as an identity, because what it points at depends on where it was
        found.
        """
        if not value.startswith("https://"):
            raise ValueError(f"expected an absolute https URL, got {value!r}")
        return value

    @field_validator("fetched_at")
    @classmethod
    def must_be_utc_timestamp(cls, value: str) -> str:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
            raise ValueError(f"expected an ISO 8601 UTC timestamp, got {value!r}")
        return value
