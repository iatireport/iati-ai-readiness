"""Part B, step 3: prepare the AI-assisted review (Level 5) and collect its answers.

Run from the project folder:

    .venv/bin/python part_b_document_review/b3_ai_review.py made-up          (prepares the made-up documents in tests/)
    .venv/bin/python part_b_document_review/b3_ai_review.py prepare          (draws the real documents; sends nothing)
    .venv/bin/python part_b_document_review/b3_ai_review.py collect made-up  (or: collect real)
    .venv/bin/python part_b_document_review/b3_ai_review.py check            (form for a person to check 10 answers)

This script never calls an AI model and makes no web requests. The review itself is done in the Claude Code app,
in a session that the author watches: the assistant starts a fresh helper for each document, with the fixed
instructions in prompts/review_v1.md and permission only to read files. The helper first gets the text of the
document and answers; only then is it told where the IATI record is. So its first answer cannot be copied from
the record.

"prepare" writes to cache/bulk_<index date>/review/ (never committed or shared):
  set-b/<number>.txt     the start of the text of one document
  set-b/<code>.txt       the IATI record of the activities that link to it. The code looks random, so that a
                         helper cannot find the record before it is told the name
and to outputs/bulk_<index date>/part_b/:
  review_plan.csv        the documents drawn, the files, and who checks or repeats what

A helper is also shown the author's recent messages in the session that starts it. So the review runs in a session
of its own, in which nothing is said about the documents or the expected answers.

"collect" reads the records that Claude Code keeps of each helper on this computer, takes the exact answers, and
writes review_answers.jsonl (one line per review, as given) and review.csv (one row per review, as a table).
Every file a helper opened is compared with the two it was told to open.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402
from b2_read import EMAIL, PHONE  # noqa: E402

MADE_UP = config.HERE / "tests" / "fixtures" / "review"
FOLDERS = {"made-up": "set-a", "real": "set-b"}  # neutral names, because a helper sees the path of its file
# Where Claude Code keeps its records of this project: a folder named after the path, with "-" for "/".
INSTRUCTIONS = config.HERE / "prompts" / "review_v1.md"
HELPER = config.HERE / ".claude" / "agents" / "document-reviewer.md"  # where Claude Code looks for the helper
SESSIONS = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(config.HERE))
START = re.compile(r"Review (\d+[ab]?), stage ([12])\. The (?:document|IATI record) is in this file: (\S.*)")


# =============================================================================
# Preparing the text
# =============================================================================
def cut(text: str, limit: int, what: str) -> str:
    """The first characters of a text, with a first line that says whether it was cut.

    Long lines are broken at about 500 characters, because the helper's reading tool shortens very long ones."""
    text = re.sub(r"(?<=\S)[ \t\r\f\v]+", " ", text.replace("\r\n", "\n"))  # indentation is kept
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    note = f"[{what}: complete]"
    if len(text) > limit:
        note = f"[{what}: cut. These are the first {limit:,} of {len(text):,} characters]"
        text = text[:limit]
    text = re.sub(r"([^\n]{500}[^\s]{0,40})\s?", r"\1\n", text)
    return f"{note}\n\n{text}\n"


def words_of(el) -> str:
    """All text inside an element, for example the narratives of a title in several languages."""
    return " / ".join(t for t in (" ".join(x.split()) for x in el.itertext()) if t)


