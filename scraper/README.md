# The polite scraper

Downloads three catalogue pages from a practice sandbox, visits all 60 book
pages, and turns messy HTML into clean, schema-checked JSON — politely, without
crashing on a broken page, and with an honest report at the end of every run.

**FlyRank Internship · Backend AI Engineering · Assignment A5**
Python lane: **Requests · Beautiful Soup · Pydantic**.

This folder is self-contained. It shares no code with the task API in the repo
root — that is a web service, this is a data collector — so it has its own
`requirements.txt` and runs on its own.

---

## Quick start

You need **Python 3.10+**. From this folder:

```bash
pip install -r requirements.txt && python src/main.py
```

That is the one documented command. It writes three files to `output/`:

| File | What it holds |
|---|---|
| `books.json` | The 60 validated records |
| `errors.json` | Records that failed the schema, each with its reason |
| `run-report.json` | The honest numbers for the run |

The first run asks the site 63 times and takes about 70 seconds, most of which
is the deliberate half-second wait between requests. Every run after that reads
`cache/` and finishes in under a second. Delete `cache/` to force real fetches
again.

```console
$ python src/main.py
FETCH      200   50,469 bytes  https://books.toscrape.com/catalogue/page-1.html  -> cache/catalogue-page-1.html
FETCH      200   50,877 bytes  https://books.toscrape.com/catalogue/page-2.html  -> cache/catalogue-page-2.html
FETCH      200   51,374 bytes  https://books.toscrape.com/catalogue/page-3.html  -> cache/catalogue-page-3.html

catalogue_pages=3
discovered=60
unique_urls=60

detail_pages=60
valid=60  invalid=0  failed_pages=0
```

Run the tests — they use saved fixtures and never touch the network:

```bash
pip install -r requirements-dev.txt && pytest
```

---

## Target classification

Written before any collecting code, because the first question is not *how* but
*may I*.

