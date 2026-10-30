"""Make reference.docx: the Word styles pandoc uses for the .docx files.

Run once (needs python-docx); the result is kept in this folder, so build.py only needs pandoc.
    pandoc -o _build/pandoc_default.docx --print-default-data-file reference.docx
    python _build/make_reference_docx.py
"""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
NAVY = RGBColor(0x1B, 0x2B, 0x4A)
BLUE = RGBColor(0x2F, 0x5E, 0x9E)
INK = RGBColor(0x16, 0x23, 0x3D)
MUTED = RGBColor(0x5A, 0x65, 0x77)
BODY_FONT = "Calibri"
HEAD_FONT = "Segoe UI"


def set_font(style, name, size=None, color=None, bold=None):
    style.font.name = name
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), name)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        fonts.attrib.pop(qn(attr), None)
    if size:
        style.font.size = Pt(size)
    if color is not None:
        style.font.color.rgb = color
    if bold is not None:
        style.font.bold = bold


def border(tag, color="DCE2EA", size=4):
    el = OxmlElement(f"w:{tag}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), color)
    return el


def style_table(doc):
    """Pandoc tables use the style "Table": light borders, navy header row."""
    st = doc.styles["Table"]
    el = st.element
    tblpr = el.find(qn("w:tblPr"))
    if tblpr is None:
        tblpr = OxmlElement("w:tblPr")
        el.append(tblpr)
    for old in tblpr.findall(qn("w:tblBorders")):
        tblpr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(border(side))
    tblpr.append(borders)
    mar = OxmlElement("w:tblCellMar")
    for side, w in (("top", 40), ("left", 80), ("bottom", 40), ("right", 80)):
        m = OxmlElement(f"w:{side}")
        m.set(qn("w:w"), str(w))
        m.set(qn("w:type"), "dxa")
        mar.append(m)
    tblpr.append(mar)
    rpr = el.find(qn("w:rPr"))
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        el.append(rpr)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "18")  # 9 pt
    rpr.append(sz)
    for old in el.findall(qn("w:tblStylePr")):
        el.remove(old)
    first = OxmlElement("w:tblStylePr")
    first.set(qn("w:type"), "firstRow")
    frpr = OxmlElement("w:rPr")
    b = OxmlElement("w:b")
    frpr.append(b)
    col = OxmlElement("w:color")
    col.set(qn("w:val"), "FFFFFF")
    frpr.append(col)
    first.append(frpr)
    tcpr = OxmlElement("w:tcPr")
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "1B2B4A")
    tcpr.append(shd)
    first.append(tcpr)
    el.append(first)


def add_page_footer(doc):
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Mm(20))
    sec.top_margin, sec.bottom_margin = Mm(18), Mm(20)
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run("AI Physical Therapy · page ")
    run.font.size, run.font.color.rgb = Pt(8), MUTED
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "16")
    rpr.append(sz)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    p._p.append(fld)


def main():
    doc = Document(HERE / "pandoc_default.docx")
    styles = doc.styles
    # No colour on body styles: a paragraph-style colour would beat the table style's white header text.
    for name in ("Normal", "Body Text", "First Paragraph", "Compact"):
        if name in [s.name for s in styles]:
            set_font(styles[name], BODY_FONT, 10.5)
    set_font(styles["Title"], HEAD_FONT, 26, NAVY, True)
    set_font(styles["Subtitle"], HEAD_FONT, 13, BLUE, False)
    for name in ("Author", "Date"):
        set_font(styles[name], BODY_FONT, 10.5)
    set_font(styles["Heading 1"], HEAD_FONT, 18, NAVY, True)
    set_font(styles["Heading 2"], HEAD_FONT, 15, NAVY, True)
    set_font(styles["Heading 3"], HEAD_FONT, 12, BLUE, True)
    set_font(styles["Heading 4"], HEAD_FONT, 10.5, NAVY, True)
    for name in ("Heading 2",):
        styles[name].paragraph_format.space_before = Pt(18)
    set_font(styles["Image Caption"], BODY_FONT, 9, MUTED, False)
    set_font(styles["Table Caption"], BODY_FONT, 9, MUTED, False)
    set_font(styles["Block Text"], BODY_FONT, 10.5)
    styles["Date"].paragraph_format.space_after = Pt(0)
    # The contents start on a new page, after the title block.
    if "TOC Heading" in [s.name for s in styles]:
        set_font(styles["TOC Heading"], HEAD_FONT, 15, NAVY, True)
        styles["TOC Heading"].paragraph_format.page_break_before = True
    style_table(doc)
    add_page_footer(doc)
    doc.save(HERE / "reference.docx")
    print("wrote", HERE / "reference.docx")


if __name__ == "__main__":
    main()