def record_text(activity) -> str:
    """The IATI record of one activity as plain lines, "element (attributes): text".

    Leaves out contact details and document links. Transactions are added up by type, year and currency."""
    lines, totals = [], {}
    default = activity.get("default-currency") or "currency not stated"

    def add(el, depth):
        if not isinstance(el.tag, str) or el.tag in ("contact-info", "document-link", "transaction"):
            return
        attributes = ", ".join(f"{k.split('}')[-1]}={v}" for k, v in el.attrib.items())
        parts = [c for c in el if isinstance(c.tag, str) and c.tag != "narrative"]
        own = " / ".join(filter(None, [" ".join((el.text or "").split())] + [words_of(c) for c in el if c.tag == "narrative"]))
        lines.append("  " * depth + el.tag + (f" ({attributes})" if attributes else "") + (f": {own}" if own else ""))
        for c in parts:
            add(c, depth + 1)

    for child in activity:
        if child.tag != "result":
            add(child, 0)
    for t in activity.iter("transaction"):
        value, kind, date = t.find("value"), t.find("transaction-type"), t.find("transaction-date")
        try:
            amount = float(value.text.replace(",", ""))
        except (AttributeError, TypeError, ValueError):
            continue
        key = ("no type" if kind is None else kind.get("code") or "no type",
               "no date" if date is None else (date.get("iso-date") or "no date")[:4], value.get("currency") or default)
        totals[key] = totals.get(key, 0) + amount
    if totals:
        lines.append(f"transactions, added up (default currency {default}; type 1 or 11 = incoming, 2 = commitment, "
                     "3 = disbursement, 4 = expenditure):")
        lines += [f"  type {k}, {y}: {v:,.0f} {c}" for (k, y, c), v in sorted(totals.items())]
    for child in activity.iter("result"):  # last, because they are the longest part if the record has to be cut
        add(child, 0)
    text = "\n".join(lines)
    return PHONE.sub("[number removed]", EMAIL.sub("[email removed]", text))


def find_activities(wanted: pd.DataFrame) -> dict:
    """{copy_id: record text}, read from the XML files of the bulk copy. Positions count from 0, as in Part A."""
    found = {}
    for (folder, file), g in wanted.groupby(["publisher_folder", "file"]):
        ids = dict(zip(g["position_in_file"], g["copy_id"]))
        path = config.BULK_DIR / "datasets" / folder / f"{file}.xml"
        for n, (_, el) in enumerate(etree.iterparse(str(path), tag="iati-activity", huge_tree=True,
                                                     resolve_entities=False, no_network=True)):
            if n in ids:
                found[ids[n]] = record_text(el)
            el.clear(keep_tail=True)
            while el.getprevious() is not None:
                del el.getparent()[0]
            if n >= max(ids):
                break
    return found


def write_packet(folder: Path, number: str, document: str, records: list[str], n_activities: int) -> dict:
    """Write the two files of one review and return their names."""
    code = hashlib.sha256(f"{config.SAMPLE_SEED}-{folder.name}-{number}".encode()).hexdigest()[:16]
    head = f"[{n_activities} activities link to this document; {len(records)} shown]\n\n" if n_activities > 1 else ""
    (folder / f"{number}.txt").write_text(cut(document, config.REVIEW_CHARS, "Text of the document"))
    (folder / f"{code}.txt").write_text(
        head + "\n".join(cut(r, config.REVIEW_RECORD_CHARS, "IATI record of one activity") for r in records))
    return {"number": number, "document_file": str(folder / f"{number}.txt"), "record_file": str(folder / f"{code}.txt")}


# =============================================================================
# The two sets of documents
# =============================================================================
def install_helper() -> None:
    """Copy the published instructions to the place where Claude Code reads them, at the start of a session."""
    if not HELPER.exists() or HELPER.read_bytes() != INSTRUCTIONS.read_bytes():
        HELPER.parent.mkdir(parents=True, exist_ok=True)
        HELPER.write_bytes(INSTRUCTIONS.read_bytes())
        print("The helper's instructions are new or changed: start a new Claude Code session before the review.")


def prepare_made_up() -> None:
    """The made-up documents in tests/fixtures/review/: <number>_document.txt and <number>_record.xml."""
    folder = config.cache_dir() / "review" / FOLDERS["made-up"]
    folder.mkdir(parents=True, exist_ok=True)
    install_helper()
    plan = []
    for path in sorted(MADE_UP.glob("*_document.txt")):
        number = path.name.split("_")[0]
        activity = etree.parse(str(MADE_UP / f"{number}_record.xml")).getroot()
        plan.append(write_packet(folder, number, path.read_text(), [record_text(activity)], 1))
    pd.DataFrame(plan).to_csv(folder / "plan.csv", index=False)
    print(f"{len(plan)} made-up documents in {folder}")


