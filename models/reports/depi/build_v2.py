"""28 Nov 2026 update of the DEPI submission: part 5 (AI Models), an addendum to part 3, covers "Part N of 5",
the combined PDF and the zip. Parts 1-4 keep their PDFs and Word files (their sources were cleaned away); only
their cover pages are re-rendered with the same template, metadata and date.

    python build_v2.py <real submission folder>
"""
import subprocess
import sys
from pathlib import Path

import fitz

import build as B

SRC = B.ROOT                                   # the sources in the scratchpad
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None   # the real submission/ folder
DATE5 = "28 November 2026 (project week 8)"
TOTAL = 5
PARTS = B.PARTS + [dict(num=5, folder="05_AI_Models", name="AI_Models",
                        subtitle="The machine-learning models: data, training and judging rules, the results of "
                                 "every model, the one final test, and how the models run in the app.")]


def meta(part, title, date):
    m = ["-M", f"title={title}", "-M", f"part=Part {part['num']} of {TOTAL}", "-M", f"subtitle={part['subtitle']}",
         "-M", f"instructor={B.INSTRUCTOR}", "-M", f"repository={B.REPOSITORY}", "-M", f"date={date}"]
    for name in B.TEAM:
        m += ["-M", f"team={name}"]
    return m


def html_to_pdf(html: Path, pdf: Path):
    B.browser("--no-pdf-header-footer", "--generate-pdf-document-outline", "--virtual-time-budget=20000",
              f"--print-to-pdf={pdf}", html.as_uri())


def cover_title(pdf: Path, num: int) -> str:
    lines = [l.strip() for l in fitz.open(pdf)[0].get_text().splitlines() if l.strip()]
    i = lines.index(f"Part {num} of 4")
    return lines[i + 1]


def new_cover(part, title, date) -> Path:
    html = B.TMP / f"cover_{part['num']}.html"
    B.pandoc(["-f", "markdown", "-t", "html5", "--standalone", "--template", str(B.BUILD / "template.html"),
              "--css", (B.BUILD / "style.css").as_uri(), *meta(part, title, date), "-o", str(html)], "")
    pdf = B.TMP / f"cover_{part['num']}.pdf"
    html_to_pdf(html, pdf)
    return pdf


def replace_cover(pdf_path: Path, cover_pdf: Path):
    doc, cov = fitz.open(pdf_path), fitz.open(cover_pdf)
    toc = doc.get_toc()
    doc.insert_pdf(cov, from_page=0, to_page=0, start_at=0)
    doc.delete_page(1)
    doc.set_toc(toc)
    out = pdf_path.with_suffix(".new.pdf")
    doc.save(out, garbage=3, deflate=True)
    doc.close()
    out.replace(pdf_path)


def build_part5():
    part = PARTS[4]
    title, body = B.split_title((SRC / part["folder"] / f"{part['name']}.md").read_text(encoding="utf-8"))
    folder = SRC / part["folder"]
    html = B.TMP / f"{part['name']}.html"
    B.pandoc(["-f", "markdown", "-t", "html5", "--standalone", "--template", str(B.BUILD / "template.html"),
              "--css", (B.BUILD / "style.css").as_uri(), "--toc", "--toc-depth=2", *meta(part, title, DATE5),
              "-o", str(html)], B.prepare(body, folder, for_html=True))
    dest = OUT / part["folder"]
    (dest / "figures").mkdir(parents=True, exist_ok=True)
    for f in (folder / "figures").iterdir():
        (dest / "figures" / f.name).write_bytes(f.read_bytes())
    pdf = dest / f"{part['name']}.pdf"
    html_to_pdf(html, pdf)
    print(f"  part 5 PDF: {B.stamp_footer(pdf, title)} pages")
    docx = dest / f"{part['name']}.docx"
    dmeta = ["-M", f"title={title}", "-M", f"subtitle={part['subtitle']}",
             "-M", f"author=Team: {', '.join(B.TEAM)}", "-M", f"author=Instructor: {B.INSTRUCTOR}",
             "-M", f"date={DATE5}"]
    B.pandoc(["-f", "markdown", "-t", "docx", "--reference-doc", str(B.BUILD / "reference.docx"),
              "--resource-path", str(folder), "--toc", "--toc-depth=2", *dmeta, "-o", str(docx)],
             B.prepare(body, folder, for_html=False))
    B.word_update([docx])
    return part, title, pdf


