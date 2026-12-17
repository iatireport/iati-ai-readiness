# Responsible AI-assisted document retrieval

Part B retrieves a sample of the documents that IATI publishers link to, and an AI model reviews a subsample of them. This was done with an AI assistant, so the retrieval is itself a test case. It shows what responsible, AI-assisted use of IATI documents requires in practice, and what still stands in the way. This file records how the retrieval is done and why. It is also where the lessons for IATI are collected. What actually happens during the crawl is recorded in [`retrieval_journal.md`](retrieval_journal.md).

The experience is part of the findings. Every practice below is reported in the results, and the last section lists the points that could go into a future IATI policy on AI and automated access to data and documents.

## Who does what

| Role | Who | What it does |
|---|---|---|
| Author | The report author | Sets the method, approves every step that touches a website or sends documents to an AI model, answers the contact address, and is responsible for the results |
| AI coding assistant | Claude Code (Anthropic), working in the author's project folder | Writes and runs the scripts, checks samples of the results, documents decisions and keeps the journal. What it reads for these checks is processed by its provider. It makes no request to a publisher website and starts no AI review without the author's explicit approval |
| Crawler | `b1_sample_retrieve.py`, a plain Python script | Requests each sampled URL once and records what happens. It is not an AI agent: it does not browse, follow links or decide what to fetch |
| AI reviewer | Claude Opus 5.5 (Anthropic), run inside Claude Code on the author's existing plan, not through a paid API. A fresh helper for each document, with fixed instructions ([`prompts/review_v1.md`](../prompts/review_v1.md)) and permission only to read files | Reads the extracted text of one document, then compares it with the IATI record. `b3_ai_review.py` prepares the texts and collects the answers; it calls no AI model |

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
| 6 | Limit the load | One request at a time; at least 2 seconds between requests to the same site (with and without `www.`), or the site's `Crawl-delay` if longer; when a site answers "too many requests" (HTTP 429) or "unavailable" (503), wait as asked and try only once more | Not to place an unreasonable load on publisher servers | Time of each request; 429 and 503 counts | Yes |
| 7 | Limit what is taken | At most 10 URLs on any one site (with and without `www.` counted as one); give up after 30 seconds without an answer, and after 5 minutes for any download; downloads stop above 50 MB; each sampled URL requested once; no links followed beyond redirects | Take only what the analysis needs | Size, time and redirects per URL | Yes |
| 8 | No circumvention | No log-in, no solving of CAPTCHAs or bot challenges, no imitation of a web browser, no paywalls, no retry from other addresses. A blocked URL is recorded as blocked. After two refusals, a site is not asked for any more URLs | Access controls express the publisher's choice. An AI tool that bypasses them is not responsible use. A block is itself a finding at Level 1 | Outcome per URL: forbidden (403), login required, bot challenge, and so on | Yes |
| 9 | Honor opt-outs | A host that asks to be left out is added to `EXCLUDED_HOSTS` in `config.py`, never requested again, and its stored files are deleted on request | Respect for the publisher's wish | Count of excluded hosts and URLs in the results; date in the journal; host names only | Yes |
| 10 | Keep files private and temporary | Files are stored on the author's computer (`cache/`, never committed), not redistributed, and deleted after the working paper is final. The records that Claude Code keeps on the same computer also hold document text and are deleted with them. Excerpts read by the AI coding assistant were processed by its provider (lesson 34) | Documents keep their own terms; publishing them is not ours to do | Retention date in `CRAWLER.md` | Yes |
| 11 | Protect personal data | Only counts of possible personal data (email addresses, telephone numbers) are recorded, never the data. The contact address never appears in outputs, logs or the results page. Temporary signed download links are shortened before they are written to the outputs | Documents may hold personal data that was not meant for reuse | Counts per document; a check that stops a run if the contact address is in any output | Yes |
| 12 | A human approves and watches each step | No request to a publisher site and no AI review of documents without the author's explicit approval; a pilot of 50 URLs before the full sample; retrieval only in sessions of at most 30 minutes, each started and watched by the author, never left running unattended | An AI assistant can act fast and at scale. Approval gates keep a person accountable | Approvals in the journal | Yes |
| 13 | Limited, recorded AI review | Only a subsample (fewer than 150 documents, at most the first 30,000 characters of each) is sent to the AI model, without files that hold a possible email address or telephone number. The instructions, model version and exact answers are saved; 10 answers are checked by a person, and 10 documents are reviewed twice. The provider's terms on use of the data sent were read before the review and are given in [`CRAWLER.md`](../CRAWLER.md) | So the review can be checked, and documents are not used for more than the review. It cannot be repeated exactly (see `METHODS.md`) | Instructions, model version, exact answers, files opened by each helper, check by a person | Yes |
| 14 | Be open about the method | Code, method decisions, this file and the journal are public | Others can check, repeat or object | The repository | Yes |

