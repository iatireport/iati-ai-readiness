"""Part B, step 1: draw the sample of document URLs, and retrieve them.

Run from the project folder:

    .venv/bin/python part_b_document_review/b1_sample_retrieve.py sample
    .venv/bin/python part_b_document_review/b1_sample_retrieve.py retrieve

"sample" makes no web requests. It reads Part A's table of unique URLs and writes
to outputs/bulk_<index date>/part_b/:

  sample.csv            one row per sampled URL, with its stratum
  sample_manifest.json  the settings, the seed, the code version and the counts

"retrieve" requests publisher websites. Run it only with the author's approval and
under the author's supervision (RESPONSIBLE_RETRIEVAL.md, practice 12). Each run is one
session: it starts no new request after config.SESSION_MINUTES and says how many URLs
are left; the next session is started by hand. It writes:

  retrieval.csv            one row per requested URL: what happened (the outcome) and what came back.
                           The 50 URLs of the pilot (8 December 2026, crawler 0.1) have pilot = True
  retrieval_manifest.json  the settings, the user agent (without the contact address), counts, one entry
                           per session, and the pilot's own manifest under "pilot"
  b1.log                   the log
  and every page or file received, including error and log-in pages, to
  cache/bulk_<index date>/ (never committed or shared), so that outcomes can be checked by hand.

Each URL is requested once. A session that stops can be started again: URLs already in
retrieval.csv are skipped. Ctrl-C ends a session at once and still writes the manifest; a URL whose
request was already sent is recorded as "interrupted" and is not requested again. A session also ends
by itself, in the same way, when this computer loses its internet connection. The rules (robots.txt, waits, redirects, what counts as a
login page or a bot challenge) are described above each function below.

How the sample is drawn (decisions in METHODS.md):
  1. Population: unique URLs of activity links that are web addresses (http or https).
  2. Each URL gets its stratum from the publisher group of its main publisher (config.STRATA).
  3. Each URL gets a random number from a fixed seed, so the sample is the same every time.
  4. Within each publisher, keep the 40 URLs with the lowest numbers (the publisher cap).
  5. Go through the URLs from the lowest number up, and take a URL if its stratum has fewer
     than 400 and its host has fewer than 10 in the sample so far (the host cap).
"retrieve" also leaves out URLs that would bring a site above 10, counting www.example.org and example.org
as one site (added after session 1; the sample itself was not redrawn).

In R terms, steps 3 and 4 are:
  urls |> mutate(key = runif(n())) |> slice_min(key, n = 40, by = main_publisher)
and step 5 is a loop over the rows in order of key.
(The pilot of 8 December 2026 was run on an earlier draw without the host cap.)
"""

import csv
import hashlib
import http.client
import json
import logging
import math
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

log = logging.getLogger("b1")


def host_of(url: str) -> str | None:
    """Host name of a URL in lower case, or None if it cannot be read."""
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None


def site_of(url: str) -> str:
    """The site a URL is on: its host name without "www.", so that www.example.org and example.org
    count as one site for the limit per site, the pauses and the opt-outs."""
    return (host_of(url) or "").removeprefix("www.")


def draw_sample(urls: pd.DataFrame, seed: int = config.SAMPLE_SEED) -> pd.DataFrame:
    """The stratified sample, one row per URL (steps 1 to 6 above)."""
    pop = urls[urls["is_web_url"]].copy()
    pop["stratum"] = pop["publisher_group"].map(config.STRATA)
    assert pop["stratum"].notna().all(), "a publisher group has no stratum in config.STRATA"
    # Sort first, so the random numbers do not depend on the order of the input file.
    pop = pop.sort_values("url", ignore_index=True)
    pop["key"] = np.random.default_rng(seed).random(len(pop))
    pop = pop.sort_values("key", ignore_index=True)

    capped = pop.groupby("main_publisher").head(config.MAX_PER_PUBLISHER)
    capped = capped.assign(host=capped["url"].map(host_of))

    per_stratum, per_host, keep = {}, {}, []
    for i, stratum, host in zip(capped.index, capped["stratum"], capped["host"].fillna("")):
        if per_stratum.get(stratum, 0) < config.SAMPLE_PER_STRATUM and per_host.get(host, 0) < config.MAX_PER_HOST:
            keep.append(i)
            per_stratum[stratum] = per_stratum.get(stratum, 0) + 1
            per_host[host] = per_host.get(host, 0) + 1
    s = capped.loc[keep].copy()

    s["order_in_stratum"] = s.groupby("stratum").cumcount() + 1
    cols = ["stratum", "order_in_stratum", "url", "host", "main_publisher", "publisher_group",
            "n_activities", "n_publishers", "declared_format", "widely_reused"]
    return s.sort_values(["stratum", "order_in_stratum"])[cols].reset_index(drop=True)


