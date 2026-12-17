"""Tests of b2_read.py on small made-up files. Run: .venv/bin/python -m pytest"""

import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "part_b_document_review")]
import b2_read as b2  # noqa: E402

LONG = "The water and sanitation project will build wells in forty villages and train local committees. " * 5


def make_pdf(*pages: str) -> bytes:
    """A small valid PDF with one line of text per page ("" for an empty page, "IMAGE" for a full-page image)."""
    n = len(pages)
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Count {n} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(n))}] >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, text in enumerate(pages):
        stream = f"BT /F1 2 Tf 10 100 Td ({text}) Tj ET"
        if text == "IMAGE":
            stream = "q 2000 0 0 200 0 0 cm BI /W 1 /H 1 /CS /G /BPC 8 ID x EI Q"
        objects += [f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 2000 200] /Contents {5 + 2 * i} 0 R "
                    "/Resources << /Font << /F1 3 0 R >> >> >>",
                    f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"]
    out, places = b"%PDF-1.4\n", []
    for i, o in enumerate(objects, 1):
        places.append(len(out))
        out += f"{i} 0 obj\n{o}\nendobj\n".encode()
    table = "".join(f"{p:010d} 00000 n \n" for p in places)
    return out + (f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}trailer\n"
                  f"<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF").encode()