def draw(d: pd.DataFrame) -> pd.DataFrame:
    """Up to 25 documents per stratum, in random order with the fixed seed.

    Only document files (not web pages) that pass Levels 1 and 2 and hold no possible email address or telephone number."""
    ok = d["level1"] & d["level2"] & (d["type"] != "html") & (d["n_emails"] == 0) & (d["n_phones"] == 0)
    d = d[ok].sort_values("url").sample(frac=1, random_state=config.SAMPLE_SEED)
    # Numbered in turn from the strata: one of each, then a second of each, and so on. So the first documents come
    # from different strata, and a larger sample only adds numbers at the end.
    d["turn"] = d.groupby("stratum").cumcount()
    d = d[d["turn"] < config.REVIEW_PER_STRATUM].sort_values(["turn", "stratum"]).reset_index(drop=True)
    d["number"] = [f"{i + 1:03d}" for i in d.index]
    d["reviewed_twice"] = d.index < config.REVIEW_TWICE
    d["checked_by_person"] = ~d["reviewed_twice"] & (d.index < config.REVIEW_TWICE + config.REVIEW_CHECKED)
    return d


def prepare() -> None:
    out, folder = config.output_dir("part_b"), config.cache_dir() / "review" / FOLDERS["real"]
    folder.mkdir(parents=True, exist_ok=True)
    install_helper()
    d = draw(pd.read_csv(out / "read.csv"))
    if (out / "review_plan.csv").exists():  # a larger sample may add documents, but not change the numbers already given
        old = pd.read_csv(out / "review_plan.csv", dtype={"number": str})
        if list(old["url"]) != list(d["url"][: len(old)]):
            raise SystemExit("The new draw does not start with the documents in review_plan.csv. Nothing was changed.")
    links = pd.read_parquet(config.output_dir("part_a") / "links.parquet", columns=["url", "copy_id"])
    links["url"] = links["url"].str.strip()
    links = links[links["url"].isin(d["url"])].drop_duplicates()
    places = pd.read_parquet(config.TRACE_DIR / "activities_clean.parquet",
                             columns=["copy_id", "publisher_folder", "file", "position_in_file", "iati_identifier"])
    links = links.merge(places, on="copy_id").sort_values(["url", "iati_identifier", "copy_id"])
    shown = links[links.groupby("url").cumcount() < config.REVIEW_MAX_ACTIVITIES]
    records = find_activities(shown)
    packets = []
    for row in d.itertuples():
        x = json.loads((config.cache_dir() / "text" / f"{row.file}.json").read_text())
        if EMAIL.search(x["text"]) or PHONE.search(x["text"]):
            raise SystemExit(f"Document {row.number} may hold contact details. Nothing more was prepared.")
        mine = [records[c] for c in shown.loc[shown["url"] == row.url, "copy_id"]]
        packets.append(write_packet(folder, row.number, x["text"], mine, row.n_activities) | {"n_chars_text": len(x["text"])})
    d = d[["number", "url", "stratum", "file", "type", "n_activities", "detected_language", "mentions_activity",
           "mentions_activity_loose", "reviewed_twice", "checked_by_person"]].merge(pd.DataFrame(packets), on="number")
    d.to_csv(out / "review_plan.csv", index=False)
    print(f"{len(d)} documents in {folder}\n{d['stratum'].value_counts().to_string()}")


# =============================================================================
# Collecting the answers
# =============================================================================
def parse_answer(text: str) -> dict | None:
    """The JSON object in an answer, or None. A code fence around it is accepted."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        answer = json.loads(text)
    except json.JSONDecodeError:
        return None
    return answer if isinstance(answer, dict) else None


def read_helper(path: Path) -> dict | None:
    """One helper's record: its answer to each stage, exactly as given, and every tool it used."""
    review, stage = None, None
    for line in path.read_text().splitlines():
        entry = json.loads(line)
        message = entry.get("message") or {}
        content = message.get("content") or []
        blocks = [{"type": "text", "text": content}] if isinstance(content, str) else content
        if entry.get("type") == "user":
            for b in blocks:
                start = START.search(b.get("text", "")) if b["type"] == "text" else None
                if start:
                    number, stage, file = start.groups()
                    review = review or {"number": number, "helper": path.stem, "started": entry.get("timestamp"),
                                        "claude_code": entry.get("version"), "models": [], "told": {}, "tools": [], "handed_in": [], "answers": {}}
                    review["told"][stage] = file.strip()
        elif entry.get("type") == "assistant" and review:
            if message.get("model") not in review["models"]:
                review["models"].append(message.get("model"))
            for b in blocks:
                if b["type"] == "tool_use" and b["name"] == "SubagentHandback":  # how a helper hands in its answer
                    review["answers"][stage] = b["input"].get("message", "")
                    review["handed_in"].append(stage)
                elif b["type"] == "tool_use":
                    review["tools"].append({"stage": stage, "tool": b["name"], "file": b["input"].get("file_path")})
    settings = path.with_suffix(".prefix.json")  # Claude Code's own note of the tools and settings it used
    if review and settings.exists():
        state = json.loads(settings.read_text()).get("state", {})
        review["tools_available"], review["effort"] = state.get("toolNames"), state.get("effortValue")
    return review


