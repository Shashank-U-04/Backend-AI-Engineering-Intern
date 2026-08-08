# The polite scraper

A small scraping pipeline that turns three pages of messy HTML into clean,
schema-checked JSON — without ever being rude to the server.

**FlyRank Internship · Backend AI Engineering · Assignment A5**
Python lane: Requests · Beautiful Soup · Pydantic.

This folder is self-contained. It shares no code with the task API in the repo
root — that is a web service, this is a data collector — so it has its own
`requirements.txt` and can be run on its own.

---

## Target classification

Written before any collecting code, because the first question is not *how*
but *may I*.

| | |
|---|---|
| **Site** | [books.toscrape.com](https://books.toscrape.com) |
| **What it is** | A practice sandbox, built to be scraped |
| **Scope** | The **first 3 catalogue pages only** — 60 books |
| **Data collected** | Title, product URL, price, availability, rating, description, and the source page and fetch time of each record |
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

Every rule below is a constant in [`src/config.py`](src/config.py), in one place,
so the pipeline cannot drift away from what this README claims.

| Rule | Value | Why |
|---|---|---|
| **Identify** | `FlyRankInternship-A5/1.0 (+repo link)` | A site owner reading their logs can see who this was and how to reach them |
| **Timeout** | 10 s | A request that hangs forever is a bug disguised as a slow network |
| **Delay** | ≥ 500 ms between *real* requests | Cached reads never touch the network, so they are not delayed |
| **Status check** | Only `200` is HTML | Anything else is a failed fetch, not a page to parse |
| **Cache** | `cache/`, gitignored | The site is asked once; the next fifty runs read the saved copy |
| **Scope** | 3 catalogue pages | The site has 1000 books. We take 60 |

---

## Quick start

You need **Python 3.10+**. From this folder:

```bash
pip install -r requirements.txt
python src/main.py
```

Run it twice. The first run asks the site; the second does not:

```console
$ python src/main.py
FETCH      200   50,469 bytes  https://books.toscrape.com/catalogue/page-1.html  -> cache/catalogue-page-1.html
fetched: 1   cache hits: 0

$ python src/main.py
CACHE HIT     -   50,469 bytes  https://books.toscrape.com/catalogue/page-1.html  <- cache/catalogue-page-1.html
fetched: 0   cache hits: 1
```

Delete `cache/` to force a real fetch again. Extraction, validation and the run
report arrive in the stages that follow.

### One trap worth naming

The site sends `Content-Type: text/html` with **no charset**, so the HTTP
fallback applies and `requests` guesses ISO-8859-1. The bytes are actually
UTF-8, which means `response.text` turns every `£51.77` into `Â£51.77` — a
corrupt price that would sail through Stage 3 as a perfectly ordinary-looking
string and only surface as a broken number in Stage 4.

So the cache stores the server's **raw bytes**, and decoding is explicit rather
than inferred. Storing bytes also means the cached file is byte-identical to
what the server sent, which is what makes it usable as evidence.

---

## Status

Built one stage at a time, each ending in a checkpoint that proves it works.

- [x] **Stage 0** — classify the target
- [x] **Stage 1** — fetch once, cache once
- [x] **Stage 2** — discover three catalogue pages
- [ ] **Stage 3** — extract the raw records
- [ ] **Stage 4** — normalize, validate, store
- [ ] **Stage 5** — survive failures, report the run
- [ ] **Stage 6** — publish the evidence
