# AI readiness of IATI documents

This pipeline assesses whether the documents that IATI publishers link to their activities (the `document-link` element) are ready for use by AI tools: whether they can be retrieved, read by machine, attributed to the right activity and interpreted with accurate metadata, and whether they add information to the structured record. It reads a dated copy of the IATI Bulk Data Service and writes tables (Parquet and CSV) that R can read directly.

It was written for the working paper on AI readiness of the IATI State of the Data report. Section 3 of the paper defines the method. The results reported there come from the Bulk Data Service copy with index date **30 October 2026**.

**A note on the code.** The author works mainly in R. The pipeline is in Python (pandas, lxml) for reading the XML and, later, the documents; the results page is in R. The code is written to be read by R users. The last section of this file translates the main pandas idioms into tidyverse terms.

## Two parts

The assessment has two parts, kept separate in the folders, the outputs and the results page:

| Part | What it does | Data | Levels of the paper (Table 3) |
|---|---|---|---|
| **A. Metadata analysis** (`part_a_metadata/`) | Reads every document link in the bulk copy and checks its metadata | IATI bulk copy and the traceability pipeline's outputs. No web access | 0; 3 (metadata); 4 (URL reuse); dataset licenses |
| **B. Document retrieval and AI-assisted review** (`part_b_document_review/`) | Retrieves a sample of the documents from publisher websites, reads them, and has an AI model review a subsample | Part A's list of unique URLs, and the documents | 1; 2; 3 (language); 4 (document text); 5; governance text checks |

Part A runs and can be reported on its own. Part B reads Part A's outputs, but nothing in Part A depends on Part B. **Both parts are complete.** Part B retrieved the sample on 8 and 16 December 2026 and ended with the AI-assisted review (Level 5) on 16 and 17 December 2026; the crawler is no longer running.

Part B is also a test of responsible AI-assisted retrieval: how the documents can be retrieved and reviewed with AI tools without harming publishers or their data, and what IATI policy would need to say about it. The practices and the lessons for IATI are in [`part_b_document_review/RESPONSIBLE_RETRIEVAL.md`](part_b_document_review/RESPONSIBLE_RETRIEVAL.md), and what happens during the crawl in [`part_b_document_review/retrieval_journal.md`](part_b_document_review/retrieval_journal.md). Website administrators: see [`CRAWLER.md`](CRAWLER.md).

## What is in this repository

| Folder or file | Content |
|---|---|
| `part_a_metadata/a1_extract.py` | Part A: document links, unique URLs, activities and the Part A measures |
| `part_b_document_review/` | Part B: `b1_sample_retrieve.py` (sample and crawler), `b2_read.py` (reads the retrieved files), `b3_ai_review.py` (prepares the AI-assisted review and collects its answers), `false_successes.csv` (pages confirmed by the author as errors, advertisements or placeholders), responsible retrieval practices and the retrieval journal |
| `prompts/review_v1.md` | The instructions given to the AI model that reviews the documents |
| `CRAWLER.md` | Information for website administrators about the crawler |
| `config.py` | Paths and the few method settings, each with a comment |
| `reference/` | IATI codelists and 2025 exchange rates, with their sources (`reference/README.md`) |
| `report/results.qmd` | The results page (R), with a Part A section and a Part B section |
| `tests/` | A small hand-made XML file with known answers, and the tests |
| `METHODS.md` | Every method decision not settled by the paper, one section for each part |
| `PLAN.md` | The first plan of the work, kept as a record |
| `requirements.txt` | Exact Python package versions |

The repository holds the code and the documentation, not the data. The IATI bulk copy, the outputs, and (in Part B) the downloaded documents and their extracted text are left out.

## Data

