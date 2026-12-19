"""Build a publication-grade Microsoft Word (.docx) RAIT B.E. Major Project Report
for MatsyaAI Maharashtra matching RAITreport.cls layout, typography, tables, figures,
IEEE references, appendices, and official certificate/approval sheets.
"""

from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, Mm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

ROOT = Path(__file__).resolve().parent
FIG_DIR = ROOT / "figures"
LOGO = ROOT / "rait-dypu-logo.png"
OUT_DOCX = ROOT.parent / "reports" / "MatsyaAI_RAIT_BE_Major_Project_Report.docx"

NAVY = RGBColor(0x0F, 0x2B, 0x46)
BLUE = RGBColor(0x03, 0x69, 0xA1)
DARK = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x47, 0x55, 0x69)


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, color="94A3B8", sz="4") -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def set_table_no_borders(table) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/>'
        f'  <w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_bottom_border(paragraph, color="0369A1", sz="12") -> None:
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        f'  <w:bottom w:val="single" w:sz="{sz}" w:space="4" w:color="{color}"/>'
        f'</w:pBdr>'
    )
    pPr.append(pBdr)


def add_page_field(run, field_text="PAGE") -> None:
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> %s </w:instrText>' % (nsdecls("w"), field_text))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.extend([fldChar1, instrText, fldChar2, fldChar3])


def add_toc_field(doc: Document) -> None:
    p = doc.add_paragraph()
    run = p.add_run()
    fld_begin = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instr = parse_xml(r'<w:instrText %s xml:space="preserve"> TOC \o "1-2" \h \z \u </w:instrText>' % nsdecls("w"))
    fld_sep = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    hint_t = parse_xml(
        r'<w:t %s>Right-click here and select "Update Field" in Microsoft Word to populate automatic page numbers.</w:t>'
        % nsdecls("w")
    )
    fld_end = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.extend([fld_begin, instr, fld_sep, hint_t, fld_end])
    run.font.name = "Times New Roman"
    run.font.size = Pt(10)
    run.italic = True
    run.font.color.rgb = MUTED


def set_section_page_numbering(section, fmt: str = "decimal", start: int = 1) -> None:
    sectPr = section._sectPr
    pgNumType = sectPr.find(qn("w:pgNumType"))
    if pgNumType is None:
        pgNumType = OxmlElement("w:pgNumType")
        sectPr.append(pgNumType)
    pgNumType.set(qn("w:fmt"), fmt)
    pgNumType.set(qn("w:start"), str(start))


def configure_a4(section, left_in=1.25, right_in=1.0, top_in=1.0, bottom_in=1.0) -> None:
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Inches(left_in)
    section.right_margin = Inches(right_in)
    section.top_margin = Inches(top_in)
    section.bottom_margin = Inches(bottom_in)


def style_run(run, size=12, bold=False, italic=False, color=DARK, font="Times New Roman"):
    run.font.name = font
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color
    return run


def add_body(doc: Document, text: str, space_after=6, line_spacing=1.5, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    r = p.add_run(text)
    style_run(r, 12)
    return p


def add_bullet(doc: Document, lead: str, text: str):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.4
    p.paragraph_format.space_after = Pt(3)
    if lead:
        r1 = p.add_run(lead + " ")
        style_run(r1, 11.5, bold=True, color=NAVY)
    r2 = p.add_run(text)
    style_run(r2, 11.5)
    return p


def add_num(doc: Document, lead: str, text: str):
    p = doc.add_paragraph(style="List Number")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.4
    p.paragraph_format.space_after = Pt(3)
    if lead:
        r1 = p.add_run(lead + " ")
        style_run(r1, 11.5, bold=True, color=NAVY)
    r2 = p.add_run(text)
    style_run(r2, 11.5)
    return p


def add_chapter_heading(doc: Document, num_label: str, title: str, page_break=True):
    if page_break:
        doc.add_page_break()
    if num_label:
        p0 = doc.add_paragraph()
        p0.paragraph_format.space_before = Pt(12)
        p0.paragraph_format.space_after = Pt(2)
        r0 = p0.add_run(num_label.upper())
        style_run(r0, 12, bold=True, color=BLUE)
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(0 if num_label else 10)
    p.paragraph_format.space_after = Pt(14)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    style_run(r, 18, bold=True, color=NAVY)
    add_bottom_border(p, "0369A1", "12")
    return p


def add_h2(doc: Document, text: str):
    p = doc.add_paragraph(style="Heading 2")
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    style_run(r, 13.5, bold=True, color=NAVY)
    return p


def add_h3(doc: Document, text: str):
    p = doc.add_paragraph(style="Heading 3")
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    style_run(r, 12, bold=True, color=BLUE)
    return p


def add_equation(doc: Document, eq_text: str, eq_num: str):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_no_borders(tbl)
    c0, c1 = tbl.rows[0].cells
    c0.width = Inches(5.3)
    c1.width = Inches(0.8)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(4)
    p0.paragraph_format.space_after = Pt(4)
    style_run(p0.add_run(eq_text), 11.5, italic=True, color=NAVY)
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(4)
    p1.paragraph_format.space_after = Pt(4)
    style_run(p1.add_run(eq_num), 11, color=DARK)


def add_styled_table(doc: Document, caption: str, headers: list, rows: list, col_widths=None, font_size=9.5):
    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pc.paragraph_format.space_before = Pt(10)
    pc.paragraph_format.space_after = Pt(4)
    pc.paragraph_format.keep_with_next = True
    style_run(pc.add_run(caption), 10.5, bold=True, color=NAVY)

    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl, "94A3B8", "4")

    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        set_cell_shading(cell, "0F2B46")
        set_cell_margins(cell, 80, 80, 95, 95)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        style_run(p.add_run(h), font_size, bold=True, color=RGBColor(0xFF, 0xFF, 0xFF))
        if col_widths:
            cell.width = Inches(col_widths[j])

    for i, rdata in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        bg = "F8FAFC" if i % 2 == 1 else "FFFFFF"
        for j, val in enumerate(rdata):
            cell = row.cells[j]
            set_cell_shading(cell, bg)
            set_cell_margins(cell, 65, 65, 95, 95)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            style_run(p.add_run(val), font_size - 0.3, bold=(j == 0 and "MatsyaAI" in val), color=DARK)
            if col_widths:
                cell.width = Inches(col_widths[j])

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(6)
    return tbl


def add_figure(doc: Document, filename: str, caption: str, width_in=6.0):
    img_path = FIG_DIR / filename
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(10)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(str(img_path), width=Inches(width_in))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(10)
    style_run(p_cap.add_run(caption), 10, bold=False, italic=True, color=MUTED)


def setup_header_footer(section, show_header=True):
    section.different_first_page_header_footer = False
    hdr = section.header
    hdr.is_linked_to_previous = False
    hp = hdr.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if show_header:
        style_run(hp.add_run("MatsyaAI Maharashtra — B.E. Major Project Report (RAIT, 2026–27)"), 9, italic=True, color=MUTED)
        add_bottom_border(hp, "CBD5E1", "4")
    else:
        hp.text = ""

    ftr = section.footer
    ftr.is_linked_to_previous = False
    fp = ftr.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = fp.add_run()
    style_run(r, 9.5, color=MUTED)
    add_page_field(r, "PAGE")


