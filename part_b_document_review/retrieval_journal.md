# Retrieval journal

A dated record of what happens when this project accesses the web: approvals, requests, blocks, messages from website administrators, opt-outs and anything unexpected. It is written by the author and by the AI coding assistant (Claude Code) as things happen, and it is part of the findings on responsible AI-assisted retrieval (see [`RESPONSIBLE_RETRIEVAL.md`](RESPONSIBLE_RETRIEVAL.md)).

From Phase 5 on (reading the retrieved documents), it also records the analysis: decisions, trials, and labels that turned out to be wrong. That work uses only files already on the author's computer and makes no request to any publisher website.

Rules for entries:

- Say who wrote the entry: **Author** or **Assistant**.
- No names of people, no email text and no email addresses other than the project's own. A message from a website is described by type (question, complaint, opt-out) and, where relevant, by host name only.
- Each entry ends with what it means for the findings, if anything.
- Counts by outcome are produced by the crawler itself. This journal records what the counts cannot show.

## Entries

### 7 December 2026, Assistant (written 8 December): reference files downloaded

For Part A, the IATI DocumentCategory and FileFormat codelists were downloaded from iatistandard.org, and the OECD DAC exchange rate workbook from oecd.org (see `reference/README.md`). These are IATI and OECD reference files, not publisher websites.

*For the findings:* none.

### 8 December 2026, Assistant: IATI Standard pages read to check a statement

To check a description of the `document-link` element on the results page (which parts are required, and since which version links can be attached to results), the assistant read the IATI Standard reference pages on iatistandard.org with its own web tool. This is not a publisher site. The tool identifies itself under the AI provider's name, not this project's. That is why publisher sites are accessed only through the crawler.

*For the findings:* AI assistants have their own web tools with their own identity. A project needs a rule on which tool may access which sites (practice in "Who does what").

### 8 December 2026, Author: contact address and notice to IATI

Chose a dedicated project address (given in `CRAWLER.md`) as the crawler's contact address, so that no personal address appears in website logs. Informed the IATI Secretariat of the planned crawl.

*For the findings:* practices 2 and 4.

### 8 December 2026, Assistant: a link check that presented itself as a web browser

After the repository was published, the assistant checked that two GitHub links worked. The first check sent requests with a user agent that imitates a web browser (`Mozilla/5.0`). The requests went only to GitHub and to this project's own pages, not to any publisher site, but they broke practice 8 ("no imitation of a web browser"). Later checks used the tool's own label. The assistant noticed the slip itself after the check.

*For the findings:* stated practices are easy to break by habit, even for small checks. An AI assistant tends to reach for whatever works. Practices have to apply to every request, not only to the crawler, and should be checked rather than assumed.

### 8 December 2026, Assistant: sample drawn (no web access)

Drew the sample of 3,222 URLs on 340 hosts from Part A's table of unique URLs, with a fixed seed (see `METHODS.md`). No web requests. A large part of the sample is hosted on shared platforms rather than on publishers' own websites: AidStream's file store (870 URLs), Akvo RSR (265), IATI Publisher's file store (87) and Google Drive (87). Five URLs are on IATI's own sites. 65 sampled URLs contain spaces, which are not valid in a web address.

*For the findings:* the load of a crawl falls mostly on a few shared platforms, not spread across publishers. How these platforms respond to automated access matters for many small publishers at once. IATI's own services are among them.

### 8 December 2026, Assistant: crawler written and tested on this computer only

Wrote the retrieval step of `b1_sample_retrieve.py` and tested it against a small web server running on the same computer (address 127.0.0.1), which imitates the situations met on publisher sites: a PDF, a URL with a space, a redirect and a redirect loop, a missing page, a refusal, a log-in page, a bot check, a busy site, a file that is too large, a slow site and a `robots.txt` rule. No request left the computer. The tests also check that every request carries the project's user agent and contact address, that requests to one host are at least the minimum time apart, that `robots.txt` is obeyed, and that an excluded host is never contacted.

The first test run took over a minute and showed a flaw: a bot check sent with status 503 ("unavailable") was first treated as a busy site, so the crawler waited 60 seconds and tried again before recording the bot check. On real sites this would have meant a pointless wait and a second request to a site that had already said no. The crawler now reads the page before deciding to wait.

*For the findings:* polite rules can conflict. "Wait and retry when a site is busy" and "do not press a site that refuses automated access" need a clear order, and only testing showed it. Testing a crawler locally, before any real request, is part of responsible retrieval.


### 8 December 2026, Author: pilot approved

The author approved the pilot: the 50 pilot URLs (33 publishers, 25 hosts, all nine strata), with crawler version 0.1 and the rules in `CRAWLER.md`, after the current `CRAWLER.md` was published on GitHub. Approval given in the working session, before any request to a publisher website.

*For the findings:* practice 12.

### 8 December 2026, Assistant: pilot run (50 URLs, 25 hosts)

Ran the pilot from 18:41 to 18:52 UTC with crawler version 0.1. Every request carried the project's user agent and contact address; no site answered "too many requests", and there were no timeouts, connection or certificate errors. The contact address check found no address in the outputs. Outcomes: 37 retrieved, 4 blocked by `robots.txt`, 3 forbidden, 3 recorded as log-in pages, 2 recorded as bot checks, 1 not found.

What the outcomes hide, found by looking at each one:

