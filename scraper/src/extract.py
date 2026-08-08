"""Reading a book's detail page into a raw record.

Two rules govern everything here.

**Aim at the product area, not the document.** Every field except the
description is read from inside `div.product_main`. "The first thing that looks
like a price" works today and betrays you the day the page grows a second one -
a related-products strip, a sale banner, a recently-viewed rail.

**Report what is there, never what ought to be.** A missing value comes back as
None rather than as a guess or an empty string. Whether None is acceptable is
the schema's decision in Stage 4, not this module's - which is what keeps the
"bad records go to errors.json with a reason" path meaningful instead of
silently repaired.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime

from bs4 import BeautifulSoup, Tag

PRODUCT_AREA_SELECTOR = "div.product_main"
TITLE_SELECTOR = "h1"
PRICE_SELECTOR = "p.price_color"
AVAILABILITY_SELECTOR = "p.availability"
RATING_SELECTOR = "p.star-rating"

# The description sits outside the product area: an empty <div id=
# "product_description"> acting as an anchor, with the actual prose in the <p>
# immediately after it. Books without a description have no anchor at all.
DESCRIPTION_ANCHOR_SELECTOR = "#product_description"

# The rating is encoded in the class attribute - class="star-rating Three" -
# rather than in any text on the page.
RATING_CLASS = "star-rating"

# This site renders "read more" without JavaScript by putting BOTH halves in
# the same paragraph: a preview truncated mid-word at ~375 characters, then a
# space, then the whole description again, then the words "...more". Taking the
# paragraph at face value therefore stores every description twice.
#
# Measured across all 60 pages: 59 carry the doubled form, and the single
# exception has a 256-character description - short enough that the site never
# truncated it, so it has no preview and no "...more" marker. The marker is a
# reliable signal for which shape a page is in.
#
# Removing the preview is not inventing text: the surviving copy is the one the
# page itself shows, byte for byte. The raw HTML stays in cache/ either way, so
# the claim is checkable rather than trusted.
TRUNCATED_SUFFIX = "...more"

# Long enough not to match by accident, short enough to survive the mid-word
# truncation point.
PREVIEW_PROBE_LENGTH = 40

_WHITESPACE = re.compile(r"\s+")

TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True)
class RawRecord:
    """A book exactly as the page described it, plus the receipt.

    Every value here is still a string, because that is what the page had.
    Turning "£51.77" into a number is Stage 4's job, and doing it here would
    throw away the original before anyone could check it.
    """

    title: str | None
    product_url: str
    price_text: str | None
    availability_text: str | None
    rating_text: str | None
    description: str | None
    source_page: str
    fetched_at: str

    def as_dict(self) -> dict[str, str | None]:
        return asdict(self)


def _clean(text: str | None) -> str | None:
    """Collapse runs of whitespace; return None rather than an empty string."""
    if text is None:
        return None
    collapsed = _WHITESPACE.sub(" ", text).strip()
    return collapsed or None


def _text_in(area: Tag | None, selector: str) -> str | None:
    if area is None:
        return None
    node = area.select_one(selector)
    return _clean(node.get_text(" ")) if node else None


def _rating_in(area: Tag | None) -> str | None:
    """Pull "Three" out of class="star-rating Three"."""
    if area is None:
        return None
    node = area.select_one(RATING_SELECTOR)
    if node is None:
        return None
    words = [word for word in node.get("class", []) if word != RATING_CLASS]
    return words[0] if words else None


def _drop_preview(text: str) -> str:
    """Remove the truncated preview the site prepends to a long description.

    Returns the text unchanged when the page is not in the doubled form, so a
    short description that was never truncated survives untouched.
    """
    if not text.endswith(TRUNCATED_SUFFIX):
        return text

    body = text[: -len(TRUNCATED_SUFFIX)].rstrip()
    probe = body[:PREVIEW_PROBE_LENGTH]
    if not probe:
        return body

    second_copy = body.find(probe, 1)
    if second_copy == -1:
        # The marker was there but the opening does not repeat, so the shape
        # is not what was measured. Return what the page said rather than
        # guessing at a split point.
        return body

    return body[second_copy:].strip()


def _description_in(soup: BeautifulSoup) -> str | None:
    """The paragraph after the description anchor, or None if there is none.

    Some books simply have no description. That is a fact about the book, and
    inventing text to fill the gap would be inventing data.
    """
    anchor = soup.select_one(DESCRIPTION_ANCHOR_SELECTOR)
    if anchor is None:
        return None
    paragraph = anchor.find_next_sibling("p")
    if paragraph is None:
        return None
    return _clean(_drop_preview(_clean(paragraph.get_text(" ")) or ""))


def format_timestamp(moment: datetime) -> str:
    return moment.strftime(TIMESTAMP_FORMAT)


def extract_raw_record(
    html: str,
    product_url: str,
    source_page: str,
    fetched_at: datetime,
) -> RawRecord:
    """Read one book detail page into the eight raw fields."""
    soup = BeautifulSoup(html, "lxml")
    area = soup.select_one(PRODUCT_AREA_SELECTOR)

    return RawRecord(
        title=_text_in(area, TITLE_SELECTOR),
        product_url=product_url,
        price_text=_text_in(area, PRICE_SELECTOR),
        availability_text=_text_in(area, AVAILABILITY_SELECTOR),
        rating_text=_rating_in(area),
        description=_description_in(soup),
        source_page=source_page,
        fetched_at=format_timestamp(fetched_at),
    )
