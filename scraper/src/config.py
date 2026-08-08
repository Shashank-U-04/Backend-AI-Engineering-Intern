"""The rules this scraper operates under, written down in one place.

Every politeness guarantee the README makes is a constant here rather than a
literal buried in a call site, so the two cannot quietly drift apart.
"""

from pathlib import Path

# --- Where we are pointed -------------------------------------------------

BASE_URL = "https://books.toscrape.com/"

# The catalogue's first page. Every later page is discovered by following the
# site's own "next" link rather than by generating page-2, page-3 ourselves:
# the site is the authority on what its pages are, and hardcoding sixty book
# URLs would be a guess that breaks the day the catalogue is reordered.
START_URL = "https://books.toscrape.com/catalogue/page-1.html"

# Three pages, and then stop. This is a scope limit, not a technical one - the
# site has 1000 books across 50 pages, and taking all of them would be both
# outside the assignment and a much larger imposition on someone else's server.
CATALOGUE_PAGE_LIMIT = 3

# --- How we behave while we are there -------------------------------------

# An honest user-agent naming the software and linking to its source. A site
# owner reading their logs can see exactly who this was and how to reach them.
# Anonymous or browser-impersonating user-agents are how a scraper becomes
# something the site has to defend itself against.
USER_AGENT = (
    "FlyRankInternship-A5/1.0 "
    "(+https://github.com/Shashank-U-04/Backend-AI-Engineering-Intern)"
)

# A request that hangs forever is a bug that looks like a slow network. Ten
# seconds is long enough for a slow response and short enough that a stuck
# request fails visibly instead of silently holding the run open.
REQUEST_TIMEOUT_SECONDS = 10

# The floor between two real requests to the site. Cached reads never touch
# the network, so they are not delayed - the delay exists to protect the
# server, and a request that was never sent needs no protection.
DELAY_BETWEEN_REQUESTS_SECONDS = 0.5

# --- Where things land ----------------------------------------------------

# Anchored to this file rather than to the working directory, so the scraper
# writes to the same place whether it is run from the repo root or from here.
PROJECT_DIR = Path(__file__).resolve().parent.parent

CACHE_DIR = PROJECT_DIR / "cache"
OUTPUT_DIR = PROJECT_DIR / "output"