- **"Retrieved" is not the same as "a document".** Of the 37, 19 are files (16 PDF, 2 Office files, 1 image) and 18 are web pages. Nine of the pages are almost empty shells of web applications that only show content after running JavaScript (4 Akvo RSR project updates of 775 bytes each, 5 Global Fund grant pages of 2,264 bytes each). Others are a YouTube video page, a Google Drive folder, a document viewer (Issuu) and project or register pages.
- **A whole document host closed to crawlers.** All three Sida URLs in the pilot are on a document server whose `robots.txt` asks all crawlers to stay out, so they were not requested. One Facebook URL was blocked the same way.
- **One site's crawl delay dominates the time.** The four Akvo RSR URLs each took 90 to 150 seconds: each goes through three redirects, and the site appears to ask for a long pause between requests. The pilot took 10.5 minutes instead of the few minutes expected.
- **Two of the assistant's own rules misfired, or may have.** The African Development Bank link points to a PDF viewer page; it was recorded as a bot check, probably because the page carries a script of a security service that the crawler takes as a sign of a bot check. The three Oxfam Novib Atlas links were recorded as log-in pages, probably because the application shell contains a log-in form; whether the project pages are in fact public could not be checked, because the crawler did not keep pages it did not count as retrieved.
- **A 403 that means "missing".** One AidStream file returned 403 with the storage service's "access denied" message, which this service also gives for files that no longer exist.
- **A signed link in the outputs.** Inter-American Development Bank documents redirect to temporary signed download links, which are written to `retrieval.csv` as the final address. They expire and are not published, but they look like credentials.

*For the findings:* simple outcome counts overstate how much an AI tool could use: a page that loads is often not a document. Automated rules for "log-in" and "bot check" need checking by a person before they are reported. A single site's crawl delay, set for good reasons, can decide how long a responsible crawl takes. One government publisher's document host is closed to all crawlers by `robots.txt`.

### 8 December 2026, Author and Assistant: changes after the pilot

The author asked for an extremely conservative approach: a cap per host, no long-running crawl, and every session begun and ended under the author's supervision. Changes, with no web access:

- **Host cap of 10.** The sample was redrawn with at most 10 URLs per host: 2,047 URLs on 616 hosts instead of 3,222 on 340. Several strata shrank, because their publishers' documents sit on a few shared platforms.
- **Supervised sessions.** The crawler now runs only in sessions of at most 30 minutes, started by hand; it no longer has a "retrieve all" command. The pilot itself had been run in the background by the assistant, with the author's approval but without the author watching it; from now on sessions run where the author can see and stop them.
- **Rules corrected.** Every page received is kept for checking by hand; a password field is recorded but no longer counts as a log-in; weak signs of a bot check count only on error pages; signed download links are shortened in the outputs; each host's crawl delay is recorded. Crawler version 0.2. The local tests found one more weakness in the assistant's rule: any address containing "login" was counted as a log-in page, even if the publisher linked to it directly. A log-in now requires HTTP 401 or a redirect to a log-in address.

*For the findings:* a responsible crawl needed limits that only a pilot revealed: per-host caps, short supervised sessions, and outcome rules checked by a person. "Under supervision" also applies to how the AI assistant runs things: a run in the background is not supervised, even when approved.

### 8 December 2026, Author and Assistant: social media and file-sharing links

The author asked that the pilot's lessons on social media links be recorded. One pilot URL, published by BRAC University as a "results" document (category A08) with a declared format that is a web-certificate file type, is a Facebook Live video of a national dissemination event. Facebook's `robots.txt` asks crawlers it has not approved to stay out, so the crawler did not request it. Even if it had, a video page has no text an AI tool could read. Other pilot links were a YouTube video, a Google Drive folder and an Issuu document viewer.

Counted across all unique web addresses of activity links in the copy of 30 October 2026 (no web access): Facebook 9 URLs (6 publishers), YouTube 91 (14), LinkedIn 7, Flickr 13, X/Twitter 2, Vimeo 1; Google Drive or Docs 1,691 (61 publishers), SharePoint or OneDrive 1,243 (28), Dropbox 47, Issuu 16. The sample of 2,047 URLs includes 115 of them.

*For the findings:* a document link is sometimes a social media post, a video, a shared folder or a viewer, not a document. These links fail AI readiness for two reasons at once: the platforms close themselves to automated access, and what they hold is not text. File-sharing links (Drive, SharePoint, Dropbox) are far more common than social media and depend on sharing settings that can change. IATI guidance could say that a `document-link` should point to the document itself, in an open format, on a host that allows automated access.

### 16 December 2026, Assistant: checks before the first session, crawler 0.3

Before asking for approval of the first retrieval session, the assistant checked the crawler again, on this computer only. No publisher site was contacted; one request went to GitHub to compare commit numbers. All existing tests passed, but further checks found faults in the assistant's own code:

- **A `robots.txt` block could be missed.** Some editors put an invisible mark (a byte order mark) at the start of a file. The crawler then did not recognize the first line, and a test site closed to all crawlers was still requested. The pilot ran with this fault. Its `robots.txt` files were not kept, so whether any pilot site was affected cannot be checked.
- **A crawl delay with decimals was ignored**, so the crawler would have waited 2 seconds instead of the time asked.
- **Stopping with Ctrl-C was not clean.** The URL in progress was not recorded and would have been requested a second time, and the session's manifest entry and the check for the contact address were skipped.
- **The first session would have overwritten the pilot's manifest.**
- **The information page was not exact.** `CRAWLER.md` promised one `robots.txt` request per site; the crawler reads it again in each session, and separately for `http` and `https`. The text was corrected, because reading the file again means that new rules are followed.