ADDENDUM_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&family=JetBrains+Mono&display=swap">
<link rel="stylesheet" href="{css}"></head><body><main>{body}</main></body></html>"""


def addendum_part3():
    md = (SRC / "03_Database_Design" / "Addendum.md").read_text(encoding="utf-8")
    body = subprocess.run(["pandoc", "-f", "markdown", "-t", "html5"], input=md.encode("utf-8"),
                          capture_output=True, check=True).stdout.decode("utf-8")
    html = B.TMP / "addendum3.html"
    html.write_text(ADDENDUM_HTML.format(css=(B.BUILD / "style.css").as_uri(), body=body), encoding="utf-8")
    pdf = B.TMP / "addendum3.pdf"
    html_to_pdf(html, pdf)
    add = fitz.open(pdf)
    n = add.page_count
    for i, page in enumerate(add):
        w, h = page.rect.width, page.rect.height
        y = h - 11 * 72 / 25.4
        page.insert_text((18 * 72 / 25.4, y), "AI Physical Therapy  |  Database Design  |  addendum, 28 November 2026",
                         fontsize=7.5, fontname="helv", color=B.MUTED)
        right = f"addendum page {i + 1} of {n}"
        rw = fitz.get_text_length(right, fontname="helv", fontsize=7.5)
        page.insert_text((w - 18 * 72 / 25.4 - rw, y), right, fontsize=7.5, fontname="helv", color=B.MUTED)
    target = OUT / "03_Database_Design" / "Database_Design.pdf"
    doc = fitz.open(target)
    toc = doc.get_toc()
    start = doc.page_count
    doc.insert_pdf(add)
    doc.set_toc(toc + [[1, "Addendum: AI fields per repetition", start + 1]])
    out = target.with_suffix(".new.pdf")
    doc.save(out, garbage=3, deflate=True)
    doc.close()
    out.replace(target)
    print(f"  part 3 PDF: {n} addendum page(s) appended")
    # Word: the addendum as a .docx with the same styles, inserted at the end of the part's document
    add_docx = B.TMP / "addendum3.docx"
    B.pandoc(["-f", "markdown", "-t", "docx", "--reference-doc", str(B.BUILD / "reference.docx"),
              "-o", str(add_docx)], md)
    word = OUT / "03_Database_Design" / "Database_Design.docx"
    script = ("$ErrorActionPreference='Stop'; $w = New-Object -ComObject Word.Application; $w.Visible = $false; "
              "$w.DisplayAlerts = 0; "
              f"$d = $w.Documents.Open('{word}'); $r = $d.Content; $r.Collapse(0); $r.InsertBreak(7); "
              f"$r = $d.Content; $r.Collapse(0); $r.InsertFile('{add_docx}'); $d.Save(); $d.Close(); $w.Quit()")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, timeout=300)
    print("  part 3 Word: addendum appended" if r.returncode == 0 else f"  part 3 Word FAILED: {r.stderr[-400:]}")


COVER = B.COMBINED_COVER.replace("Planning, stakeholders, database and UI/UX design",
                                 "Planning, stakeholders, database, UI/UX design and AI models") \
    .replace("Four documents in one file", "Five documents in one file")


def combined(built):
    start, rows = 3, []
    for part, title, pdf in built:
        n = fitz.open(pdf).page_count
        rows.append(f"<tr><td>{part['num']}</td><td><strong>{title}</strong></td>"
                    f"<td>{part['subtitle']}</td><td>{start}</td></tr>")
        start += n
    html = B.TMP / "combined_cover.html"
    html.write_text(COVER.format(css=(B.BUILD / "style.css").as_uri(), team=" · ".join(B.TEAM),
                                 instructor=B.INSTRUCTOR, repository=B.REPOSITORY, date=DATE5, rows="".join(rows)),
                    encoding="utf-8")
    cover = B.TMP / "combined_cover.pdf"
    B.browser("--no-pdf-header-footer", "--virtual-time-budget=20000", f"--print-to-pdf={cover}", html.as_uri())
    out = fitz.open()
    out.insert_pdf(fitz.open(cover))
    toc = [[1, "Cover and contents", 1]]
    for part, title, pdf in built:
        offset = out.page_count
        src = fitz.open(pdf)
        out.insert_pdf(src)
        toc.append([1, f"Part {part['num']} — {title}", offset + 1])
        toc += [[lvl + 1, t, p + offset] for lvl, t, p in src.get_toc()]
    out.set_toc(toc)
    out.set_metadata({"title": "AI Physical Therapy — DEPI submission", "author": B.AUTHOR,
                      "subject": "DEPI graduation project", "creator": "", "producer": ""})
    path = OUT / "AI_Physical_Therapy_Submission.pdf"
    out.save(path, garbage=3, deflate=True)
    print(f"  combined: {out.page_count} pages")


def main():
    B.TMP.mkdir(exist_ok=True)
    built = []
    for part in B.PARTS:
        pdf = OUT / part["folder"] / f"{part['name']}.pdf"
        title = cover_title(pdf, part["num"])
        replace_cover(pdf, new_cover(part, title, B.DATE))
        print(f"  part {part['num']} cover: Part {part['num']} of {TOTAL} ({title})")
        built.append((part, title, pdf))
    addendum_part3()
    built.append(build_part5())
    combined(built)
    B.ROOT = OUT
    B.build_zip()


if __name__ == "__main__":
    main()
