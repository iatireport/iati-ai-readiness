# About the iati-ai-readiness crawler

If you found `iati-ai-readiness` in your server logs, this page explains what it is.

**The retrieval ended on 16 December 2026. The crawler is no longer running.** Questions and requests to delete files are still welcome (see the end of this page).

## What it is

A research crawler for a working paper on how ready the documents linked from IATI data are for use by AI tools. IATI, the International Aid Transparency Initiative, is a standard that aid organizations use to publish data about their activities. Many publishers add links to documents on their own websites, such as project reports, evaluations and budgets. The paper is part of the IATI State of the Data report.

The crawler checks whether those linked documents can be retrieved and read by a machine. It requests only web addresses that publishers listed in their own IATI data.

## What it does

- Requests a sample of about 2,000 document addresses, drawn from all IATI publishers, **each once**, and **at most 10 addresses on any one site** (with and without `www.` counted as one site; see the note on redirects below), plus its `robots.txt`, which is read again in each session so that new rules are followed (and separately for `http` and `https` addresses).
- Sends **one request at a time**, with at least **2 seconds** between requests to the same site, or longer if your `robots.txt` sets a `Crawl-delay` (rounded up to whole seconds). If a site answers that it is busy, the crawler waits as asked and tries once more.
- Follows **`robots.txt`**. To exclude this crawler only, add:

  ```
  User-agent: iati-ai-readiness
  Disallow: /
  ```

- Does not log in, solve CAPTCHAs, get around access controls or pretend to be a web browser. If a site refuses a request, that is recorded and the request is not repeated. After a site has refused two different addresses, no more are requested from it.
- Stops downloads above 50 MB, gives up if a site does not answer within 30 seconds, and stops any single download after 5 minutes.
- Identifies itself in every request with the user agent `iati-ai-readiness/<version> (+https://github.com/iatireport/iati-ai-readiness/blob/master/CRAWLER.md; iatiresearch@gmail.com)` and the same address in the `From` header.

## When

A test of 50 addresses on 8 December 2026, then the sample in six sessions of about 30 minutes each on 16 December 2026. Each session was started by a person, who watched it. No further sessions are planned. If that changes, this page will be updated first.

**Redirects.** The limit of 10 addresses per site counts the addresses that publishers listed. Some of them redirect to another site, so three sites ended up answering for more than 10: `ec.europa.eu` (20), `youtube.com` (15) and `projects.rvo.nl` (11). These requests were spread over several sessions, with the usual pauses.

## What happens to the files

The files are stored on the researcher's computer for the analysis. They are **not redistributed** or published, and they are deleted when the working paper is final. The code was written and the results were checked with an AI coding assistant (Claude Code, by Anthropic). To check the results, the assistant read short excerpts of some of the files, which were processed by its provider. An earlier version of this page did not say so. The project does not collect documents to train AI models. The published results are counts and shares by type of publisher, with notes on individual publishers based on their public IATI data.

## Review by an AI model

The next step is a review of a small subsample, fewer than 150 documents, by an AI model (Claude, by Anthropic). It tests how usable the documents are for AI tools. The model gets at most the first 30,000 characters of each document's text, and the public IATI record of the activity. Files in which a script found a possible email address or telephone number are left out. Names of people may remain in the text.

The text is processed by Anthropic under its terms for consumer accounts, read on 16 December 2026. The account's setting that allows its content to be used to train models is off. With that setting off, the terms say:

- The text is not used to train models, and is kept for 30 days.
- Text flagged in a safety review is an exception: it can be kept for up to 2 years and used for training.
- Feedback sent to Anthropic is another exception. This project sends none.

The same terms apply to the excerpts read earlier.

## How to be left out, or ask a question

Write to **iatiresearch@gmail.com**. If you ask to be left out, your site is not requested again, any files already retrieved from it are deleted, its documents are left out of any AI review still to be done, and the exclusion is counted (by site name only) in the published method. Text that an AI model has already processed cannot be recalled: it stays with the provider for the periods given above. You can also block the crawler in `robots.txt` as shown above.

The method, the code and a record of how the crawl went are in this repository: see [`part_b_document_review/RESPONSIBLE_RETRIEVAL.md`](part_b_document_review/RESPONSIBLE_RETRIEVAL.md).