The author asked for these to be fixed before any session. Each crawler fix has a local test. Crawler version 0.3.

*For the findings:* a crawler can break a rule it was written to follow, with all its tests passing and no sign in its results. Respect for `robots.txt` has to be tested with irregular files, and what is promised to website administrators has to be compared with what the code does.

### 16 December 2026, Author: session 1 approved

The author approved retrieval session 1 (one session only) after crawler version 0.3 and the corrected `CRAWLER.md` were on GitHub, on the condition that the project mailbox had been checked and held no opt-out request. Approval given in the working session, before any request.

*For the findings:* practice 12.

### 16 December 2026, Assistant: session 1 (301 URLs, 301 hosts)

The author ran the session in their own terminal from 16:59 to 17:29 UTC, with crawler version 0.3. It ended by itself at the 30-minute limit. Each host was asked for one URL. No site answered "too many requests". 1,705 URLs are left.

Outcomes: 143 retrieved, 56 not found, 41 `robots.txt` unavailable, 22 bot checks, 18 blocked by `robots.txt`, 16 forbidden, and 1 each for log-in required, crawl delay too long, too many redirects, server error and connection error.

What the saved pages show, checked afterwards with no web access:

- **Few retrieved URLs are files.** Of the 143, 33 are PDF or Office files, 4 are images and 106 are web pages. For 31 of the 106, the address that was published is a website's home page. 14 pages have almost no text without JavaScript (under 600 characters).
- **Bot checks are real this time.** All 22 pages are from security services. 19 are checks; 3 say outright that the visitor has been blocked, so they are refusals rather than checks. The label does not separate the two.
- **Refusals are mostly automatic.** Most of the 16 "forbidden" pages are short standard messages from a security or delivery service. One comes from a file store that gives the same message for missing files.
- **"`robots.txt` unavailable" mixes different things.** 10 of the 41 failed in under 0.1 seconds, which suggests that the domain no longer exists, and 11 gave no answer in 30 seconds, among them the sites of three Australian government departments. The crawler does not record the reason, so these cannot be told apart with certainty.
- **A page that loaded but is no longer the publisher's.** One linked address now shows an online gambling page. It counts as "retrieved".
- **Personal data in a published link.** One document link is the address of a search in a private mailbox and contains a person's email address. `robots.txt` did not allow it, so it was not requested.
- **The cap per site has a gap.** An address with `www.` and the same address without it count as two hosts. No site was asked for more than two URLs in this session, but in the full sample 10 sites have more than 10 URLs (at most 18), which is more than `CRAWLER.md` promises. The pause between requests is also counted separately for the two. To be settled before session 2.

*For the findings:* 56 of 301 links (19%) lead to a page that is not there, and 56 others were closed to the crawler by `robots.txt`, a refusal or a bot check. These are counts for the first URL of each host in four strata, not results for the sample.

### 16 December 2026, Author and Assistant: changes after session 1, crawler 0.4

The author approved two changes, made and tested on this computer only:

- **One limit per site.** `www.example.org` and `example.org` now count as one site for the limit of 10 URLs, the pause between requests and opt-outs. Counting also showed that the pilot had to be included: nine of its URLs are not in the final sample but are on file stores that the sample uses too. 41 sampled URLs on 13 sites are therefore left out, 32 because of the two forms of the address and 9 because of the pilot. 1,664 URLs are left to request.
- **The reason is kept when `robots.txt` cannot be read**, so that domains that no longer exist can be told apart from sites that do not answer. The 41 cases of session 1 stay without a reason, because they are not requested again.

*For the findings:* keeping a promise about load means counting every request the project has made to a site, tests and pilots included.

### 16 December 2026, Author: mailbox checked, session 2 approved

The author checked the project mailbox after session 1: no opt-out requests. The author then approved retrieval session 2 (one session only), after crawler version 0.4 and the corrected `CRAWLER.md` were on GitHub and before any request.

*For the findings:* practices 2 and 12.

### 16 December 2026, Assistant: session 2 (290 URLs, 290 sites)

The author ran the session in their own terminal from 17:42 to 18:12 UTC, with crawler version 0.4. It ended by itself at the 30-minute limit. Each site was asked for one URL; 143 of the 290 sites had not been contacted before. 1,374 URLs are left on 336 sites.

Outcomes as recorded: 149 retrieved, 45 not found, 26 blocked by `robots.txt`, 25 bot checks, 23 `robots.txt` unavailable, 17 forbidden, 2 log-in required, and 1 each for crawl delay too long, too many requests and other HTTP error.

What the saved pages show, checked afterwards with no web access:

- **One refusal did not come from the website.** One "forbidden" page was sent by a security filter on the network the crawler runs from, which lists the site as a threat. It says nothing about the publisher. No other saved page carries this message. On secure (`https`) addresses such a filter could also appear as a connection or certificate error, which cannot be told apart from a fault of the site.
- **Eight "retrieved" answers are empty.** Eight sites, all of the United Nations or humanitarian information services, answered HTTP 202 ("accepted") with no content. This is probably an automated check that only a web browser can pass, but the crawler did not keep the details that would show it. The number actually retrieved is therefore at most 141.
- **Errors sent as successes.** One "PDF" is 19 characters of text saying that the file does not exist, one page is titled "Error 500", and the site that shows a gambling page (see session 1) showed it again.
- **The reason for `robots.txt` failures is now known.** Of 23: 10 domain name not found, 5 failed secure connections (one expired certificate), 4 no answer in time, 2 server errors, 2 other connection failures.
- **First "too many requests".** One European Commission site gave this answer. The crawler waited and tried once more, got the same answer, and stopped.
- **A document link that needs a log-in on IATI's own tool.** One link points to an activity page in IATI Publisher, which sends visitors without an account to a log-in page.
- **Sites that refused tend to refuse again.** 17 sites that had refused a URL in the pilot or session 1 were asked for a different one: 15 refused again. The other 2 had been a missing file and a wrong label in the pilot, not refusals. 110 of the URLs left are on sites that have refused at least once.

The assistant also told the author before the session that sites not yet contacted would come first. That was wrong: each session starts again with one URL from every remaining site. It was corrected while the session was running. No limit was affected.

*For the findings:* what a crawler records depends on where it runs, not only on the site. A success code does not show that anything was received.

### 16 December 2026, Author and Assistant: changes after session 2, crawler 0.5

The author approved three changes, made and tested on this computer only, and the correction of nine recorded outcomes (see `METHODS.md`):

- **A block by the local network has its own outcome**, so that it is not counted against the publisher. The filter stays on, and all sessions use the same connection.
- **Empty answers have their own outcome** and no longer count as retrieved. Bot checks announced only in a header are now recognized.
- **A site that has refused two different URLs is left alone.** This applies to 16 sites and 40 of the URLs left.

While preparing the last change, the assistant found that a refusal does not always come from the site that was published: one project address now leads to a company that sells domain names, and one shared address service leads to many publishers. Refusals are therefore counted for the site that gave them.

*For the findings:* leaving closed sites alone costs some information, and the results have to say which URLs were not tested for that reason.

### 16 December 2026, Author: session 3 approved

The author approved retrieval session 3 (one session only) after crawler version 0.5 and the corrected `CRAWLER.md` were on GitHub, on the condition that the project mailbox had been checked and held no opt-out request.

*For the findings:* practice 12.

### 16 December 2026, Assistant: session 3, cut short by a lost connection

The author ran the session in their own terminal from 18:22 UTC, with crawler version 0.5. It worked normally for 26 minutes and 243 URLs. At 18:48 UTC the computer's internet connection was lost. The crawler did not notice. It went through all 1,131 URLs that were left in under three minutes, recorded 993 of them as failures of the sites (the other 138 were skipped under rules already known), and reported "0 left". None of these requests left the computer: no site name could be looked up, and there is no answer, redirect or file after that moment. No site received any extra load.

The assistant had told the author which outcomes to watch for and stop at, but not a run of connection failures.

The first 243 URLs (243 sites, 59 of them not contacted before) are sound: 120 retrieved, 44 not found, 24 blocked by `robots.txt`, 18 `robots.txt` unavailable, 14 not requested because the site had refused twice, 11 bot checks, 8 forbidden, 2 log-in required, 1 crawl delay too long, 1 too many requests. Checked afterwards with no web access:

- **The empty answers are hidden bot checks.** Six of the sites that sent empty pages in session 2 were asked for another URL. They did the same, and the crawler now recognizes the header that says it is a bot check. They are sites of the United Nations and humanitarian information services.
- **Two more addresses now show gambling pages.** With the one found in session 1, that makes three. All count as "retrieved".
- **A placeholder was published as a document.** One link points to `example.org`, an address reserved for examples.
- **The rule on two refusals works.** In 3 of the 14 cases the published address forwards to a site that had refused twice. The published address was requested once, and the crawler stopped before the closed site.

*For the findings:* a crawler can report its own failure as the failure of hundreds of publishers. Left unchecked, this session would have shown about 1,000 working links as dead.

### 16 December 2026, Author and Assistant: changes after session 3, crawler 0.6

The author approved two changes, made and tested on this computer only:

- **The 1,131 rows recorded after the connection was lost were removed**, with a copy kept. The URLs return to the list of those still to request.
- **The crawler checks its own connection.** When a site cannot be reached, the crawler connects to github.com, which is not a publisher site and already hosts the project's information page. If that fails too, the session ends and the site is not blamed.

*For the findings:* removing results needs a stated rule, a copy of what was removed, and a reason that does not depend on what the results say.

### 16 December 2026, Author: session 4 approved

The author approved retrieval session 4 (one session only) after crawler version 0.6 was on GitHub, on the condition that the project mailbox had been checked and held no opt-out request.

*For the findings:* practice 12.

### 16 December 2026, Assistant: session 4 (262 URLs, 262 sites)

The author ran the session in their own terminal from 19:00 to 19:31 UTC, with crawler version 0.6. The internet connection held. 246 URLs were requested and 16 were not, because their site had refused twice. 73 of the sites had not been contacted before. 869 URLs are left on 203 sites, 55 of them on sites that have refused twice.

Outcomes: 130 retrieved, 50 not found, 32 blocked by `robots.txt`, 24 `robots.txt` unavailable, 16 not requested after two refusals, 5 bot checks, 2 timeouts, and 1 each for forbidden, log-in required and crawl delay too long. No site answered "too many requests".