def population_counts(urls: pd.DataFrame) -> pd.DataFrame:
    """Unique web URLs and publishers per stratum, before and after the cap."""
    pop = urls[urls["is_web_url"]].assign(stratum=lambda d: d["publisher_group"].map(config.STRATA))
    per_pub = pop.groupby(["stratum", "main_publisher"]).size()
    return pd.DataFrame({
        "urls": pop.groupby("stratum").size(),
        "publishers": per_pub.groupby("stratum").size(),
        "urls_after_cap": per_pub.clip(upper=config.MAX_PER_PUBLISHER).groupby("stratum").sum(),
    })


def run_sample() -> None:
    urls = pd.read_parquet(config.output_dir("part_a") / "urls.parquet")
    sample = draw_sample(urls)
    counts = population_counts(urls)
    counts["sampled"] = sample.groupby("stratum").size()

    out = config.output_dir("part_b")
    out.mkdir(parents=True, exist_ok=True)
    sample.to_csv(out / "sample.csv", index=False)
    with open(out / "sample_manifest.json", "w") as fh:
        json.dump({
            "code_version": config.code_version(),
            "drawn": pd.Timestamp.now("UTC").isoformat(timespec="seconds"),
            "seed": config.SAMPLE_SEED,
            "per_stratum": config.SAMPLE_PER_STRATUM,
            "max_per_publisher": config.MAX_PER_PUBLISHER,
            "max_per_host": config.MAX_PER_HOST,
            "sampled_urls": len(sample),
            "sampled_hosts": int(sample["host"].nunique()),
            "by_stratum": counts.reset_index().to_dict("records"),
        }, fh, indent=1, default=int)
    print(counts.to_string())
    print(f"\nSample: {len(sample):,} URLs on {sample['host'].nunique():,} hosts")
    print(f"Wrote {out}")


# =============================================================================
# Retrieval
# =============================================================================
# What can happen to a URL. Every requested URL gets exactly one of these outcomes.
OUTCOMES = {
    "retrieved": "a file or page came back (HTTP 2xx) and was saved",
    "empty_answer": "the site reported success (HTTP 2xx) but sent nothing",
    "login_required": "the site asks for a log-in (HTTP 401, or a redirect to a log-in page)",
    "bot_challenge": "the site shows a bot check or CAPTCHA instead of the document",
    "forbidden": "the site refuses the request (HTTP 403)",
    "not_found": "the document is not there (HTTP 404 or 410)",
    "too_many_requests": "the site still asked us to slow down after one wait (HTTP 429)",
    "server_error": "the site had an error (HTTP 5xx)",
    "other_http_error": "any other HTTP error code",
    "too_many_redirects": "more than config.MAX_REDIRECTS redirects",
    "too_large": "the file is larger than config.MAX_BYTES",
    "timeout": "no answer within config.TIMEOUT_SECONDS, or the download took longer than config.DOWNLOAD_SECONDS",
    "tls_error": "the secure connection failed (for example an expired certificate)",
    "connection_error": "no connection (for example the domain no longer exists)",
    "invalid_url": "the address cannot be requested even after encoding",
    "blocked_by_robots": "robots.txt asks crawlers not to request this URL; it was not requested",
    "robots_unavailable": "robots.txt could not be read because of a server error or no answer; not requested",
    "crawl_delay_too_long": "robots.txt asks for more than config.MAX_CRAWL_DELAY seconds between requests; not requested",
    "excluded_on_request": "the host asked to be left out (config.EXCLUDED_HOSTS); not requested",
    "blocked_by_local_network": "a security filter on the network the crawler runs from blocked the site; not the site's answer",
    "site_refused_twice": "the site had already refused config.MAX_REFUSALS other URLs; not requested",
    "interrupted": "the session was stopped (Ctrl-C or lost connection) after this URL was requested; not requested again",
}
FIELDS = ["url", "stratum", "pilot", "session", "url_encoded", "request_url", "robots", "crawl_delay", "outcome",
          "http_status", "final_url", "n_redirects", "redirects", "content_type", "sniffed_type", "bytes", "sha256",
          "file", "login_form", "started_utc", "seconds", "error"]