def make_zip(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return buffer.getvalue()


def status(body: bytes) -> str:
    return b2.text_status(b2.extract(body))


def test_pdf():
    x = b2.extract(make_pdf(LONG, LONG))
    assert x["type"] == "pdf" and len(x["page_chars"]) == 2 and "forty villages" in x["text"] and not x["encrypted"]
    assert b2.text_status(x) == "text"
    assert status(b"stray bytes" + make_pdf(LONG)) == "text"
    assert status(make_pdf("IMAGE", "IMAGE", LONG)) == "scanned"  # two of three pages have no text
    assert status(make_pdf("", "", LONG)) == "not scanned, text not stored as text"
    assert status(make_pdf("", LONG)) == "text"  # exactly half is not more than half
    assert status(b"%PDF-1.4 nothing else") == "damaged"


def test_html():
    page = f"""<html><head><title>Project</title><style>p {{}}</style></head><body><!-- hidden --><p>{LONG}</p>
    <script>var secret</script><noscript>Enable JavaScript</noscript><footer>© 2020 Aid Org</footer></body></html>"""
    x = b2.extract(page.encode())
    assert x["title"] == "Project" and status(page.encode()) == "text"
    assert not any(w in x["text"] for w in ["hidden", "secret", "JavaScript"])
    assert "Aid Org" in x["text"] and "Aid Org" not in x["main_text"]
    assert status(b"<html><body><div id='app'></div><script>x</script></body></html>") == "too little text"


def test_viewer_page():
    x = b2.extract(f"<html><body>{LONG}</body></html>".encode())
    assert b2.text_status(x, url="https://www.youtube.com/watch?v=1") == "viewer page"
    assert b2.text_status(x, url="https://notyoutube.com/") == "text"


def test_title_in_menu_does_not_count():
    page = f"<html><body><nav>Rural Water Programme</nav><p>{LONG}</p></body></html>"
    row = {"url": "http://a.org/x", "final_url": "http://a.org/x", "file": "a.html", "declared_formats": [], "declared_languages": []}
    assert not b2.label(row, b2.extract(page.encode()), [("A-1", "A", "Rural Water Programme")], {})["mentions_title"]


def test_office():
    docx = make_zip({"word/document.xml": f'<w:d xmlns:w="w"><w:p><w:r><w:t>Wa</w:t></w:r><w:r><w:t>ter {LONG}</w:t></w:r></w:p></w:d>'})
    assert "Water" in b2.extract(docx)["text"] and status(docx) == "text"
    xlsx = make_zip({"xl/workbook.xml": "<w/>", "xl/sharedStrings.xml": '<s xmlns="m"><si><t>Budget</t></si></s>',
                     "xl/worksheets/sheet1.xml": '<s xmlns="m"><c t="s"><v>0</v></c><c><v>1500</v></c></s>'})
    assert b2.extract(xlsx)["text"].split() == ["Budget", "1500"]
    odt = make_zip({"mimetype": "x", "content.xml": '<o xmlns:t="t"><t:p>Hello <t:span>world</t:span></t:p></o>'})
    assert b2.extract(odt)["type"] == "opendocument" and b2.extract(odt)["text"] == "Hello world"


def test_suspects():
    check = lambda title, text: b2.suspect({"type": "html", "title": title, "text": text})  # noqa: E731
    assert check("Error 500", "x") and check("Win", "slot gacor casino") and check("", "")
    assert check("Report", "The page you asked for could not be found")
    assert check("Archive", "Verifying your browser") == "bot check"
    assert not check("Women denied services: study", LONG) and not check("Project", LONG)
    assert b2.suspect(b2.extract(b"File does not exist"))


def test_mentions():
    act = [("GB-1-202345", "GB-1", "Water and Sanitation in Rural Areas")]
    get = lambda text, a=act: {k[9:] for k, v in b2.mentions(text, a).items() if v} - {"activity", "activity_loose", "most_of_title"}  # noqa: E731
    assert get("Project GB-1-202345, phase 2") == {"identifier", "project_number"}
    assert get("Project number 202345.") == {"project_number"}
    assert get("Invoice 12023456") == set()  # part of a longer number
    assert get("WATER AND SANITATION\nin rural areas: final report") == {"title"}
    assert get("Water & Sanitation in Rural Areas") == {"title"}
    assert get("strategy for 2022-26", [("A-1-2022-26", "A-1", "Grant")]) == set()  # a range of years
    assert get("in 2019", [("GB-1-2019", "GB-1", "Training")]) == set()  # a year, and a short title
    assert get("training", [("GB-1-2019", "GB-1", "Training")]) == set()
    assert get("라오스 농촌개발 사업 보고서", [("KR-1", "KR", "라오스 농촌 개발사업")]) == {"title"}


def test_most_of_title():
    near = lambda text, title: b2.mentions(text, [("A-1", "A", title)])  # noqa: E731
    y = near("RIFT VALLEY WATER SUPPLY AND SANITATION PROJECT", "Kenya - Rift Valley Water Supply & Sanitation")
    assert y["mentions_most_of_title"] and y["mentions_activity_loose"] and not y["mentions_activity"]
    assert not near("the water supply and sanitation sector", "Kenya - Rift Valley Water Supply & Sanitation")["mentions_most_of_title"]
    assert not near("support to schools", "Support to schools")["mentions_most_of_title"]  # fewer than four words


def test_urls_and_formats():
    assert b2.is_home_page("https://a.org") and b2.is_home_page("http://a.org/en/") and b2.is_home_page("http://a.org/index.html")
    assert not b2.is_home_page("http://a.org/?p=12") and not b2.is_home_page("http://a.org/report.pdf")
    assert not b2.is_home_page("http://a.org/#/project/12")
    assert b2.declared_family("application/pdf") == "pdf" and b2.declared_family("application/http") == "other"


def test_governance():
    assert b2.reuse_terms("Licensed under CC BY 4.0. © 2020") == "open or Creative Commons license"
    assert b2.reuse_terms("Copyright 2019 Aid Org") == "copyright notice"
    assert b2.reuse_terms("The consultant assigns copyright to the client") == "none"
    assert b2.reuse_terms("This publication is licensed under the terms of the Open\nGovernment Licence") == "open or Creative Commons license"
    assert b2.reuse_terms("We follow the principles of Creative Commons") == "none"
    assert b2.reuse_terms("Photo: © Jane Doe. In the field") == "none" and b2.reuse_terms("map ©2023 Google") == "none"
    assert b2.reuse_terms("© Aid Org, 2021") == "copyright notice"
    assert b2.reuse_terms("No part of this report may be reproduced without permission") == "copyright notice"
    assert b2.reuse_terms("This report may be freely reproduced") == "reuse statement"
    n = b2.personal_data_counts("Write to a@b.org or A@b.org. Tel: 020 7946 0000, +44 20 7946 0001. Budget 12 345 678 900")
    assert n == {"n_emails": 1, "n_phones": 2}


def test_label():
    row = {"url": "http://a.org/x.pdf", "final_url": "http://a.org/x.pdf", "file": "a.html", "declared_formats": ["application/pdf"],
           "declared_languages": ["fr"]}
    x = b2.extract(f"<html><head><title>t</title></head><body>{LONG}</body></html>".encode())
    y = b2.label(row, x, [("A-1", "A", "T")], {})
    assert y["page_instead_of_file"] and not y["level1"] and y["level2"]
    assert y["detected_language"] == "en" and y["language_matches"] is False
    y = b2.label(row | {"declared_formats": ["text/html"]}, x, [], {"http://a.org/x.pdf": "gambling page"})
    assert not y["level1"] and not y["level2"] and "reuse_terms" not in y


def test_extract_in_a_separate_process(tmp_path):
    (tmp_path / "a.pdf").write_bytes(make_pdf(LONG))
    assert "forty villages" in b2.extract_safely(tmp_path / "a.pdf")["text"]
    assert b2.extract_safely(tmp_path / "missing.pdf")["error"] == "reader crashed"


def test_garbled_pdf():
    row = {"url": "http://a.org/x.pdf", "final_url": "http://a.org/x.pdf", "file": "a.pdf", "declared_formats": [], "declared_languages": ["en"]}
    x = {"type": "pdf", "text": "7 92978 26-017 30324 30324 60648 ;:- !: " * 30, "page_chars": [600], "page_images": [None]}
    y = b2.label(row, x, [("A-1", "A", "T")], {})
    assert y["text_status"] == "garbled text" and not y["level2"] and "mentions_activity" not in y


def test_offline_page_loads_nothing():
    page = (b'<html><head><meta http-equiv="refresh" content="0;url=https://x.org"><link rel="stylesheet" href="https://x.org/a.css">'
            b'</head><body background="https://x.org/b.png"><script>go()</script>before<img src="https://x.org/c.png">after'
            b'<a href="https://x.org">link</a><iframe src="https://x.org"></iframe></body></html>')
    copy = b2.offline_page(page).decode()
    assert "x.org" not in copy and "go()" not in copy
    assert "before" in copy and "after" in copy and "link" in copy