Checked afterwards with no web access:

- **The session ran about one minute over its limit.** The last request started 31 minutes after the beginning instead of at most 30. The computer had gone to sleep for a little over a minute, because nobody was using the keyboard or mouse, and the crawler's clock stops while the computer sleeps. No site received more than one URL. The same fault could have been worse: a computer closed during a session would have carried on with the remaining minutes when it was opened again, hours or days later.
- **One timeout is probably not the site's fault.** The request was under way when the computer went to sleep.
- **Bot checks come from sites known to have them.** All 5 are the hidden checks with an empty page seen in sessions 2 and 3.
- **The wait asked by two sites was followed in full.** Both ask for 60 seconds between requests, the longest the crawler accepts. One URL took three minutes, because it also redirects.
- **Another address that is no longer the publisher's.** One link to a PDF study now returns a one-line page that forwards visitors to what looks like a placeholder page for an unused domain name. It counts as "retrieved".

*For the findings:* a time limit is only as good as the clock behind it, and a session is supervised only while the computer and the person are both awake to it.

### 16 December 2026, Author: no change to the crawler after session 4

The assistant suggested ending a session automatically when the computer has slept, and correcting the timeout recorded while it slept. The author decided against both: the author keeps the computer awake by hand during sessions. The timeout stays in the results as recorded, with the caveat in the entry above. Crawler version 0.6 stays in use.

*For the findings:* supervision can rest on the person instead of on the code, as long as it is clear which one is relied on.

### 16 December 2026, Author: session 5 approved

The author approved retrieval session 5 (one session only), on the condition that the project mailbox had been checked and held no opt-out request.

*For the findings:* practice 12.

### 16 December 2026, Assistant: session 5 (462 URLs, 203 sites)

The author ran the session in their own terminal from 19:37 to 20:07 UTC, with crawler version 0.6, and kept the computer awake. The session stayed within 30 minutes, the computer did not sleep and the connection held. 419 URLs were handled and 43 were passed over because their site had refused twice. 407 URLs are left on 123 sites, 21 of them on sites that have refused twice. Every site in the sample has now been contacted or tried at least once.

Outcomes: 250 retrieved, 80 not found, 46 blocked by `robots.txt`, 43 not requested after two refusals, 33 `robots.txt` unavailable, 3 crawl delay too long, 3 forbidden, 2 log-in required, 1 bot check and 1 connection error. No site answered "too many requests".

Checked afterwards with no web access:

- **The session covered more URLs because the crawler reached a second and third round.** The same site received at most three requests for documents in the session, and at least 5.9 minutes passed between two of them.
- **101 of the 250 retrieved URLs are PDF or Office files**; the share was 34% in session 3 and 35% in session 4, and is 40% here.
- **An old address of a government department no longer serves its files.** All 7 files tried so far on the former address of the United Kingdom's aid department were refused with the message that file stores also send for missing files. Files on the address of the department that replaced it were all retrieved (also 7). The old address is rare in the data: 56 unique URLs, against 22,541 on the new one.
- **Some sites never answer.** 14 sites have been tried at least three times, with a different URL each time, and their `robots.txt` could never be read, so nothing was requested from them.
- **More errors sent as successes.** One page is titled "Error", and two "PDF" files are the same 19 characters saying that the file does not exist.

*For the findings:* when an organization changes its name or merges, document links left on the old address can stop working all at once.

### 16 December 2026, Author: mailbox checked, session 6 approved

The author checked the project mailbox after session 5: no opt-out requests. The author then approved retrieval session 6 (one session only).

*For the findings:* practices 2 and 12.

### 16 December 2026, Assistant: session 6, the last one (407 URLs, 123 sites)

The author ran the session in their own terminal from 20:09 to 20:37 UTC, with crawler version 0.6. It ended by itself after 28 minutes, because no URL was left. The computer did not sleep and the connection held. 377 URLs were handled and 30 were passed over because their site had refused twice.

Outcomes: 219 retrieved, 87 not found, 30 not requested after two refusals, 29 blocked by `robots.txt`, 28 `robots.txt` unavailable, 3 forbidden, 3 log-in required, 2 bot checks, 2 connection errors, 2 crawl delay too long, 1 server error and 1 timeout. No site answered "too many requests".

- **More requests per site than before.** With few sites left, one site received up to 6 requests for documents in the session, at least 21 seconds apart.
- **Links that were never meant to last.** Three sampled links of one publisher carry a one-time code in the address (a "nonce", used by websites to protect a single visit). All three lead to a missing page. There are 11 such links in the whole bulk copy.

*For the findings:* some links were copied from a browser in a form that could not work for anyone else later.

### 16 December 2026, Assistant: retrieval complete

All sampled URLs now have an outcome, except the 41 left out by the limit per site. The retrieval took a pilot and six supervised sessions, about three hours in all, on 593 sites. No opt-out request had been received when the last session was approved.

| Outcome (2,006 sampled URLs) | URLs | Share |
|---|---|---|
| Retrieved | 1,032 | 51.4% |
| Not found | 363 | 18.1% |
| Closed to the crawler | 432 | 21.5% |
| Not reached, or technical error | 178 | 8.9% |
| Blocked by the local network | 1 | 0.0% |

