"""Part B, step 1: draw the sample of document URLs (and, later, retrieve them).

Run from the project folder:

    .venv/bin/python part_b_document_review/b1_sample_retrieve.py sample

"sample" makes no web requests. It reads Part A's table of unique URLs and writes
to outputs/bulk_<index date>/part_b/:

  sample.csv            one row per sampled URL, with its stratum and whether it is in the pilot
  sample_manifest.json  the settings, the seed, the code version and the counts

How the sample is drawn (decisions in METHODS.md):
  1. Population: unique URLs of activity links that are web addresses (http or https).
  2. Each URL gets its stratum from the publisher group of its main publisher (config.STRATA).
  3. Each URL gets a random number from a fixed seed, so the sample is the same every time.
  4. Within each publisher, keep the 40 URLs with the lowest numbers (the cap).
  5. Within each stratum, keep the 400 URLs with the lowest numbers (all, if fewer).
  6. The pilot takes sampled URLs in turn from each stratum, in the same order, until it has 50.

In R terms, steps 3 to 5 are:
  urls |> mutate(key = runif(n())) |> slice_min(key, n = 40, by = main_publisher) |>
          slice_min(key, n = 400, by = stratum)
"""

import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402


def host_of(url: str) -> str | None:
    """Host name of a URL in lower case, or None if it cannot be read."""
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None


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
    s = capped.groupby("stratum").head(config.SAMPLE_PER_STRATUM).copy()

    s["order_in_stratum"] = s.groupby("stratum").cumcount() + 1
    turn = s.sort_values(["order_in_stratum", "stratum"]).index[: config.PILOT_SIZE]
    s["pilot"] = s.index.isin(turn)
    s["host"] = s["url"].map(host_of)
    cols = ["stratum", "order_in_stratum", "pilot", "url", "host", "main_publisher", "publisher_group",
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
    counts["pilot"] = sample[sample["pilot"]].groupby("stratum").size()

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
            "pilot_size": config.PILOT_SIZE,
            "sampled_urls": len(sample),
            "sampled_hosts": int(sample["host"].nunique()),
            "by_stratum": counts.reset_index().to_dict("records"),
        }, fh, indent=1, default=int)
    print(counts.to_string())
    print(f"\nSample: {len(sample):,} URLs on {sample['host'].nunique():,} hosts; pilot: {sample['pilot'].sum()}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    steps = {"sample": run_sample}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        raise SystemExit(f"Usage: b1_sample_retrieve.py {' | '.join(steps)}")
    steps[sys.argv[1]]()
