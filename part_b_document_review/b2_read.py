"""Part B, step 2: read the retrieved documents.

Run from the project folder:

    .venv/bin/python part_b_document_review/b2_read.py trial    (about 50 files)
    .venv/bin/python part_b_document_review/b2_read.py all      (every file, about 7 minutes)
    .venv/bin/python part_b_document_review/b2_read.py labels   (every file, using the text already extracted)
    .venv/bin/python part_b_document_review/b2_read.py check    (draws 40 files for a person to check)

Works only on the files already in cache/. It makes no web requests and uses no paid service.

Writes to outputs/bulk_<index date>/part_b/ (trial: read_trial.csv, read_trial_manifest.json):

  read.csv            one row per retrieved URL of the sample: labels and counts, never any text
  read_manifest.json  the settings, the code version and the counts

and to cache/bulk_<index date>/ (never committed or shared):

  text/<file>.json    the extracted text of each file
  suspects.csv        pages that may be an error, an advertisement or a placeholder, for a person to check
                      (trial: suspects_trial.csv)

"check" writes check_by_hand.csv to outputs/ (a form to fill in, without the script's labels) and copies of
the files to cache/bulk_<index date>/check/.

The files come from many websites and are untrusted. Each one is read in a separate process with a time
limit, so a damaged or hostile file can only stop its own process. Nothing in a file is ever run, and
pages are read without loading anything they refer to.

How it works, for each file:
  1. extract()  finds the type from the first bytes and takes out the text (in the separate process)
  2. label()    compares the text and the type with what the IATI data say (Levels 1 to 4, governance)

In R terms, the main loop is:  files |> mutate(x = map(file, extract)) |> mutate(y = map(x, label))
"""

import io
import json
import math
import re
import subprocess
import sys
import unicodedata
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
from lxml import etree, html

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config  # noqa: E402

# Pages confirmed by a person as errors, advertisements or placeholders (columns: url, reason).
CONFIRMED_FILE = Path(__file__).resolve().parent / "false_successes.csv"


# =============================================================================
# 1. Type and text of a file
# =============================================================================
def file_type(body: bytes) -> str:
    """The type from the first bytes; for zip and old Office files, from what is inside."""
    head = body[:1024]
    if b"%PDF" in head:  # a few files have stray bytes before the PDF starts; PDF readers accept this
        return "pdf"
    if body.startswith(b"PK\x03\x04"):
        try:
            names = set(zipfile.ZipFile(io.BytesIO(body)).namelist())
        except zipfile.BadZipFile:
            return "other"
        for part, name in [("word/document.xml", "docx"), ("xl/workbook.xml", "xlsx"), ("ppt/presentation.xml", "pptx"),
                           ("content.xml", "opendocument")]:
            if part in names:
                return name
        return "other"
    if body.startswith(b"\xd0\xcf\x11\xe0"):
        for mark, name in [("WordDocument", "doc"), ("Workbook", "xls"), ("PowerPoint Document", "ppt")]:
            if mark.encode("utf-16-le") in body:
                return name
        return "old office"
    if body.startswith((b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"II*\x00", b"MM\x00*")):
        return "image"
    if body[4:8] == b"ftyp":
        return "video"
    start = head.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if start.startswith(b"<!doctype html") or b"<html" in head.lower():
        return "html"
    return "other"


def largest_image(page) -> float:
    """Share of the page covered by its largest image: close to 1 on a scanned page."""
    import pypdfium2 as pdfium
    size, share = page.get_width() * page.get_height(), 0.0
    for image in page.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE], max_depth=3):
        left, bottom, right, top = image.get_bounds()
        share = max(share, (right - left) * (top - bottom) / size)
    return round(share, 2)