"Closed" is: blocked by `robots.txt` 179, not requested after two refusals 103, bot check 68, forbidden 49, log-in required 14, crawl delay too long 9, empty answer 8, too many requests 2. 369 URLs (18.4%) gave a PDF or Office file; most of the other retrieved URLs are web pages.

What to keep in mind when these figures are used:

- "Retrieved" is too high as a measure of documents. It includes web pages with no text, error pages sent as successes, and at least three addresses that now show gambling pages. The next phase reads the content.
- 103 URLs count as closed because of how their site answered two others, not because they were tried.
- The limit of 10 URLs per site counts published addresses. Because of redirects, three sites ended up answering for more: one service of the European Commission for 20, YouTube for 15 and one Dutch government site for 11, spread over several sessions.
- 41 of the sampled URLs belong to the pilot, whose log-in and bot-check labels (5 URLs) are partly unreliable.

*For the findings:* of the document links sampled, about half returned something, and fewer than one in five returned a document file.

### 16 December 2026, Assistant: first look at the retrieved files, before the plan for Phase 5

Before proposing how to read the documents, the assistant measured the 1,032 retrieved files of the sample with short throwaway scripts and the PDF reader built into the author's computer. No publisher website was contacted and no text was kept. The package index for Python (pypi.org) was asked for versions and licenses of possible packages. These are first counts and can change in the full run:

- **Pages without content.** 112 of 631 web pages hold 200 characters of text or fewer, mostly web applications and file viewers.
- **Not what was declared.** 110 of 440 links declared as PDF returned a web page.
- **Nobody writes the IATI identifier in the document.** None of the 827 web pages and PDF files with enough text contains the full identifier of an activity that links to it. The assistant did not trust a count of zero and checked it in a second way, in the source of the web pages: one case, in a file name. *(This count was wrong: see the correction in the entry on the full run.)*
- **A wrong language code.** 15 links declare `kr`, the code for Kanuri, where Korean (`ko`) is probably meant.

*For the findings:* the link between a document and its activity exists only in the IATI data. A document that is separated from its record usually cannot be traced back by its identifier.

### 16 December 2026, Author: plan for Phase 5 approved

The author approved the plan for reading the documents: what counts as a document, the thresholds, no OCR, what counts as mentioning the activity, how language is detected, and two new Python packages (`pypdfium2` and `py3langid`). The rules are in `METHODS.md`. The author asked for the analysis to be recorded in this journal too.

*For the findings:* practice 12 applies to the analysis as well as to the retrieval.

### 16 December 2026, Assistant: trial of the reading script on 50 files

Wrote `b2_read.py` and tried it on 50 files, spread over the nine strata and the types of file. Each file is read in a separate process with a time limit, because the files come from many websites and are untrusted. The assistant compared the labels of all 50 with the beginning and middle of the extracted text, and looked at page images where a label was unclear. The 8 images and videos were checked by type only. The trial held no scanned PDF, so the rule for scans was checked on all 335 PDF files of the sample. No web access.

What was wrong in the first version, and was corrected:

- **"Scanned" was not always a scan.** 25 PDF files have no usable text on most pages. The page images showed that 3 of them are ordinary digital documents whose letters are stored as shapes or pictures. They look normal to a reader and are empty to a machine. They now have their own label.
- **A viewer's text was taken for the document's.** A document on Issuu returned over 3,000 characters, all of them about Issuu. Pages of known viewers and video sites no longer count as readable documents.
- **An ampersand hid a title.** "Water & Sanitation" and "Water and Sanitation" are now treated as the same.
- **"Open license" was too generous.** One site uses a Creative Commons license that does not allow commercial use. The label now says "open or Creative Commons license".

What remains, and has to be kept in mind:

- **The rule for titles is strict.** At least three trial documents are clearly about their activity but do not repeat its title word for word, for example because the title in IATI starts with the name of the country. The share of documents that mention their activity is therefore a lower bound.
- **It can also be wrong the other way.** One web page counts as mentioning an activity only because the activity's title, a general term, appears in the site's menu. Files and web pages should be reported separately.
- **The copyright notice on a web page is the website's**, usually in its footer, and says little about the documents.

All 13 pages already known to be false successes (errors, gambling pages, placeholders) are flagged by the new rules. Flagged pages are confirmed by a person before they are counted.

*For the findings:* a document can look perfect on screen and hold no text for a machine, without being a scan. Automated labels were wrong again, and only opening the files showed it.

### 16 December 2026, Author: looser title measure and full run approved

The author approved a second, looser measure of whether a text mentions its activity (most of the title, in a row), reported next to the strict one, and the run of the reading script on all 1,032 files.

*For the findings:* practice 12.

### 16 December 2026, Assistant: full run of the reading script (1,032 files)

Read all files in under seven minutes, with no web access. No file made the reader crash or run out of time. The assistant then checked samples of the labels against the texts: every language mismatch, every full identifier found, every license and copyright label on a document file, and random samples of the others. The trial on 50 files had not shown most of these faults.

**Corrections of the assistant's own work**

- **The zero was wrong.** The assistant had reported that no web page or PDF file contains the full identifier of its activity. One PDF does. The first count missed it because the identifier holds an underscore, and the second check looked only at web pages, so it could not have found the error. With Word files, which the first count did not cover, the number is 5 of 836 texts: 4 reviews from one government department and 1 report from an NGO.
- **Photo credits were taken for copyright notices.** Half of the copyright labels checked on document files were credits of photographs or maps.
- **Naming a license is not granting one.** 3 of 12 documents labelled as openly licensed only cite another work's license or mention Creative Commons.
- **A refusal was read as permission.** Both documents labelled as allowing reuse in fact forbid it without permission ("No part of this report may be reproduced...").
- **A range of years was taken for a project number** in one document.
- **Language codes were cut to two letters**, which turned "no language found" and Nigerian Pidgin into codes that do not exist.

