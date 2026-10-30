"""Build the submission documents from their Markdown sources.

For each part:
- Markdown -> HTML (pandoc, template.html + style.css) -> PDF (headless Edge), then a page footer is
  stamped on every page (PyMuPDF);
- Markdown -> Word (pandoc, reference.docx), then Word updates the table of contents.
Then the combined PDF (cover + contents + the four parts) and the zip.

    python submission/_build/build.py              # everything
    python submission/_build/build.py --part 3     # one part only (no combined PDF, no zip)
    python submission/_build/build.py --no-word    # PDFs only

Needs pandoc 3, Microsoft Edge (or Chrome), Python with PyMuPDF and Pillow; Word for the contents
of the .docx files (without Word they still build, and Word asks to update the contents when opened).

Markdown conventions (the .md files also read well on GitHub):
- the first line "# Title" becomes the cover title;
- images get their print size from their pixel size (at most 170 x 200 mm); a title "w=120" on an
  image, as in ![caption](file.png "w=120"), caps its width at 120 mm ("h=150" caps the height at
  150 mm); when file.svg exists next to
  file.png, the PDF uses the SVG (Word keeps the PNG);
- links to other files in the folder become plain text in the PDF and Word files.
"""
import argparse
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image

BUILD = Path(__file__).resolve().parent
ROOT = BUILD.parent  # submission/
TMP = BUILD / "tmp"

TEAM = [
    "Fares Ayman Gaber",
    "Sama El Moataz Bellah Mohammed",
    "Malak Abdelaziz Shoaib",
    "Sarah Abdullrahman Kamal El-Din",
    "Mohamed Elsayed Ahmed Afify",
]
INSTRUCTOR = "Eng. Abdelrahman Elmashtoly"
REPOSITORY = "github.com/Fares-Ayman-1/AI-Physical-Therapy-CV"
DATE = "31 October 2026 (project week 4)"
AUTHOR = "AI Physical Therapy team"

PARTS = [
    dict(num=1, folder="01_Project_Planning", name="Project_Planning",
         subtitle="Scope, work breakdown, timeline, milestones, roles, risks and KPIs."),
    dict(num=2, folder="02_Stakeholder_Analysis", name="Stakeholder_Analysis",
         subtitle="Who is affected by the project, what they need, how much they can influence it, "
                  "and how we involve them."),
    dict(num=3, folder="03_Database_Design", name="Database_Design",
         subtitle="The PostgreSQL data model of the web platform: ERD, data dictionary, "
                  "normalization, constraints and the SQL scripts."),
    dict(num=4, folder="04_UI_UX_Design", name="UI_UX_Design",
         subtitle="Users, information architecture, user flows, the design system and every "
                  "screen of the patient and physiotherapist portals."),
]

BOX_W, BOX_H = 170.0, 200.0  # largest printed image, mm
MUTED = (0x5A / 255, 0x65 / 255, 0x77 / 255)

IMAGE = re.compile(r'!\[([^\]]*)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)')
LINK = re.compile(r'(?<!!)\[([^\]]+)\]\(([^)\s]+)\)')


def find_browser():
    for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if Path(p).exists():
            return p
    for name in ("msedge", "google-chrome", "chromium", "chrome"):
        if shutil.which(name):
            return shutil.which(name)
    sys.exit("Edge or Chrome is needed to print the PDFs.")


def browser(*args):
    """Run the browser headless with its own throw-away profile."""
    cmd = [find_browser(), "--headless=new", "--disable-gpu", "--no-first-run",
           f"--user-data-dir={TMP / 'browser-profile'}", *args]
    subprocess.run(cmd, check=True, capture_output=True, timeout=180)


def split_title(text):
    """The first '# Title' line is the cover title; the rest is the body."""
    first, _, rest = text.partition("\n")
    if not first.startswith("# "):
        sys.exit("The first line of each part must be '# Title'.")
    return first[2:].strip(), rest


def print_size(path, cap_w, cap_h):
    w, h = Image.open(path).size
    width = min(BOX_W, cap_w or BOX_W, (cap_h or BOX_H) * w / h)
    return f"{width:.0f}mm"