def was_cut(file: str, what: str) -> bool | None:
    """Whether a text given to the helper was cut, from the note that cut() wrote above it."""
    return f"[{what}: cut." in Path(file).read_text() if file and Path(file).exists() else None


def as_row(r: dict) -> dict:
    """One review as one row of the table."""
    one, two = (parse_answer(r["answers"].get(s, "")) or {} for s in "12")
    row = {"number": r["number"], "helper": r["helper"], "started": r["started"], "model": "; ".join(map(str, r["models"])),
           "claude_code": r["claude_code"], "effort": r.get("effort"),
           "one_answer_per_stage": r["handed_in"] == ["1", "2"],
           "answers_valid": one.get("stage") == 1 and two.get("stage") == 2,
           "only_told_files": all(t["tool"] == "Read" and t["file"] == r["told"].get(t["stage"]) for t in r["tools"]),
           "read_both_files": {t["stage"] for t in r["tools"]} == {"1", "2"}}
    # What was really cut. The model's own label "cut text limits the review" can mean the document or the record.
    row["document_cut"] = was_cut(r["told"].get("1"), "Text of the document")
    row["record_cut"] = was_cut(r["told"].get("2"), "IATI record of one activity")
    flat = lambda v: v if v is None or isinstance(v, str) else json.dumps(v, ensure_ascii=False)  # noqa: E731
    for key in ("document_type", "document_languages", "covers", "activity_name", "activity_identifiers", "organizations",
                "objectives", "results", "dates", "locations", "budget", "evidence"):
        row[key] = flat(one.get(key))
    for key in ("same_activity", "matched_identifier", "basis", "reason", "adds_information", "new_information"):
        row[key] = flat(two.get(key))
    for item in ("objectives", "results", "dates", "locations", "budget"):
        row[f"compare_{item}"] = ((two.get("comparison") or {}).get(item) or {}).get("result")
    row["problems"] = "; ".join(sorted({p["type"] for a in (one, two) for p in a.get("problems") or []}))
    return row