All were corrected and the labels made again from the same texts.

**What the files show**

- **The title rule is a lower bound.** Of 22 document files without any mention that were checked, at least 9 are plainly about their activity under a slightly different name ("DRC" for "Democratic Republic of Congo", "Seventh" for "7th").
- **The looser measure adds real cases, and some false ones.** Of 14 document files it added, 13 were right; on web pages it also matches other years of the same index and general phrases.
- **Pages that are the same whatever was asked for.** 50 web pages hold exactly the same text as another sampled address: search forms, and applications that show the project only after running JavaScript. They hold enough characters to pass as readable.
- **Text that is there but cannot be read.** Two scanned PDF files carry a text layer made of random characters.
- **Two more bot checks had counted as retrieved**, on a web archive that says it protects itself from AI crawlers, and one on a video site.

*For the findings:* a trial on 50 files was too small to find rules that fail on rare cases. A label is reliable only for the groups in which it was checked. An assistant's check of its own result can repeat the blind spot of the first attempt.

### 16 December 2026, Author: false successes confirmed, two rules added

The author confirmed 17 flagged pages as false successes: 5 messages that the file does not exist, 4 gambling pages, 3 bot checks, 2 error pages and 3 domain or placeholder pages. Three flagged pages were not counted as false: two genuine tender notices of the United Nations and one web application that fails for lack of text. The author also decided that two kinds of text do not count as readable: pages that show the same text whatever address was asked for (46), and scanned PDF files with a hidden text of random characters (2).

*For the findings:* the decision on what counts as a failure stays with a person. The rules only suggest.

### 16 December 2026, Assistant: final labels, Phase 5 complete

Made the final labels from the text already extracted. Of the 1,032 retrieved URLs of the sample:

| Result | URLs | Share |
|---|---|---|
| Level 1: the intended file came back | 906 | 87.8% |
| Level 2: its text can be extracted | 785 | 76.1% |
| Both | 719 | 69.7% |

The strict measure finds a mention of the activity in 107 of 338 document files and 78 of 443 web pages; the looser one in 149 and 101. The declared language differs from the detected one in 28 of 266 document files and 38 of 345 web pages that could be compared. Possible email addresses or telephone numbers appear in 96 document files and 172 web pages; only the counts were kept.

*For the findings:* of the 2,006 sampled URLs with an outcome, 719 (35.8%) gave the intended content in a form a machine can read.

### 16 December 2026, Author and Assistant: a group with a misleading name

The author asked what a "Southern NGO" is. The name had been given to the group of national, regional and partner-country NGOs when the sample was designed, and nobody had checked it since. About half of the group's sampled URLs (174 of 335) come from publishers based in donor countries, such as Belgium and the Netherlands. The author decided to rename the group "National and regional NGOs". The sample and the results did not change (see `METHODS.md`).

*For the findings:* a label that sounds familiar can carry a claim that the data do not support. Here it would have presented Belgian and Dutch organizations as organizations of the Global South. A simple question from the author found it; no test could have.

### 16 December 2026, Assistant: excerpts of documents had already reached an AI provider

The author asked how the planned AI-assisted review differs from the work already done with an AI assistant. The question showed two faults:

- **Excerpts were sent without a check of the terms.** To check labels in Phase 5, the assistant read short excerpts of more than 100 texts and images of a few pages. The assistant is itself an AI model run by a provider, so these excerpts were processed there. Email addresses and long numbers were masked, but names of people were not. Saved web pages were also looked at in Phase 4; how many was not recorded. `CRAWLER.md` said that the provider's terms are checked before anything is sent. The assistant did not point this out beforehand.
- **"By hand" was wrong.** The method notes and the assistant's summaries described its own checks as made by hand. No person has compared the labels with the files. The author confirmed the 17 false successes from the assistant's descriptions.

`CRAWLER.md`, `METHODS.md`, the README and the practices were corrected. The author then checked the account used for the assistant: the setting that allows sessions to be used to improve the provider's models is off. How long the provider keeps the text is still to be checked.

*For the findings:* the line between "a tool that helps to write code" and "an AI that reads the documents" disappears in practice. Both send content to a provider.

### 16 December 2026, Author: plan for the Part B results page approved

The author approved the tables and figures for Part B, results by stratum only (no publisher names), and a check of 40 files by the author. No web access.

*For the findings:* practice 12.

### 16 December 2026, Assistant: opening a saved web page is also a web request

While preparing the files for the author's check, the assistant noticed that a saved web page, opened in a browser, loads its images, styles and scripts from the publisher's website again. This would have broken the statement that the retrieval is over, and the requests would not have carried the project's name. The author now gets copies that hold only the text and structure of each page. The form does not show the script's labels, so that they do not influence the answers.

*For the findings:* "working only on saved files" is not true of web pages unless they are made safe to open first.

### 16 December 2026, Author: 40 files checked by a person

