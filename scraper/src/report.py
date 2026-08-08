"""The honest numbers at the end of every run.

A scraper that reports nothing can fail silently for weeks: the file is still
there, it still parses, and nobody notices it stopped growing. The report is
how that gets noticed - which is why it records what went wrong as well as what
went right, and why it is written even when pages failed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from extract import format_timestamp


@dataclass(frozen=True)
class PageFailure:
    """One page that could not be collected, and why."""

    url: str
    reason: str
    status_code: int | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "url": self.url,
            "reason": self.reason,
            "status_code": self.status_code,
        }


@dataclass
class RunReport:
    """Counters gathered as the run happens, written out at the end."""

    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    catalogue_pages: int = 0
    book_urls_discovered: int = 0
    unique_book_urls: int = 0
    detail_pages_read: int = 0

    pages_fetched: int = 0
    cache_hits: int = 0
    retries: int = 0

    valid_records: int = 0
    invalid_records: int = 0
    duplicates_dropped: int = 0

    failures: list[PageFailure] = field(default_factory=list)

    def record_failure(self, failure: PageFailure) -> None:
        self.failures.append(failure)

    @property
    def failed_pages(self) -> int:
        return len(self.failures)

    def as_dict(self, finished_at: datetime | None = None) -> dict[str, object]:
        finished = finished_at or datetime.now(timezone.utc)
        return {
            "started_at": format_timestamp(self.started_at),
            "finished_at": format_timestamp(finished),
            "duration_seconds": round(
                (finished - self.started_at).total_seconds(), 3
            ),
            "catalogue_pages": self.catalogue_pages,
            "book_urls_discovered": self.book_urls_discovered,
            "unique_book_urls": self.unique_book_urls,
            "detail_pages_read": self.detail_pages_read,
            "pages_fetched": self.pages_fetched,
            "cache_hits": self.cache_hits,
            "retries": self.retries,
            "valid_records": self.valid_records,
            "invalid_records": self.invalid_records,
            "duplicates_dropped": self.duplicates_dropped,
            "failed_pages": self.failed_pages,
            "failures": [failure.as_dict() for failure in self.failures],
        }
