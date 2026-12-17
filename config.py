"""Paths and settings for the AI-readiness pipeline. Every script imports this file.

Local settings are read from environment variables. They can be written in a file
named .env in the project folder, one KEY=value per line (like .Renviron in R).
The .env file is never committed (see .gitignore).

    AIRWP_BULK_DIR    folder of the Bulk Data Service copy (holds datasets-minimal.json)
    AIRWP_TRACE_DIR   output folder of the traceability pipeline for the same copy
    AIRWP_OUTPUT_DIR  folder where the outputs of this run are written
    AIRWP_CACHE_DIR   folder where Part B stores the retrieved files (never committed)
    AIRWP_CONTACT_EMAIL  contact address sent by the crawler (Part B)
"""

import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_env_file(path: Path) -> None:
    """Load KEY=value lines from a local .env file. Variables already set are kept."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


read_env_file(HERE / ".env")

# =============================================================================
# Paths (defaults: the bulk copy inside the project folder, the traceability
# pipeline in a folder next to it)
# =============================================================================
BULK_DIR = Path(os.environ.get("AIRWP_BULK_DIR", HERE / "iati-data"))
TRACE_DIR = Path(
    os.environ.get(
        "AIRWP_TRACE_DIR", HERE.parent / "iati-network-traceability" / "outputs" / "bulk_2026-10-30"
    )
)
REFERENCE_DIR = HERE / "reference"


def index_date(bulk_dir: Path = BULK_DIR) -> str:
    """Date (YYYY-MM-DD) on which the bulk copy's index was created."""
    with open(bulk_dir / "datasets-minimal.json") as fh:
        return json.load(fh)["index_created"][:10]