def pdf_text(body: bytes) -> dict:
    """Text of each page. "error" is set if the file needs a password or is damaged."""
    import pypdfium2 as pdfium
    try:
        doc = pdfium.PdfDocument(body)
        pages, images = [], []
        for page in doc:
            pages.append(page.get_textpage().get_text_bounded())
            images.append(largest_image(page) if n_chars(pages[-1]) < config.MIN_PAGE_CHARS else None)
    except pdfium.PdfiumError as error:
        return {"error": "password" if "password" in str(error).lower() else "damaged"}
    # A word split at the end of a line is marked by U+FFFE or a soft hyphen: join it again.
    pages = [re.sub("[￾­]\\s*", "", p) for p in pages]
    return {"text": "\n".join(pages), "page_chars": [n_chars(p) for p in pages], "page_images": images,
            "encrypted": pdfium.raw.FPDF_GetSecurityHandlerRevision(doc) != -1}


def page_encoding(body: bytes) -> str | None:
    """utf-8 if the page can be read as such; otherwise None: the page itself says which encoding it uses."""
    try:
        body.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return None


def html_text(body: bytes) -> dict:
    """The text a page holds without running JavaScript. Scripts, styles and "please enable JavaScript"
    messages are left out. "main_text" also leaves out the menu and the footer, which say little about the page itself."""
    try:
        page = html.document_fromstring(body, parser=html.HTMLParser(encoding=page_encoding(body), no_network=True))
    except (etree.ParserError, etree.XMLSyntaxError):  # nothing on the page
        return {"text": ""}
    hidden = "ancestor::script or ancestor::style or ancestor::noscript or ancestor::template or ancestor::svg"
    around = ("ancestor::nav or ancestor::footer or ancestor::*[not(self::body or self::html)]"
              "[contains(@id, 'footer') or contains(@class, 'footer')]")
    get = lambda test: " ".join(page.xpath(f"//body//text()[{test}]"))  # noqa: E731
    return {"title": " ".join(page.xpath("//head//title//text()")), "text": get(f"not({hidden})"),
            "main_text": get(f"not({hidden}) and not({around})"),
            "license_links": " ".join(page.xpath("//a[contains(@href, 'creativecommons.org/')]/@href"))}


def office_text(body: bytes, kind: str) -> dict:
    """Text of a docx, xlsx, pptx or OpenDocument file: a zip file with XML inside."""
    z = zipfile.ZipFile(io.BytesIO(body))
    if sum(i.file_size for i in z.infolist()) > config.MAX_UNPACKED_BYTES:
        return {"error": "too large when unpacked"}
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
    read = lambda name: etree.fromstring(z.read(name), parser)  # noqa: E731
    local = lambda el: etree.QName(el).localname if isinstance(el.tag, str) else ""  # noqa: E731
    names = sorted(z.namelist())
    if kind == "xlsx":
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = ["".join(t.text or "" for t in si.iter("{*}t")) for si in read("xl/sharedStrings.xml").iter("{*}si")]
        cells = []
        for name in names:
            if re.fullmatch(r"xl/worksheets/[^/]+\.xml", name):
                for c in read(name).iter("{*}c"):
                    value = c.findtext("{*}v")
                    if c.get("t") == "s" and value:
                        cells.append(shared[int(value)])
                    else:
                        cells.append(value or "".join(t.text or "" for t in c.iter("{*}t")))
        return {"text": "\n".join(cells)}
    want = {"docx": r"word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml", "pptx": r"ppt/slides/[^/]+\.xml",
            "opendocument": r"(content|styles)\.xml"}[kind]
    out = []
    for name in names:
        if re.fullmatch(want, name):
            for el in read(name).iter():
                if kind == "opendocument":  # text sits directly in paragraphs and spans
                    if local(el) in ("p", "h"):
                        out.append("".join(el.itertext()))
                elif local(el) == "p":  # one paragraph at a time; words are split over several <t>
                    out.append("".join(t.text or "" for t in el.iter("{*}t")))
    return {"text": "\n".join(out)}