def prepare(body, folder, for_html):
    """Size the images and turn file links into plain text."""
    def image(m):
        alt, src, title = m.group(1), m.group(2), m.group(3) or ""
        path = (folder / src).resolve()
        if not path.exists():
            sys.exit(f"Missing image in {folder.name}: {src}")
        cap_w = float(title[2:]) if title.startswith("w=") else None
        cap_h = float(title[2:]) if title.startswith("h=") else None
        svg = path.with_suffix(".svg")
        if for_html:  # the PDF gets the vector drawing when there is one, so it stays sharp when zoomed
            target = (svg if svg.exists() else path).as_uri()
        else:
            target = src
        return f"![{alt}]({target}){{width={print_size(path, cap_w, cap_h)}}}"

    def link(m):
        text, target = m.group(1), m.group(2)
        if target.startswith(("http://", "https://", "#", "mailto:")):
            return m.group(0)
        return text

    return LINK.sub(link, IMAGE.sub(image, body))


def pandoc(args, text):
    subprocess.run(["pandoc", *args], input=text.encode("utf-8"), check=True)


def stamp_footer(pdf_path, title):
    doc = fitz.open(pdf_path)
    n = doc.page_count
    for i, page in enumerate(doc):
        if i == 0:
            continue  # the cover
        w, h = page.rect.width, page.rect.height
        y = h - 11 * 72 / 25.4
        left = f"AI Physical Therapy  |  {title}"
        right = f"page {i + 1} of {n}"
        page.insert_text((18 * 72 / 25.4, y), left, fontsize=7.5, fontname="helv", color=MUTED)
        rw = fitz.get_text_length(right, fontname="helv", fontsize=7.5)
        page.insert_text((w - 18 * 72 / 25.4 - rw, y), right, fontsize=7.5, fontname="helv",
                         color=MUTED)
    doc.set_metadata({"title": f"AI Physical Therapy — {title}", "author": AUTHOR,
                      "subject": "DEPI graduation project", "creator": "", "producer": ""})
    out = pdf_path.with_suffix(".stamped.pdf")
    doc.save(out, garbage=3, deflate=True)
    doc.close()
    out.replace(pdf_path)
    return n


def build_pdf(part, title, body):
    folder = ROOT / part["folder"]
    html = TMP / f"{part['name']}.html"
    meta = ["-M", f"title={title}", "-M", f"part=Part {part['num']} of 4",
            "-M", f"subtitle={part['subtitle']}", "-M", f"instructor={INSTRUCTOR}",
            "-M", f"repository={REPOSITORY}", "-M", f"date={DATE}"]
    for name in TEAM:
        meta += ["-M", f"team={name}"]
    pandoc(["-f", "markdown", "-t", "html5", "--standalone", "--template", str(BUILD / "template.html"),
            "--css", (BUILD / "style.css").as_uri(), "--toc", "--toc-depth=2", *meta,
            "-o", str(html)], prepare(body, folder, for_html=True))
    pdf = folder / f"{part['name']}.pdf"
    browser("--no-pdf-header-footer", "--generate-pdf-document-outline",
            "--virtual-time-budget=20000", f"--print-to-pdf={pdf}", html.as_uri())
    pages = stamp_footer(pdf, title)
    print(f"  {pdf.relative_to(ROOT)}: {pages} pages")
    return pdf


def build_docx(part, title, body):
    folder = ROOT / part["folder"]
    out = folder / f"{part['name']}.docx"
    meta = ["-M", f"title={title}", "-M", f"subtitle={part['subtitle']}",
            "-M", f"author=Team: {', '.join(TEAM)}", "-M", f"author=Instructor: {INSTRUCTOR}",
            "-M", f"date={DATE}"]
    pandoc(["-f", "markdown", "-t", "docx", "--reference-doc", str(BUILD / "reference.docx"),
            "--resource-path", str(folder), "--toc", "--toc-depth=2", *meta, "-o", str(out)],
           prepare(body, folder, for_html=False))
    print(f"  {out.relative_to(ROOT)}")
    return out


def word_update(paths):
    """Let Word fill in the tables of contents (pandoc leaves them empty)."""
    if not paths or not shutil.which("powershell"):
        return
    files = ",".join(f"'{p}'" for p in paths)
    script = (
        "$ErrorActionPreference='Stop'; $w = New-Object -ComObject Word.Application; "
        "$w.Visible = $false; $w.DisplayAlerts = 0; "
        f"foreach ($p in @({files})) {{ $d = $w.Documents.Open($p); "
        "foreach ($t in $d.TablesOfContents) { $t.Update() }; $d.Save(); $d.Close() }; $w.Quit()")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)
    if r.returncode:
        print("  (Word not available: the contents will update when the files are opened)")
    else:
        print("  Word filled in the contents")