def code_version() -> str:
    """Git commit of the code that made a run, with "+edits" if tracked files were changed since."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True).stdout.strip()
    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    return commit + ("+edits" if git("status", "--porcelain", "--untracked-files=no") else "")


def output_dir(part: str) -> Path:
    """outputs/bulk_<index date>/<part>/, for part "part_a" or "part_b"."""
    base = os.environ.get("AIRWP_OUTPUT_DIR") or HERE / "outputs" / f"bulk_{index_date()}"
    return Path(base) / part


def cache_dir() -> Path:
    """cache/bulk_<index date>/: the files retrieved in Part B. Never committed or shared."""
    return Path(os.environ.get("AIRWP_CACHE_DIR") or HERE / "cache" / f"bulk_{index_date()}")


# =============================================================================
# Part A settings (decisions in METHODS.md)
# =============================================================================
SPENDING_YEAR = 2025
SPENDING_TYPES = {"3", "4"}  # disbursement, expenditure
# Activities left out of the 2025 spending measure because their values are clearly
# wrong. MZ-MOJ-100717344-PAJMoz (imdmozambique, a national NGO) reports single
# expenditures of up to EUR 9.3 billion, EUR 74.7 billion in 2025, 22% of all 2025
# spending. Its links stay in every other measure. Decided 7 December 2026.
SPENDING_EXCLUDE = {"MZ-MOJ-100717344-PAJMoz"}
EARLIEST_PLAUSIBLE_DATE = "1990-01-01"  # latest plausible date = index date
RECENT_MONTHS = 24  # "recent" = dated within this many months before the index date
ACTIVE_STATUS = {"2"}  # IATI ActivityStatus: implementation
REUSE_THRESHOLD = 10  # a URL used by more than this many activities is "widely reused"
SMALL_BASE = 30  # shares with a smaller denominator are flagged small_base

# Dataset licence_id values that state no license.
NO_LICENSE = {"", "notspecified"}

# IATI organization types (OrganisationType codelist), as in the traceability pipeline.
ORG_TYPE = {
    "10": "Government",
    "11": "Local government",
    "15": "Other public sector",
    "21": "International NGO",
    "22": "National NGO",
    "23": "Regional NGO",
    "24": "Partner country based NGO",
    "30": "Public private partnership",
    "40": "Multilateral",
    "60": "Foundation",
    "70": "Private sector",
    "71": "Private sector (provider country)",
    "72": "Private sector (recipient country)",
    "73": "Private sector (third country)",
    "80": "Academic, training and research",
    "90": "Other",
}


# =============================================================================
# Part B settings: retrieval (decisions in METHODS.md and
# part_b_document_review/RESPONSIBLE_RETRIEVAL.md)
# =============================================================================
# The contact address sent with every request. It is read from the environment
# (or the local .env file), so that anyone who reuses this code sends their own
# address, never this project's by mistake. The crawler stops if it is not set.
CONTACT_EMAIL = os.environ.get("AIRWP_CONTACT_EMAIL", "")
CRAWLER_NAME = "iati-ai-readiness"  # the name to use in robots.txt rules
CRAWLER_VERSION = "0.6"  # 0.1 for the pilot; 0.2 after the pilot fixes; 0.3 for session 1; 0.4 for session 2; 0.5 for session 3; 0.6 after session 3
INFO_PAGE = "https://github.com/iatireport/iati-ai-readiness/blob/master/CRAWLER.md"


def user_agent(contact: str = CONTACT_EMAIL) -> str:
    """The user agent sent with every request. Written to outputs with contact="<contact>"."""
    return f"{CRAWLER_NAME}/{CRAWLER_VERSION} (+{INFO_PAGE}; {contact})"


# Sample (decisions in METHODS.md). Strata merge the 15 publisher groups of Part A.
STRATA = {
    "Government": "Government",
    "Local government": "Government",
    "Multilateral": "Multilateral",
    "International NGO": "International NGO",
    "Other public sector": "Other public sector",
    "National NGO": "National and regional NGOs",
    "Regional NGO": "National and regional NGOs",
    "Partner country based NGO": "National and regional NGOs",
    "Foundation": "Foundation",
    "Academic, training and research": "Academic, training and research",
    "Private sector": "Private sector",
    "Private sector (provider country)": "Private sector",
    "Private sector (recipient country)": "Private sector",
    "Private sector (third country)": "Private sector",
    "Public private partnership": "Private sector",
    "Other": "Other",
}
SAMPLE_PER_STRATUM = 400  # unique URLs per stratum (all of them if fewer)
MAX_PER_PUBLISHER = 40  # at most this many URLs of one publisher in the sample
MAX_PER_HOST = 10  # at most this many URLs on one host (web server) in the sample, to limit the load on any one site
# The crawler applies the same limit to each site, counting www.example.org and example.org as one.
MAX_REFUSALS = 2  # a site that has refused this many URLs is not asked for any more
SAMPLE_SEED = 20261030  # fixed, so the same sample is drawn every time

SESSION_MINUTES = 30  # a retrieval session starts no new request after this time; the next session is started by hand
MIN_SECONDS_PER_HOST = 2  # at least this long between two requests to the same host
TIMEOUT_SECONDS = 30  # give up if a site does not answer within this time
DOWNLOAD_SECONDS = 300  # stop any single download after this time
MAX_BYTES = 50 * 1024 * 1024  # downloads stop above 50 MB
MAX_REDIRECTS = 10
# When a site cannot be reached, the crawler checks its own internet connection by connecting here (no page is
# requested). Not a publisher site; it already hosts the crawler's information page.
CONNECTION_CHECK = ("github.com", 443)
MAX_WAIT_SECONDS = 300  # longest wait when a site asks us to come back later (HTTP 429 or 503)
MAX_CRAWL_DELAY = 60  # a robots.txt Crawl-delay up to this is followed; a longer one means the site is skipped
# Hosts that asked to be left out: never requested. Each one is dated in METHODS.md.
EXCLUDED_HOSTS: set[str] = set()


# =============================================================================
# Part B settings: reading the documents (decisions in METHODS.md)
# =============================================================================
MIN_TEXT_CHARS = 200  # fewer characters than this in the whole document: text is "not extractable"
MIN_PAGE_CHARS = 50  # a PDF page with fewer characters than this has no usable text
SCANNED_SHARE = 0.5  # a PDF has no usable text if this is true of more than this share of its pages
SCAN_IMAGE_SHARE = 0.8  # a page without text is a scan if one image covers at least this share of it
MIN_TITLE_CHARS = 15  # shorter activity titles are too general to show that a text is about the activity
MIN_TITLE_CHARS_CJK = 8  # the same for Chinese, Japanese and Korean, which need fewer characters
NEAR_TITLE_WORDS = 4  # looser title measure: at least this many words of the title in a row ...
NEAR_TITLE_SHARE = 0.75  # ... and at least this share of the title
MIN_NUMBER_DIGITS = 5  # a project number needs this many digits, so that a year does not count as one
READ_SECONDS = 180  # give up on a file that takes longer than this to read
MAX_UNPACKED_BYTES = 300 * 1024 * 1024  # do not unpack an Office file that is larger than this inside
TRIAL_FILES = 50
CHECK_FILES = 40  # files drawn for a person to check, half of them web pages

# =============================================================================
# Part B settings: AI-assisted review (decisions in METHODS.md)
# =============================================================================
REVIEW_PER_STRATUM = 25  # documents per stratum (all of them if fewer); 15 for the trial on five documents
REVIEW_CHARS = 30_000  # only the first characters of a document are sent
REVIEW_RECORD_CHARS = 15_000  # the same for the IATI record of each activity
REVIEW_MAX_ACTIVITIES = 3  # for a document linked from several activities, at most this many records are given
REVIEW_TWICE = 10  # documents reviewed twice, to see how much the answers vary
REVIEW_CHECKED = 10  # documents whose answers a person checks