def extract(body: bytes) -> dict:
    """The type and the text of one file."""
    kind = file_type(body)
    out = {"type": kind, "text": ""}
    try:
        if kind == "pdf":
            out |= pdf_text(body)
        elif kind == "html":
            out |= html_text(body)
        elif kind in ("docx", "xlsx", "pptx", "opendocument"):
            out |= office_text(body, kind)
        elif kind == "other" and b"\x00" not in body:
            out |= {"type": "plain text", "text": body.decode("utf-8", errors="replace")}
    except (zipfile.BadZipFile, etree.XMLSyntaxError, KeyError, IndexError, ValueError):
        out["error"] = "damaged"
    return out


def extract_safely(path: Path) -> dict:
    """extract() in a separate process with a time limit."""
    try:
        done = subprocess.run([sys.executable, __file__, "extract-one", str(path)], capture_output=True,
                              timeout=config.READ_SECONDS)
        return json.loads(done.stdout) if done.returncode == 0 else {"type": "unknown", "text": "", "error": "reader crashed"}
    except subprocess.TimeoutExpired:
        return {"type": "unknown", "text": "", "error": "took too long"}


# =============================================================================
# 2. Labels
# =============================================================================
def n_chars(text: str) -> int:
    """Characters without spaces and line breaks."""
    return len(re.sub(r"\s+", "", text))


# Sites that show a file or a video inside their own page. The text of the page is the site's, not the document's.
VIEWER_SITES = ("youtube.com", "youtu.be", "vimeo.com", "issuu.com", "drive.google.com", "box.com")
# The four old Office files (doc, xls) of the sample, read separately by the assistant on 16 December 2026: all hold text.
OLD_OFFICE_WITH_TEXT = {"83d0c7fd", "15fd6f35", "874062da", "385b8a74"}  # start of the file name in the cache


def text_status(x: dict, file: str = "", url: str = "") -> str:
    """Level 2: can the text be extracted? file: name in the cache; url: final address."""
    if x.get("error"):
        return x["error"]
    if x["type"] in ("image", "video"):
        return "not a text format"
    if x["type"] in ("doc", "xls", "ppt", "old office"):
        return "text, checked separately" if file[:8] in OLD_OFFICE_WITH_TEXT else "check by hand"
    host = urlsplit(str(url)).hostname or ""
    if x["type"] == "html" and any(host == v or host.endswith("." + v) for v in VIEWER_SITES):
        return "viewer page"
    if pages := x.get("page_chars"):
        images = [i for n, i in zip(pages, x["page_images"]) if n < config.MIN_PAGE_CHARS]  # pages without text
        if len(images) / len(pages) > config.SCANNED_SHARE:
            # A scan is one image over the whole page. Otherwise the letters are stored as shapes or small pictures.
            scans = sum(i >= config.SCAN_IMAGE_SHARE for i in images)
            return "scanned" if scans / len(images) > 0.5 else "not scanned, text not stored as text"
    return "text" if n_chars(x["text"]) >= config.MIN_TEXT_CHARS else "too little text"


# Signs of a page that is not what the publisher linked to. They only select pages for a person to check.
ERROR_TITLE = re.compile(r"\berror\b|not found|\b40[34]\b|\b50[0-4]\b|unavailable|maintenance|no encontrad|introuvable|"
                         r"nicht gefunden|niet gevonden|account suspended|coming soon", re.I)
ERROR_TEXT = re.compile(r"(page|file|document|resource)[^.]{0,40}(not (be )?found|does not exist|no longer (exists|available))|"
                        r"page introuvable|domain (name )?(is|may be) for sale|this domain|access denied", re.I)
BOT_CHECK = re.compile(r"verifying your browser|verify to continue|(confirm|verify) that you.{0,3}re (a )?human", re.I)
GAMBLING = re.compile(r"\b(slot|casino|gacor|togel|judi|maxwin|sportsbook|betting|poker)\b", re.I)


def suspect(x: dict) -> str:
    """Why a page may be a false success ("" if there is no sign of it)."""
    title, text = x.get("title", ""), x["text"]
    if x["type"] not in ("html", "plain text"):
        return ""
    if len(GAMBLING.findall(title + " " + text)) >= 3:
        return "gambling words"
    if n_chars(text) < 3000 and BOT_CHECK.search(title + " " + text):
        return "bot check"
    if ERROR_TITLE.search(title):
        return "title looks like an error"
    if n_chars(text) < 3000 and ERROR_TEXT.search(text):
        return "text looks like an error"
    if x["type"] == "plain text" or (not title.strip() and n_chars(text) < config.MIN_TEXT_CHARS):
        return "almost empty, no title"
    return ""