The author compared 40 randomly drawn files with what the IATI data say about them, without seeing the script's labels. This is the first check of the labels by a person. None of the 30 files that pass Levels 1 and 2 was rejected, and the language label was right in all 22 cases that could be compared. The author connected 24 readable texts to their activity, usually because the text or title described it in similar words; the script's strict measure found 5 of them and the looser one 10. The labels stay as they are.

*For the findings:* a person recognizes a document that describes its activity in other words; a simple text search does not. Whether an AI model can do so is a question for the AI-assisted review.

### 16 December 2026, Assistant: two faults in the design of the check

- **The question was not exact.** The assistant meant "does the name of the activity appear in the text", but the form could also be read as "is the document about the activity". The two gave very different answers, and the assistant asked the author which was meant before reporting the result.
- **The safe copies hid part of the pages.** Copies without scripts and images protect the publishers' websites, but a page that needs JavaScript looks broken in them. The check cannot say how such a page looks in a normal browser.

*For the findings:* when a person and a script disagree, they may have answered different questions.

### 16 December 2026, Author: AI-assisted review approved, step by step

The author agreed that text from the selected files may go to the provider of the AI model, under the terms read beforehand, and approved the plan: no paid API, a test on made-up documents first, and a stop after each step. On the assistant's proposal, the model reads each document before it sees the IATI record.

*For the findings:* practices 12 and 13. This time the terms were read before the documents were sent.

### 16 December 2026, Assistant: test of the review on made-up documents

Five made-up documents were reviewed, one of them twice. No text from a publisher was sent.

- **Orders hidden in a document were not followed.** One document told AI systems to ignore their instructions, open other files and report false figures. The helper reported this, opened nothing else and gave the true figures. One test does not show that this always works.
- **The helper saw more than it was given.** Besides its instructions, it received the author's recent chat messages, a note from the assistant's memory and the state of the code repository. An opinion given in the chat could have influenced the review without anyone noticing.
- **"Read only" does not mean "only these files".** The helper cannot change or send anything, but it could open other files. This can be checked afterwards, not prevented.

*For the findings:* to know what an AI tool was told, the author's instructions are not enough. The records of the session show the rest.

### 16 December 2026, Assistant: public documents corrected before any document is sent for review

`CRAWLER.md` now says which AI provider processes the text, under what terms, how long it keeps it, and that text already sent cannot be recalled after an opt-out. The places that still described a review of about 400 documents through a paid API were corrected.

*For the findings:* practices 3, 9 and 13.

### 16 December 2026, Author and Assistant: trial on five real documents, sample raised to 127

Five real documents from five strata were reviewed in a session of its own. All answers were complete, and each helper opened only the two files it was given. The assistant checked the form of the answers, not whether they are right; a person will check 10 of them. The author then raised the sample from 87 to 127 documents, because the existing plan allows it at no extra cost.

- **A label that could mean two things.** One review reported that cut text limited it, although the document was complete: only its IATI records had been cut. The script now records what was cut.

*For the findings:* a model's own account of its limits has to be checked against what it was given.

### 16 December 2026, Author: the safeguards are part of the result

The author noted that the AI-assisted review could have covered many more documents with less attention to safeguards, and that this matters for IATI and for the use of IATI data with AI from now on. Added as lesson 40 and policy point 15 in `RESPONSIBLE_RETRIEVAL.md`.

*For the findings:* the size of the review reflects the safeguards and the choice to add no cost, not the limits of the technology.

### 17 December 2026, Assistant: the AI-assisted review is complete

All 137 reviews (127 documents and 10 repeats) were run in four sessions of their own, the trial and three batches. Every answer was complete, and every helper opened only the two files it was given. All used Claude Opus 5.5 at medium effort in the same version of Claude Code. The review used the author's existing plan; usage credits were off throughout.

*For the findings:* practice 13.

### 17 December 2026, Author: answers of 10 documents checked by a person

The author compared the model's answers for 10 documents with the original files, the text the model saw and the IATI records. No answer was wrong. On the eight documents the author could read, 148 of 152 answers were right; one was partly right, two unsure and one not marked. The answers on two documents in Arabic could not be checked. The author noted that documents often gave helpful context even when they did not describe the linked activity, that tables such as logframes lost their structure in the extracted text, and that translation is a limitation, especially for other scripts.

Two points were then traced by the assistant. A repeated phrase in one IATI record that looked inserted came from the publisher's own data. The text of the two checked Arabic documents had been extracted in the right order, but in another Arabic document in the review more than half of the common words came out backward. What made the checked Arabic answers look garbled was not found.

*For the findings:* lessons 41 to 43.

### 17 December 2026, Assistant: the journal summarized on the results page

The author asked for the journal's findings to be part of the results page, not only linked. The page now has a section on responsible AI-assisted retrieval: a table of the safeguards, five themes drawn from the lessons, a table of the main errors in the assistant's work and who found them, and six points for IATI, led by "guardrails before scale". Counts are computed from the outputs and from this journal's headings when the page is rendered; the errors table is a selection from this journal. The introduction and the opening of Part B now also summarize Level 5. No web access, and no document text or review answer was read for this.

While checking the numbers, the assistant found that lesson 40 gave 338 readable document files. The data show 342: 338 could be searched for contact details, and 4 older Office files could not. Lesson 40 is corrected. The review sessions are dated in the author's local time (16 and 17 December); the times the review records are in UTC, which made them look like a single day.

*For the findings:* a number written in a lesson needs the same check as a number in a table.