## What the crawl records as findings

The crawler records one outcome per URL. These outcomes are results in their own right, because an AI tool working for IATI users would meet the same barriers:

- **Allowed and retrieved**: the file or page returned, its type and size.
- **Blocked by `robots.txt`**: the site asks automated tools not to access the URL.
- **Refused**: forbidden (403), login required (401 or a login page), bot challenge or CAPTCHA page, too many requests (429).
- **Not found or gone**: 404, 410, or a domain that no longer exists.
- **Technical failure**: timeout, connection or certificate error, file above the size limit.
- **Redirected**: to another address, possibly a general home page instead of the document.
- **Empty answer**: the site reports success but sends nothing.
- **Not requested after two refusals**: the site had already refused two other URLs.
- **Blocked by the local network**: a filter on the crawler's own network, not the site's answer.
- **Excluded on request**: the host asked to be left out.

These are summarized by publisher group in the Part B section of the results page, next to the notes in the journal.

## Lessons learned so far

What this exercise has shown about using AI tools to retrieve IATI documents responsibly. Each lesson points to a dated entry in [`retrieval_journal.md`](retrieval_journal.md) (8 December 2026 unless stated).

1. **Settle identification before the first request.** The contact address, information page and notice to IATI had to exist before any request, and the information page had to be public, because every request links to it.
2. **An AI assistant has its own web identity.** Its built-in web tools identify themselves under the AI provider's name, not the project's. Publisher sites are reached only through the identified crawler.
3. **Stated practices slip by habit.** The assistant checked two GitHub links with a user agent that imitates a browser, against practice 8, and noticed only afterwards. Practices must apply to every request, and be checked.
4. **Polite rules can conflict.** "Wait and retry when a site is busy" first overrode "do not press a site that refuses automated access". Only local testing showed it.
5. **Test locally before any real request.** Tests on a server on the same computer found two flaws in the assistant's own rules (one before the pilot, one after), without touching any website. The pilot found two more.
6. **"Retrieved" is not "usable".** In the pilot, 18 of 37 retrieved URLs were web pages, half of them empty shells of web applications that need JavaScript, plus videos, folders and viewers.
7. **Social media and file-sharing links are not documents.** Links to Facebook, YouTube, LinkedIn or Flickr, and to Google Drive, SharePoint, Dropbox or Issuu, are published as documents. Social media platforms close themselves to crawlers, and file-sharing links depend on settings that can change. File-sharing links are common: about 3,000 unique URLs in the bulk copy.
8. **Automated labels need a person.** Two of the assistant's rules labelled pages as log-ins or bot checks that probably were not. Every page received is now kept so that labels can be checked before they are reported.
9. **One site's settings can set the pace.** One platform's crawl delay would have made the crawl last about 8 hours. A cap of 10 URLs per host keeps the load on every site small and the sessions short.
10. **The load falls on shared platforms.** Many small publishers' documents sit on a few platforms (AidStream, Akvo RSR, IATI Publisher, Google Drive). Their settings for automated access matter for many publishers at once, and IATI's own publishing tool is one of them.
11. **Some publishers close their document hosts.** One government publisher's document server asks all crawlers to stay out. Whether this is intended for documents linked from open IATI data is a question for the publisher.
12. **Supervision means watching, not only approving.** The pilot was approved but run in the background. Retrieval now runs only in short sessions that the author starts, watches and ends.
13. **Outputs can carry things that look like credentials.** Temporary signed download links ended up in the outputs and are now shortened.
14. **Passing tests do not show that the rules are followed.** All tests passed, yet the crawler could miss a site's `robots.txt` block because of an invisible mark at the start of the file. Permission rules need tests with the irregular files that real sites publish, and a fresh check before each new stage (16 December 2026).
15. **Public statements about a crawler have to be checked against the code.** The information page promised one `robots.txt` request per site, but the crawler reads the file again in each session. The page was corrected before any session ran (16 December 2026).
16. **A limit "per site" needs a definition.** The crawler counted `www.example.org` and `example.org` as two sites, so a few sites could have received more requests than promised. Found after session 1 and corrected before any site went over the limit (session 1, 16 December 2026).
17. **A link that works can lead to the wrong content.** A linked address now shows a gambling page, and the crawler counts it as retrieved. A successful answer does not show that the page is still the publisher's (session 1, 16 December 2026).
18. **Links themselves can hold personal data.** One published link contains a person's email address. Checks for personal data have to cover the links, not only the documents (session 1, 16 December 2026).
19. **The crawler's own network can distort the results.** A security filter on the local network blocked one site, and the crawler recorded it as a refusal by the publisher. Refusals have to be checked for their source before a publisher is described as closed (session 2, 16 December 2026).
20. **A success code can come with nothing.** Eight sites answered "accepted" with an empty page, and one "PDF" was a short error message. Success has to be judged from the content, not the code (session 2, 16 December 2026).
21. **A site that refuses once usually refuses again.** 15 of 17 sites refused a second, different URL. Asking a closed site for more documents adds load and little information (session 2, 16 December 2026).
22. **A crawler has to know when the fault is its own.** When the computer lost its internet connection, the crawler recorded about 1,000 links as dead in under three minutes. A tool that judges other organizations' links must first check its own connection; the crawler now does (session 3, 16 December 2026).
23. **Abandoned addresses are taken over.** Three published addresses now show gambling pages. Anyone, or any AI tool, that follows the link from open IATI data arrives there (sessions 1 and 3, 16 December 2026).
24. **A limit can fail without anyone noticing.** The computer fell asleep during a session, the crawler's clock stopped with it, and the session ran a minute over its 30-minute limit. Limits have to be checked afterwards against the recorded times, not assumed (session 4, 16 December 2026).
25. **Documents can be lost when an organization changes.** All 7 files tried on the address of a government department that no longer exists were refused, while files on its successor's address were retrieved. Links need to be moved along with the files (session 5, 16 December 2026).
26. **Redirects can move the load.** The limit of 10 URLs per site counted the published addresses, but several addresses can lead to the same site. One site ended up answering for 20. A limit should also count where requests end (all sessions, 16 December 2026).
27. **Some links could never work for others.** Addresses with one-time codes, private mailbox searches and an example address were published as documents. They could be caught by a simple check before publishing (sessions 1 to 6, 16 December 2026).
28. **A document can look normal and still be empty to a machine.** Some digital PDF files store their letters as shapes or pictures. The first rule called them scans; only looking at the pages showed the difference (trial of the reading step, 16 December 2026).
29. **Text on a page is not always the document's text.** Viewers and web platforms return thousands of characters about themselves, and website footers carry the site's copyright notice, not the document's. An AI tool could take either for the content (trial of the reading step, 16 December 2026).
30. **A second check must be able to find the error.** The assistant reported that no document contained its activity's full identifier, and confirmed it with a check that looked only at web pages. The full run found five. A check that shares the blind spot of the first attempt proves nothing (16 December 2026).
31. **Documents are almost never marked with their identifier.** 5 of 836 readable texts contain the full IATI identifier of an activity that links to them. A document separated from its record can rarely be traced back (full run, 16 December 2026).
32. **Words about licenses can be read backwards.** Simple rules took "no part may be reproduced" for permission, and photo credits for copyright notices. An AI tool that decides by such signs whether it may reuse a document can get the answer exactly wrong (full run, 16 December 2026).
33. **Names of groups need checking too.** A group called "Southern NGOs" held mostly URLs from publishers in donor countries. The numbers were right and the name was wrong (16 December 2026).
34. **An AI assistant that checks files also sends them to its provider.** The project had planned to check the provider's terms before the AI review, but the coding assistant had already read excerpts of the documents to check its own rules. Nobody had counted that as sending data. The rule has to cover every AI tool that sees the content, not only the planned one (16 December 2026).
35. **"Checked by hand" has to say whose hand.** The assistant called its own checks "by hand". A check by an AI model is not a check by a person, and reports must not confuse the two (16 December 2026).
36. **A saved web page still reaches the website when it is opened.** A browser loads its images and scripts from the publisher again, under the browser's identity. Pages have to be reduced to their text before a person checks them (16 December 2026).
37. **A person and a script can answer different questions.** Asked whether a document names its activity, the author recognized 24 texts, often by similar words; the script's word-for-word search found 5. Neither was wrong. A low automated score says what a simple tool can connect, not what the document is about (16 December 2026).
38. **An AI tool is told more than its instructions.** In a test on made-up documents, each helper also received the author's recent chat messages, a note from the assistant's memory and the state of the code repository. Remarks about the documents in the chat could influence a review that looks independent. The review has to run in a session of its own, and its records have to be checked (16 December 2026).
39. **An opt-out cannot recall what an AI provider already has.** The project can delete its own files, but text already sent stays with the provider for the period in its terms. Publishers have to be told this before documents are sent, not after (16 December 2026).
40. **Guardrails limit the scale, and that is a choice.** The AI review could have been much larger. 338 document files were readable and 242 met the rules for the review; 127 are reviewed. Sending less of other people's documents, leaving out files with contact details, using no paid service, and having a person approve and watch each step all keep it small. With less attention to these safeguards, an AI tool could process far more documents, and nothing in the open data would prevent it or show that it had happened. The safeguards are therefore a finding of this work, not only a limit on it (16 December 2026).