- **IATI Bulk Data Service copy.** See the [traceability pipeline](https://github.com/iatireport/iati-network-traceability#data-source) for how to get one. The default location is `iati-data/` in the project folder; set `AIRWP_BULK_DIR` to use another (see Setup). The published results use the copy with index date 30 October 2026 (`index_created` in `datasets-minimal.json`).
- **Outputs of the traceability pipeline** for the same copy: `activities_clean.parquet` (one copy per activity, with its publisher group), `transactions_clean.parquet` (for 2025 spending), `publishers.parquet` and `run_manifest.json`. Reusing them keeps the activity population and the publisher groups the same as in the network working paper. The default location is `../iati-network-traceability/outputs/bulk_2026-10-30` (a folder next to this one); set `AIRWP_TRACE_DIR` to use another. Part A stops if the traceability outputs come from a different bulk copy.

## Requirements

- **Python 3.15** (the version used and tested), with the packages in `requirements.txt`: pandas, pyarrow, lxml, pypdfium2 (text of PDF files), py3langid (language detection), pytest and their dependencies.
- **R (only for the results page):** R 4.3 or later and [Quarto](https://quarto.org/). R packages: tidyverse, arrow, jsonlite, knitr, DT, scales.

## Setup

From the project folder, in a terminal:

```bash
python3.15 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

This makes a Python environment in `.venv/` that belongs to this project, like `renv` in R.

If the data are not in the default locations, write the paths in a file named `.env` in the project folder, one setting per line. It works like `.Renviron` in R and is never committed:

```
AIRWP_BULK_DIR=/path/to/iati-data
AIRWP_TRACE_DIR=/path/to/iati-network-traceability/outputs/bulk_2026-10-30
```

## How to run

**Part A** (about 1.5 minutes on a laptop):

```bash
.venv/bin/python part_a_metadata/a1_extract.py
```

**Part B** (complete; the commands are kept so that the work can be checked or repeated). Drawing the sample makes no web requests:

```bash
.venv/bin/python part_b_document_review/b1_sample_retrieve.py sample
```

Retrieval requests publisher websites and is run only with the author's approval; see [`CRAWLER.md`](CRAWLER.md) and [`RESPONSIBLE_RETRIEVAL.md`](part_b_document_review/RESPONSIBLE_RETRIEVAL.md). It needs a contact address in `.env` (`AIRWP_CONTACT_EMAIL=...`):

```bash
.venv/bin/python part_b_document_review/b1_sample_retrieve.py retrieve
```

Each run is one session of at most 30 minutes (`SESSION_MINUTES` in `config.py`); run it again to continue. Ctrl-C stops it at once without losing results; a URL that was being requested at that moment is recorded as `interrupted` and is not requested again.

Reading the retrieved files makes no web requests. `trial` reads about 50 files, `all` reads every one (about 7 minutes), and `labels` makes the labels again from the text already extracted:

```bash
.venv/bin/python part_b_document_review/b2_read.py all
```

`check` draws 40 files for a person to check, with a form to fill in (`check_by_hand.csv` in the outputs). Open the copies it makes, not the saved web pages themselves, which would load content from the publishers' websites:

```bash
.venv/bin/python part_b_document_review/b2_read.py check
```

The AI-assisted review (Level 5) was done in the Claude Code app, not by a script. This script only prepares the texts and collects the answers; it calls no AI model and makes no web requests. `made-up` prepares the made-up documents in `tests/`, `prepare` draws the real ones, and `collect made-up` or `collect real` gathers the answers:

```bash
.venv/bin/python part_b_document_review/b3_ai_review.py made-up
```

**Results page**, after Part A:

```bash
cd report && quarto render results.qmd
```

Each part's section renders only if that part's outputs exist. If the output folder has a new date, render with `quarto render results.qmd -P out_dir:../outputs/bulk_<date>`.

**Tests** (about 10 seconds; no bulk copy needed; the crawler is tested against a small web server on the same computer, so no request leaves it):

```bash
.venv/bin/python -m pytest
```

## Part A outputs

All in `outputs/bulk_<index date>/part_a/`:

| File | One row per | Content |
|---|---|---|
| `links.parquet` | document link in a kept activity | The link's URL, format, title, categories, languages and date as published; where it sits (`parent`); the activity, publisher and publisher group; the dataset license; one TRUE/FALSE column per check |
| `org_links.parquet` | document link in an organization file | As above, for organization files |
| `urls.parquet` | unique URL of activity links | Number of links, activities and publishers using it; main publisher and its group; most common declared format. Part B draws its sample from this table |
| `activities.parquet` | kept activity | Number of links; whether it is active and has a recent document; 2025 spending in US dollars |
| `indicators_a.csv` | measure and publisher group | Numerator, denominator, share, unit, and a flag for denominators below 30 |
| `run_manifest_a.json` | run | The bulk copy, the files that could not be read, the counts, and the currencies without an exchange rate |
| `a1.log` | run | The log |

### Measures

| Level | Measure | Unit and denominator |
|---|---|---|
| 0. Declared | Activities with at least one document link | Kept activities |
| 0. Declared | 2025 spending in those activities | US dollars of 2025 disbursements and expenditure |
| 1 (form) | URL is a web address (http or https) | Links |
| 3. Described | Title, category, language and date each provided, and all four | Links |
| 3. Described | Category codes valid; category of the wrong level; format code valid; date plausible | Links that carry the item |
| 3. Described | A document dated in the last 24 months | Active activities with at least one link |
| 4. Attributable | Link to a URL used by more than 10 activities | Links with a URL |
| Governance | The dataset states a license | Links |

Every measure is reported for all publishers and for each publisher group, separately for activity links and organization-file links. The rules behind each measure (for example what "plausible" and "active" mean, and what is left out of the spending measure) are in `METHODS.md`.

## How this was made

The code and documentation were written with an AI coding assistant (Claude Code, by Anthropic), under the author's direction. The author set the method, reviewed the code and the results, and approved every step that touched a website. The results page is produced by the pipeline itself: every number, table and figure is computed from the outputs when the page is rendered.

## License

- **Code:** MIT license (see `LICENSE`).
- **Documentation** (this file, `METHODS.md`, `PLAN.md`): [Creative Commons Attribution 4.0 (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
- **Reference data** in `reference/` keeps the license of its source (see `reference/README.md`): the IATI codelists under CC BY 4.0, and the OECD exchange rates under CC BY 4.0.
- **IATI data** is not included; each dataset carries its publisher's license.

## Reading this code as an R user

| Python (pandas) | R (tidyverse) |
|---|---|
| `df = pd.read_parquet("x.parquet")` | `df <- arrow::read_parquet("x.parquet")` |
| `df["col"]` | `df$col` |
| `df[df["col"] == 1]` | `filter(df, col == 1)` |
| `df["new"] = df["a"] + 1` | `mutate(df, new = a + 1)` |
| `df.groupby("g").agg(n=("x", "size"))` | `df \|> group_by(g) \|> summarise(n = n())` |
| `df.merge(other, on="id", how="left")` | `left_join(df, other, by = "id")` |
| `s.isin(values)` | `s %in% values` |
| `s.notna()` / `s.isna()` | `!is.na(s)` / `is.na(s)` |
| `~flag` | `!flag` |
| `x.where(cond, other)` | `if_else(cond, x, other)` |
| `pd.concat([a, b])` | `bind_rows(a, b)` |

- Indexing starts at 0, not 1. A list `[a, b]` is like `c(a, b)`; a dict `{"k": v}` is like `list(k = v)`; `None` is like `NA`.
- Indentation is part of the syntax: the body of an `if`, a loop or a function is whatever is indented under it.
- `def f(x: str) -> int:` defines a function; `x: str` and `-> int` only document what goes in and comes out.
- `assert condition` stops the run if the condition fails, like `stopifnot()`.
- `Pool().map(f, files)` runs `f` on many files at once, like `parallel::mclapply()`.

**Reading the outputs in R**

```r
library(arrow); library(readr)
out <- "outputs/bulk_2026-10-30/part_a"
ind   <- read_csv(file.path(out, "indicators_a.csv"), na = "")
links <- read_parquet(file.path(out, "links.parquet"))
urls  <- read_parquet(file.path(out, "urls.parquet"))
```

`links.parquet` has 1.6 million rows. Read only the columns you need with `col_select`.