COMBINED_COVER = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;700;800&display=swap">
<link rel="stylesheet" href="{css}"></head><body>
<section class="cover">
  <div class="kicker">Digital Egypt Pioneers Initiative (DEPI) · Microsoft Machine Learning track</div>
  <div class="project">AI Physical Therapy</div>
  <div class="tag">An AI rehabilitation assistant using computer vision and machine learning</div>
  <div class="bar"></div>
  <div class="part">Graduation project submission</div>
  <h1 class="title">Planning, stakeholders, database and UI/UX design</h1>
  <p class="subtitle">Four documents in one file. Each part also exists on its own, as PDF and Word, in
  the numbered folders of this submission.</p>
  <div class="meta">
    <p><strong>Team:</strong> {team}</p>
    <p><strong>Instructor:</strong> {instructor}</p>
    <p><strong>Repository:</strong> {repository}</p>
    <p>{date}</p>
  </div>
</section>
<nav class="toc"><h2>Contents</h2><table><thead><tr><th>Part</th><th>Document</th><th>What it covers</th>
<th>Page</th></tr></thead><tbody>{rows}</tbody></table></nav>
</body></html>"""


def build_combined(built):
    """built: list of (part, title, pdf_path)."""
    start, rows = 3, []
    for part, title, pdf in built:
        n = fitz.open(pdf).page_count
        rows.append(f"<tr><td>{part['num']}</td><td><strong>{title}</strong></td>"
                    f"<td>{part['subtitle']}</td><td>{start}</td></tr>")
        start += n
    html = TMP / "combined_cover.html"
    html.write_text(COMBINED_COVER.format(
        css=(BUILD / "style.css").as_uri(), team=" · ".join(TEAM), instructor=INSTRUCTOR,
        repository=REPOSITORY, date=DATE, rows="".join(rows)), encoding="utf-8")
    cover_pdf = TMP / "combined_cover.pdf"
    browser("--no-pdf-header-footer", "--virtual-time-budget=20000", f"--print-to-pdf={cover_pdf}",
            html.as_uri())
    out = fitz.open()
    out.insert_pdf(fitz.open(cover_pdf))
    toc = [[1, "Cover and contents", 1]]
    for part, title, pdf in built:
        offset = out.page_count
        src = fitz.open(pdf)
        out.insert_pdf(src)
        toc.append([1, f"Part {part['num']} — {title}", offset + 1])
        toc += [[lvl + 1, t, p + offset] for lvl, t, p in src.get_toc()]
    out.set_toc(toc)
    out.set_metadata({"title": "AI Physical Therapy — DEPI submission", "author": AUTHOR,
                      "subject": "DEPI graduation project", "creator": "", "producer": ""})
    path = ROOT / "AI_Physical_Therapy_Submission.pdf"
    out.save(path, garbage=3, deflate=True)
    print(f"  {path.name}: {out.page_count} pages")


def build_zip():
    path = ROOT / "AI_Physical_Therapy_Submission.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(ROOT.rglob("*")):
            rel = f.relative_to(ROOT)
            if f.is_dir() or rel.parts[0] == "_build" or f == path:
                continue
            z.write(f, Path("AI_Physical_Therapy_Submission") / rel)
    print(f"  {path.name}: {path.stat().st_size / 2**20:.1f} MB")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--part", type=int, choices=[1, 2, 3, 4])
    ap.add_argument("--no-word", action="store_true")
    args = ap.parse_args()
    TMP.mkdir(exist_ok=True)
    built, docx = [], []
    for part in PARTS:
        if args.part and part["num"] != args.part:
            continue
        print(f"Part {part['num']}: {part['folder']}")
        md = ROOT / part["folder"] / f"{part['name']}.md"
        title, body = split_title(md.read_text(encoding="utf-8-sig"))
        built.append((part, title, build_pdf(part, title, body)))
        if not args.no_word:
            docx.append(build_docx(part, title, body))
    word_update(docx)
    if not args.part:
        print("Combined")
        build_combined(built)
        build_zip()


if __name__ == "__main__":
    main()
