"""Polite fetching, with a cache that means the site is asked once.

Four rules, applied to every request without exception: say who you are, give
up after a timeout, check the status code before treating the body as HTML,
and wait your turn between real requests.

The cache is what makes the politeness affordable. This script will be run
fifty times while the later stages are written; the site should feel it once.
"""

from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

# books.toscrape.com sends "Content-Type: text/html" with no charset, and the
# HTTP spec's fallback for that is ISO-8859-1 - which is what requests will
# guess. The bytes are actually UTF-8, so accepting the guess turns every
# "£51.77" into "Â£51.77" and quietly poisons the price field three stages
# later. Decoding is therefore explicit rather than inferred.
SITE_ENCODING = "utf-8"

# Long enough to stay readable, short enough to leave room for the directory
# it sits in. Windows caps a full path at 260 characters unless long paths are
# switched on, and some of this site's slugs are 74 characters before the
# "catalogue-" prefix - so a generous cap here is spent entirely on a filename
# nobody reads to the end anyway.
MAX_CACHE_FILENAME_LENGTH = 80

_UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._-]")

# One retry, and only for failures where trying again could plausibly work: a
# timeout, a dropped connection, or a 5xx saying the server broke on its side.
#
# A 404 is never retried - the page does not exist, and asking again will not
# create it. Neither is a 403 - the site said no, and asking again is how a
# polite robot turns into a pest. Both are answers, not accidents.
MAX_ATTEMPTS = 2
RETRY_WAIT_SECONDS = 1.0


class FetchError(Exception):
    """A page could not be retrieved.

    Carries the status code when there was one, because Stage 5 has to tell a
    404 (asking again will not create the page) apart from a 503 (asking again
    might work).
    """

    def __init__(self, url: str, reason: str, status_code: int | None = None) -> None:
        super().__init__(f"{url}: {reason}")
        self.url = url
        self.reason = reason
        self.status_code = status_code

    @property
    def is_retryable(self) -> bool:
        """Whether asking again could plausibly produce a different answer."""
        if self.status_code is None:
            # No status means the request never completed - a timeout or a
            # dropped connection. Those are exactly the transient kind.
            return True
        return 500 <= self.status_code < 600


@dataclass(frozen=True)
class FetchResult:
    """One page, and the receipt for how it got here."""

    url: str
    content: bytes
    from_cache: bool
    cache_path: Path
    fetched_at: datetime
    status_code: int | None = None

    @property
    def size_bytes(self) -> int:
        return len(self.content)

    @property
    def html(self) -> str:
        return self.content.decode(SITE_ENCODING)


def cache_filename_for(url: str) -> str:
    """Turn a URL into a stable, readable, filesystem-safe filename.

    The name is derived from the URL path, so the same URL always maps to the
    same file and a human can tell what is in the cache by listing it:

        .../catalogue/page-1.html            -> catalogue-page-1.html
        .../catalogue/a-light-..._1000/index.html
                                             -> catalogue-a-light-..._1000-index.html
    """
    path = urlparse(url).path.strip("/")
    name = path.replace("/", "-") or "index"
    name = _UNSAFE_FILENAME_CHARS.sub("_", name)

    if not name.endswith(".html"):
        name = f"{name}.html"

    if len(name) > MAX_CACHE_FILENAME_LENGTH:
        # Truncating alone could map two different books to one file, so the
        # part that is thrown away is replaced by a digest of the whole URL.
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:8]
        keep = MAX_CACHE_FILENAME_LENGTH - len(digest) - len("-.html")
        name = f"{name[:keep]}-{digest}.html"

    return name