FILE_FAMILIES = {"pdf", "word", "excel", "powerpoint", "opendocument"}


def declared_family(code: str) -> str:
    """The kind of file a declared format code stands for."""
    code = str(code).strip().lower()
    for pattern, name in [(r"application/(x-)?pdf", "pdf"), (r"text/html|application/xhtml\+xml", "html"),
                          (r"application/(msword|vnd\.openxmlformats-officedocument\.wordprocessingml\.document)", "word"),
                          (r"application/(vnd\.ms-excel|vnd\.openxmlformats-officedocument\.spreadsheetml\.sheet)", "excel"),
                          (r"application/(vnd\.ms-powerpoint|vnd\.openxmlformats-officedocument\.presentationml\.presentation)",
                           "powerpoint"),
                          (r"application/vnd\.oasis\.opendocument\.(text|spreadsheet|presentation)", "opendocument"),
                          (r"image/.+", "image"), (r"video/.+", "video"), (r"text/plain", "plain text")]:
        if re.fullmatch(pattern, code):
            return name
    return "other"


RETURNED_FAMILY = {"docx": "word", "doc": "word", "xlsx": "excel", "xls": "excel", "pptx": "powerpoint", "ppt": "powerpoint"}


def is_home_page(url: str) -> bool:
    """The address of a website's front page: no path, or only a language or an index page."""
    p = urlsplit(str(url))
    return not p.query and not p.fragment.strip("/!") and bool(
        re.fullmatch(r"/*((index|default|home)(\.\w+)?|[a-z]{2}([-_][a-z]{2})?)?/*", p.path.lower()))


def words(text: str) -> str:
    """Lower case, only letters and digits, one space between words, "&" as "and": for comparing titles with texts."""
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold().replace("&", " and ")))


CJK = re.compile("[぀-ヿ㐀-鿿가-힯]")


def most_of_title(title: str, plain: str, joined: str) -> bool:
    """The looser title measure: a run of words from the title is in the text, at least config.NEAR_TITLE_WORDS
    words long and at least config.NEAR_TITLE_SHARE of the title. title, plain: as words() returns them.
    In Chinese, Japanese and Korean, characters are counted instead of words (joined: the text without spaces)."""
    if CJK.search(title):
        parts, least, text, glue = list(title.replace(" ", "")), config.MIN_TITLE_CHARS_CJK, joined, ""
    else:
        parts, least, text, glue = title.split(), config.NEAR_TITLE_WORDS, plain, " "
    n = max(least, math.ceil(config.NEAR_TITLE_SHARE * len(parts)))
    runs = (glue.join(parts[i:i + n]) for i in range(len(parts) - n + 1))
    return any((f" {run} " if glue else run) in text for run in runs)