REDIRECT_CODES = {301, 302, 303, 307, 308}

# Signs of a bot check or CAPTCHA page. Clear signs count on any page. Weaker signs count only on an
# error page (403, 429 or 503), because ordinary pages also carry them: security services add their
# scripts ("challenge-platform") to normal pages, and contact forms often have a CAPTCHA. (The pilot
# counted a weak sign on a normal page as a bot check.)
CHALLENGE_SIGNS = ["just a moment...", "checking your browser", "attention required! | cloudflare"]
CHALLENGE_SIGNS_ON_ERROR = ["challenge-platform", "cf-chl", "_incapsula_resource", "ddos protection by", "px-captcha",
                            "please enable js and disable", "captcha"]
# The page shown by the security filter of the network used for sessions 1 and 2, instead of the site's own.
LOCAL_FILTER_SIGN = "this site is blocked because it is a known security threat"
LOGIN_URL_SIGNS = ["login", "signin", "sign-in", "sign_in", "accounts.google.com", "/auth/", "logon"]
# Query parameters of temporary signed download links (for example on cloud storage). They are removed
# from the addresses written to the outputs, because they look like credentials.
SIGNED_LINK_SIGNS = ["signature", "x-amz-", "awsaccesskeyid", "sig=", "token="]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Hand redirects back to us instead of following them, so each step is checked and recorded."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def encode_url(url: str) -> str:
    """The URL with spaces and other characters that are not allowed in a web address percent-encoded,
    as a web browser does (a space becomes %20). Characters that are already allowed, and existing %
    codes, are kept."""
    return quote(url, safe=":/?#[]@!$&'()*+,;=%~")


def sniff(body: bytes) -> str:
    """The type of a file from its first bytes, whatever the server says it is."""
    head = body[:1024].lstrip().lower()
    if not body:
        return "empty"
    if body.startswith(b"%PDF"):
        return "pdf"
    if body.startswith(b"PK\x03\x04"):
        return "zip (docx, xlsx, odt or other)"
    if body.startswith(b"\xd0\xcf\x11\xe0"):
        return "ole (doc, xls or ppt)"
    if body.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if body.startswith(b"\x89PNG"):
        return "png"
    if head.startswith(b"<!doctype html") or b"<html" in head:
        return "html"
    if head.startswith(b"<?xml"):
        return "xml"
    if head[:1] in (b"{", b"["):
        return "json"
    return "other"


EXTENSION = {"pdf": ".pdf", "zip (docx, xlsx, odt or other)": ".zip", "ole (doc, xls or ppt)": ".ole",
             "jpeg": ".jpg", "png": ".png", "html": ".html", "xml": ".xml", "json": ".json"}


def without_signature(url: str | None) -> str | None:
    """The address without its query if it is a temporary signed link (see SIGNED_LINK_SIGNS)."""
    if url and "?" in url and any(sign in url.split("?", 1)[1].lower() for sign in SIGNED_LINK_SIGNS):
        return url.split("?", 1)[0] + "?[signed query removed]"
    return url


def retry_after_seconds(value: str | None) -> float:
    """Seconds asked for by a Retry-After header (a number or a date); 60 if not given."""
    if not value:
        return 60.0
    try:
        return float(value)
    except ValueError:
        try:
            return max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
        except (TypeError, ValueError):
            return 60.0


