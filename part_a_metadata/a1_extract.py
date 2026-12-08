"""Part A: metadata analysis of document links (no web access).

Reads every <document-link> in the bulk copy, keeps the links of the activity
copies kept by the traceability pipeline, and computes the metadata measures
(Levels 0, 3 and 4, and dataset licenses), overall and by publisher group.

Run from the project folder:  .venv/bin/python part_a_metadata/a1_extract.py

Writes to outputs/bulk_<index date>/part_a/:
  links.parquet       one row per document link in a kept activity
  org_links.parquet   one row per document link in an organization file
  urls.parquet        one row per unique URL of activity links (Part B samples from it)
  activities.parquet  one row per kept activity: links, recent document, 2025 spending
  indicators_a.csv    every measure: numerator, denominator, share
"""

import json
import logging
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import pandas as pd
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

log = logging.getLogger("a1")


# =============================================================================
# 1. Reading the XML
# =============================================================================
def clean(x: str | None) -> str | None:
    """Trim spaces; empty text becomes None (NA)."""
    x = " ".join((x or "").split())
    return x or None


def text_of(el) -> str | None:
    """Text of a title or description: its first narrative (IATI v2) or its own text (v1)."""
    if el is None:
        return None
    n = el.find("narrative")
    return clean(n.text if n is not None else el.text)


def codes(dl, tag: str) -> str | None:
    """All codes of one child element (category or language), joined with ';'."""
    found = [clean(c.get("code")) for c in dl.findall(tag)]
    return ";".join(c for c in found if c) or None


def read_link(dl) -> dict:
    """The fields of one <document-link>."""
    date = dl.find("document-date")
    return {
        "parent": dl.getparent().tag,  # iati-activity, result, indicator, ... or iati-organisation
        "url": clean(dl.get("url")),
        "format": clean(dl.get("format")),
        "title": text_of(dl.find("title")),
        "has_description": text_of(dl.find("description")) is not None,
        "categories": codes(dl, "category"),
        "languages": codes(dl, "language"),
        "document_date": None if date is None else clean(date.get("iso-date")),
    }


def parse_file(path: Path) -> tuple[list[dict], dict]:
    """All document links of one file, and a short description of the file.

    Activities are numbered in file order from 0, as in the traceability pipeline,
    so that (publisher_folder, file, position_in_file) finds the same activity copy."""
    folder, file = path.parent.name, path.stem
    rows, info = [], {"publisher_folder": folder, "file": file, "kind": None, "status": "ok"}
    n = {"iati-activity": 0, "iati-organisation": 0}
    try:
        for _, el in etree.iterparse(
            str(path),
            tag=("iati-activity", "iati-organisation"),
            huge_tree=True,
            resolve_entities=False,
            no_network=True,
        ):
            kind = "activity" if el.tag == "iati-activity" else "organisation"
            info["kind"] = kind
            ident_el = el.find("iati-identifier" if kind == "activity" else "organisation-identifier")
            if ident_el is None:  # IATI v1 organization files
                ident_el = el.find("iati-identifier")
            rep = el.find("reporting-org")
            for dl in el.iter("document-link"):
                rows.append(
                    {
                        "publisher_folder": folder,
                        "file": file,
                        "kind": kind,
                        "position_in_file": n[el.tag],
                        "identifier": clean(None if ident_el is None else ident_el.text),
                        "reporting_org_type": None if rep is None else clean(rep.get("type")),
                        **read_link(dl),
                    }
                )
            n[el.tag] += 1
            el.clear(keep_tail=True)  # free memory as we go
            while el.getprevious() is not None:
                del el.getparent()[0]
    except (etree.XMLSyntaxError, OSError, UnicodeDecodeError, ValueError) as e:
        info["status"] = f"failed: {type(e).__name__}"
    return rows, info