def build_report():
    doc = Document()

    # Configure base Normal style
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = DARK

    # Section 1: Front Matter (no page numbers on cover/cert/approval/declaration)
    s_cover = doc.sections[0]
    configure_a4(s_cover)
    s_cover.header.paragraphs[0].text = ""
    s_cover.footer.paragraphs[0].text = ""

    # ---- TITLE PAGE ----
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(24)
    style_run(
        p.add_run("MATSYAAI MAHARASHTRA:\nAI-ASSISTED MARINE DECISION-SUPPORT, OFFLINE NAVIGATION, AND EMBEDDED ESP32 CHARTPLOTTER SYSTEM"),
        15.5, bold=True, color=NAVY,
    )

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(18)
    style_run(p.add_run("Submitted in the partial fulfillment of the requirements\nfor the degree of B.Tech in Computer Engineering\n\nby"), 12)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(22)
    style_run(
        p.add_run(
            "[Name of Student 1]  ([USN – Roll No])\n"
            "[Name of Student 2]  ([USN – Roll No])\n"
            "[Name of Student 3]  ([USN – Roll No])\n"
            "[Name of Student 4]  ([USN – Roll No])"
        ),
        12, bold=True, color=DARK,
    )

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(20)
    style_run(p.add_run("Supervisor\n"), 12)
    style_run(p.add_run("[Name of Project Guide]"), 12, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(18)
    if LOGO.exists():
        p.add_run().add_picture(str(LOGO), width=Inches(2.3))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    style_run(
        p.add_run(
            "DEPARTMENT OF COMPUTER ENGINEERING\n"
            "Ramrao Adik Institute of Technology\n"
            "Sector 7, Nerul, Navi Mumbai\n"
            "(Under the ambit of D. Y. Patil Deemed to be University)\n\n"
            "April 2027"
        ),
        12, bold=True, color=NAVY,
    )

    # ---- CERTIFICATE PAGE ----
    doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    if LOGO.exists():
        p.add_run().add_picture(str(LOGO), width=Inches(2.2))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    style_run(p.add_run("Ramrao Adik Institute of Technology\n"), 17, bold=True, color=NAVY)
    style_run(
        p.add_run(
            "(Under the ambit of D. Y. Patil Deemed to be University)\n"
            "Dr. D. Y. Patil Vidyanagar, Sector 7, Nerul, Navi Mumbai 400 706\n\n"
        ),
        10.5, bold=True, color=DARK,
    )
    style_run(p.add_run("CERTIFICATE"), 15, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.45
    p.paragraph_format.space_after = Pt(28)
    style_run(p.add_run("This is to certify that the Major Project report entitled\n\n"), 12)
    style_run(
        p.add_run("MATSYAAI MAHARASHTRA: AI-ASSISTED MARINE DECISION-SUPPORT, OFFLINE NAVIGATION, AND EMBEDDED ESP32 CHARTPLOTTER SYSTEM\n\n"),
        12.5, bold=True, color=NAVY,
    )
    style_run(p.add_run("is a bonafide work done by\n\n"), 12)
    style_run(
        p.add_run(
            "[Name of Student 1] ([USN – Roll No])\n"
            "[Name of Student 2] ([USN – Roll No])\n"
            "[Name of Student 3] ([USN – Roll No])\n"
            "[Name of Student 4] ([USN – Roll No])\n\n"
        ),
        11.5, bold=True,
    )
    style_run(
        p.add_run(
            "and is submitted in the partial fulfillment of the requirement for the degree of\n"
            "B.Tech in Computer Engineering\nto the\nD. Y. Patil Deemed to be University"
        ),
        11.5, bold=False,
    )

    sig = doc.add_table(rows=2, cols=2)
    sig.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_no_borders(sig)
    sig_entries = [
        ("_________________________\nSupervisor\n([Name of Project Guide])", "_________________________\nProject Co-ordinator\n([Name of Division Coordinator])"),
        ("_________________________\nHead of Department\n(Dr. Amarsinh V. Vidhate)", "_________________________\nPrincipal\n(Dr. Mukesh D. Patil)"),
    ]
    for i, row_data in enumerate(sig_entries):
        for j, txt in enumerate(row_data):
            cell = sig.rows[i].cells[j]
            cell.width = Inches(3.0)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(34 if i == 1 else 14)
            p.paragraph_format.space_after = Pt(6)
            style_run(p.add_run(txt), 10.5, bold=True, color=DARK)

    # ---- APPROVAL SHEET ----
    doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(20)
    p.paragraph_format.space_after = Pt(24)
    style_run(p.add_run("Major Project Report Approval"), 18, bold=True, color=NAVY)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.6
    p.paragraph_format.space_after = Pt(40)
    style_run(p.add_run("This is to certify that the Major Project entitled "), 12)
    style_run(p.add_run("“MatsyaAI Maharashtra: AI-Assisted Marine Decision-Support, Offline Navigation, and Embedded ESP32 Chartplotter System”"), 12, bold=True, italic=True)
    style_run(p.add_run(" is a bonafide work done by "), 12)
    style_run(p.add_run("[Name of Student 1 (USN – Roll No)], [Name of Student 2 (USN – Roll No)], [Name of Student 3 (USN – Roll No)], and [Name of Student 4 (USN – Roll No)]"), 12, bold=True, italic=True)
    style_run(p.add_run(" under the supervision of "), 12)
    style_run(p.add_run("[Name of Project Guide]"), 12, bold=True, italic=True)
    style_run(p.add_run(". This Major Project is approved in the partial fulfillment of the requirement for the degree of "), 12)
    style_run(p.add_run("B.Tech in Computer Engineering."), 12, bold=True, italic=True)

    for grp in ("Internal Examiners:", "External Examiners:"):
        pg = doc.add_paragraph()
        pg.paragraph_format.space_before = Pt(18)
        pg.paragraph_format.space_after = Pt(10)
        style_run(pg.add_run(grp), 12, bold=True, color=NAVY)
        for idx in (1, 2):
            pe = doc.add_paragraph()
            pe.paragraph_format.space_after = Pt(16)
            pe.paragraph_format.left_indent = Inches(2.5)
            style_run(pe.add_run(f"{idx}. __________________________________"), 12)

    pd = doc.add_paragraph()
    pd.paragraph_format.space_before = Pt(36)
    style_run(pd.add_run("Date:   ____ / ____ / ________\n\nPlace:  ______________________"), 12)

    # ---- DECLARATION ----
    doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(22)
    style_run(p.add_run("DECLARATION"), 16, bold=True, color=NAVY)

    add_body(
        doc,
        "We declare that this written submission represents our ideas in our own words and does not involve plagiarism. "
        "We have adequately cited and referenced the original sources wherever others' ideas or words have been included. "
        "We also declare that we have adhered to all principles of academic honesty and integrity and have not misrepresented, "
        "fabricated, or falsified any idea, data, fact, or source in this submission. We understand that any violation of the above "
        "will be cause for disciplinary action against us by the Institute and can also evoke penal action from the sources which "
        "have thus not been properly cited or from whom proper permission has not been taken when needed.",
        space_after=48, line_spacing=1.6,
    )

    p = doc.add_paragraph()
    style_run(p.add_run("Date: ______________________\n\n"), 12)
    style_run(
        p.add_run(
            "[Name of Student 1] ([USN – Roll No])\n"
            "[Name of Student 2] ([USN – Roll No])\n"
            "[Name of Student 3] ([USN – Roll No])\n"
            "[Name of Student 4] ([USN – Roll No])"
        ),
        12, bold=True,
    )

    # ---- SECTION 2: ROMAN NUMERAL FRONT MATTER (Abstract, TOC, LoT, LoF) ----
    s_roman = doc.add_section()
    configure_a4(s_roman)
    set_section_page_numbering(s_roman, fmt="lowerRoman", start=1)
    setup_header_footer(s_roman, show_header=False)

    add_chapter_heading(doc, "", "Abstract", page_break=False)
    add_body(
        doc,
        "Small-scale and coastal fishing vessels operating along Maharashtra's Arabian Sea shelf (15.40°N–20.25°N, 70.75°E–74.45°E) "
        "face three tightly coupled operational challenges: high fuel expenditure during uncertain searches for fishing grounds, "
        "rapidly changing marine weather beyond mobile network coverage, and lack of affordable, offline-capable marine navigation hardware. "
        "MatsyaAI Maharashtra addresses these challenges through an integrated, safety-first platform combining causal spatiotemporal machine "
        "learning, geospatial backend services, an offline-capable Progressive Web Application (PWA), a privacy-preserving community reporting "
        "network, and a low-cost embedded DOIT ESP32 DEVKIT V1 marine chartplotter."
    )
    add_body(
        doc,
        "At the analytical core, Phase4_SpatioOcean_v1 implements a two-stage XGBClassifier pipeline trained over five years of historical "
        "Global Fishing Watch (GFW) v3 AIS effort (175,764 panel records across 97 grid cells at 0.25° resolution) fused with sea surface "
        "temperature (SST), chlorophyll-a, ocean currents, and 30 arc-second bathymetry. Strict 6-fold expanding-window out-of-fold validation "
        "prevents temporal leakage. On the unseen full-year 2024 holdout test set (n = 35,405), the model achieves ROC-AUC = 0.9254, "
        "PR-AUC = 0.5444, F1 = 0.5305, Brier Score = 0.0387, and ECE = 0.0067 after dual Platt calibration, reducing self-cell AIS persistence "
        "attribution from 95.26% (Phase 3 baseline) to 78.86% while raising non-AIS oceanographic and spatial signal share to 12.12%. "
        "Crucially, the model predicts next-day apparent fishing activity (>1.0 fishing hours), never guaranteed catch or fish biomass. "
        "Maritime safety is governed independently by SafetyGate using authoritative warnings and marine weather thresholds."
    )
    add_body(
        doc,
        "The software stack couples FastAPI, PostgreSQL 16 with PostGIS 3.4, and React 19 / Vite 8 with Workbox caching and an "
        "IndexedDB-backed Community Intelligence Network enforcing k-anonymity (≥3 verified reports from ≥2 contributors per 0.25° cell) "
        "and explicit zero-catch integrity. On the vessel side, custom dual-target C++11 PlatformIO firmware drives a 2.8-inch ST7789 SPI TFT "
        "(240×320 via a 76.8 KB two-strip framebuffer), NEO-6M GNSS, MLX90393 digital compass, optional microSD card, and four tactile buttons "
        "within 20.7% static RAM and 40.1% flash (huge_app.csv). Nine primary screens—including an animated hero home page and a Dark Mode "
        "51-vertex nautical chart—plus five overlays provide Man Overboard (MOB) recovery, HDOP-aware Anchor Watch, 16-slot waypoints, "
        "256-point track logging, a 16-rule SafetyGate, and non-blocking Core-0 Wi-Fi/TLS bundle synchronization (/api/v1/marine_bundle)."
    )

    add_chapter_heading(doc, "", "Table of Contents", page_break=True)
    add_toc_field(doc)
    add_body(doc, "", space_after=6)
    add_styled_table(
        doc, "Summary of Contents", ["Section", "Title"],
        [
            ["Front Matter", "Title Page, Certificate, Approval Sheet, Declaration, Abstract, LoT, LoF"],
            ["Chapter 1", "Introduction (Overview, Motivation, Objectives, Scope, Organization)"],
            ["Chapter 2", "Literature Survey & Comparative Analysis of Existing Systems"],
            ["Chapter 3", "Proposed System (Math, Methodology, Architecture, Requirements)"],
            ["Chapter 4", "Results and Discussion (Implementation, Testing, Metrics, Hardware)"],
            ["Chapter 5", "Conclusion, Known Limitations, and Future Scope"],
            ["References", "IEEE Bibliography (15 Authentic References)"],
            ["Appendix A–C", "Weekly Progress Report, Plagiarism Report, Publications / Competitions"],
            ["Back Matter", "Acknowledgement"],
        ],
        col_widths=[1.5, 4.7], font_size=10,
    )

    add_chapter_heading(doc, "", "List of Tables", page_break=True)
    for item in [
        "Table 2.1: Comparative Analysis of Existing Marine Advisory and Navigation Systems",
        "Table 3.1: Four-Button Debounced Gesture and Timing Matrix",
        "Table 3.2: ESP32 Chartplotter Screens (9 Primary) and Modal Overlays (5)",
        "Table 3.3: Independent Embedded SafetyGate Matrix (16 Codes) and External Bus Status",
        "Table 3.4: Verified ESP32 Chartplotter Hardware Requirements (Strictly 3.3 V Logic)",
        "Table 3.5: Software Stack and Tooling Requirements",
        "Table 4.1: Phase 4 SpatioOcean Validation (2023) and Holdout Test (2024) Metrics",
        "Table 4.2: DOIT ESP32 DEVKIT V1 Build Footprint (huge_app.csv) and Verification",
        "Table A.1: Project Development Milestones and Progress Log",
    ]:
        add_body(doc, item, space_after=5, align=WD_ALIGN_PARAGRAPH.LEFT)

    add_chapter_heading(doc, "", "List of Figures", page_break=True)
    for item in [
        "Figure 3.1: Phase 4 SpatioOcean Two-Stage XGBClassifier and Dual Platt Calibration Pipeline",
        "Figure 3.2: End-to-End MatsyaAI Maharashtra Software, API, PWA, and ESP32 Hardware Architecture",
        "Figure 3.3: DOIT ESP32 DEVKIT V1 Bus Topology, Dual-Core Split, and Verified 3.3 V Pin Mapping",
        "Figure 4.1: Real Photo Placeholder — Complete DOIT ESP32 DEVKIT V1 Breadboard Circuit",
        "Figure 4.2: Real Photo Placeholder — Animated MATSYA AI Boot Home Page (MSCR_HOME)",
        "Figure 4.3: Real Photo Placeholder — Dark Mode 51-Vertex Maharashtra Nautical Chart",
        "Figure 4.4: Real Photo Placeholder — Compass Navigation HUD / SafetyGate / MOB Overlay",
        "Figure 4.5: Real Photo Placeholder — Live MatsyaAI Web Platform Dashboard",
        "Figure 4.6: Phase 4 Performance (2023 Val vs. 2024 Test) and 7-Bin Reliability Diagram",
        "Figure 4.7: Feature-Signal Attribution Shift — Phase 3 Baseline vs. Phase 4 SpatioOcean",
        "Figure 4.8: Maharashtra Shelf — 97 Phase 4 Grid Cells, 18 INCOIS PFZ Markers & 9 Harbours",
    ]:
        add_body(doc, item, space_after=5, align=WD_ALIGN_PARAGRAPH.LEFT)

    # ---- SECTION 3: ARABIC PAGE NUMBERS FOR MAIN REPORT ----
    s_main = doc.add_section()
    configure_a4(s_main)
    set_section_page_numbering(s_main, fmt="decimal", start=1)
    setup_header_footer(s_main, show_header=True)

    # =========================================================================
    # CHAPTER 1: INTRODUCTION
    # =========================================================================
    add_chapter_heading(doc, "Chapter 1", "Introduction", page_break=False)
    add_body(
        doc,
        "Marine fisheries sustain millions of coastal livelihoods along India's western seaboard. Along Maharashtra's roughly 720 km "
        "Konkan coastline—spanning Palghar, Thane, Mumbai, Raigad, Ratnagiri, and Sindhudurg—small-scale and mechanized vessels routinely "
        "venture tens of kilometres offshore into the Arabian Sea without reliable cellular connectivity or affordable chartplotting "
        "instruments. In practice, trip profitability and crew safety remain closely constrained by uncertain zone selection, sudden swell "
        "and wind shifts, and fragmented access to satellite advisories."
    )
    add_h2(doc, "1.1 Overview")
    add_body(
        doc,
        "MatsyaAI Maharashtra is an integrated marine decision-support, offline navigation, and embedded chartplotting system engineered "
        "specifically for Maharashtra's coastal and shelf waters (15.40°N–20.25°N, 70.75°E–74.45°E). Rather than treating fishing-zone "
        "discovery, weather monitoring, and offshore navigation as isolated applications, MatsyaAI unifies four cooperating subsystems:"
    )
    add_num(doc, "Spatio-Oceanographic Forecasting Engine:", "Two-stage XGBClassifier pipeline (Phase4_SpatioOcean_v1) trained on five years of GFW v3 AIS effort [2], SST, chlorophyll-a, ocean currents, and 30 arc-second bathymetry [10].")
    add_num(doc, "Geospatial Backend and Independent SafetyGate:", "FastAPI [15] and PostgreSQL 16 / PostGIS 3.4 [14] service aggregating Open-Meteo marine forecasts [11], official INCOIS PFZ bulletins [12], and IMD advisories—keeping safety strictly decoupled from ML scores.")
    add_num(doc, "Web Platform, Offline Expedition PWA & Community Network:", "React 19 / Vite 8 application offering bilingual (English/Marathi) maps, Workbox offline expedition tools, and a k-anonymous trip-reporting portal for artisanal vessels absent from AIS logs.")
    add_num(doc, "Embedded ESP32 Marine Chartplotter:", "Low-cost prototype built on DOIT ESP32 DEVKIT V1 [13], 2.8-inch ST7789 SPI TFT (240×320), NEO-6M GNSS, MLX90393 digital compass, optional FAT32 microSD slot, and four rugged tactile buttons.")

    add_h2(doc, "1.2 Motivation")
    add_bullet(doc, "Blind Fuel Expenditure:", "Searching historically productive waters by intuition consumes substantial diesel when seasonal thermal fronts shift offshore.")
    add_bullet(doc, "Connectivity Cliff Beyond Shore:", "Mobile internet typically drops 5–15 km from landing centres, rendering cloud-only weather apps and web maps unusable mid-voyage.")
    add_bullet(doc, "Cost Barrier of Marine Electronics:", "Commercial multifunction chartplotters frequently cost tens of thousands to lakhs of rupees—prohibitive for artisanal operators.")
    add_bullet(doc, "Conflation of Fishing Score with Safety:", "Presenting high fishing scores during rough swell or cyclone warnings encourages unsafe departures unless safety operates as an independent gate.")

    add_h2(doc, "1.3 Problem Statement and Objectives")
    add_body(
        doc,
        "Problem Statement: Design, build, and validate an offline-capable, scientifically honest marine decision-support platform and "
        "affordable ESP32 chartplotter for Maharashtra's coastal fisheries that forecasts next-day apparent fishing activity, decouples "
        "maritime safety warnings from ML predictions, supports artisanal community reporting with strict privacy guarantees, and operates "
        "reliably without continuous internet access."
    )
    add_num(doc, "", "Develop a leak-free, temporally validated two-stage SpatioOcean forecasting model over 97 coastal and offshore 0.25° grid cells with calibrated probability estimates [3], [9].")
    add_num(doc, "", "Implement an independent SafetyGate layer that never permits high fishing-activity scores to mask missing, stale, or severe warnings.")
    add_num(doc, "", "Deliver a unified web and PWA platform supporting offline bathymetry, SST, currents, wave layers, and emergency return routing.")
    add_num(doc, "", "Build a bilingual Community Intelligence Network enforcing k-anonymity [7], explicit zero-catch honesty, and an isolated ML promotion gate.")
    add_num(doc, "", "Engineer dual-target C++11 firmware for DOIT ESP32 DEVKIT V1 with dark nautical chart, 16-rule SafetyGate, MOB, Anchor Watch, waypoint/track logging, and Core-0 Wi-Fi/TLS harbour sync.")

    add_h2(doc, "1.4 Scope and Scientific Disclaimer")
    add_body(
        doc,
        "MatsyaAI is strictly scoped as a decision-support aid for Maharashtra coastal waters. Its machine learning outputs predict "
        "next-calendar-day apparent fishing activity (>1.0 fishing hours) inferred from historical AIS vessel patterns and oceanographic cues; "
        "they do NOT predict fish presence, biomass, species abundance, or guaranteed catch. Furthermore, vector coastlines and great-circle "
        "routes do not replace official National Hydrographic Office (NHO) electronic navigational charts (ENC)."
    )

    add_h2(doc, "1.5 Organization of the Report")
    add_body(
        doc,
        "Chapter 2 surveys existing marine advisory systems, vessel-tracking datasets, and embedded chartplotters. Chapter 3 presents "
        "the mathematical formulation, proposed methodology, architecture, database schema, API contracts, and hardware/software requirements. "
        "Chapter 4 details implementation, testing strategies, and quantitative results. Chapter 5 concludes with limitations and future scope."
    )

    # =========================================================================
    # CHAPTER 2: LITERATURE SURVEY
    # =========================================================================
    add_chapter_heading(doc, "Chapter 2", "Literature Survey", page_break=True)
    add_body(
        doc,
        "The design of MatsyaAI Maharashtra draws from four intersecting domains: satellite-derived Potential Fishing Zone (PFZ) advisories, "
        "large-scale AIS vessel-effort analytics, calibrated machine learning for imbalanced spatiotemporal prediction, and low-power embedded marine navigation."
    )
    add_h2(doc, "2.1 Survey of Existing Systems")
    add_h3(doc, "2.1.1 INCOIS Potential Fishing Zone (PFZ) Advisories")
    add_body(
        doc,
        "The Indian National Centre for Ocean Information Services (INCOIS) issues official PFZ advisories leveraging satellite sea surface "
        "temperature (SST) thermal fronts and chlorophyll-a gradients [4], [5], [12]. Cost-benefit studies show targeting convergence zones "
        "reduces search time and fuel expenditure, though monsoon cloud cover heavily occludes optical sensors and static bulletins require shore connectivity."
    )
    add_h3(doc, "2.1.2 Global Fishing Watch (GFW) AIS Fishing Effort")
    add_body(
        doc,
        "Kroodsma et al. [2] mapped global fishing effort from Automatic Identification System (AIS) broadcasts using ML classifiers to "
        "separate transit from active fishing. GFW provides open historical rasters ideal for research, yet suffers publication latency "
        "and underrepresents small artisanal boats lacking AIS transponders."
    )
    add_h3(doc, "2.1.3 Marine Weather Services and Bathymetric Datasets")
    add_body(
        doc,
        "Open-Meteo Marine API [11] exposes hourly significant wave height, wave period, swell, and 10 m wind grids suitable for automated "
        "coastal hazard checks, while GEBCO gridded bathymetry [10] supplies global seafloor depth and shelf-break slope. Alone, however, "
        "neither fuses with fishing-zone forecasts nor persists onto low-cost offline deck hardware."
    )
    add_h3(doc, "2.1.4 Gradient Boosted Trees and Probability Calibration")
    add_body(
        doc,
        "XGBoost [1] excels on heterogeneous tabular datasets featuring missingness flags and mixed temporal-spatial lags. Bergmeir and "
        "Benítez [8] emphasize respecting chronological ordering in time-series validation to prevent autocorrelation leakage. Under severe "
        "class imbalance (4%–6% positive cell-days), Saito and Rehmsmeier [9] demonstrate PR-AUC outperforms ROC-AUC alone. Platt scaling [3] "
        "and Expected Calibration Error (ECE) [6] turn raw classifier log-odds into trustworthy probabilities."
    )
    add_h3(doc, "2.1.5 Commercial Chartplotters and Privacy-Preserving Crowdsourcing")
    add_body(
        doc,
        "Commercial plotters deliver rugged dark nautical charts, MOB beacons, and anchor alarms, yet are closed and costly for artisanal "
        "crews. Participatory fisheries reporting risks exposing personal catch spots unless governed by Sweeney's k-anonymity model [7]."
    )

    add_styled_table(
        doc,
        "Table 2.1: Comparative Analysis of Existing Marine Advisory and Navigation Systems",
        ["System / Work", "Fishing Forecast", "Offline Use", "SafetyGate", "Artisanal Privacy", "Low-Cost HW"],
        [
            ["INCOIS PFZ [4], [12]", "Thermal/Chl-a fronts", "Partial (PDF/SMS)", "Separate bulletins", "N/A", "No"],
            ["GFW Effort [2]", "Historical AIS", "No (Cloud API)", "No", "Public rasters", "No"],
            ["Open-Meteo [11]", "None", "No (Online)", "Raw metrics only", "N/A", "No"],
            ["Commercial Plotters", "Sonar / Paid maps", "Yes", "Basic depth/GPS", "N/A", "No (High cost)"],
            ["MatsyaAI (Proposed)", "2-Stage SpatioOcean + PFZ", "Yes (PWA + ESP32)", "Yes (16-Rule Gate)", "Yes (k-Anon >=3/2)", "Yes (ESP32)"],
        ],
        col_widths=[1.45, 1.15, 0.95, 0.95, 0.95, 0.75],
        font_size=8.6,
    )

    add_h2(doc, "2.2 Limitations of Existing Systems and Research Gaps")
    add_num(doc, "Over-Reliance on Self-Cell AIS Persistence:", "Single-stage baselines attribute >95% weight to yesterday's effort in the same cell, weakening responsiveness to SST fronts, chlorophyll blooms, and shelf-break slope.")
    add_num(doc, "Calibration Drift Under Feed Latency:", "Applying a daily calibrator to stale seasonal priors distorts probabilities or risks accidental double-calibration suppression.")
    add_num(doc, "Missing Offline End-to-End Integration:", "Academic models rarely extend from notebooks onto offline-first PWAs and microcontroller chartplotters synchronized atomically at harbour.")
    add_num(doc, "Lack of Ethical Participatory Feedback:", "Few platforms isolate artisanal verification, zero-catch logs, and k-anonymous mapping from live production ML weights.")

    # =========================================================================
    # CHAPTER 3: PROPOSED SYSTEM
    # =========================================================================
    add_chapter_heading(doc, "Chapter 3", "Proposed System", page_break=True)
    add_h2(doc, "3.1 Problem Statement and Mathematical Formulation")
    add_body(
        doc,
        "Given 97 discrete 0.25° × 0.25° cells covering Maharashtra's Arabian Sea shelf (c ∈ {1, ..., 97}) and calendar day t, let H_(c,t) "
        "denote apparent fishing hours observed via GFW v3 AIS inside cell c. The next-day binary target is:"
    )
    add_equation(doc, "y_(c, t+1)  =  I( H_(c, t+1)  >  1.0 hour )", "(3.1)")
    add_body(
        doc,
        "The system estimates calibrated conditional probability P_cal(y_(c,t+1) = 1 | x_ocean, x_AIS, x_nbr, x_met) strictly from causal "
        "inputs available at or before time t."
    )

    add_h2(doc, "3.2 Proposed Methodology and Algorithms")
    add_h3(doc, "3.2.1 Two-Stage SpatioOcean Pipeline (Phase4_SpatioOcean_v1)")
    add_bullet(doc, "Stage 1 — Habitat Suitability (XGBClassifier, 32 features):", "Trained exclusively on pure ocean thermal, biological (Chl-a lags 3/7/14d), bathymetric (depth, slope), wave/current, geographic, and calendar features—zero AIS inputs. Uses 6 expanding-window chronological OOF folds (2020-01-15 to 2023-03-17).")
    add_bullet(doc, "Stage 2 — Operational Activity (XGBClassifier, 50 features):", "Fuses the OOF habitat_suitability_score with 10 causal self-cell AIS lags, 7 spatial neighbor features (1-ring and 2-ring fleet effort), marine weather, and oceanographic predictors.")
    add_figure(doc, "fig_phase4_ml_pipeline.png", "Figure 3.1: Phase 4 SpatioOcean Two-Stage XGBClassifier and Dual Platt Calibration pipeline.", width_in=6.1)

    add_h3(doc, "3.2.2 Dual Platt Calibration")
    add_equation(doc, "P_cal(y = 1 | z)  =  1  /  ( 1 + exp( −(a·z + b) ) )", "(3.2)")
    add_bullet(doc, "Daily Operational Calibrator:", "a = 1.000473, b = −2.447351, threshold τ = 0.23.")
    add_bullet(doc, "Seasonal Climatology Calibrator:", "a = 0.517074, b = −2.819718, threshold τ = 0.12 (verified single-pass, diff = 0.0).")

    add_h3(doc, "3.2.3 Navigation Geodesy and Drift Compensation")
    add_equation(doc, "d = 2R · arcsin( √[ sin²(Δφ/2) + cos φ₁ cos φ₂ sin²(Δλ/2) ] ),   R = 6,371,000 m", "(3.3)")
    add_body(
        doc,
        "When live ocean-current set (θ_c, v_c) is present in the synced marine bundle, the navigation engine applies a current-triangle "
        "crab angle α = arcsin((v_c / v_b) · sin(θ_c − θ_brg)) clamped to [−1, 1] and configurable magnetic declination (δ ≈ −0.5°W): θ_true = θ_mag + δ."
    )

    add_h3(doc, "3.2.4 Independent SafetyGate and Community k-Anonymity")
    add_body(
        doc,
        "SafetyGate evaluates weather limits, official IMD/INCOIS advisories, GNSS staleness/HDOP, shoreline proximity, and MPAs strictly "
        "independently of ML probability. The Community Network enforces k-anonymity (≥3 verified reports from ≥2 unique contributors per 0.25° "
        "cell), preserves explicit zero-catch logs (activity = 1, CPUE = 0), and unlocks COMMUNITY_ENHANCED_MODE only after passing an isolated "
        "promotion gate (≥50 verified trips, ≥5 contributors, ≥10 cells, zero blocking bias alerts, lower holdout error across ≥2 regions)."
    )

    add_h2(doc, "3.3 System Design")
    add_figure(doc, "fig_system_architecture.png", "Figure 3.2: End-to-end MatsyaAI Maharashtra software, API, PWA, and ESP32 hardware architecture.", width_in=6.1)
    add_h3(doc, "3.3.1 PostgreSQL 16 + PostGIS 3.4 Spatial Database")
    add_bullet(doc, "Expedition Tables (Alembic e7a1c0ffee01):", "expeditions, expedition_track_points, catch_records, and field_observations with idempotent INSERT ... ON CONFLICT (client_uuid) DO NOTHING.")
    add_bullet(doc, "Community Tables (8 tables, Alembic a9c4e2f1b801 & b1d5f3a2c902):", "community_users (PBKDF2-SHA256, consent flags), fish_species (16 seeded Maharashtra species), fishing_trips (Geometry POINT 4326), fishing_catches, trip_observations, trip_media (private storage outside public root), contribution_history (non-quantity points), and data_verification_logs.")
    add_h3(doc, "3.3.2 Unified Hardware Sync Contract (/api/v1/marine_bundle v2.0)")
    add_body(
        doc,
        "Both FastAPI (backend/app/api/v1/marine.py) and the Node dev server (scripts/dev-server/local_api_server.js) expose GET /api/v1/marine_bundle "
        "returning schema_version '2.0' with provenance, conditions (live boolean flags, wave/period/wind/SST/current, 5 coastal districts, advisory), "
        "up to 97 packed cells, up to 32 pfz markers, and 6 spots. Missing feeds return false / UNAVAILABLE—never fabricated data."
    )
    add_h3(doc, "3.3.3 Embedded ESP32 Dual-Core Chartplotter Design")
    add_body(
        doc,
        "Core 1 handles GNSS parsing, MLX90393 heading fusion, 16-rule SafetyGate evaluation, MarineFeatures tracking, and two-strip RGB565 "
        "rendering (240×160 = 76.8 KB heap reused across two passes). Core 0 runs a FreeRTOS Wi-Fi/TLS sync worker validating schema and "
        "Maharashtra bounds (14.5–21.5°N, 70.0–75.5°E), verifying /marine_data.tmp byte count and leading '{' before atomic rename to "
        "/marine_data.json, and unconditionally calling WiFi.mode(WIFI_OFF) via an RAII guard."
    )
    add_figure(doc, "fig_esp32_hardware_wiring.png", "Figure 3.3: DOIT ESP32 DEVKIT V1 bus topology, dual-core split, and verified 3.3 V pin mapping.", width_in=6.0)

    add_h3(doc, "3.3.4 Breadboard Power Rails, Boot-Strapping, and Antenna Layout")
    add_body(
        doc,
        "All external peripherals share dedicated breadboard 3.3 V (+) and GND (−) rails fed strictly from the ESP32 3V3 and GND pins; "
        "the 5 V VIN pin is never used to protect 3.3 V logic inputs. Two ESP32 boot-strapping pins are wired to the ST7789 display—"
        "GPIO 2 (DC) and GPIO 15 (CS); holding the onboard BOOT button or temporarily unplugging D2 recovers serial uploads if bootloader "
        "entry stalls. The NEO-6M board connects via a miniature gold U.FL coaxial plug to an active ceramic patch antenna oriented flat "
        "toward open sky away from metal. Displays with full-size SD cages use a passive microSD-to-SD adapter for an 8 GB FAT32 card, "
        "and touchscreen pins (T_CLK, T_CS, T_DIN, T_DO, T_IRQ) are left disconnected (-DTOUCH_CS=-1) for reliable wet-hand button operation."
    )
    add_h3(doc, "3.3.5 Shared VSPI Arbitration, Partition Layout, and NVS Persistence")
    add_body(
        doc,
        "TFT writes (TFT_CS = GPIO 15, 27 MHz) and optional SD reads/writes (SD_CS = GPIO 5, 4 MHz) share VSPI (MOSI 23, MISO 19, SCK 18) "
        "strictly guarded by a FreeRTOS recursive mutex (SpiBusGuard). Switching the partition table from default.csv (92.7% flash) to "
        "huge_app.csv (3,145,728 B app partition) freed ~1.9 MB. Persistent state uses four ESP32 NVS namespaces: matsya_cfg (theme, units, "
        "8 layers, declination, weather limits, Wi-Fi/sync config), matsya_mlx (hard-iron offsets), matsya_mob (emergency MOB surviving power loss), "
        "and matsya_wpt (16 waypoints mirrored to /waypoints.csv when SD is mounted)."
    )
    add_h3(doc, "3.3.6 GNSS and MLX90393 Sensor Fusion Pipeline")
    add_body(
        doc,
        "NavEngine polls the NEO-6M receiver continuously on UART2 (9600 bps, RX2 = GPIO 16, TX2 = GPIO 17), providing latitude, longitude, "
        "satellites, HDOP, altitude, ageMs, UTC, and IST (UTC+05:30). A two-sample glitch filter rejects implausible jumps (>250 m in ≤2.5 s). "
        "The SmartElex MLX90393 3-axis magnetometer auto-probes I2C addresses 0x0C–0x1B on SDA 21 / SCL 22, runs a 10-second figure-8 NVS "
        "calibration, applies circular smoothing and Maharashtra declination (−0.5°W), and falls back to GPS COG when moving ≥1.5 knots."
    )
    add_styled_table(
        doc, "Table 3.1: Four-Button Debounced Gesture and Timing Matrix (INPUT_PULLUP, Active LOW)",
        ["Button (GPIO)", "Short Press", "Long Press / Hold", "Special Gesture"],
        [
            ["PREV (32)", "Prev item / cell / map up", "0.9 s: Boat Center, Safety, Del WPT", "PREV+NEXT (≥1.5 s): MOB"],
            ["NEXT (33)", "Next item / cell / map down", "0.9 s: Pan, Filter, Tools, Anchor, Ack All", "PREV+NEXT (≥1.5 s): MOB"],
            ["LOCK (25)", "Enter / Lock / Toggle / Arm / Ack", "2.5 s: MLX90393 Cal (10 s figure-8)", "Debounce: 35 ms"],
            ["PAGE (26)", "Next screen / Close overlay", "3.0 s: Harbour Wi-Fi Sync (Core 0)", "Double (<380 ms): Theme"],
        ],
        col_widths=[1.1, 1.55, 1.95, 1.6], font_size=8.3,
    )
    add_styled_table(
        doc, "Table 3.2: ESP32 Chartplotter Screens (9 Primary) and Modal Overlays (5)",
        ["Identifier", "Displayed Content and Operational Role"],
        [
            ["MSCR_HOME (Boot)", "Deep-ocean animated hero (MATSYA AI), fish/waves, emblem, ENTER PLATFORM, GPS/MAG/SD bar."],
            ["MSCR_OVERVIEW", "Independent SafetyGate banner, 2×2 dynamic KPIs, and 5 coastal district cards."],
            ["MSCR_MARINE_CHART", "Dark Mode 51-vertex coastline, 6 islands, Sahyadri ridge, 10/20/50/100 m bands, hatched cells, PFZ, track, WPT, Anchor, MOB, boat chevron."],
            ["MSCR_HOTSPOTS", "97 ranked cells, 7 filter/sort modes (ALL/HIGH/≤5/10/25 km/HAB/NEAR), Decision Assistant card."],
            ["MSCR_COMPASS_NAV", "Rotating compass rose, True/Mag heading, SAT/HDOP/IST/UTC, drift crab vector, MOB→WPT→Cell routing."],
            ["MSCR_SEA_CONDITIONS", "Summary banner + 6 cards (SST, Current, Wave, Wind, Tide/Sun, Advisory); honest UNAVAILABLE flags."],
            ["MSCR_HARBOUR_SYNC", "Core-0 TLS/HTTP sync bar, schema v2.0 status, atomic SD replace, auto WIFI_OFF."],
            ["MSCR_COMPASS_CAL", "10 s figure-8 MLX90393 calibration progress, raw X/Y/Z counts, NVS save."],
            ["MSCR_DISPLAY_SYS", "Scrollable 20-item menu: 8 layers, theme, units, declination, auto-sync, wave limit, tools, QA preview, MOB."],
            ["MOVL_SAFETY", "Active SafetyGate rules, coast distance, acknowledge actions, and 16-entry history ring buffer."],
            ["MOVL_MOB", "Red emergency rescue readout (NVS coords, UTC time, live range, bearing, steer cue)."],
            ["MOVL_ANCHOR", "Valid GPS arm check, HDOP margin (4–25 m), ±10 m radius tuning, drift bar, critical drag alarm."],
            ["MOVL_MARINE_TOOLS", "3 tabs: 16 Waypoints (NVS+.csv), Trip Computer + 256-pt Track (.csv), and 9 Landing Centres."],
            ["MOVL_DIAGNOSTICS", "1/2 SYS: FW, GNSS, MLX, SD/Wi-Fi, heap/flash, uptime. 2/2 EXT: 4 NOT CONNECTED buses + pin map."],
        ],
        col_widths=[1.7, 4.5], font_size=8.1,
    )
    add_styled_table(
        doc, "Table 3.3: Independent Embedded SafetyGate Matrix (16 Codes) and External Bus Status",
        ["Rule / Expansion Bus", "Level / State", "Trigger Condition or Interface Note"],
        [
            ["SGC_MOB_ACTIVE / ANCHOR_DRAG", "CRITICAL", "Emergency MOB active or anchor drift > radiusM + hdopMarginM."],
            ["SGC_HIGH_WAVE / HIGH_WIND", "WARN / CRIT", "Exceeds wave (2.2 m) or wind (22 kt) limit; CRIT at +0.7 m / +8 kt."],
            ["SGC_OFFICIAL_WARN", "WARN / CRIT", "IMD/INCOIS advisory (SEVERE/CYCLONE escalates to CRIT)."],
            ["SGC_SHORE_PROX / MPA_ZONE", "WARN / CRIT", "<300 m from coast (<150 m CRIT), target onshore, or inside 4 protected/reef zones."],
            ["SGC_GPS_LOST / STALE / HDOP", "WARNING", "No fix, age >5 s, or HDOP >3.5; SGC_GPS_JUMP (INFO) logs >250 m glitches."],
            ["SGC_COMPASS / SD / SYNC", "WARN / INFO", "Missing MLX90393 (WARN), uncalibrated compass, absent SD, or stale bundle (INFO)."],
            ["Depth Sounder / AIS (NMEA0183)", "NOT CONN.", "Declared in ext_interfaces.h; UART1 unassigned on bench build."],
            ["Barometer / Alarm Buzzer", "NOT CONN.", "Declared in ext_interfaces.h; I2C 0x76/0x77 & PWM GPIO unassigned."],
        ],
        col_widths=[2.0, 1.0, 3.2], font_size=8.1,
    )

    add_h2(doc, "3.4 Details of Hardware and Software Requirements")
    add_styled_table(
        doc,
        "Table 3.4: Verified ESP32 Chartplotter Hardware Requirements (Strictly 3.3 V Logic)",
        ["Component", "Model / Spec", "ESP32 GPIO Interface", "Function"],
        [
            ["Microcontroller", "DOIT ESP32 DEVKIT V1 (ESP32-D0WD-V3)", "Dual-core 240 MHz, 320 KB RAM, 4 MB Flash", "Compute, NVS, Wi-Fi/TLS"],
            ["TFT Display", "2.8\" ST7789 SPI (240×320)", "VSPI: MOSI 23, MISO 19, SCK 18, CS 15, DC 2, RST 4", "9-screen Dark Mode UI"],
            ["MicroSD (Opt.)", "8 GB FAT32 + SD adapter", "Shared VSPI, SD_CS = 5 (4 MHz)", "Bundle, CSV track/WPT"],
            ["GNSS Receiver", "u-blox NEO-6M GY-GPS6MV2", "UART2: RX2 16, TX2 17 (9600 bps)", "Fix, SOG, COG, IST, HDOP"],
            ["Digital Compass", "SmartElex MLX90393", "I2C: SDA 21, SCL 22 (auto-probe)", "3-axis heading, NVS cal"],
            ["Push Buttons", "4× Tactile Switches", "PREV 32, NEXT 33, LOCK 25, PAGE 26", "Menu, pan, sync, MOB"],
        ],
        col_widths=[1.25, 1.75, 1.85, 1.35],
        font_size=8.6,
    )
    add_styled_table(
        doc,
        "Table 3.5: Software Stack and Tooling Requirements",
        ["Layer", "Primary Technologies", "Role in MatsyaAI"],
        [
            ["Backend API", "Python 3.10+, FastAPI, Uvicorn, SQLAlchemy, Alembic", "Async REST API, migrations, RBAC auth, marine bundle"],
            ["Database", "PostgreSQL 16 + PostGIS 3.4", "Spatial geometry storage, k-anonymous queries"],
            ["Machine Learning", "XGBoost, scikit-learn, joblib, NumPy, pandas", "Two-stage SpatioOcean training, Platt calibration, audits"],
            ["Web & PWA", "React 19.2, TypeScript 6, Vite 8.2, Leaflet 1.9, Protomaps, Workbox, idb", "Dashboard, editorial site, offline Expedition & Community"],
            ["Embedded Firmware", "PlatformIO, Arduino ESP32 core, TFT_eSPI, TinyGPSPlus, Adafruit MLX90393, ArduinoJson", "Dual-target C++11 chartplotter (huge_app.csv)"],
            ["Deployment", "Docker Compose, Nginx 1.27 Alpine, TLS 1.2/1.3", "Reverse proxy, HSTS, rate limiting, media isolation"],
        ],
        col_widths=[1.25, 2.55, 2.40],
        font_size=8.6,
    )

    # =========================================================================
    # CHAPTER 4: RESULTS AND DISCUSSION
    # =========================================================================
    add_chapter_heading(doc, "Chapter 4", "Results and Discussion", page_break=True)
    add_h2(doc, "4.1 Implementation Details")
    add_bullet(doc, "Web Platform & Public Website:", "React 19 + Vite 8 application with Arabian Sea hero (HomePage.tsx + UnderwaterFishCanvas), 9-section editorial site, EN/MR localization, and Leaflet MarineMap displaying 97 Phase 4 cells, PFZ markers, GEBCO contours, ocean currents, SST/Chl-a rasters, and k-anonymous community aggregates.")
    add_bullet(doc, "Offline Expedition Mode PWA:", "5-stage workflow (Plan → Download → At-Sea → Catch Log → Sync) using Workbox precaching, IndexedDB persistence, HTTPS dev-CA certificates, and 12 offline ocean GeoJSON/PNG layers.")
    add_bullet(doc, "Community Intelligence Network:", "8-table PostGIS schema, PBKDF2-SHA256 + HMAC-SHA256 auth, RBAC admin verification queue, private photo isolation, offline IndexedDB queue, and isolated 3-mode ML promotion gate.")
    add_bullet(doc, "ESP32 Chartplotter (Milestones 0–10):", "Dual-target PlatformIO build on huge_app.csv (3.0 MB app partition) featuring 9 primary screens—animated MATSYA AI hero boot page and Dark Mode 51-vertex Maharashtra nautical chart with islands, Sahyadri ridge, shaded depth bands (10/20/50/100 m), dotted graticule, and hatched fishing cells—plus 5 overlays (16-rule SafetyGate, NVS MOB via PREV+NEXT ≥ 1.5s, HDOP-margin Anchor Watch, Waypoints/Trip/Harbours, and 2-page Diagnostics reporting unattached buses honestly as NOT CONNECTED).")

    add_h3(doc, "4.1.1 Hardware Prototype and Live Implementation Snapshots")
    add_body(
        doc,
        "Figures 4.1–4.5 provide dedicated placement slots for real hardware photographs and live browser screenshots. "
        "Right-click any placeholder image in Microsoft Word and choose 'Change Picture → From a File' to drop in your real photo "
        "without altering layout, numbering, or captions."
    )
    add_figure(doc, "photo_01_esp32_breadboard_setup.png", "Figure 4.1: Real Photo Placeholder — Complete DOIT ESP32 DEVKIT V1 breadboard setup showing 3.3 V rails, ST7789 TFT, NEO-6M GPS with ceramic patch antenna, MLX90393 compass, and four tactile buttons.", width_in=5.8)
    add_figure(doc, "photo_02_tft_home_screen.png", "Figure 4.2: Real Photo Placeholder — Powered 2.8-inch ST7789 display booting onto the animated MATSYA AI Home Page (MSCR_HOME).", width_in=4.7)
    add_figure(doc, "photo_03_tft_dark_nautical_map.png", "Figure 4.3: Real Photo Placeholder — 2.8-inch ST7789 display rendering the Dark Mode 51-vertex Maharashtra nautical chart (MSCR_MARINE_CHART).", width_in=4.7)
    add_figure(doc, "photo_04_tft_nav_and_safety.png", "Figure 4.4: Real Photo Placeholder — 2.8-inch ST7789 display showing Compass Navigation HUD, SafetyGate, or emergency MOB overlay.", width_in=4.7)
    add_figure(doc, "photo_05_webapp_live_dashboard.png", "Figure 4.5: Real Photo Placeholder — Live MatsyaAI web platform dashboard (https://localhost:5173/) displaying Phase 4 predictions, Open-Meteo weather, and INCOIS PFZ markers.", width_in=5.8)

    add_h2(doc, "4.2 Testing Strategies")
    add_num(doc, "Temporal Leakage & Calibration Audits:", "Confirmed Stage 1 purity (0 AIS inputs across 32 features), 6-fold expanding-window OOF generation, and single-pass Platt execution (diff = 0.0).")
    add_num(doc, "Backend Pytest Suite:", "Executed test_marine_bundle_api.py, test_phase4_integration.py, and test_prediction_provenance.py: 34 passed, 0 failed (8 warnings) in 79.65 s.")
    add_num(doc, "Frontend Vitest Suites:", "Verified Expedition geodesy, navigation engine, offline safety, package integrity, sync, voyage recorder, community portal, and prediction interpretability.")
    add_num(doc, "Firmware Builds & Flashing:", "Both PlatformIO targets build cleanly under -std=gnu++11; esp32_chartplotter_v2 flashed and SHA-verified onto physical ESP32-D0WD-V3 over COM3 at 921,600 baud.")

    add_h2(doc, "4.3 Result Analysis")
    add_styled_table(
        doc,
        "Table 4.1: Phase 4 SpatioOcean Validation (2023) and Holdout Test (2024) Metrics",
        ["Metric", "Validation 2023 (n = 28,033)", "Holdout Test 2024 (n = 35,405)"],
        [
            ["Event Prevalence (H > 1.0 h)", "4.59% (1,288 pos)", "6.11% (2,165 pos)"],
            ["ROC-AUC", "0.9160", "0.9254"],
            ["PR-AUC", "0.4302", "0.5444"],
            ["Precision (τ = 0.23)", "0.4569", "0.5072"],
            ["Recall (τ = 0.23)", "0.4689", "0.5561"],
            ["F1 Score (τ = 0.23)", "0.4628", "0.5305"],
            ["Brier Score", "0.0329", "0.0387"],
            ["Expected Calibration Error (ECE)", "0.004245", "0.006678"],
            ["Confusion Matrix (TN / FP / FN / TP)", "26,027 / 718 / 684 / 604", "32,070 / 1,170 / 961 / 1,204"],
            ["Precision@5 / @10 (All Days)", "27.54% / 22.73%", "38.25% / 30.66%"],
            ["Precision@5 / @10 (Active Days)", "39.41% / 32.52%", "50.04% / 40.11%"],
        ],
        col_widths=[2.5, 1.85, 1.85],
        font_size=9.2,
    )
    add_figure(doc, "fig_phase4_calibration_metrics.png", "Figure 4.6: Phase 4 performance across 2023 validation and 2024 test sets (left) and 7-bin post-Platt reliability diagram (right).", width_in=6.1)
    add_body(
        doc,
        "Relative to the uncalibrated Stage 1 ocean-only model (2023 val ROC-AUC 0.8159, PR-AUC 0.1496, ECE 0.2734), fusing habitat suitability "
        "with spatial-temporal dynamics cuts calibration error by roughly 64× (0.2734 → 0.004245) and nearly triples PR-AUC."
    )

    add_h3(doc, "4.3.1 Persistence Shift vs. Phase 3 Baseline")
    add_body(
        doc,
        "Figure 4.7 shows self-cell AIS persistence dropping from 95.26% (Phase 3) to 78.86% (Phase 4 Stage 2), incorporating spatial neighbor "
        "effort (9.02%), direct ocean/bathymetry cues (6.49%), and Stage 1 habitat suitability (1.30%), raising total non-AIS signal share from 4.74% to 12.12%."
    )
    add_figure(doc, "fig_persistence_shift.png", "Figure 4.7: Feature-signal attribution shift from Phase 3 baseline to Phase 4 SpatioOcean Stage 2.", width_in=5.5)

    add_h3(doc, "4.3.2 Spatial Coverage Across Maharashtra's Shelf")
    add_body(
        doc,
        "Figure 4.8 plots all 97 embedded Phase 4 cells, 18 INCOIS PFZ markers, and 9 landing centres from firmware/src/phase4_grid_data.h. "
        "Peak seasonal activity probability is 28.2% at 17.375°N, 72.375°E (outer shelf off Ratnagiri)."
    )
    add_figure(doc, "fig_maharashtra_grid_map.png", "Figure 4.8: Maharashtra shelf spatial distribution of 97 Phase 4 cells, 18 INCOIS PFZ markers, and 9 landing centres.", width_in=5.0)

    add_h3(doc, "4.3.3 ESP32 Firmware Resource Utilization & Live Verification")
    add_styled_table(
        doc,
        "Table 4.2: DOIT ESP32 DEVKIT V1 Build Footprint (huge_app.csv) and Verification",
        ["Target Environment", "Status", "Static RAM", "Flash Used", "Notes"],
        [
            ["esp32_chartplotter_v2", "SUCCESS", "67,992 B (20.7%)", "1,262,905 B (40.1%)", "9 screens, 5 overlays, flashed COM3"],
            ["esp32_garmin_classic", "SUCCESS", "68,128 B (20.8%)", "1,216,225 B (38.7%)", "3-page landscape HUD target"],
        ],
        col_widths=[1.55, 0.75, 1.15, 1.20, 1.55],
        font_size=8.6,
    )
    add_body(
        doc,
        "Using a reusable 240×160 RGB565 strip sprite (76.8 KB heap) kept RAM under 21%. Physical upload over COM3 wrote 1,269,488 bytes "
        "with verified SHA digest and clean RTS reset. Live dev servers simultaneously passed HTTP/HTTPS checks: frontend on https://localhost:5173/ "
        "(HTTPS 200) and backend on http://localhost:8000 (HTTP 200, live Open-Meteo marine/wind forecasts and 80 live INCOIS PFZ zones)."
    )

    # =========================================================================
    # CHAPTER 5: CONCLUSION AND FURTHER WORK
    # =========================================================================
    add_chapter_heading(doc, "Chapter 5", "Conclusion and Further Work", page_break=True)
    add_h2(doc, "5.1 Conclusion")
    add_body(doc, "MatsyaAI Maharashtra successfully integrates causal spatiotemporal ML, offline-first web engineering, ethical participatory sensing, and affordable embedded marine electronics, fulfilling all five stated objectives:")
    add_num(doc, "Scientifically Grounded Forecasting:", "Phase4_SpatioOcean_v1 achieves ROC-AUC 0.9254, PR-AUC 0.5444, and ECE 0.0067 on the unseen 2024 test year with leak-free validation and single-pass dual Platt calibration.")
    add_num(doc, "Decoupled Maritime Safety:", "Backend, PWA, and ESP32 enforce an independent SafetyGate ensuring severe weather or official alerts are never masked by high ML scores.")
    add_num(doc, "True Offline Endurance:", "Workbox PWA caching, IndexedDB storage, 12 offline ocean layers, and ESP32 NVS/SD persistence maintain navigation without cellular connectivity.")
    add_num(doc, "Ethical Community Integration:", "8-table PostGIS network enforces k-anonymity (≥3 reports, ≥2 contributors), zero-catch honesty, and an isolated ML promotion gate.")
    add_num(doc, "Low-Cost Deck Hardware:", "DOIT ESP32 DEVKIT V1 runs 9 screens (including animated Home hero & Dark Mode 51-vertex nautical chart) and 5 overlays in 20.7% RAM and 40.1% flash, flashed on COM3.")

    add_h2(doc, "5.2 Known Limitations")
    add_bullet(doc, "Activity vs. Catch Target:", "Predicts apparent AIS fishing activity (>1.0 h), not fish biomass, species distribution, or guaranteed catch.")
    add_bullet(doc, "Unattached External Buses:", "Depth sounder, AIS receiver, barometer, and buzzer are not wired on the bench build; System Diags (2/2 EXT) explicitly reports NOT CONNECTED.")
    add_bullet(doc, "Outdoor GNSS Dependency:", "Anchor Watch requires a valid outdoor GPS fix to arm; coastal/MPA proximity displays '--' indoors.")
    add_bullet(doc, "Simplified Charts:", "Vector shorelines and ~1 km land masks do not replace official NHO/ENC hydrographic charts.")
    add_bullet(doc, "Landing Centre Verification:", "Mock seed harbour coordinates carry verified=False until field-surveyed.")

    add_h2(doc, "5.3 Future Scope")
    add_num(doc, "External Marine Bus Hardware:", "Integrate physical NMEA 0183 depth sounders, AIS receivers, I2C BMP280 barometers, and piezo alarm buzzers via ext_interfaces.h.")
    add_num(doc, "IP67 Enclosure & Solar Power:", "Package ESP32 chartplotter in a waterproof deck enclosure with LiFePO4 battery management, solar trickle charging, and auto-dimming.")
    add_num(doc, "Expanded Ocean Feeds:", "Integrate live INCOIS Ocean State Forecasts (OSF) with full TLS certificate-chain verification and pre-rendered microSD RGB565 basemaps.")
    add_num(doc, "Community-Enhanced Promotion:", "Gather ≥50 verified artisanal trips across Maharashtra districts to evaluate COMMUNITY_ENHANCED_MODE against the frozen Phase 4 baseline.")

    # =========================================================================
    # REFERENCES (IEEE Style)
    # =========================================================================
    add_chapter_heading(doc, "", "References", page_break=True)
    refs = [
        "[1] T. Chen and C. Guestrin, \"XGBoost: A Scalable Tree Boosting System,\" in Proc. 22nd ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining, 2016, pp. 785–794, doi: 10.1145/2939672.2939785.",
        "[2] D. A. Kroodsma et al., \"Tracking the Global Footprint of Fisheries,\" Science, vol. 359, no. 6378, pp. 904–908, 2018, doi: 10.1126/science.aao5646.",
        "[3] J. C. Platt, \"Probabilistic Outputs for Support Vector Machines and Comparisons to Regularized Likelihood Methods,\" in Advances in Large Margin Classifiers, MIT Press, 1999, pp. 61–74.",
        "[4] S. Nayak, H. U. Solanki, and R. M. Dwivedi, \"Utilization of IRS P4 Ocean Colour Data for Potential Fishing Zone — A Cost Benefit Analysis,\" Indian Journal of Marine Sciences, vol. 32, no. 3, pp. 244–248, 2003.",
        "[5] H. U. Solanki et al., \"Application of Remotely Sensed Closely Coupled Biological and Physical Processes for Marine Fishery Resources Exploration,\" Int. J. Remote Sensing, vol. 26, no. 10, pp. 2029–2034, 2005.",
        "[6] C. Guo, G. Pleiss, Y. Sun, and K. Q. Weinberger, \"On Calibration of Modern Neural Networks,\" in Proc. 34th ICML, PMLR vol. 70, 2017, pp. 1321–1330.",
        "[7] L. Sweeney, \"k-Anonymity: A Model for Protecting Privacy,\" Int. J. Uncertainty, Fuzziness and Knowledge-Based Systems, vol. 10, no. 5, pp. 557–570, 2002.",
        "[8] C. Bergmeir and J. M. Benítez, \"On the Use of Cross-Validation for Time Series Predictor Evaluation,\" Information Sciences, vol. 191, pp. 192–213, 2012.",
        "[9] T. Saito and M. Rehmsmeier, \"The Precision-Recall Plot Is More Informative than the ROC Plot When Evaluating Binary Classifiers on Imbalanced Datasets,\" PLOS ONE, vol. 10, no. 3, e0118432, 2015.",
        "[10] GEBCO Compilation Group, \"GEBCO Gridded Bathymetry Data,\" 2024. Available: https://www.gebco.net/",
        "[11] Open-Meteo, \"Open-Meteo Marine Weather and Forecast API,\" 2024. Available: https://open-meteo.com/en/docs/marine-weather-api",
        "[12] INCOIS, \"Potential Fishing Zone (PFZ) Advisory Service,\" Indian National Centre for Ocean Information Services, 2024. Available: https://incois.gov.in/portal/datainfo/pfz.jsp",
        "[13] Espressif Systems, \"ESP32 Series Datasheet (ESP32-D0WD-V3),\" 2024. Available: https://www.espressif.com/",
        "[14] PostGIS Project Steering Committee, \"PostGIS 3.4 Spatial and Geographic Objects for PostgreSQL,\" 2024. Available: https://postgis.net/",
        "[15] S. Ramírez, \"FastAPI: Modern, Fast Web Framework for Building APIs with Python,\" 2024. Available: https://fastapi.tiangolo.com/",
    ]
    for r in refs:
        pr = doc.add_paragraph()
        pr.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pr.paragraph_format.left_indent = Inches(0.35)
        pr.paragraph_format.first_line_indent = Inches(-0.35)
        pr.paragraph_format.line_spacing = 1.25
        pr.paragraph_format.space_after = Pt(5)
        style_run(pr.add_run(r), 10.5)

    # =========================================================================
    # APPENDICES
    # =========================================================================
    doc.add_page_break()
    pa = doc.add_paragraph()
    pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pa.paragraph_format.space_before = Pt(220)
    style_run(pa.add_run("APPENDICES"), 26, bold=True, color=NAVY)

    add_chapter_heading(doc, "Appendix A", "Weekly Progress Report", page_break=True)
    add_styled_table(
        doc,
        "Table A.1: Project Development Milestones and Progress Log",
        ["Phase", "Module", "Key Deliverables Completed", "Status"],
        [
            ["Phase 1", "Data Acquisition & Audit", "Collected GFW v3 AIS (2020–2024), 30 arc-sec bathymetry, SST/Chl-a layers, Open-Meteo marine weather, and INCOIS PFZ advisories.", "Done"],
            ["Phase 2", "Baseline ML & SafetyGate", "Trained Phase 3 XGBoost baseline; designed decoupled SafetyGate independent of ML probability outputs.", "Done"],
            ["Phase 3", "Offline Expedition PWA", "Built Workbox SW caching, IndexedDB voyage storage, geodesy engine, and 12 offline GeoJSON/PNG ocean layers.", "Done"],
            ["Phase 4", "SpatioOcean Two-Stage ML", "32-feature Habitat + 50-feature Operational XGBoost, 6-fold expanding-window OOF, dual Platt calibration & audit.", "Done"],
            ["Phase 5", "Community Network", "8-table PostGIS schema, PBKDF2/HMAC auth, RBAC admin queue, k-anonymity, EN/MR wizard, ML promotion gate.", "Done"],
            ["Phase 6", "ESP32 Chartplotter (M0–M10)", "Dual-target PlatformIO (huge_app.csv), 16-rule SafetyGate, MOB, Anchor Watch, Waypoints, Track, Dark chart & Home hero; flashed COM3.", "Done"],
            ["Phase 7", "Verification & Docs", "34-case pytest suite, dual-target PIO builds, GitHub push, LaTeX & Word project reports.", "Done"],
        ],
        col_widths=[0.85, 1.55, 3.15, 0.65],
        font_size=8.8,
    )

    add_chapter_heading(doc, "Appendix B", "Plagiarism Report", page_break=True)
    add_body(doc, "Insert the official Institute plagiarism-check summary report PDF/image below prior to final hardbound submission.")
    bx = doc.add_table(rows=1, cols=1)
    bx.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(bx, "94A3B8", "6")
    bc = bx.rows[0].cells[0]
    bc.width = Inches(5.8)
    bp = bc.paragraphs[0]
    bp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    bp.paragraph_format.space_before = Pt(72)
    bp.paragraph_format.space_after = Pt(72)
    style_run(bp.add_run("[ Insert Official Plagiarism Check Summary Page Here ]"), 12, italic=True, color=MUTED)

    add_chapter_heading(doc, "Appendix C", "Publication Details / Copyright / Project Competitions", page_break=True)
    add_num(
        doc, "",
        "[Author Names], \"MatsyaAI: Spatio-Oceanographic Fishing Activity Forecasting with Offline Marine Navigation and Embedded ESP32 Chartplotter,\" "
        "[Conference / Journal Name], [Month Year]. [Status: Under Preparation / Submitted / Published]",
    )

    # =========================================================================
    # ACKNOWLEDGMENT
    # =========================================================================
    add_chapter_heading(doc, "", "Acknowledgement", page_break=True)
    add_body(
        doc,
        "We take this opportunity to express our profound gratitude and deep regards to our guide [Name of Project Guide] and project coordinator "
        "[Name of Division Coordinator], for their exemplary guidance, constant encouragement, and valuable supervision throughout the completion of "
        "this project. Their mentorship has been invaluable in enhancing our understanding of machine learning, geospatial systems, full-stack web "
        "engineering, and embedded systems design.",
        line_spacing=1.6,
    )
    add_body(
        doc,
        "We also take this privilege to express our sincere thanks to Dr. Mukesh D. Patil, Principal, Ramrao Adik Institute of Technology (RAIT), "
        "D. Y. Patil Deemed to be University, for providing the necessary facilities and academic environment conducive to research and innovation. "
        "We are equally thankful to Dr. Amarsinh V. Vidhate, Head of the Department of Computer Engineering, for his constant support and motivation.",
        line_spacing=1.6,
    )
    add_body(
        doc,
        "We gratefully acknowledge the open-data marine research communities—Global Fishing Watch (GFW), INCOIS, Open-Meteo, and GEBCO—whose "
        "publicly accessible oceanographic, meteorological, and bathymetric datasets made this engineering work possible. Last but not least, we thank "
        "our families and peers for their steady encouragement throughout the project.",
        line_spacing=1.6, space_after=48,
    )
    p = doc.add_paragraph()
    style_run(p.add_run("Date: ______________________"), 12)

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_DOCX))
    print(f"SUCCESS: Saved Word report to {OUT_DOCX} ({OUT_DOCX.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build_report()