class Crawler:
    """The state of one crawl, shared by the steps below (like an R environment): the headers sent,
    when each host was last contacted, and what each site's robots.txt says."""

    def __init__(self, contact: str, cache: Path):
        self.headers = {"User-Agent": config.user_agent(contact), "From": contact, "Accept": "*/*"}
        self.cache = cache
        self.opener = urllib.request.build_opener(NoRedirect)
        self.last_request: dict[str, float] = {}  # site -> time of the last request to it
        self.delay: dict[str, float] = {}  # site -> seconds between requests (2, or a longer Crawl-delay)
        self.robots: dict[str, tuple[str, RobotFileParser | None]] = {}  # site -> ("found", rules) etc.
        self.robots_error: dict[str, str] = {}  # robots.txt address -> why it could not be read
        self.refusals: dict[str, int] = {}  # site -> number of URLs it has refused, in all sessions
        self.sent: list[str] = []  # addresses requested so far for the current sampled URL

    def open(self, url: str):
        """One request, after waiting so that requests to the same site are far enough apart.
        Redirects and HTTP errors come back as responses too (they have a status, headers and a body)."""
        site = site_of(url)
        wait = self.last_request.get(site, -1e9) + self.delay.get(site, config.MIN_SECONDS_PER_HOST) - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self.last_request[site] = time.monotonic()
        self.sent.append(url)
        try:
            return self.opener.open(urllib.request.Request(url, headers=self.headers), timeout=config.TIMEOUT_SECONDS)
        except urllib.error.HTTPError as response:
            return response

    def site_rules(self, url: str) -> tuple[str, RobotFileParser | None]:
        """robots.txt of the URL's site, read once per site and session, following RFC 9309 (the robots.txt standard):
        an answer in the 400s (for example 404, no file) means no rules; a server error or no answer
        means the site may not be crawled for now. Returns ("found", rules), ("none", None) or
        ("unavailable", None)."""
        parts = urlsplit(url)
        site = f"{parts.scheme}://{parts.netloc}"
        if site not in self.robots:
            self.robots[site] = self.read_robots(site + "/robots.txt")
        return self.robots[site]

    def read_robots(self, robots_url: str) -> tuple[str, RobotFileParser | None]:
        try:
            response = self.open(robots_url)
            for _ in range(5):  # RFC 9309: follow at least five redirects
                location = response.headers.get("Location")
                if response.status not in REDIRECT_CODES or not location:
                    break
                response = self.open(urljoin(robots_url, location))
            status, body = response.status, response.read(500_000)
        except (OSError, ValueError, http.client.HTTPException) as e:
            self.robots_error[robots_url] = f"robots.txt: {type(e).__name__}: {e}"[:300]
            return ("unavailable", None)
        if 200 <= status < 300:
            # "utf-8-sig" drops the invisible mark (BOM) some editors put at the start of a file. With the
            # mark left in, the first line ("User-agent: *") would not be recognized and its rules missed.
            text = body.decode("utf-8-sig", errors="replace")
            # Python's parser ignores a Crawl-delay with decimals, so round it up (2.5 becomes 3).
            text = re.sub(r"(?im)^(\s*crawl-delay\s*:\s*)(\d*\.\d+)",
                          lambda m: m[1] + str(math.ceil(float(m[2]))), text)
            rules = RobotFileParser()
            rules.parse(text.splitlines())
            return ("found", rules)
        if 400 <= status < 500:
            return ("none", None)
        self.robots_error[robots_url] = f"robots.txt: HTTP {status}"
        return ("unavailable", None)

    def not_allowed(self, url: str) -> tuple[str, str | None]:
        """The robots state of the URL's site, and the outcome if the URL may not be requested (else None)."""
        site = site_of(url)
        if site in {h.removeprefix("www.") for h in config.EXCLUDED_HOSTS}:
            return ("not read", "excluded_on_request")
        if self.refusals.get(site, 0) >= config.MAX_REFUSALS:
            return ("not read", "site_refused_twice")
        state, rules = self.site_rules(url)
        if state == "unavailable":
            return (state, "robots_unavailable")
        if rules is not None:
            if not rules.can_fetch(config.CRAWLER_NAME, url):
                return (state, "blocked_by_robots")
            delay = rules.crawl_delay(config.CRAWLER_NAME)
            if delay:
                if float(delay) > config.MAX_CRAWL_DELAY:
                    return (state, "crawl_delay_too_long")
                if site not in self.delay:
                    log.info("%s asks for %s seconds between requests (Crawl-delay)", site, delay)
                # www.example.org and example.org may ask for different delays: follow the longer one
                self.delay[site] = max(config.MIN_SECONDS_PER_HOST, float(delay), self.delay.get(site, 0))
        return (state, None)

    def fetch(self, url: str) -> dict:
        """Request one sampled URL, following redirects one by one, and return what happened."""
        rec = {f: None for f in FIELDS}
        rec["started_utc"] = pd.Timestamp.now("UTC").isoformat(timespec="seconds")
        start = time.monotonic()
        current = encode_url(url)
        rec["url_encoded"], rec["request_url"] = current != url, current
        chain = []
        self.sent = []
        try:
            for _ in range(config.MAX_REDIRECTS + 1):
                if urlsplit(current).scheme not in ("http", "https") or not urlsplit(current).hostname:
                    return self.done(rec, start, "invalid_url", chain=chain)
                rec["robots"], refused = self.not_allowed(current)
                rec["crawl_delay"] = self.delay.get(site_of(current))
                if refused == "robots_unavailable":  # keep the reason: no such domain, no answer, server error ...
                    parts = urlsplit(current)
                    rec["error"] = self.robots_error.get(f"{parts.scheme}://{parts.netloc}/robots.txt")
                if refused:
                    return self.done(rec, start, refused, chain=chain)
                response = self.open(current)
                location = response.headers.get("Location")
                if response.status in REDIRECT_CODES and location:
                    chain.append(current)
                    response.close()
                    current = urljoin(current, encode_url(location))
                    continue
                if response.status in (429, 503):
                    # Look at the page first: a bot check is recorded as such, with no wait and no second try.
                    page = response.read(200_000)
                    if self.is_challenge(response, page):
                        rec.update(http_status=response.status, content_type=response.headers.get("Content-Type"))
                        self.keep(rec, page)
                        return self.done(rec, start, "bot_challenge", chain=chain, final=current)
                    # The site asks us to come back later: wait as asked (within limits), then try once more.
                    time.sleep(min(retry_after_seconds(response.headers.get("Retry-After")), config.MAX_WAIT_SECONDS))
                    response = self.open(current)
                return self.finish(rec, start, response, current, chain)
            return self.done(rec, start, "too_many_redirects", chain=chain)
        except TimeoutError as e:
            return self.done(rec, start, "timeout", chain=chain, error=e)
        except (ssl.SSLError, ssl.CertificateError) as e:
            return self.done(rec, start, "tls_error", chain=chain, error=e)
        except urllib.error.URLError as e:
            kind = "tls_error" if isinstance(e.reason, ssl.SSLError) else (
                "timeout" if isinstance(e.reason, TimeoutError) else "connection_error")
            return self.done(rec, start, kind, chain=chain, error=e)
        except (http.client.InvalidURL, UnicodeError, ValueError) as e:
            return self.done(rec, start, "invalid_url", chain=chain, error=e)
        except (http.client.HTTPException, OSError) as e:
            return self.done(rec, start, "connection_error", chain=chain, error=e)
        except KeyboardInterrupt:  # Ctrl-C
            if rec["request_url"] not in self.sent:
                raise  # the URL itself was not requested yet: leave it for the next session
            return self.done(rec, start, "interrupted", chain=chain)

    def finish(self, rec: dict, start: float, response, url: str, chain: list) -> dict:
        """Read the final answer, decide the outcome and save the file if one came back."""
        status = response.status
        rec.update(http_status=status, content_type=response.headers.get("Content-Type"))
        length = response.headers.get("Content-Length")
        if length and length.isdigit() and int(length) > config.MAX_BYTES:
            return self.done(rec, start, "too_large", chain=chain, final=url)
        body, deadline = bytearray(), start + config.DOWNLOAD_SECONDS
        while chunk := response.read(65536):
            body.extend(chunk)
            if len(body) > config.MAX_BYTES:
                return self.done(rec, start, "too_large", chain=chain, final=url)
            if time.monotonic() > deadline:
                return self.done(rec, start, "timeout", chain=chain, final=url)
        body = bytes(body)
        self.keep(rec, body)
        rec["login_form"] = self.has_password_field(body)
        if status == 403 and LOCAL_FILTER_SIGN in body[:200_000].decode("utf-8", errors="replace").lower():
            outcome = "blocked_by_local_network"
        elif self.is_challenge(response, body):
            outcome = "bot_challenge"
        elif status == 401 or (200 <= status < 300 and chain and any(sign in url.lower() for sign in LOGIN_URL_SIGNS)):
            # a log-in wall: HTTP 401, or a redirect that ends on a log-in address
            outcome = "login_required"
        elif 200 <= status < 300:
            outcome = "retrieved" if body else "empty_answer"
        elif status == 403:
            outcome = "forbidden"
        elif status in (404, 410):
            outcome = "not_found"
        elif status == 429:
            outcome = "too_many_requests"
        elif status >= 500:
            outcome = "server_error"
        else:
            outcome = "other_http_error"
        return self.done(rec, start, outcome, chain=chain, final=url)

    def keep(self, rec: dict, body: bytes) -> None:
        """Save what the site sent (a file, a page, an error or a log-in page) in the private cache, so that
        the outcome can be checked by hand, and record its size, type and fingerprint (sha256)."""
        rec.update(bytes=len(body), sniffed_type=sniff(body), sha256=hashlib.sha256(body).hexdigest())
        if body:
            name = hashlib.sha256(rec["request_url"].encode()).hexdigest()[:20] + EXTENSION.get(rec["sniffed_type"], ".bin")
            self.cache.mkdir(parents=True, exist_ok=True)
            (self.cache / name).write_bytes(body)
            rec["file"] = name

    @staticmethod
    def is_challenge(response, body: bytes) -> bool:
        """A bot check or CAPTCHA page (see CHALLENGE_SIGNS)."""
        # Two security services say so in a header; the second often sends an empty page with HTTP 202.
        if (response.headers.get("cf-mitigated") or "").lower() == "challenge":
            return True
        if (response.headers.get("x-amzn-waf-action") or "").lower() in ("challenge", "captcha"):
            return True
        text = body[:200_000].decode("utf-8", errors="replace").lower()
        if any(sign in text for sign in CHALLENGE_SIGNS):
            return True
        return response.status in (403, 429, 503) and any(sign in text for sign in CHALLENGE_SIGNS_ON_ERROR)

    @staticmethod
    def has_password_field(body: bytes) -> bool:
        """An HTML page with a password field. Recorded for checking by hand, not as an outcome: web
        applications often carry a log-in form next to public content (the pilot counted these as log-ins)."""
        text = body[:200_000].decode("utf-8", errors="replace").lower()
        return sniff(body) == "html" and any(p in text for p in ('type="password"', "type='password'", "type=password"))

    @staticmethod
    def done(rec: dict, start: float, outcome: str, chain: list, final: str | None = None,
             error: Exception | None = None) -> dict:
        assert outcome in OUTCOMES
        rec.update(outcome=outcome, final_url=without_signature(final), n_redirects=len(chain),
                   redirects=" > ".join(without_signature(u) for u in chain) or None,
                   seconds=round(time.monotonic() - start, 2))
        if error is not None:
            rec["error"] = f"{type(error).__name__}: {error}"[:300]
        return rec


