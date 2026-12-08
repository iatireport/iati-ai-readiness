# Responsible AI-assisted document retrieval

Part B retrieves a sample of the documents that IATI publishers link to, and an AI model reviews a subsample of them. This was done with an AI assistant, so the retrieval is itself a test case. It shows what responsible, AI-assisted use of IATI documents requires in practice, and what still stands in the way. This file records how the retrieval is done and why. It is also where the lessons for IATI are collected. What actually happens during the crawl is recorded in [`retrieval_journal.md`](retrieval_journal.md).

The experience is part of the findings. Every practice below is reported in the results, and the last section lists the points that could go into a future IATI policy on AI and automated access to data and documents.

## Who does what

| Role | Who | What it does |
|---|---|---|
| Author | The report author | Sets the method, approves every step that touches a website or a paid service, answers the contact address, and is responsible for the results |
| AI coding assistant | Claude Code (Anthropic), working in the author's project folder | Writes and runs the scripts, documents decisions and keeps the journal. It makes no request to a publisher website and no paid AI call without the author's explicit approval |
| Crawler | `b1_sample_retrieve.py`, a plain Python script | Requests each sampled URL once and records what happens. It is not an AI agent: it does not browse, follow links or decide what to fetch |
| AI reviewer | An AI model through a paid API (`b3_ai_review.py`) | Reviews the extracted text of a subsample of documents against the IATI record |

All requests to publisher websites go through the crawler, which identifies the project. The assistant's own web tools are not used on publisher websites, because they identify themselves under the AI provider's name, not this project's, and do not follow the rules below.

## Practices

Each practice says what is done, why, what is recorded as evidence, and whether it is proposed as a point for an IATI policy on AI and automated access (last column).

| # | Practice | What is done | Why | Evidence recorded | Policy point |
|---|---|---|---|---|---|
| 1 | Identify the crawler | Every request carries a user agent with the project name, version, a link to [`CRAWLER.md`](../CRAWLER.md) and a contact address, and the same address in the HTTP `From` header | Website administrators can see who is accessing their site and why, and can ask questions or object instead of only blocking | User agent form in the run manifest (address replaced by `<contact>`) | Yes |
| 2 | A contact address that is read | A dedicated project address, given in [`CRAWLER.md`](../CRAWLER.md). Checked daily during each crawl and weekly for three months after | Identification is only useful if someone answers | Messages received and answered, by type, in the journal (no names or message text) | Yes |
| 3 | Information page | [`CRAWLER.md`](../CRAWLER.md): what, why, when, how much, how to opt out | Administrators need one plain page | The page, in the repository | Yes |
| 4 | Tell IATI first | The IATI Secretariat was informed before the crawl | Publishers may contact IATI; the IATI Terms of Service ask users not to place an unreasonable load on services | Date in the journal | Yes |
| 5 | Obey `robots.txt` | Rules for the crawler's name and for all crawlers (`*`) are followed. A URL disallowed by `robots.txt` is not requested | It is the site's stated wish about automated access | Outcome "blocked by robots.txt" per URL | Yes |
| 6 | Limit the load | One request at a time; at least 2 seconds between requests to the same host, or the site's `Crawl-delay` if longer; when a site answers "too many requests" (HTTP 429) or "unavailable" (503), wait as asked and try only once more | Not to place an unreasonable load on publisher servers | Time of each request; 429 and 503 counts | Yes |
| 7 | Limit what is taken | Give up after 30 seconds without an answer, and after 5 minutes for any download; downloads stop above 50 MB; each sampled URL requested once; no links followed beyond redirects | Take only what the analysis needs | Size, time and redirects per URL | Yes |
| 8 | No circumvention | No log-in, no solving of CAPTCHAs or bot challenges, no imitation of a web browser, no paywalls, no retry from other addresses. A blocked URL is recorded as blocked | Access controls express the publisher's choice. An AI tool that bypasses them is not responsible use. A block is itself a finding at Level 1 | Outcome per URL: forbidden (403), login required, bot challenge, and so on | Yes |
| 9 | Honor opt-outs | A host that asks to be left out is added to `EXCLUDED_HOSTS` in `config.py`, never requested again, and its stored files are deleted on request | Respect for the publisher's wish | Count of excluded hosts and URLs in the results; date in the journal; host names only | Yes |
| 10 | Keep files private and temporary | Files are stored only on the author's computer (`cache/`, never committed), not redistributed, and deleted after the working paper is final | Documents keep their own terms; publishing them is not ours to do | Retention date in `CRAWLER.md` | Yes |
| 11 | Protect personal data | Only counts of possible personal data (email addresses, telephone numbers) are recorded, never the data. The contact address never appears in outputs, logs or the results page | Documents may hold personal data that was not meant for reuse | Counts per document; a check that stops a run if the contact address is in any output | Yes |
| 12 | A human approves each step | No request to a publisher site and no paid AI call without the author's explicit approval; a pilot of 50 URLs before the full sample | An AI assistant can act fast and at scale. Approval gates keep a person accountable | Approvals in the journal | Yes |
| 13 | Limited, recorded AI review | Only a subsample (about 400 documents, truncated text) is sent to the AI model; the prompt, model version and raw responses are saved; 10% are checked by hand. The provider's terms on use of the data sent are checked before any call | So the review can be checked and repeated, and documents are not used for more than the review | Prompt file, model version, responses, manual check | Yes |
| 14 | Be open about the method | Code, method decisions, this file and the journal are public | Others can check, repeat or object | The repository | Yes |

## What the crawl records as findings

The crawler records one outcome per URL. These outcomes are results in their own right, because an AI tool working for IATI users would meet the same barriers:

- **Allowed and retrieved**: the file or page returned, its type and size.
- **Blocked by `robots.txt`**: the site asks automated tools not to access the URL.
- **Refused**: forbidden (403), login required (401 or a login page), bot challenge or CAPTCHA page, too many requests (429).
- **Not found or gone**: 404, 410, or a domain that no longer exists.
- **Technical failure**: timeout, connection or certificate error, file above the size limit.
- **Redirected**: to another address, possibly a general home page instead of the document.
- **Excluded on request**: the host asked to be left out.

These are summarized by publisher group in the Part B section of the results page, next to the notes in the journal.

## Points for an IATI policy on AI and automated access

This list grows as the work goes on. Each point comes from a practice above or from something that happened during the crawl (journal entry in brackets).

1. **Identification.** Automated tools that access IATI data or the documents IATI publishers link to should identify themselves, with a contact address that is read and an information page (practices 1 to 3).
2. **Notice.** Research or AI projects that crawl publisher documents at scale could tell the IATI Secretariat beforehand (practice 4).
3. **Respect for publisher controls.** `robots.txt`, rate limits and access controls should be followed, never bypassed, including by AI agents (practices 5, 6 and 8).
4. **Opt-out route.** Publishers need a simple way to ask to be left out, and it should be honored and reported (practice 9).
5. **Document terms.** IATI dataset licenses cover the IATI data, not the linked documents. Guidance could ask publishers to state reuse terms for documents, including use by AI tools (Part A, Table A6; practice 10).
6. **Personal data.** Guidance on personal data in documents published through IATI links, and on how AI tools should handle it (practice 11).
7. **Human oversight.** AI-assisted use of IATI documents should keep a named person accountable, with approval before actions that affect other organizations' systems (practice 12).
8. **Transparency of AI review.** When an AI model interprets IATI documents, the model, instructions and checks should be recorded so the results can be verified (practice 13).