def read_bulk(bulk_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """All document links in the bulk copy (one row per link), and one row per file."""
    files = sorted((bulk_dir / "datasets").glob("*/*.xml"))
    with Pool() as pool:
        results = pool.map(parse_file, files, chunksize=20)
    links = pd.DataFrame([r for rows, _ in results for r in rows])
    return links, pd.DataFrame([info for _, info in results])


# =============================================================================
# 2. Link-level checks (Level 3 metadata, URL form)
# =============================================================================
def add_checks(links: pd.DataFrame, idx_date: str) -> pd.DataFrame:
    """Columns that say whether each piece of metadata is present and valid."""
    categories = pd.read_csv(config.REFERENCE_DIR / "DocumentCategory.csv", dtype=str, keep_default_na=False)
    formats = pd.read_csv(config.REFERENCE_DIR / "FileFormat.csv", dtype=str, keep_default_na=False)
    valid_cat = set(categories["code"])
    org_cat = set(categories.loc[categories["category"] == "B", "code"])
    act_cat = set(categories.loc[categories["category"] == "A", "code"])
    valid_fmt = set(formats["code"])

    cat_list = links["categories"].fillna("").str.split(";")
    links["has_url"] = links["url"].notna()
    links["scheme"] = links["url"].str.extract(r"^([A-Za-z][A-Za-z0-9+.-]*):", expand=False).str.lower()
    links["is_web_url"] = links["scheme"].isin(["http", "https"])
    links["has_title"] = links["title"].notna()
    links["has_category"] = links["categories"].notna()
    links["has_language"] = links["languages"].notna()
    links["has_date"] = links["document_date"].notna()
    links["has_all_four"] = links[["has_title", "has_category", "has_language", "has_date"]].all(axis=1)
    links["category_valid"] = cat_list.map(lambda cs: all(c in valid_cat for c in cs)) & links["has_category"]
    # Category of the wrong level: an organization category (B) on an activity link, or the reverse.
    wrong = cat_list.map(lambda cs: any(c in org_cat for c in cs)).where(
        links["kind"] == "activity", cat_list.map(lambda cs: any(c in act_cat for c in cs))
    )
    links["category_wrong_level"] = wrong & links["has_category"]
    links["has_format"] = links["format"].notna()
    links["format_valid"] = links["format"].isin(valid_fmt)
    day = links["document_date"].str[:10]  # a few dates carry a time after the day
    links["date_valid"] = pd.to_datetime(day, format="%Y-%m-%d", errors="coerce").notna()
    links["date_plausible"] = links["date_valid"] & day.between(
        config.EARLIEST_PLAUSIBLE_DATE, idx_date
    )
    recent_from = (pd.Timestamp(idx_date) - pd.DateOffset(months=config.RECENT_MONTHS)).strftime("%Y-%m-%d")
    links["date_recent"] = links["date_plausible"] & (day >= recent_from)
    return links


# =============================================================================
# 3. Joining to the traceability outputs
# =============================================================================
def check_same_copy(bulk_dir: Path, trace_dir: Path) -> str:
    """Stop if the traceability outputs come from another bulk copy. Returns index_created."""
    with open(bulk_dir / "datasets-minimal.json") as fh:
        bulk = json.load(fh)["index_created"]
    with open(trace_dir / "run_manifest.json") as fh:
        trace = json.load(fh)["bulk_copy"]["index_created"]
    if bulk != trace:
        raise SystemExit(f"Traceability outputs are from the copy of {trace}, the bulk copy is {bulk}.")
    return bulk


def keep_activity_links(links: pd.DataFrame, trace_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Links of the activity copies kept by the traceability pipeline, and the kept activities."""
    kept = pd.read_parquet(
        trace_dir / "activities_clean.parquet",
        columns=["copy_id", "publisher_folder", "file", "position_in_file", "iati_identifier",
                 "reporting_org_ref", "publisher_group", "activity_status"],
    )
    act = links[links["kind"] == "activity"].drop(columns=["kind", "reporting_org_type"])
    act = act.merge(kept, on=["publisher_folder", "file", "position_in_file"], how="inner")
    # Same activity? The traceability pipeline trims identifiers, so compare trimmed text.
    differ = (act["identifier"].fillna("").str.strip() != act["iati_identifier"].fillna("").str.strip()).sum()
    log.info("Activity links in kept copies: %s of %s; identifier differs in %s",
             f"{len(act):,}", f"{(links['kind'] == 'activity').sum():,}", differ)
    assert differ <= 0.001 * len(act), "positions do not match the traceability pipeline"
    return act.drop(columns="identifier"), kept


def spending_usd(trace_dir: Path) -> tuple[pd.Series, dict]:
    """2025 disbursements and expenditure per kept activity, in US dollars.

    Values in currencies without a 2025 rate in reference/exchange_rates_2025.csv
    are left out; the second result says how many."""
    tx = pd.read_parquet(
        trace_dir / "transactions_clean.parquet",
        columns=["copy_id", "value", "value_valid", "currency", "exact_duplicate"],
        filters=[("transaction_year", "==", config.SPENDING_YEAR),
                 ("transaction_type", "in", sorted(config.SPENDING_TYPES))],
    )
    tx = tx[tx["value_valid"] & ~tx["exact_duplicate"]]
    rates = pd.read_csv(config.REFERENCE_DIR / "exchange_rates_2025.csv").set_index("currency")["units_per_usd_2025"]
    tx = tx.assign(usd=tx["value"] / tx["currency"].map(rates))
    no_rate = tx["usd"].isna()
    coverage = {
        "transactions": int(len(tx)),
        "transactions_without_rate": int(no_rate.sum()),
        "currencies_without_rate": tx.loc[no_rate, "currency"].value_counts(dropna=False).to_dict(),
    }
    return tx[~no_rate].groupby("copy_id")["usd"].sum(), coverage


def activity_table(kept: pd.DataFrame, act_links: pd.DataFrame, usd: pd.Series) -> pd.DataFrame:
    """One row per kept activity: number of links, recent document, 2025 spending."""
    per = act_links.groupby("copy_id").agg(n_links=("url", "size"), has_recent=("date_recent", "any"))
    a = kept.drop(columns=["file", "position_in_file"]).join(per, on="copy_id")
    a["n_links"] = a["n_links"].fillna(0).astype(int)
    a["has_link"] = a["n_links"] > 0
    a["has_recent"] = a["has_recent"].fillna(False).astype(bool)
    a["is_active"] = a["activity_status"].isin(config.ACTIVE_STATUS)
    a["active_with_link"] = a["is_active"] & a["has_link"]
    a["usd_2025"] = a["copy_id"].map(usd).where(~a["iati_identifier"].isin(config.SPENDING_EXCLUDE))
    a["has_spending"] = a["usd_2025"] > 0  # net spending; activities with net zero or negative left out
    return a


def org_group(org: pd.DataFrame, trace_dir: Path) -> pd.Series:
    """Publisher group of an organization-file link, by the traceability rule: the
    reporting-org type in the file if it is a known code, else the registry's type."""
    pubs = pd.read_parquet(trace_dir / "publishers.parquet", columns=["publisher_folder", "organisation_type"])
    reg = org["publisher_folder"].map(pubs.set_index("publisher_folder")["organisation_type"])
    otype = org["reporting_org_type"].where(org["reporting_org_type"].isin(config.ORG_TYPE), reg)
    return otype.map(config.ORG_TYPE).fillna("Unknown")


def url_table(act_links: pd.DataFrame) -> pd.DataFrame:
    """One row per unique URL of activity links. The main publisher is the one with
    the most links to the URL (ties: first by name); its group is the URL's group."""
    w = act_links[act_links["has_url"]]
    u = w.groupby("url").agg(
        n_links=("copy_id", "size"),
        n_activities=("copy_id", "nunique"),
        n_publishers=("publisher_folder", "nunique"),
        scheme=("scheme", "first"),
        is_web_url=("is_web_url", "first"),
    )
    main = (w.groupby(["url", "publisher_folder", "publisher_group"]).size().rename("n").reset_index()
            .sort_values(["url", "n", "publisher_folder"], ascending=[True, False, True])
            .drop_duplicates("url").set_index("url"))
    fmt = (w.dropna(subset=["format"]).groupby(["url", "format"]).size().rename("n").reset_index()
           .sort_values(["url", "n", "format"], ascending=[True, False, True])
           .drop_duplicates("url").set_index("url")["format"])
    u["main_publisher"] = main["publisher_folder"]
    u["publisher_group"] = main["publisher_group"]
    u["declared_format"] = fmt
    u["widely_reused"] = u["n_activities"] > config.REUSE_THRESHOLD
    return u.reset_index()


# =============================================================================
# 4. Indicators
# =============================================================================
# (indicator, level, label, numerator column, denominator column or None = all rows,
#  weight column or None = count rows)
ACTIVITY_MEASURES = [
    ("A0.1", "0", "Activities with at least one document link", "has_link", None, None),
    ("A0.2", "0", "2025 spending (USD) in activities with at least one document link", "has_link", "has_spending", "usd_2025"),
    ("A3.10", "3", "Active activities with a link that have a document dated in the last 24 months", "has_recent", "active_with_link", None),
]
LINK_MEASURES = [
    ("A1.0", "1", "URL is a web address (http or https)", "is_web_url", None, None),
    ("A3.1", "3", "Title provided", "has_title", None, None),
    ("A3.2", "3", "Category provided", "has_category", None, None),
    ("A3.3", "3", "Language provided", "has_language", None, None),
    ("A3.4", "3", "Date provided", "has_date", None, None),
    ("A3.5", "3", "Title, category, language and date all provided", "has_all_four", None, None),
    ("A3.6", "3", "Category codes valid (of links with a category)", "category_valid", "has_category", None),
    ("A3.7", "3", "Category of the wrong level (of links with a category)", "category_wrong_level", "has_category", None),
    ("A3.8", "3", "Format code valid (of links with a format)", "format_valid", "has_format", None),
    ("A3.9", "3", "Date plausible (of links with a date)", "date_plausible", "has_date", None),
    ("A4.1", "4", f"URL used by more than {config.REUSE_THRESHOLD} activities (of links with a URL)", "widely_reused", "has_url", None),
    ("AG.1", "Governance", "Dataset states a license", "license_stated", None, None),
]


def indicator_rows(df: pd.DataFrame, scope: str, unit: str, measures: list) -> pd.DataFrame:
    """Numerator, denominator and share of each measure, overall and by publisher group."""
    rows = []
    for group, sub in [("All", df), *sorted(df.groupby("publisher_group"))]:
        for ind, level, label, num, den, weight in measures:
            if num not in sub:
                continue
            base = sub if den is None else sub[sub[den]]
            w = base[weight] if weight else pd.Series(1, index=base.index)
            n, d = w[base[num]].sum(), w.sum()
            rows.append({
                "part": "A", "scope": scope, "indicator": ind, "level": level, "label": label,
                "unit": "USD" if weight else unit, "publisher_group": group,
                "numerator": n, "denominator": d, "share": n / d if d else None,
                "base_n": len(base), "small_base": len(base) < config.SMALL_BASE,
            })
    return pd.DataFrame(rows)


# =============================================================================
# 5. Run
# =============================================================================
def licenses(bulk_dir: Path) -> pd.Series:
    """licence_id of each dataset, by file name (short_name in datasets-minimal.json)."""
    with open(bulk_dir / "datasets-minimal.json") as fh:
        ds = pd.DataFrame(json.load(fh)["datasets"])
    return ds.set_index("short_name")["licence_id"].fillna("")


def code_version() -> str:
    """Git commit of the code that made this run, with "+edits" if tracked files were changed since."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=config.HERE, capture_output=True, text=True).stdout.strip()
    commit = git("rev-parse", "--short", "HEAD") or "unknown"
    return commit + ("+edits" if git("status", "--porcelain", "--untracked-files=no") else "")


def main() -> None:
    out = config.output_dir("part_a")
    out.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                        handlers=[logging.StreamHandler(), logging.FileHandler(out / "a1.log", mode="w")])
    index_created = check_same_copy(config.BULK_DIR, config.TRACE_DIR)
    idx_date = index_created[:10]

    links, files = read_bulk(config.BULK_DIR)
    log.info("Files read: %s; failed: %s; document links: %s",
             len(files), (files["status"] != "ok").sum(), f"{len(links):,}")
    links = add_checks(links, idx_date)
    links["licence_id"] = links["file"].map(licenses(config.BULK_DIR)).fillna("")
    links["license_stated"] = ~links["licence_id"].isin(config.NO_LICENSE)

    act_links, kept = keep_activity_links(links, config.TRACE_DIR)
    urls = url_table(act_links)
    act_links["widely_reused"] = act_links["url"].map(urls.set_index("url")["widely_reused"]).fillna(False).astype(bool)
    usd, coverage = spending_usd(config.TRACE_DIR)
    log.info("2025 spending transactions without an exchange rate: %s of %s",
             f"{coverage['transactions_without_rate']:,}", f"{coverage['transactions']:,}")
    acts = activity_table(kept, act_links, usd)

    org_links = links[links["kind"] == "organisation"].drop(columns="kind").copy()
    org_links["publisher_group"] = org_group(org_links, config.TRACE_DIR)

    ind = pd.concat([
        indicator_rows(acts, "activity links", "activity", ACTIVITY_MEASURES),
        indicator_rows(act_links, "activity links", "link", LINK_MEASURES),
        indicator_rows(org_links, "organization links", "link", LINK_MEASURES),
    ])

    act_links.to_parquet(out / "links.parquet", index=False)
    org_links.to_parquet(out / "org_links.parquet", index=False)
    urls.to_parquet(out / "urls.parquet", index=False)
    acts.to_parquet(out / "activities.parquet", index=False)
    ind.to_csv(out / "indicators_a.csv", index=False)
    with open(out / "run_manifest_a.json", "w") as fh:
        json.dump({
            "index_created": index_created,
            "code_version": code_version(),
            "traceability_outputs": str(config.TRACE_DIR),
            "run_finished": pd.Timestamp.now("UTC").isoformat(timespec="seconds"),
            "files_read": len(files),
            "files_failed": files.loc[files["status"] != "ok", ["publisher_folder", "file", "status"]].to_dict("records"),
            "document_links_all": len(links),
            "activity_links_kept": len(act_links),
            "organization_links": len(org_links),
            "unique_urls": len(urls),
            "spending_coverage": coverage,
        }, fh, indent=1, default=str)
    log.info("Wrote %s", out)


if __name__ == "__main__":
    main()