class PoliteFetcher:
    """Fetches pages, caches them, and never hurries the server.

    Counts what it did, because Stage 5's run report has to answer "how much
    of that run actually touched the site?" and a number nobody kept is a
    number nobody can report.
    """

    def __init__(
        self,
        *,
        cache_dir: Path,
        user_agent: str,
        timeout_seconds: float,
        delay_seconds: float,
        session: requests.Session | None = None,
    ) -> None:
        self._cache_dir = Path(cache_dir)
        self._timeout_seconds = timeout_seconds
        self._delay_seconds = delay_seconds
        self._session = session or requests.Session()
        self._session.headers["User-Agent"] = user_agent
        self._last_request_at: float | None = None

        self.fetch_count = 0
        self.cache_hit_count = 0
        self.retry_count = 0
        self.cache_write_failures = 0

    def fetch(self, url: str) -> FetchResult:
        """Return the page at `url`, from the cache if it is already there."""
        cache_path = self._cache_dir / cache_filename_for(url)

        if cache_path.exists():
            self.cache_hit_count += 1
            return FetchResult(
                url=url,
                content=cache_path.read_bytes(),
                from_cache=True,
                cache_path=cache_path,
                # When the page really came from the site, which is what
                # provenance is asking. "Now" would be the time this program
                # read a file off its own disk - a timestamp that says the
                # data is fresh when it may be a week old.
                fetched_at=datetime.fromtimestamp(
                    cache_path.stat().st_mtime, tz=timezone.utc
                ),
            )

        response = self._request_with_one_retry(url)

        self.fetch_count += 1
        self._try_to_cache(cache_path, response.content)

        return FetchResult(
            url=url,
            content=response.content,
            from_cache=False,
            cache_path=cache_path,
            fetched_at=datetime.now(timezone.utc),
            status_code=response.status_code,
        )

    def _try_to_cache(self, cache_path: Path, content: bytes) -> None:
        """Save the page, but never fail the run because saving failed.

        The cache is an optimisation: the page has already arrived and is in
        memory, so a filesystem that will not accept it costs speed and
        politeness on the next run, not correctness on this one. Chiefly this
        catches Windows' 260-character path limit when the repo is cloned
        somewhere deep.

        It warns rather than passing silently, because a cache that quietly
        stopped working looks exactly like a scraper that is simply slow.
        """
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            cache_path.write_bytes(content)
        except OSError as error:
            self.cache_write_failures += 1
            if self.cache_write_failures == 1:
                print(f"WARNING    could not write to the cache: {error}")
                print("           the run continues, but every page will be "
                      "re-fetched next time")

    def _request_with_one_retry(self, url: str) -> requests.Response:
        """Ask for the page, once more if the first failure looked transient."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = self._request(url)
                # The status check comes before anything else touches the
                # body. A 404 page is still a page - it has HTML in it, and a
                # parser will find no books in it and report zero rather than
                # a problem.
                if response.status_code == 200:
                    return response
                error = FetchError(
                    url,
                    f"HTTP {response.status_code}",
                    status_code=response.status_code,
                )
            except FetchError as transport_error:
                error = transport_error

            if attempt < MAX_ATTEMPTS and error.is_retryable:
                self.retry_count += 1
                time.sleep(RETRY_WAIT_SECONDS)
                continue
            raise error

        raise AssertionError("unreachable")  # pragma: no cover

    def _request(self, url: str) -> requests.Response:
        self._wait_turn()
        try:
            return self._session.get(url, timeout=self._timeout_seconds)
        except requests.Timeout as exc:
            raise FetchError(url, f"timed out after {self._timeout_seconds}s") from exc
        except requests.RequestException as exc:
            raise FetchError(url, f"request failed: {exc}") from exc
        finally:
            # Recorded even when the request failed: the server was still
            # asked, so the next one still has to wait its turn.
            self._last_request_at = time.monotonic()

    def _wait_turn(self) -> None:
        """Sleep until at least `delay_seconds` has passed since the last request."""
        if self._last_request_at is None:
            return
        remaining = self._delay_seconds - (time.monotonic() - self._last_request_at)
        if remaining > 0:
            time.sleep(remaining)