| | |
|---|---|
| **Site** | [books.toscrape.com](https://books.toscrape.com) |
| **What it is** | A practice sandbox, built to be scraped |
| **Scope** | The **first 3 catalogue pages only** — 60 of the site's 1000 books |
| **Data collected** | Title, product URL, price, availability, rating, description, and the source page and fetch time of every record |
| **robots.txt** | **HTTP 404 — no robots file found** |

**Why this site is appropriate.** toscrape.com describes Books to Scrape in its
own words as a *"Scraping Sandbox"* and *"a fictional bookstore that desperately
wants to be scraped… a safe place for beginners learning web scraping and for
developers validating their scraping technologies."* The site exists for this
purpose, the data is invented rather than personal or commercial, and three
pages is a trivial load — 63 requests, once, spaced half a second apart.

**On the missing robots.txt.** `https://books.toscrape.com/robots.txt` returns
`404 Not Found`. That is recorded here as what it is: a missing file, not a
grant of permission. Nothing was inferred from its absence — the permission for
this project comes from the sandbox statement above, and the scope stays
deliberately small regardless.

> **I will not reuse this code on another site without checking its rules and
> terms first.**

### Ethics

Use an official API when one exists — it is cheaper for both sides and it does
not break when the HTML changes. Never bypass a login, a paywall, or a block: a
site saying no is an answer, not an obstacle. Collect only what is needed for
the task and no more, and keep the receipt — every record here stores where it
came from and when — so any value can be traced back to its source.

---

## The politeness rules

Every rule below is a constant in [`src/config.py`](src/config.py), in one
place, so the pipeline cannot drift away from what this README claims.

| Rule | Value | Why |
|---|---|---|
| **Identify** | `FlyRankInternship-A5/1.0 (+repo link)` | A site owner reading their logs can see who this was and how to reach them |
| **Timeout** | 10 s | A request that hangs forever is a bug disguised as a slow network |
| **Delay** | ≥ 500 ms between *real* requests | Cached reads never touch the network, so they are not delayed |
| **Status check** | Only `200` is HTML | A 404 page is still a page; a parser finds no books in it and reports zero rather than a problem |
| **Retry** | Once, and only for timeouts and `5xx` | Never a `404` (asking again will not create it) or a `403` (the site said no) |
| **Cache** | `cache/`, gitignored | The site is asked once; the next fifty runs read the saved copy |
| **Scope** | 3 catalogue pages | The site has 1000 books. We take 60 |

---

## The record schema

Nine fields, defined once in [`src/schema.py`](src/schema.py) with Pydantic and
enforced on every record before it is allowed into `books.json`.

| Field | Type | Notes |
|---|---|---|
| `title` | string, non-empty | |
| `product_url` | absolute `https://` URL | The **canonical identity** — two records with this value equal are one book |
| `price_text` | string | The original, kept |
| `price_gbp` | number ≥ 0 | The clean value, parsed from `price_text` |
| `availability_text` | string, non-empty | |
| `rating_text` | `One`\|`Two`\|`Three`\|`Four`\|`Five` | Constrained to the site's whole vocabulary |
| `description` | string **or null** | The only optional field |
| `source_page` | absolute `https://` URL | Provenance: which catalogue page this came from |
| `fetched_at` | ISO 8601 UTC | Provenance: when the page was really retrieved |

```json
{
  "title": "A Light in the Attic",
  "product_url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
  "price_text": "£51.77",
  "price_gbp": 51.77,
  "availability_text": "In stock (22 available)",
  "rating_text": "Three",
  "description": "It's hard to imagine a world without A Light in the Attic. …",
  "source_page": "https://books.toscrape.com/catalogue/page-1.html",
  "fetched_at": "2026-08-08T08:48:56Z"
}
```

The raw string and the clean value live side by side on purpose: keeping
`price_text` next to `price_gbp` is what makes a suspicious number checkable
three weeks later without re-fetching the page.

A record that fails the schema never reaches `books.json`. It goes to
`errors.json` with its reason, because a record that vanished silently is
indistinguishable from a record that never existed.

---

## One real run

`output/run-report.json`, from a run with an empty cache:

```json
{
  "started_at": "2026-08-08T08:48:53Z",
  "finished_at": "2026-08-08T08:50:05Z",
  "duration_seconds": 71.515,
  "catalogue_pages": 3,
  "book_urls_discovered": 60,
  "unique_book_urls": 60,
  "detail_pages_read": 60,
  "pages_fetched": 63,
  "cache_hits": 0,
  "retries": 0,
  "valid_records": 60,
  "invalid_records": 0,
  "duplicates_dropped": 0,
  "failed_pages": 0,
  "failures": []
}
```

Seventy seconds for 63 pages is almost entirely the politeness: 62 waits of half
a second is 31 seconds of deliberate idling, and the rest is the network. A
scraper that reports nothing can fail silently for weeks — the file is still
there, it still parses, and nobody notices it stopped growing.

### Proving one bad page cannot take the run down

```bash
python src/main.py --break-one-url
```

That injects one URL that does not exist. Failure is tested on our own side, by
asking the site for something it will honestly answer `404` to — never by
hammering it.

```console
SKIPPED    https://books.toscrape.com/catalogue/this-book-does-not-exist_0/index.html: HTTP 404
detail_pages=60
valid=60  invalid=0  failed_pages=1
```

The run finishes, all 60 good records survive, and the report names the page
that failed. `retries` stays at `0` — a 404 is an answer, not an accident.

---

## Why this needed no browser

**The data is already in the HTML the server sends, so a browser would only add
cost.** toscrape.com says so itself in its own summary table for Books to
Scrape — *Requires JavaScript: ✗* — and `curl` confirms it: every title, price,
rating and description this scraper stores is present in the raw response. A
headless browser would boot a rendering engine, execute scripts and wait for a
paint, to arrive at markup that was already sitting in a 50 KB response.

---

## An honest limitation

**The selectors are tied to this site's current HTML, and nothing here would
notice if the page changed shape in a way that still parses.** If
`div.product_main` were renamed tomorrow, every field would come back `None`,
every record would fail the schema, and the run would end with 60 entries in
`errors.json` — loud, which is the good case. But if the site added a second
`p.price_color` inside the product area for a sale price, this scraper would
silently take the first one and be confidently wrong. The schema checks that a
price is *a number*; it cannot check that it is *the right number*.

A second, smaller one: the description de-duplication relies on the `...more`
marker, which is a fact about this site's template rather than a standard. If
that marker disappeared while the doubling stayed, descriptions would quietly go
back to being stored twice.

A third, found by cloning this repo into a deep directory and running it:
Windows caps a full path at 260 characters unless long paths are enabled, and
some of this site's slugs are 74 characters long. Cache filenames are therefore
capped at 80 characters with a digest replacing what is trimmed, and a cache
write that fails anyway warns and lets the run continue — the page has already
arrived and is in memory, so an unwritable cache costs speed on the next run,
not correctness on this one.

### The site's messy HTML, and what was done about it

Two traps, both found by looking at real output rather than by reading docs.

**The encoding.** The site sends `Content-Type: text/html` with **no charset**,
so the HTTP fallback applies and `requests` guesses ISO-8859-1. The bytes are
actually UTF-8, which turns every `£51.77` into `Â£51.77` — a corrupt price that
would pass extraction as a perfectly ordinary string and only surface as a
broken number at validation. The cache therefore stores the server's **raw
bytes** and decoding is explicit. That also makes each cached file
byte-identical to what the server sent, which is what makes it usable as
evidence.

**The doubled description.** The site renders "read more" without JavaScript by
putting both halves in one paragraph: a preview truncated mid-word at ~375
characters, then a space, then the whole description again, then `...more`.
Taken at face value, every description is stored twice. Measured across all 60
pages: 59 carry the doubled form, and the single exception has a 256-character
description — short enough that the site never truncated it, so it has neither a
preview nor the marker. Pages without the marker are returned untouched.
Removing the preview is not inventing text: the surviving copy is the one the
page itself shows, byte for byte.

---

## How it is built

```
src/
  config.py    the rules as constants - one place, so README and code cannot drift
  fetch.py     PoliteFetcher: user-agent, timeout, status check, delay, cache, one retry
  crawl.py     follows the catalogue's own "next" link; resolves relative hrefs
  extract.py   reads a detail page into the eight raw fields
  schema.py    the Pydantic model every record must satisfy
  store.py     validates, deduplicates, writes books.json and errors.json
  report.py    the counters, written out as run-report.json
  main.py      the pipeline, and the per-page error isolation
tests/
  fixtures/    four saved HTML pages - no test touches the network
  test_parsing.py
cache/         raw HTML, gitignored: regenerable, and large
output/        books.json, errors.json, run-report.json - committed as evidence
```

Three decisions worth defending:

1. **The catalogue is asked what its pages are, not told.** Page 1 links to page
   2, page 2 to page 3. Generating `page-2.html` ourselves would work today and
   would be a guess — it assumes the pagination scheme, the page size, and that
   every page in between exists.

2. **Relative hrefs are resolved with `urljoin`, never string concatenation.**
   Gluing strings together is how a scraper ends up requesting
   `…/catalogue/catalogue/…` the first time a path shape changes.

3. **Extraction reports what is there; the schema decides whether it is
   acceptable.** A missing value comes back as `None` rather than a guess or an
   empty string. That split is what keeps the `errors.json` path meaningful
   instead of silently repaired.

`fetched_at` on a cached page is the cache file's mtime, not `now()`. "Now"
would be the moment this program read a file off its own disk — a timestamp
claiming the data is fresh when it may be a week old.

---

## Tests

```bash
pip install -r requirements-dev.txt && pytest
```

19 tests, entirely against four saved fixtures in `tests/fixtures/`: a book with
no description, one wrapped in template whitespace, one whose template broke,
and a two-book catalogue page with relative hrefs. They cover price
normalization, relative-to-absolute resolution, the missing description, the
duplicate URL, the malformed page, and a rating the site has never used.

Not one touches the network — which is the point of a fixture: the parser can be
exercised a thousand times, on shapes the live site does not currently serve,
without asking books.toscrape.com for anything.

---

## Status

Built one stage at a time, each ending in a checkpoint that proves it works.

- [x] **Stage 0** — classify the target
- [x] **Stage 1** — fetch once, cache once
- [x] **Stage 2** — discover three catalogue pages
- [x] **Stage 3** — extract the raw records
- [x] **Stage 4** — normalize, validate, store
- [x] **Stage 5** — survive failures, report the run
- [x] **Stage 6** — publish the evidence
- [ ] *Bonus* — the AI rematch