def mentions(text: str, activities: list[tuple]) -> dict:
    """Level 4: does the text mention an activity that links to it? activities: (identifier, reference of
    the reporting organization, title). Three signs, from strong to weak, count for "mentions_activity". The
    looser title measure is reported next to them and counts only for "mentions_activity_loose"."""
    plain = f" {words(text)} "
    joined = plain.replace(" ", "")
    found = {"mentions_identifier": False, "mentions_project_number": False, "mentions_title": False}
    near = False
    for identifier, org, title in set(activities):
        identifier, org, title = (str(v).strip() if isinstance(v, str) else "" for v in (identifier, org, title))

        def whole(code: str) -> bool:
            """The code is in the text, whatever its separators, and is not part of a longer number or word."""
            parts = re.findall(r"[^\W_]+", code)
            return bool(parts) and bool(re.search(r"(?<![^\W_])" + r"[\W_]{0,3}".join(map(re.escape, parts)) + r"(?![^\W_])",
                                                  text, re.I))
        if not found["mentions_identifier"] and len(identifier) >= 8:
            found["mentions_identifier"] = whole(identifier)
        if not found["mentions_project_number"] and org and identifier.casefold().startswith(org.casefold()):
            number = identifier[len(org):]
            without_years = re.sub(r"(?<!\d)(19|20)\d\d(?!\d)", "", number)
            if sum(c.isdigit() for c in without_years) >= config.MIN_NUMBER_DIGITS:
                found["mentions_project_number"] = whole(number)
        if not found["mentions_title"]:
            t = words(title)
            short = t.replace(" ", "")
            if CJK.search(t):  # spaces between words vary in these scripts
                found["mentions_title"] = len(short) >= config.MIN_TITLE_CHARS_CJK and short in joined
            else:
                found["mentions_title"] = len(short) >= config.MIN_TITLE_CHARS and f" {t} " in plain
        if not near:
            near = most_of_title(words(title), plain, joined)
    strict = any(found.values())
    return found | {"mentions_most_of_title": near, "mentions_activity": strict, "mentions_activity_loose": strict or near}


def language_code(code: str) -> str:
    """The code without a country (en-GB is en); the codes for Norwegian (nb, nn) count as one language."""
    code = re.split("[-_]", code.strip().lower())[0]
    return "no" if code in ("nb", "nn") else code


# The text has to say that something is licensed, not only name a license (reports cite other works' licenses).
OPEN_LICENSE = re.compile(r"(licen[cs]ed|available|published|released|distributed|shared|covered)( \w+)? (under|by|with)\b[^.]{0,80}?"
                          r"(creative ?commons|\bCC[ -]BY|\bCC0\b|open government licen[cs]e|open data commons)", re.I)
PERMISSION = re.compile(r"(may|can) be (freely )?(reproduced|copied|quoted|reprinted)(?![^.]{0,80}without)|"
                        r"reproduction is (authori[sz]ed|permitted)|reproduction (est )?autoris", re.I)
# "©" needs a year after it: without one it is usually the credit of a photograph. Map credits are left out.
COPYRIGHT = re.compile(r"(?<!photo credit )(©|\(c\)|\bcopyright\b)(?! ?(19|20)\d\d (google|openstreetmap))[^©]{0,40}?\b(19|20)\d\d\b|"
                       r"all ?rights reserved|no part of this [^.]{0,60}may be reproduced|"
                       r"tous droits r[ée]serv[ée]s|todos los derechos reservados|todos os direitos reservados|"
                       r"alle rechten voorbehouden|alle rechte vorbehalten|tutti i diritti riservati|無断転載|"
                       r"저작권|版权所有|جميع الحقوق محفوظة", re.I)


def reuse_terms(text: str, license_links: str = "") -> str:
    """Governance: the most open terms stated in the text. license_links: links to a Creative Commons license."""
    text = " ".join(text.split())  # a phrase can run over two lines
    if license_links.strip() or OPEN_LICENSE.search(text):
        return "open or Creative Commons license"
    no_part = re.compile(r"no part of this [^.]{0,60}$", re.I)
    if any(not no_part.search(text[:m.start()][-80:]) for m in PERMISSION.finditer(text)):
        return "reuse statement"
    return "copyright notice" if COPYRIGHT.search(text) else "none"


EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+")
PHONE = re.compile(r"(?:(?<![\w+])\+|\b(?:tel|tél|phone|telephone|téléphone|telefon|telefoon|teléfono|telefone|mobile|mob|cell|fax"
                   r"|전화|電話)\b[ .:()]{0,4}\+?)(\(?\d[\d ().\-/ ]{6,20}\d)", re.I)


def personal_data_counts(text: str) -> dict:
    """Governance: how many different email addresses and telephone numbers. Only the counts leave this function."""
    phones = {re.sub(r"\D", "", p) for p in PHONE.findall(text)}
    return {"n_emails": len({e.lower() for e in EMAIL.findall(text)}),
            "n_phones": len({p for p in phones if 8 <= len(p) <= 15})}