def check_no_contact(folder: Path, contact: str) -> None:
    """Stop with an error if the contact address appears in any output file (practice 11)."""
    for f in folder.iterdir():
        if f.is_file() and contact.lower() in f.read_text(errors="replace").lower():
            raise SystemExit(f"The contact address appears in {f.name}: remove it before using the outputs.")


def crawl_order(todo: pd.DataFrame) -> pd.DataFrame:
    """Take sites in turn (first URL of each site, then the second, ...), so that the wait between two
    requests to the same site is mostly spent on other sites."""
    todo = todo.assign(turn=todo.groupby(todo["url"].map(site_of)).cumcount())
    return todo.sort_values(["turn", "stratum", "order_in_stratum"]).drop(columns="turn")


def within_site_limit(todo: pd.DataFrame, done_urls: pd.Series) -> pd.DataFrame:
    """The URLs still to request, in crawl order, without those that would bring a site above
    config.MAX_PER_HOST URLs in all (pilot and earlier sessions included)."""
    already = todo["url"].map(site_of).map(done_urls.map(site_of).value_counts()).fillna(0)
    place = todo.groupby(todo["url"].map(site_of)).cumcount() + 1  # 1st, 2nd, ... URL left on its site
    return todo[already + place <= config.MAX_PER_HOST]