## Points for an IATI policy on AI and automated access

This list grows as the work goes on. Each point comes from a practice above or from something that happened during the crawl (journal entry in brackets).

1. **Identification.** Automated tools that access IATI data or the documents IATI publishers link to should identify themselves, with a contact address that is read and an information page (practices 1 to 3).
2. **Notice.** Research or AI projects that crawl publisher documents at scale could tell the IATI Secretariat beforehand (practice 4).
3. **Respect for publisher controls.** `robots.txt`, rate limits and access controls should be followed, never bypassed, including by AI agents (practices 5, 6 and 8).
4. **Opt-out route.** Publishers need a simple way to ask to be left out, and it should be honored and reported (practice 9).
5. **Document terms.** IATI dataset licenses cover the IATI data, not the linked documents. Guidance could ask publishers to state reuse terms for documents, including use by AI tools (Part A, Table A6; practice 10).
6. **Personal data.** Guidance on personal data in documents published through IATI links, and on how AI tools should handle it (practice 11).
7. **Human oversight.** AI-assisted use of IATI documents should keep a named person accountable, with approval before actions that affect other organizations' systems (practice 12).
8. **Transparency of AI review.** When an AI model interprets IATI documents, the model, instructions and checks should be recorded so the results can be verified (practice 13). They should also say which provider processed the documents, under what terms and for how long it keeps them (lessons 34 and 39).
9. **What a document link should point to.** Guidance could say that a `document-link` should point to the document itself, in an open format, not to a social media post, a video, a shared folder, a viewer or a web application page, and that file-sharing links should be public and stable (lessons 6 and 7).
10. **Shared platforms.** Platforms that host documents for many publishers, including IATI's own publishing tool, could publish their terms for automated access, so that responsible tools can follow them (lesson 10).
11. **Stated intent on automated access.** Publishers that close their document hosts to crawlers could say whether this applies to documents linked from their IATI data, which are published as open data (lesson 11).
12. **Supervision of AI-run processes.** Automated retrieval run by or with an AI assistant should be limited in time and load, and started and ended by an accountable person (lessons 9 and 12).
13. **Checking links over time.** Publishers could check from time to time that their document links still work, still lead to their own content and contain no personal data (lessons 17 and 18).
14. **Documents that machines can read and trace.** Guidance could ask for PDF files with real text, checked by selecting and copying a sentence, and for the IATI activity identifier to be written in the document itself, because documents often name their activity in different words from the IATI record (lessons 28, 31 and 37). Reuse terms should be stated as a license that machines can recognize (lesson 32).
15. **Guardrails before scale.** The technical means to process IATI documents with AI in large numbers already exist; agreed rules for doing so responsibly do not follow from them. IATI could set out the safeguards it expects of AI use of its data and the linked documents (identification, respect for access controls, limits on what is sent to AI providers, protection of personal data, human oversight and open reporting), and ask larger projects to show how they meet them (practices 1 to 14, lesson 40).