def label(row: dict, x: dict, activities: list[tuple], confirmed: dict) -> dict:
    """All labels of one retrieved URL. row: its line of retrieval.csv, with declared_formats and
    declared_languages (lists) added. x: what extract() returned."""
    from py3langid import classify
    kind, text = x["type"], f'{x.get("title", "")}\n{x["text"]}'
    status = text_status(x, row["file"], row["final_url"])
    declared = {declared_family(f) for f in row["declared_formats"]}
    returned = RETURNED_FAMILY.get(kind, kind)
    out = {
        "type": kind,
        # Level 1
        "false_success": confirmed.get(row["url"], ""), "suspect": suspect(x),
        "published_home_page": is_home_page(row["url"]),
        "redirected_to_home_page": is_home_page(row["final_url"]) and not is_home_page(row["url"]),
        "format_matches": returned in declared if declared else None,
        "page_instead_of_file": kind == "html" and bool(declared) and declared <= FILE_FAMILIES,
        # Level 2
        "text_status": status, "n_chars": n_chars(x["text"]),
        "n_pages": len(x["page_chars"]) if "page_chars" in x else None,
        "pages_without_text": sum(n < config.MIN_PAGE_CHARS for n in x["page_chars"]) if "page_chars" in x else None,
        "encrypted": x.get("encrypted"),
        "proprietary_format": kind in ("doc", "xls", "ppt", "old office"),
    }
    out["level1"] = not (out["false_success"] or out["redirected_to_home_page"] or out["page_instead_of_file"])
    out["level2"] = status.startswith("text") and not out["false_success"]
    if status != "text" or out["false_success"]:
        return out  # nothing to compare: the columns below stay empty
    # Level 3
    codes = {language_code(c) for c in row["declared_languages"]}
    out["detected_language"] = language_code(classify(text[:200_000])[0])
    if kind == "pdf" and out["detected_language"] == "zxx":  # scans with a hidden text of random characters
        return out | {"text_status": "garbled text", "level2": False, "detected_language": None}
    out["declared_languages"] = ";".join(sorted(codes))
    # zxx: no language found (numbers or garbled text). pcm: Nigerian Pidgin, often confused with lists of
    # English names. Neither says whether the declared language is right, so they are not compared.
    unclear = not codes or out["detected_language"] in ("zxx", "pcm")
    out["language_matches"] = None if unclear else out["detected_language"] in codes
    out["korean_declared_as_kr"] = out["detected_language"] == "ko" and "kr" in codes
    # Level 4 and governance
    main = f'{x.get("title", "")}\n{x.get("main_text", x["text"])}'  # a title in a site's menu does not count
    out |= mentions(main, activities)
    out["reuse_terms"] = reuse_terms(text, x.get("license_links", ""))
    out["reuse_terms_only_around_page"] = out["reuse_terms"] != "none" and reuse_terms(main, x.get("license_links", "")) == "none"
    return out | personal_data_counts(text)


# =============================================================================
# 3. The run
# =============================================================================
def load_files() -> tuple[pd.DataFrame, dict]:
    """The retrieved URLs of the sample, and for each URL the links and activities that use it."""
    part_b = config.output_dir("part_b")
    d = pd.read_csv(part_b / "retrieval.csv", low_memory=False)
    sample = pd.read_csv(part_b / "sample.csv", keep_default_na=False)
    d = d[d["outcome"] == "retrieved"].drop(columns="stratum")
    d = d.merge(sample[["url", "stratum", "main_publisher", "n_activities"]], on="url")  # leaves out the 9 pilot-only URLs
    links = pd.read_parquet(config.output_dir("part_a") / "links.parquet",
                            columns=["url", "format", "languages", "copy_id", "iati_identifier", "reporting_org_ref"])
    links["url"] = links["url"].str.strip()
    links = links[links["url"].isin(d["url"])]
    titles = pd.read_parquet(config.TRACE_DIR / "activities_clean.parquet", columns=["copy_id", "title"])
    links = links.merge(titles, on="copy_id", how="left")
    by_url = {}
    for url, g in links.groupby("url"):
        by_url[url] = {
            "declared_formats": sorted(g["format"].dropna().loc[lambda s: s.str.strip() != ""].unique()),
            "declared_languages": sorted({c for v in g["languages"].dropna() for c in v.split(";") if c.strip()}),
            "activities": list(g[["iati_identifier", "reporting_org_ref", "title"]].itertuples(index=False, name=None))}
    return d, by_url


