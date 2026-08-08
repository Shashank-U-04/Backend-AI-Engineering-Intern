"""Validating raw records and writing the two output files.

Nothing reaches books.json without passing the schema, and nothing that fails
it is thrown away - it goes to errors.json with the reason, because a record
that vanished silently is indistinguishable from a record that never existed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from extract import RawRecord
from schema import Book, PriceFormatError, to_price_gbp


@dataclass(frozen=True)
class InvalidRecord:
    """A record that did not meet the schema, and why."""

    product_url: str
    reason: str

    def as_dict(self) -> dict[str, str]:
        return {"product_url": self.product_url, "reason": self.reason}


@dataclass(frozen=True)
class ValidationOutcome:
    books: tuple[Book, ...]
    errors: tuple[InvalidRecord, ...]
    duplicates_dropped: int


def _describe(error: ValidationError) -> str:
    """Flatten pydantic's report into one readable sentence per record."""
    return "; ".join(
        f"{'.'.join(str(p) for p in item['loc']) or 'record'}: {item['msg']}"
        for item in error.errors()
    )


def validate_records(records: list[RawRecord]) -> ValidationOutcome:
    """Normalize, validate and deduplicate, keeping the failures.

    Deduplication is by product_url - the canonical URL - so the same book
    reached by two routes counts once. First one wins, which keeps the
    catalogue's ordering stable across runs.
    """
    books: list[Book] = []
    errors: list[InvalidRecord] = []
    seen: set[str] = set()
    duplicates = 0

    for record in records:
        if record.product_url in seen:
            duplicates += 1
            continue
        seen.add(record.product_url)

        fields = record.as_dict()

        try:
            fields["price_gbp"] = to_price_gbp(record.price_text or "")
        except PriceFormatError as error:
            errors.append(InvalidRecord(record.product_url, f"price_text: {error}"))
            continue

        try:
            books.append(Book(**fields))
        except ValidationError as error:
            errors.append(InvalidRecord(record.product_url, _describe(error)))

    return ValidationOutcome(
        books=tuple(books),
        errors=tuple(errors),
        duplicates_dropped=duplicates,
    )


def write_json(path: Path, payload: object) -> None:
    """Write one JSON file, creating its directory if needed.

    Always a whole-file write, never an append. That is what makes a second run
    produce 60 records rather than 120: the run's result is the file, not
    something added to whatever was there before.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def write_outputs(
    output_dir: Path,
    outcome: ValidationOutcome,
) -> tuple[Path, Path]:
    books_path = output_dir / "books.json"
    errors_path = output_dir / "errors.json"

    write_json(books_path, [book.model_dump() for book in outcome.books])
    write_json(errors_path, [error.as_dict() for error in outcome.errors])

    return books_path, errors_path