def refusing_site(rec) -> str | None:
    """The site that refused this URL (after any redirect), or None if it was not refused. The message a
    file store sends for one file (an XML page, often meaning that the file is missing) does not count."""
    if rec["outcome"] not in ("forbidden", "bot_challenge", "too_many_requests") or "xml" in str(rec["content_type"]):
        return None
    return site_of(str(rec["final_url"]))


def online() -> bool:
    """Whether this computer can reach the internet (a connection to config.CONNECTION_CHECK, nothing sent)."""
    try:
        socket.create_connection(config.CONNECTION_CHECK, timeout=10).close()
        return True
    except OSError:
        return False


def could_not_reach(rec: dict) -> bool:
    """The site did not answer at all, which may be the fault of our own connection."""
    return rec["outcome"] in ("connection_error", "timeout") or (
        rec["outcome"] == "robots_unavailable" and "robots.txt: HTTP" not in str(rec["error"]))


def was_sent(rec: dict) -> bool:
    """Whether the request for the published address was sent. Python reports a failure to connect (no such
    name, no connection) as URLError; any other error, or a redirect, means that the site was contacted."""
    return rec["n_redirects"] > 0 or (
        rec["outcome"] != "robots_unavailable" and not str(rec["error"]).startswith("URLError"))


def run_retrieve() -> None:
    """One supervised retrieval session: request the sampled URLs not yet in retrieval.csv, in turn by
    host, and start no new request after config.SESSION_MINUTES. Ctrl-C stops it at once; every result
    is already saved, so the next session carries on from there. The manifest is written and the outputs
    are checked for the contact address either way."""
    contact = config.CONTACT_EMAIL
    if "@" not in contact:
        raise SystemExit("Set AIRWP_CONTACT_EMAIL (in .env): the crawler does not run without a contact address.")
    out = config.output_dir("part_b")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out / "b1.log", mode="a")])
    sample = pd.read_csv(out / "sample.csv", keep_default_na=False, na_values=[""])
    results_file = out / "retrieval.csv"
    done_urls, refused = pd.Series(dtype=str), []
    if results_file.exists():
        done = pd.read_csv(results_file)
        if list(done.columns) != FIELDS:  # columns added since the pilot: rewrite the file with all of them
            done.reindex(columns=FIELDS).to_csv(results_file, index=False)
        done_urls = done["url"]
        # The pilot's refusals are not counted: some of its labels were wrong (METHODS.md).
        refused = [refusing_site(rec) for rec in done[~done["pilot"].astype(bool)].to_dict("records")]
        sample = sample[~sample["url"].isin(done_urls)]
    todo = within_site_limit(crawl_order(sample), done_urls)
    over_limit = len(sample) - len(todo)
    session = pd.Timestamp.now("UTC").isoformat(timespec="seconds")
    stop_at = time.monotonic() + 60 * config.SESSION_MINUTES
    if over_limit:
        log.info("%s sampled URLs are left out, because their site already has %s", over_limit, config.MAX_PER_HOST)
    log.info("Session %s: %s URLs left on %s sites; this session stops starting new requests after %s minutes",
             session, len(todo), todo["url"].map(site_of).nunique(), config.SESSION_MINUTES)

    crawler = Crawler(contact, config.cache_dir())
    crawler.refusals = pd.Series(refused, dtype=object).value_counts().to_dict()
    new_file = not results_file.exists()
    n, skipped, stopped_by_hand, lost_connection = 0, 0, False, False
    with open(results_file, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        try:
            for row in todo.itertuples():
                if time.monotonic() > stop_at:
                    break
                rec = crawler.fetch(row.url)
                # A failure may be our own: if the connection is lost, end the session and do not blame the site.
                if could_not_reach(rec) and crawler.sent and not online():
                    lost_connection = True
                    log.info("This computer has lost its internet connection: the session ends here")
                    if not was_sent(rec):
                        break  # nothing reached the site: leave the URL for the next session
                    rec["outcome"] = "interrupted"
                rec.update(url=row.url, stratum=row.stratum, pilot=False, session=session)
                writer.writerow(rec)
                fh.flush()  # each result is saved at once, so a stopped session can be resumed
                n += 1
                skipped += rec["outcome"] == "site_refused_twice"
                if site := refusing_site(rec):
                    crawler.refusals[site] = crawler.refusals.get(site, 0) + 1
                log.info("%s/%s %s %s", n, len(todo), rec["outcome"], row.url[:100])
                if lost_connection:
                    break
                if rec["outcome"] == "interrupted":
                    raise KeyboardInterrupt
        except KeyboardInterrupt:  # Ctrl-C: stop here, then write the manifest as usual
            stopped_by_hand = True
            log.info("Stopped by hand (Ctrl-C)")

    results = pd.read_csv(results_file)
    manifest_file = out / "retrieval_manifest.json"
    previous = json.loads(manifest_file.read_text()) if manifest_file.exists() else {}
    sessions = previous.get("sessions", [])
    # The pilot wrote the first manifest, in an older form: keep it whole under "pilot".
    pilot = previous if previous.get("run") == "pilot" else previous.get("pilot")
    sessions.append({"session": session, "finished_utc": pd.Timestamp.now("UTC").isoformat(timespec="seconds"),
                     "code_version": config.code_version(), "crawler_version": config.CRAWLER_VERSION,
                     "stopped_by_hand": stopped_by_hand, "lost_connection": lost_connection,
                     "urls_requested": n - skipped,
                     "not_requested_site_refused_twice": skipped, "crawl_delays": {h: d for h, d in crawler.delay.items()}})
    with open(manifest_file, "w") as fh:
        json.dump({
            "user_agent": config.user_agent("<contact>"),
            "settings": {k: getattr(config, k) for k in [
                "MAX_PER_HOST", "MAX_REFUSALS", "SESSION_MINUTES", "MIN_SECONDS_PER_HOST", "TIMEOUT_SECONDS", "DOWNLOAD_SECONDS",
                "MAX_BYTES", "MAX_REDIRECTS", "MAX_WAIT_SECONDS", "MAX_CRAWL_DELAY"]},
            "excluded_hosts": sorted(config.EXCLUDED_HOSTS),
            "left_out_over_site_limit": over_limit,
            "sessions": sessions,
            "outcomes_all_sessions": results["outcome"].value_counts().to_dict(),
            "outcome_meanings": OUTCOMES,
            "pilot": pilot,
        }, fh, indent=1, default=int)
    check_no_contact(out, contact)
    left = len(todo) - n
    log.info("Session ended: %s URLs requested, %s not requested because their site had refused twice, %s left. "
             "Outcomes so far: %s", n - skipped, skipped, left,
             results["outcome"].value_counts().to_dict())


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["sample"]:
        run_sample()
    elif args == ["retrieve"]:
        run_retrieve()
    else:
        raise SystemExit("Usage: b1_sample_retrieve.py sample | retrieve")
