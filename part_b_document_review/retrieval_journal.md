# Retrieval journal

A dated record of what happens when this project accesses the web: approvals, requests, blocks, messages from website administrators, opt-outs and anything unexpected. It is written by the author and by the AI coding assistant (Claude Code) as things happen, and it is part of the findings on responsible AI-assisted retrieval (see [`RESPONSIBLE_RETRIEVAL.md`](RESPONSIBLE_RETRIEVAL.md)).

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