def trial_files(d: pd.DataFrame) -> pd.DataFrame:
    """Files for the trial, spread over strata and types: the first of each combination, then the second, ..."""
    d = d.sample(frac=1, random_state=config.SAMPLE_SEED)
    turn = d.groupby(["stratum", "sniffed_type"]).cumcount()
    return d.iloc[turn.argsort(kind="stable")[: config.TRIAL_FILES]]


def run(trial: bool, reuse_text: bool = False) -> None:
    out, cache = config.output_dir("part_b"), config.cache_dir()
    d, by_url = load_files()
    if trial:
        d = trial_files(d)
    confirmed = {}
    if CONFIRMED_FILE.exists():
        confirmed = pd.read_csv(CONFIRMED_FILE).set_index("url")["reason"].to_dict()
    (cache / "text").mkdir(exist_ok=True)

    def read_one(name: str) -> dict:
        if reuse_text:
            return json.loads((cache / "text" / f"{name}.json").read_text())
        x = extract_safely(cache / name)
        (cache / "text" / f"{name}.json").write_text(json.dumps(x))
        return x
    with ThreadPoolExecutor(4) as pool:  # four files at a time
        texts = list(pool.map(read_one, d["file"]))

    rows, suspects = [], []
    for row, x in zip(d.to_dict("records"), texts):
        info = by_url[row["url"]]
        y = label(row | info, x, info["activities"], confirmed)
        rows.append({k: row[k] for k in ["url", "stratum", "main_publisher", "n_activities", "file"]} | y)
        if y["suspect"] and not y["false_success"]:
            suspects.append({"url": row["url"], "final_url": row["final_url"], "suspect": y["suspect"], "file": row["file"],
                             "title": x.get("title", "").strip(), "start_of_text": " ".join(x["text"].split())[:200]})
    end = "_trial" if trial else ""
    result = pd.DataFrame(rows)
    # Web pages with exactly the same text at different addresses: a search form, or an application that needs
    # JavaScript to show the project. Home pages are left out (they are the same page on purpose).
    pages = pd.DataFrame({"text": [x["text"] for x in texts], "address": d["final_url"].str.replace(r"^https?://(www\.)?", "", regex=True).to_numpy()})
    pages = pages[((result["type"] == "html") & (result["text_status"] == "text") & ~result["published_home_page"]
                   & ~result["redirected_to_home_page"]).to_numpy()]
    same = pages.groupby("text")["address"].transform("nunique") > 1
    generic = same[same].index[result.loc[same[same].index, "false_success"] == ""]
    result.loc[generic, "text_status"] = "generic page"
    result.loc[generic, "level2"] = False
    content = list(result.columns[result.columns.get_loc("detected_language"):])
    result[content] = result[content].astype(object)
    result.loc[generic, content] = None  # the text says nothing about the document
    result.to_csv(out / f"read{end}.csv", index=False)
    pd.DataFrame(suspects).to_csv(cache / f"suspects{end}.csv", index=False)
    settings = ["MIN_TEXT_CHARS", "MIN_PAGE_CHARS", "SCANNED_SHARE", "SCAN_IMAGE_SHARE", "MIN_TITLE_CHARS", "MIN_TITLE_CHARS_CJK",
                "NEAR_TITLE_WORDS", "NEAR_TITLE_SHARE", "MIN_NUMBER_DIGITS", "READ_SECONDS", "MAX_UNPACKED_BYTES"]
    counts = {c: result[c].value_counts(dropna=False).rename(str).to_dict() for c in ["type", "text_status", "level1", "level2"]}
    (out / f"read{end}_manifest.json").write_text(json.dumps({
        "run_utc": pd.Timestamp.now("UTC").isoformat(timespec="seconds"), "code_version": config.code_version(),
        "settings": {k: getattr(config, k) for k in settings}, "files": len(result), "still_to_check_by_hand": len(suspects),
        "counts": {c: {str(k): int(v) for k, v in n.items()} for c, n in counts.items()}}, indent=1))
    print(f"{len(result)} files read; {len(suspects)} suspects to check by hand")


