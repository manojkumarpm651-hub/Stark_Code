"""The house style every document is built in: page, type, tables, callouts, figures and footer,
and how a share and a date are printed.

Twenty-five documents share it. It was written inside the Brainstorm 01 generator, the first
document, and every later generator imported that generator to reach it -- so each of them
depended on another document's builder, and the style lived in a file named for one piece of
content. It moved here unchanged on 20 October 2026, when the repository was sorted into
folders by kind of work and the generators into scripts/documents/. On 25 October the last of
it joined: placing a figure with its caption, printing a share and printing a date had been
copied into seven, seven and seven generators, one copy at a time.

    from shironeko.docstyle import GREY, NAVY, Doc, pct, when
    doc = Doc("Audit 03")
    doc.h1(f"Measured {when('2026-10-25')}: {pct(0.489, 1)} late")
    doc.figure(FIGURES / "audits" / "aud1.png", "Figure 1. ...")
    doc.save(OUT)
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

NAVY = RGBColor(0x1F, 0x38, 0x64)
GREY = RGBColor(0x59, 0x59, 0x59)
HEADER_FILL = "1F3864"
ZEBRA_FILL = "F2F5FA"
CALLOUT_FILL = "EAF1FB"
# in English whatever the machine's locale: strftime's %B is the locale's
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


# --------------------------------------------------------------------------- shares and dates
def pct(x: float | None, d: int = 0, *, signed: bool = False, missing: str = "n/a") -> str:
    """A share as the documents print it: 0.489 is '49%' at no decimals and '48.9%' at one,
    '+48.9%' signed; a value that is missing prints as ``missing``."""
    if x is None:
        return missing
    return f"{x * 100:+.{d}f}%" if signed else f"{x * 100:.{d}f}%"


def when(iso: str, *, short: bool = False) -> str:
    """A date as the documents print it: '2026-10-25' is '25 October 2026', or '25 Oct 2026'
    short. Raises ValueError for anything that is not an ISO date."""
    day = date.fromisoformat(iso)
    month = MONTHS[day.month - 1]
    return f"{day.day} {month[:3] if short else month} {day.year}"


# --------------------------------------------------------------------------- helpers


def set_cell_fill(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def set_par_fill(paragraph, hex_fill: str) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    p_pr.append(shd)


def add_hyperlink(paragraph, url: str, text: str):
    part = paragraph.part
    r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "1F4E79")
    r_pr.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.append(underline)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "18")  # 9pt
    r_pr.append(sz)
    run.append(r_pr)
    t = OxmlElement("w:t")
    t.text = text
    t.set(qn("xml:space"), "preserve")
    run.append(t)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)
    return hyperlink


def add_page_number_field(paragraph) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.append(begin)
    run._r.append(instr)
    run._r.append(end)


class Doc:
    def __init__(self, footer_label: str) -> None:
        self.d = Document()
        self.footer_label = footer_label
        self._setup_page()
        self._setup_styles()
        self._setup_footer()

    # -- setup
    def _setup_page(self) -> None:
        s = self.d.sections[0]
        s.orientation = WD_ORIENT.PORTRAIT
        s.page_width = Cm(21.0)
        s.page_height = Cm(29.7)
        s.left_margin = s.right_margin = Cm(2.0)
        s.top_margin = Cm(2.0)
        s.bottom_margin = Cm(1.8)

    def _setup_styles(self) -> None:
        st = self.d.styles
        normal = st["Normal"]
        normal.font.name = "Calibri"
        normal.font.size = Pt(10.5)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.08
        for lvl, size in ((1, 16), (2, 13), (3, 11.5)):
            h = st[f"Heading {lvl}"]
            h.font.name = "Calibri"
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.color.rgb = NAVY
            h.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
            h.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
            h.paragraph_format.space_after = Pt(4)
            h.paragraph_format.keep_with_next = True
        for name in ("List Bullet", "List Number"):
            st[name].font.name = "Calibri"
            st[name].font.size = Pt(10.5)
            st[name].paragraph_format.space_after = Pt(3)

    def _setup_footer(self) -> None:
        footer = self.d.sections[0].footer
        p = footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(f"Project Shironeko  |  {self.footer_label}  |  Page ")
        r.font.size = Pt(8.5)
        r.font.color.rgb = GREY
        add_page_number_field(p)
        for run in p.runs:
            run.font.size = Pt(8.5)
            run.font.color.rgb = GREY

    # -- primitives
    def h1(self, text: str):
        return self.d.add_heading(text, level=1)

    def h2(self, text: str):
        return self.d.add_heading(text, level=2)

    def h3(self, text: str):
        return self.d.add_heading(text, level=3)

    def p(
        self,
        text: str = "",
        *,
        bold=False,
        italic=False,
        size=None,
        color=None,
        align=None,
        after=None,
    ):
        par = self.d.add_paragraph()
        if text:
            run = par.add_run(text)
            run.bold = bold
            run.italic = italic
            if size:
                run.font.size = Pt(size)
            if color:
                run.font.color.rgb = color
        if align:
            par.alignment = align
        if after is not None:
            par.paragraph_format.space_after = Pt(after)
        return par

    def rich(self, parts):
        """parts: list of (text, {"bold":..,"italic":..}) tuples."""
        par = self.d.add_paragraph()
        for text, fmt in parts:
            run = par.add_run(text)
            run.bold = fmt.get("bold", False)
            run.italic = fmt.get("italic", False)
        return par

    def bullets(self, items, style="List Bullet"):
        for it in items:
            if isinstance(it, tuple):
                lead, rest = it
                par = self.d.add_paragraph(style=style)
                r = par.add_run(lead)
                r.bold = True
                par.add_run(rest)
            else:
                self.d.add_paragraph(it, style=style)

    def _fresh_num_id(self) -> int:
        """A new numbering instance for 'List Number' that restarts at 1.

        Word shares one counter per style, so consecutive numbered lists would otherwise
        continue counting across sections.
        """
        style = self.d.styles["List Number"]
        base_num_id = style.element.pPr.numPr.numId.val
        numbering = self.d.part.numbering_part.element
        abstract_id = numbering.num_having_numId(base_num_id).abstractNumId.val
        num = numbering.add_num(abstract_id)
        num.add_lvlOverride(ilvl=0).add_startOverride(1)
        return num.numId

    def numbered(self, items):
        num_id = self._fresh_num_id()
        for it in items:
            par = self.d.add_paragraph(style="List Number")
            if isinstance(it, tuple):
                lead, rest = it
                r = par.add_run(lead)
                r.bold = True
                par.add_run(rest)
            else:
                par.add_run(it)
            num_pr = par._p.get_or_add_pPr().get_or_add_numPr()
            num_pr.get_or_add_ilvl().val = 0
            num_pr.get_or_add_numId().val = num_id

    def callout(self, text: str, *, label: str | None = None):
        par = self.d.add_paragraph()
        set_par_fill(par, CALLOUT_FILL)
        par.paragraph_format.left_indent = Cm(0.3)
        par.paragraph_format.space_before = Pt(4)
        par.paragraph_format.space_after = Pt(8)
        if label:
            r = par.add_run(label + "  ")
            r.bold = True
            r.font.color.rgb = NAVY
        par.add_run(text)
        return par

    def page_break(self):
        self.d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def figure(
        self, path: Path, caption: str, width_cm: float = 16.5, *, skip_missing: bool = False
    ) -> None:
        """A figure, centred, its caption beneath in small grey italic. With ``skip_missing``
        a figure that has not been drawn is left out, rather than failing the build."""
        if skip_missing and not Path(path).exists():
            return
        self.d.add_picture(str(path), width=Cm(width_cm))
        self.d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap = self.p(
            caption, italic=True, size=8.5, color=GREY, align=WD_ALIGN_PARAGRAPH.CENTER, after=10
        )
        cap.paragraph_format.space_before = Pt(2)

    def table(self, headers, rows, widths_cm, *, font_pt=9, zebra=True, bold_first_col=False):
        t = self.d.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        hdr = t.rows[0].cells
        for i, h in enumerate(headers):
            hdr[i].text = ""
            par = hdr[i].paragraphs[0]
            run = par.add_run(h)
            run.bold = True
            run.font.size = Pt(font_pt)
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            set_cell_fill(hdr[i], HEADER_FILL)
        # repeat header row on page breaks
        tr_pr = t.rows[0]._tr.get_or_add_trPr()
        tbl_header = OxmlElement("w:tblHeader")
        tbl_header.set(qn("w:val"), "true")
        tr_pr.append(tbl_header)
        for r_idx, row in enumerate(rows):
            cells = t.add_row().cells
            for i, val in enumerate(row):
                cells[i].text = ""
                par = cells[i].paragraphs[0]
                par.paragraph_format.space_after = Pt(0)
                run = par.add_run(str(val))
                run.font.size = Pt(font_pt)
                if bold_first_col and i == 0:
                    run.bold = True
                if zebra and r_idx % 2 == 1:
                    set_cell_fill(cells[i], ZEBRA_FILL)
        for row in t.rows:
            for i, w in enumerate(widths_cm):
                row.cells[i].width = Cm(w)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def kv_table(self, pairs, widths_cm=(3.6, 13.4), font_pt=9.5):
        t = self.d.add_table(rows=0, cols=2)
        t.style = "Table Grid"
        t.autofit = False
        for k, v in pairs:
            cells = t.add_row().cells
            cells[0].text = ""
            cells[1].text = ""
            rk = cells[0].paragraphs[0].add_run(k)
            rk.bold = True
            rk.font.size = Pt(font_pt)
            set_cell_fill(cells[0], ZEBRA_FILL)
            cells[0].paragraphs[0].paragraph_format.space_after = Pt(0)
            rv = cells[1].paragraphs[0].add_run(v)
            rv.font.size = Pt(font_pt)
            cells[1].paragraphs[0].paragraph_format.space_after = Pt(0)
        for row in t.rows:
            for i, w in enumerate(widths_cm):
                row.cells[i].width = Cm(w)
        self.d.add_paragraph().paragraph_format.space_after = Pt(2)
        return t

    def save(self, path: Path) -> None:
        """Save, every part deflated at the highest level: lossless, and 1.8 % smaller than the
        level python-docx writes at -- little, because a document's bulk is its figures, which are
        compressed already. records/files.json re-measures the saving each run."""
        import io
        import zipfile

        path.parent.mkdir(parents=True, exist_ok=True)
        buf = io.BytesIO()
        self.d.save(buf)
        with (
            zipfile.ZipFile(io.BytesIO(buf.getvalue())) as zin,
            zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zout,
        ):
            for info in zin.infolist():
                zout.writestr(info, zin.read(info.filename), compresslevel=9)
