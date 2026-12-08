# Method decisions

Decisions not settled by the working paper (Section 3). Each entry says what was decided and why.

## Part A: metadata analysis

**Publisher groups.** Part A reports by the 15 publisher groups of the traceability pipeline (`publisher_group` in `activities_clean.parquet`: the IATI organization type of the reporting organization), so that the activity population and groups match the network working paper. Shares with a denominator below 30 are flagged as small bases. The paper uses the term "publisher group" throughout. Decided 7 December 2026.

**2025 spending (Level 0).** The share of 2025 spending in activities with at least one document link is kept. Spending is disbursements and expenditure (transaction types 3 and 4) dated in 2025, from `transactions_clean.parquet`. Commitments are left out so the same money is not counted twice, and incoming funds are left out. Values are converted to US dollars with 2025 annual exchange rates (source to be saved in `reference/`), because a share of total spending needs one currency. The traceability pipeline itself never adds across currencies. Decided 7 December 2026.

**Document dates (Level 3).** A date is plausible if it is on or after 1 January 1990 and not after the index date of the bulk copy (30 October 2026). A document is recent if it is dated on or after 30 October 2024 (24 months before the index date). An activity is active if its status is 2 (implementation). Decided 7 December 2026.

**Category codes at the wrong level (Level 3).** A category code is valid if it is in the IATI DocumentCategory codelist. Activity links that use organization categories (B codes), and organization links that use activity categories (A codes), count as valid and are reported separately as a mismatch. Decided 7 December 2026.

**Which links.** Every `document-link` in an activity is counted, including the 1.2% (18,771 in the copy of 30 October 2026) placed inside a result, indicator, baseline, target or actual value. The column `parent` says where each link sits. Links are kept only for the activity copies kept by the traceability pipeline, matched by publisher folder, file and position in the file. Of 1,593,320 activity links, 1,585,617 are in kept copies. The rest are in duplicate copies or in the nine files that cannot be read. Organization-file links (25,257) are reported separately, all of them, with the publisher group set by the traceability rule (reporting-org type in the file, otherwise the registry type).

**Denominators.** Link measures count links. Measures of validity use the links that carry the item (for example, category valid of links with a category). The recent-document measure (Level 3) counts active activities with at least one document link, so that it is not mixed with Level 0. The spending measure (Level 0) counts activities with net 2025 spending above zero. A URL is a unique text after trimming spaces; no other normalization.

**Currencies without a 2025 rate.** The OECD DAC table covers the currencies of DAC members. 7,726 of 693,243 transactions in 2025 (1.1%) are in other currencies and are left out of the spending measure. 6,117 of them are in IMF Special Drawing Rights (XDR), almost all from the African Development Bank (4.3 billion XDR, roughly 1.7% of the total). No XDR rate is added: the African Development Bank's XDR spending stays out of the spending measure, and every table or caption that reports it says so. Decided 7 December 2026.

**One activity left out of the spending measure.** `MZ-MOJ-100717344-PAJMoz` (publisher `imdmozambique`, a national NGO) reports single 2025 expenditures of up to EUR 9.3 billion, EUR 74.7 billion in all: 22% of all 2025 spending, almost certainly local currency or cents labelled as euros. With it, the overall spending share was 70.7% and the National NGO share 100%; without it they are 62.6% and 76.4%. It is left out of the spending measure only (`SPENDING_EXCLUDE` in `config.py`); its links stay in every other measure. No general size rule is used, because the next largest activities (up to USD 12 billion) may be genuine. Decided 7 December 2026.

## Part B: document retrieval and AI-assisted review

**Strata.** The Part B sample is drawn from 9 strata, merged from the 15 publisher groups because six groups have fewer than 50 unique URLs: Government; Multilateral; International NGO; Other public sector; Southern NGOs (national, regional and partner-country NGOs); Foundation; Academic, training and research; Private sector (all private sector groups and public private partnerships); Other (all 22 URLs taken). Decided 7 December 2026.

**Drawing the sample.** The population is the unique URLs of activity links that are web addresses (456,519 in the copy of 30 October 2026). Each URL takes its stratum from the publisher group of its main publisher (the publisher with most links to it). Each URL gets a random number from a fixed seed (20261030), after sorting by URL so that the draw does not depend on file order. Within each publisher the 40 URLs with the lowest numbers are kept, then within each stratum the 400 with the lowest numbers. Result: 3,222 URLs (400 in each of eight strata, all 22 in Other) from 455 publishers on 340 hosts. The pilot takes sampled URLs in turn from each stratum until it has 50. Drawing the sample twice gives the same file. Decided 8 December 2026.

**Hosts in the sample.** Many sampled URLs are not on the publishers' own websites but on shared platforms: 870 on the file store of AidStream (a publishing tool for small organizations), 265 on Akvo RSR, 87 on the file store of IATI Publisher (the IATI Secretariat's publishing tool) and 87 on Google Drive. Five sampled URLs are on IATI's own sites (d-portal.org and publisher.iatistandard.org). They are kept: the IATI Secretariat was informed of the crawl, and the rate limit applies per host. Noted 8 December 2026.

**Weighting.** The sample has a cap of URLs per publisher, so it does not reflect each publisher's share of URLs in its stratum. Shares are reported unweighted, and the reports say so, because the paper describes publishing practice rather than estimating the share of all URLs. Decided 7 December 2026.

**Identification and contact.** Every request carries the user agent `iati-ai-readiness/<version> (+<link to CRAWLER.md>; <contact address>)` and the contact address in the HTTP `From` header. The contact address is a dedicated project address (given in `CRAWLER.md`), so that no personal address appears in website logs. It is read from a local setting, not written in the code, so that anyone who reuses the code sends their own address. It is not written to any output, log or the results page. Decided 8 December 2026.

**Notice to IATI.** The IATI Secretariat was informed of the crawl before the pilot. Decided 8 December 2026.

**Responsible retrieval.** The retrieval follows the practices in `part_b_document_review/RESPONSIBLE_RETRIEVAL.md` (robots.txt, rate limit, no circumvention of access controls, opt-outs, storage, personal data, approval gates). What happens during the crawl is recorded in `part_b_document_review/retrieval_journal.md` and reported as part of the findings. Decided 8 December 2026.

**Opt-outs.** A host that asks to be left out is added to `EXCLUDED_HOSTS` in `config.py` with a dated line here. Its sampled URLs stay in the sample with the outcome "excluded on request", so the denominators stay clear; the sample is not redrawn. None so far.
