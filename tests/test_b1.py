"""Test of the Part B sampling rules on made-up URLs. Run: .venv/bin/python -m pytest"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "part_b_document_review")]
import b1_sample_retrieve as b1  # noqa: E402
import config  # noqa: E402


def made_up_urls() -> pd.DataFrame:
    """One big publisher (1,000 URLs) and 30 small ones (20 URLs each) in Government; 5 URLs in Other;
    and one URL that is not a web address."""
    rows = [("big", "Government", f"https://big.example/{i}") for i in range(1000)]
    rows += [(f"p{j}", "Government", f"https://p{j}.example/{i}") for j in range(30) for i in range(20)]
    rows += [("o", "Other", f"https://o.example/{i}") for i in range(5)]
    d = pd.DataFrame(rows, columns=["main_publisher", "publisher_group", "url"])
    d.loc[len(d)] = ["o", "Other", "ftp://o.example/file"]
    return d.assign(is_web_url=d["url"].str.startswith("https"), n_activities=1, n_publishers=1,
                    declared_format=None, widely_reused=False)


def test_sample_rules():
    s = b1.draw_sample(made_up_urls())
    assert s["main_publisher"].value_counts().max() <= config.MAX_PER_PUBLISHER  # the publisher cap
    assert s["host"].value_counts().max() <= config.MAX_PER_HOST  # the host cap
    # Government: the big publisher's single host gives 10, each of the 30 small publishers 10 (its host cap)
    assert s["stratum"].value_counts().to_dict() == {"Government": 10 + 30 * config.MAX_PER_HOST, "Other": 5}
    assert s["url"].str.startswith("https").all()  # only web addresses
    assert s.equals(b1.draw_sample(made_up_urls().sample(frac=1, random_state=1)))  # same draw in any order


# =============================================================================
# The crawler, tested against a small web server on this computer only (127.0.0.1).
# No request leaves the computer.
# =============================================================================
import http.server  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import signal  # noqa: E402
import threading  # noqa: E402
import time  # noqa: E402

import pytest  # noqa: E402

PDF = b"%PDF-1.4 test document"
SEEN = []  # (time, path, user agent, From) of every request the test server receives
BUSY = {"count": 0}
ROBOTS = b"User-agent: *\nDisallow: /private/\n"
SITE = {"robots": ROBOTS, "robots_status": 200}  # what the test server sends as robots.txt


class FakeSite(http.server.BaseHTTPRequestHandler):
    """Answers that imitate what publisher websites do."""

    def do_GET(self):
        SEEN.append((time.monotonic(), self.path, self.headers.get("User-Agent"), self.headers.get("From")))
        routes = {
            "/robots.txt": (SITE["robots_status"], "text/plain", SITE["robots"]),
            "/doc.pdf": (200, "application/pdf", PDF),
            "/my%20report.pdf": (200, "application/pdf", PDF),
            "/missing": (404, "text/html", b"<html>not here</html>"),
            "/secret": (403, "text/html", b"<html>Forbidden</html>"),
            "/login-page": (200, "text/html", b'<html><form><input type="password"></form></html>'),
            "/account/login": (200, "text/html", b"<html>Please sign in</html>"),
            "/normal-page": (200, "text/html", b'<html><script src="/cdn-cgi/challenge-platform/x.js"></script>Report</html>'),
            "/challenge": (503, "text/html", b"<html><title>Just a moment...</title></html>"),
            "/empty": (202, "text/html", b""),
            "/filter": (403, "text/html", b"<html>This site is blocked because it is a known security threat.</html>"),
            "/big": (200, "application/pdf", b"%PDF" + b"x" * 5000),
            "/private/doc.pdf": (200, "application/pdf", PDF),
        }
        path = self.path.split("?")[0]
        if path == "/silent-check":  # a bot check announced only in a header, with an empty page
            return self.reply(202, "text/html", b"", extra=("x-amzn-waf-action", "challenge"))
        if path == "/to-login":
            return self.reply(302, "text/html", b"", location="/account/login")
        if path == "/signed":
            return self.reply(302, "text/html", b"", location="/doc.pdf?X-Amz-Signature=abc123&Expires=1")
        if self.path == "/redirect":
            return self.reply(302, "text/html", b"", location="/doc.pdf")
        if self.path == "/loop":
            return self.reply(302, "text/html", b"", location="/loop")
        if self.path == "/busy":  # first answer: come back in 1 second; then the file
            BUSY["count"] += 1
            if BUSY["count"] == 1:
                return self.reply(429, "text/plain", b"slow down", retry_after="1")
            return self.reply(200, "application/pdf", PDF)
        if self.path == "/ctrl-c":  # as if the author pressed Ctrl-C while this page was loading
            os.kill(os.getpid(), signal.SIGINT)
            time.sleep(0.5)
        if self.path == "/slow":
            time.sleep(2)
        self.reply(*routes.get(path, (404, "text/html", b"")))

    def reply(self, status, ctype, body, location=None, retry_after=None, extra=None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if location:
            self.send_header("Location", location)
        if extra:
            self.send_header(*extra)
        if retry_after:
            self.send_header("Retry-After", retry_after)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep the test output quiet
        pass


@pytest.fixture
def site(tmp_path, monkeypatch):
    """Start the test server; make waits and limits small so the test runs in a few seconds."""
    monkeypatch.setattr(config, "MIN_SECONDS_PER_HOST", 0.2)
    monkeypatch.setattr(config, "TIMEOUT_SECONDS", 1)
    monkeypatch.setattr(config, "MAX_BYTES", 1000)
    monkeypatch.setattr(config, "MAX_REDIRECTS", 3)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeSite)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    SEEN.clear()
    BUSY["count"] = 0
    SITE.update(robots=ROBOTS, robots_status=200)
    yield f"http://127.0.0.1:{server.server_port}", b1.Crawler("test@example.org", tmp_path)
    server.shutdown()


def test_outcomes(site):
    base, crawler = site
    expected = {
        "/doc.pdf": "retrieved", "/my report.pdf": "retrieved", "/redirect": "retrieved",
        "/missing": "not_found", "/secret": "forbidden", "/login-page": "retrieved", "/to-login": "login_required",
        "/normal-page": "retrieved", "/signed": "retrieved", "/challenge": "bot_challenge", "/big": "too_large", "/private/doc.pdf": "blocked_by_robots",
        "/loop": "too_many_redirects", "/slow": "timeout", "/busy": "retrieved",
        "/empty": "empty_answer", "/silent-check": "bot_challenge", "/filter": "blocked_by_local_network",
    }
    got = {path: crawler.fetch(base + path) for path in expected}
    assert {p: r["outcome"] for p, r in got.items()} == expected
    assert got["/my report.pdf"]["url_encoded"] and got["/my report.pdf"]["request_url"].endswith("my%20report.pdf")
    assert got["/redirect"]["n_redirects"] == 1 and got["/doc.pdf"]["sniffed_type"] == "pdf"
    assert (crawler.cache / got["/doc.pdf"]["file"]).read_bytes() == PDF
    assert got["/missing"]["file"] and got["/challenge"]["file"]  # pages that are not documents are kept too
    assert got["/login-page"]["login_form"] and not got["/doc.pdf"]["login_form"]  # flagged, not an outcome
    assert got["/signed"]["final_url"].endswith("?[signed query removed]")
    assert not any(path.startswith("/private/") for _, path, _, _ in SEEN)  # robots.txt was obeyed


def test_identifies_itself_and_waits(site):
    base, crawler = site
    for path in ["/doc.pdf", "/missing", "/secret"]:
        crawler.fetch(base + path)
    agents = {agent for _, _, agent, _ in SEEN}
    assert agents == {config.user_agent("test@example.org")} and "Mozilla" not in agents.pop()
    assert {sender for _, _, _, sender in SEEN} == {"test@example.org"}
    times = [t for t, _, _, _ in SEEN]
    assert all(b - a >= 0.19 for a, b in zip(times, times[1:]))  # at least MIN_SECONDS_PER_HOST apart
    assert [path for _, path, _, _ in SEEN].count("/robots.txt") == 1  # read once per site


def test_excluded_host_is_never_requested(site, monkeypatch):
    base, crawler = site
    monkeypatch.setattr(config, "EXCLUDED_HOSTS", {"127.0.0.1"})
    assert crawler.fetch(base + "/doc.pdf")["outcome"] == "excluded_on_request"
    assert SEEN == []


def test_robots_txt_with_invisible_mark_is_obeyed(site):
    base, crawler = site
    SITE["robots"] = b"\xef\xbb\xbfUser-agent: *\nDisallow: /\n"  # a byte order mark before the first line
    assert crawler.fetch(base + "/doc.pdf")["outcome"] == "blocked_by_robots"
    assert [path for _, path, _, _ in SEEN] == ["/robots.txt"]


@pytest.mark.parametrize("asked, used", [("3", 3), ("2.5", 3), ("10.0", 10)])
def test_crawl_delay_with_decimals_is_followed(site, asked, used):
    base, crawler = site
    SITE["robots"] = f"User-agent: *\r\nCrawl-delay: {asked}\r\n".encode()
    assert crawler.not_allowed(base + "/doc.pdf") == ("found", None)
    assert crawler.delay["127.0.0.1"] == used


def test_ctrl_c_ends_a_session_cleanly(site, tmp_path, monkeypatch):
    base, _ = site
    out = tmp_path / "part_b"
    out.mkdir()
    monkeypatch.setattr(config, "output_dir", lambda part: out)
    monkeypatch.setattr(config, "cache_dir", lambda: tmp_path / "cache")
    monkeypatch.setattr(config, "CONTACT_EMAIL", "test@example.org")
    pd.DataFrame({"url": [base + p for p in ["/doc.pdf", "/ctrl-c", "/missing"]], "host": "127.0.0.1",
                  "stratum": "Other", "order_in_stratum": [1, 2, 3]}).to_csv(out / "sample.csv", index=False)
    (out / "retrieval_manifest.json").write_text('{"run": "pilot", "code_version": "abc"}')

    def outcomes():
        return pd.read_csv(out / "retrieval.csv")["outcome"].tolist()

    b1.run_retrieve()  # stopped by Ctrl-C while the second URL is loading
    assert outcomes() == ["retrieved", "interrupted"]
    b1.run_retrieve()  # the next session carries on with the third URL only
    assert outcomes() == ["retrieved", "interrupted", "not_found"]
    assert [path for _, path, _, _ in SEEN].count("/ctrl-c") == 1
    manifest = json.loads((out / "retrieval_manifest.json").read_text())
    assert [(s["stopped_by_hand"], s["urls_requested"]) for s in manifest["sessions"]] == [(True, 2), (False, 1)]
    assert manifest["pilot"] == {"run": "pilot", "code_version": "abc"}  # kept through both sessions


def test_www_and_plain_address_are_one_site(site, monkeypatch):
    # The limit: 6 URLs on www.a.org and 6 on a.org, 2 of them already requested -> 8 of the other 10 may follow
    urls = [f"https://{w}a.org/{i}" for i in range(6) for w in ("", "www.")] + ["https://b.org/1"]
    sample = pd.DataFrame({"url": urls, "stratum": "Other", "order_in_stratum": range(len(urls))})
    done, todo = sample["url"][:2], b1.crawl_order(sample[2:])
    kept = b1.within_site_limit(todo, done)
    assert kept["url"].map(b1.site_of).value_counts().to_dict() == {"a.org": config.MAX_PER_HOST - 2, "b.org": 1}

    # The pause and the opt-out (no connection is made: the opener is replaced)
    _, crawler = site
    times = []
    monkeypatch.setattr(crawler.opener, "open", lambda *a, **k: times.append(time.monotonic()))
    crawler.open("https://www.a.org/1")
    crawler.open("https://a.org/2")
    assert times[1] - times[0] >= 0.19
    monkeypatch.setattr(config, "EXCLUDED_HOSTS", {"www.a.org"})
    assert crawler.not_allowed("https://a.org/3") == ("not read", "excluded_on_request")
    assert len(times) == 2


def test_reason_is_kept_when_robots_txt_cannot_be_read(site):
    base, crawler = site
    SITE["robots_status"] = 500
    rec = crawler.fetch(base + "/doc.pdf")
    assert (rec["outcome"], rec["error"]) == ("robots_unavailable", "robots.txt: HTTP 500")
    rec = crawler.fetch("http://127.0.0.1:1/doc.pdf")  # nothing listens on port 1 of this computer
    assert rec["outcome"] == "robots_unavailable" and "refused" in rec["error"]


def test_site_is_left_alone_after_two_refusals(site, tmp_path, monkeypatch):
    base, _ = site
    out = tmp_path / "part_b"
    out.mkdir()
    monkeypatch.setattr(config, "output_dir", lambda part: out)
    monkeypatch.setattr(config, "cache_dir", lambda: tmp_path / "cache")
    monkeypatch.setattr(config, "CONTACT_EMAIL", "test@example.org")

    def session(*paths):
        pd.DataFrame({"url": [base + p for p in paths], "host": "127.0.0.1", "stratum": "Other",
                      "order_in_stratum": range(len(paths))}).to_csv(out / "sample.csv", index=False)
        b1.run_retrieve()
        return pd.read_csv(out / "retrieval.csv")["outcome"].tolist()

    # The local network's filter is not a refusal by the site; two real ones are, also across sessions
    assert session("/filter", "/secret") == ["blocked_by_local_network", "forbidden"]
    assert session("/challenge", "/doc.pdf")[2:] == ["bot_challenge", "site_refused_twice"]
    SEEN.clear()
    assert session("/missing")[4:] == ["site_refused_twice"]
    assert SEEN == []  # not even robots.txt was requested
    last = json.loads((out / "retrieval_manifest.json").read_text())["sessions"][-1]
    assert (last["urls_requested"], last["not_requested_site_refused_twice"]) == (0, 1)


def test_message_of_a_file_store_is_not_a_refusal_by_the_site():
    rec = {"outcome": "forbidden", "final_url": "https://www.a.org/x", "content_type": "application/xml"}
    assert b1.refusing_site(rec) is None
    assert b1.refusing_site({**rec, "content_type": "text/html"}) == "a.org"


@pytest.mark.parametrize("connected", [True, False])
def test_lost_connection_ends_the_session(site, tmp_path, monkeypatch, connected):
    base, _ = site
    out = tmp_path / "part_b"
    out.mkdir()
    monkeypatch.setattr(config, "output_dir", lambda part: out)
    monkeypatch.setattr(config, "cache_dir", lambda: tmp_path / "cache")
    monkeypatch.setattr(config, "CONTACT_EMAIL", "test@example.org")
    monkeypatch.setattr(b1, "online", lambda: connected)  # so that the test itself contacts no one
    dead = "http://127.0.0.1:1/doc.pdf"  # nothing listens on port 1 of this computer
    pd.DataFrame({"url": [base + "/doc.pdf", dead, base + "/missing"], "host": "127.0.0.1", "stratum": "Other",
                  "order_in_stratum": [1, 2, 3]}).to_csv(out / "sample.csv", index=False)
    b1.run_retrieve()
    got = pd.read_csv(out / "retrieval.csv")["outcome"].tolist()
    # Connected: the failure is the site's. Not connected: nothing is recorded for it and the session ends
    assert got == (["retrieved", "robots_unavailable", "not_found"] if connected else ["retrieved"])
    assert json.loads((out / "retrieval_manifest.json").read_text())["sessions"][-1]["lost_connection"] is not connected


def test_url_already_sent_when_the_connection_is_lost_is_not_sent_again():
    rec = {"outcome": "connection_error", "n_redirects": 0, "error": "URLError: <urlopen error no such name>"}
    assert b1.could_not_reach(rec) and not b1.was_sent(rec)
    assert b1.was_sent({**rec, "n_redirects": 1})  # the published address had already answered with a redirect
    assert b1.was_sent({**rec, "error": "ConnectionResetError: reset by peer"})
    assert not b1.was_sent({**rec, "outcome": "robots_unavailable", "error": "robots.txt: TimeoutError: timed out"})
    assert not b1.could_not_reach({**rec, "outcome": "robots_unavailable", "error": "robots.txt: HTTP 500"})