def offline_page(body: bytes) -> bytes:
    """A copy of a web page that is safe to open in a browser: only its text and structure. Opening the saved page
    itself would load images and scripts from the website, which is a request to a publisher site."""
    try:
        page = html.document_fromstring(body, parser=html.HTMLParser(encoding=page_encoding(body), no_network=True))
    except (etree.ParserError, etree.XMLSyntaxError):
        page = html.document_fromstring("<html><body></body></html>")
    etree.strip_elements(page, "script", "style", "noscript", "template", "svg", "iframe", "frame", "frameset", "object", "embed",
                         "link", "meta", "base", "img", "video", "audio", "source", "picture", etree.Comment, with_tail=False)
    for el in page.iter():
        el.attrib.clear()  # no addresses, no actions, nothing to load
    return (b'<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'">'
            + html.tostring(page, encoding="utf-8"))


def draw_check() -> None:
    """The files for a person to check: half document files, half web pages, taken in turn from the strata."""
    out, folder = config.output_dir("part_b"), config.cache_dir() / "check"
    form = out / "check_by_hand.csv"
    if form.exists():
        raise SystemExit(f"{form} exists already. It may hold answers, so it is not replaced.")
    d, by_url = load_files()
    labels = pd.read_csv(out / "read.csv")[["url", "type"]]
    trial = pd.read_csv(out / "read_trial.csv")["url"]  # the rules were corrected on these, so they prove little
    d = d.merge(labels, on="url").loc[lambda x: ~x["url"].isin(trial)]
    d = d.sample(frac=1, random_state=config.SAMPLE_SEED)
    picked = []
    for group in (d[d["type"] != "html"], d[d["type"] == "html"]):
        turn = group.groupby("stratum").cumcount()
        picked.append(group.iloc[turn.argsort(kind="stable")[: config.CHECK_FILES // 2]])
    picked = pd.concat(picked).reset_index(drop=True)
    folder.mkdir(exist_ok=True)
    rows = []
    for i, row in picked.iterrows():
        body = (config.cache_dir() / row["file"]).read_bytes()
        ending = {"opendocument": "odt", "image": "jpg", "video": "mp4", "plain text": "txt"}.get(row["type"], row["type"])
        name = f"{i + 1:02d}.{ending}"
        (folder / name).write_bytes(offline_page(body) if row["type"] == "html" else body)
        info = by_url[row["url"]]
        activities = sorted({(a, t if isinstance(t, str) else "") for a, _, t in info["activities"]})
        rows.append({"open_this_file": name, "intended_file": "", "text_readable": "", "language_right": "", "names_activity": "",
                     "note": "", "declared_formats": "; ".join(info["declared_formats"]),
                     "declared_languages": "; ".join(info["declared_languages"]),
                     "activities": " | ".join(f"{a}: {t}" for a, t in activities[:5]), "n_activities": len(activities),
                     "published_address": row["url"], "final_address": row["final_url"], "file": row["file"]})
    pd.DataFrame(rows).to_csv(form, index=False, encoding="utf-8-sig")  # the mark lets Excel read the accents
    print(f"{len(rows)} files to check: fill in {form}; the files are in {folder}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2 and args[0] == "extract-one":  # used by extract_safely()
        print(json.dumps(extract(Path(args[1]).read_bytes())))
    elif args in (["trial"], ["all"], ["labels"]):
        run(trial=args == ["trial"], reuse_text=args == ["labels"])
    elif args == ["check"]:
        draw_check()
    else:
        raise SystemExit("Usage: b2_read.py trial | all | labels | check")