def collect(which: str) -> None:
    folder = config.cache_dir() / "review" / FOLDERS[which]
    reviews = [read_helper(p) for p in SESSIONS.glob("*/subagents/agent-*.jsonl")]
    reviews = [r for r in reviews if r and r["told"].get("1", "").startswith(f"{folder}/")]
    out = folder if which == "made-up" else config.output_dir("part_b")
    if (out / "review_answers.jsonl").exists():  # keep answers whose session records are no longer on the computer
        old = map(json.loads, (out / "review_answers.jsonl").read_text().splitlines())
        reviews += [r for r in old if r["helper"] not in {x["helper"] for x in reviews}]
    reviews.sort(key=lambda r: (r["number"], r["started"]))
    (out / "review_answers.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in reviews))
    d = pd.DataFrame([as_row(r) for r in reviews])
    d.to_csv(out / "review.csv", index=False)
    print(d[["number", "model", "one_answer_per_stage", "answers_valid", "only_told_files", "read_both_files", "same_activity"]].to_string(index=False)
          if len(d) else "No reviews found.")
    if which == "real" and len(d):
        plan = pd.read_csv(out / "review_plan.csv", dtype={"number": str})
        wanted = [*plan["number"], *(plan.loc[plan["reviewed_twice"], "number"] + "b")]
        complete = d.loc[d["one_answer_per_stage"] & d["answers_valid"], "number"]
        left = [n for n in wanted if n not in set(complete)]
        print(f"{len(wanted) - len(left)} of {len(wanted)} reviews complete. Still to do: {', '.join(left) or 'none'}")
        twice = sorted(complete[complete.duplicated()].unique())
        if twice:
            print(f"More than one complete review with the same number: {', '.join(twice)}")


# =============================================================================
# The check by a person
# =============================================================================
CHECK_ITEMS = [  # (stage, key in the answer, what the person checks)
    ("1", "covers", "What the document covers"), ("1", "activity_name", "Name of the activity"),
    ("1", "activity_identifiers", "Project numbers or identifiers"), ("1", "organizations", "Organizations"),
    ("1", "objectives", "Objectives"), ("1", "results", "Results achieved"), ("1", "dates", "Dates"),
    ("1", "locations", "Locations"), ("1", "budget", "Budget"), ("1", "evidence", "Words copied as evidence"),
    ("2", "same_activity", "Same activity as the IATI record"), ("2", "reason", "Reason given"),
    ("2", "comparison.objectives", "Comparison: objectives"), ("2", "comparison.results", "Comparison: results"),
    ("2", "comparison.dates", "Comparison: dates"), ("2", "comparison.locations", "Comparison: locations"),
    ("2", "comparison.budget", "Comparison: budget"), ("2", "new_information", "What the document adds"),
    ("1+2", "problems", "Problems listed")]


def check_form() -> None:
    """A form with the model's answers for the documents marked checked_by_person, one row per item.

    Copies of each original file, of the text the model saw and of the IATI record go to cache/.../review/check/."""
    out = config.output_dir("part_b")
    form = out / "review_check.csv"
    if form.exists():
        raise SystemExit(f"{form} exists already. It may hold answers, so it is not replaced.")
    plan = pd.read_csv(out / "review_plan.csv", dtype={"number": str})
    plan = plan[plan["checked_by_person"]]
    answers = {r["number"]: r for r in map(json.loads, (out / "review_answers.jsonl").read_text().splitlines())}
    folder = config.cache_dir() / "review" / "check"
    folder.mkdir(exist_ok=True)
    rows = []
    for p in plan.itertuples():
        ending = {"opendocument": "odt"}.get(p.type, p.type)
        (folder / f"{p.number}_original.{ending}").write_bytes((config.cache_dir() / p.file).read_bytes())
        (folder / f"{p.number}_text_the_model_saw.txt").write_text(Path(p.document_file).read_text())
        (folder / f"{p.number}_iati_record.txt").write_text(Path(p.record_file).read_text())
        given = {s: parse_answer(answers[p.number]["answers"][s]) or {} for s in "12"}
        for stage, key, what in CHECK_ITEMS:
            if stage == "1+2":
                value = [x for s in "12" for x in given[s].get(key) or []]
            else:
                value = given[stage]
                for k in key.split("."):
                    value = (value or {}).get(k)
            if isinstance(value, dict):
                value = f"{value.get('result')}: {value.get('note')}"
            elif isinstance(value, list):
                value = " | ".join(
                    ", ".join(str(v) for v in x.values()) if isinstance(x, dict) else str(x) for x in value)
            rows.append({"number": p.number, "item": what, "model_answer": "" if value is None else value,
                         "verdict": "", "note": ""})
        rows.append({"number": p.number, "item": "Anything important the model missed", "model_answer": "",
                     "verdict": "", "note": ""})
    pd.DataFrame(rows).to_csv(form, index=False, encoding="utf-8-sig")  # the mark lets Excel read the accents
    print(f"{len(plan)} documents, {len(rows)} rows: fill in {form}; the files are in {folder}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["made-up"]:
        prepare_made_up()
    elif args == ["prepare"]:
        prepare()
    elif args == ["check"]:
        check_form()
    elif args in (["collect", "made-up"], ["collect", "real"]):
        collect(args[1])
    else:
        raise SystemExit("Usage: b3_ai_review.py made-up | prepare | collect made-up | collect real | check")
