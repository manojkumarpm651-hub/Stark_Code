# ruff: noqa: E501
"""Build 'Brainstorm 01 - Pain Points and ML Project Ideas.docx' for Project Shironeko.

Run with the project venv:
    Dependencies/.venv/Scripts/python.exe "Project Shironeko/docs/build_brainstorm_01.py"
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

OUT = Path(r"D:\Stark_Code\Project Shironeko\docs\Brainstorm-01-Pain-Points-and-ML-Ideas.docx")

NAVY = RGBColor(0x1F, 0x38, 0x64)
GREY = RGBColor(0x59, 0x59, 0x59)
HEADER_FILL = "1F3864"
ZEBRA_FILL = "F2F5FA"
CALLOUT_FILL = "EAF1FB"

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
    def __init__(self, footer_label: str = "Brainstorm 01") -> None:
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
        path.parent.mkdir(parents=True, exist_ok=True)
        self.d.save(str(path))


# --------------------------------------------------------------------------- content

SOURCES = [
    # id, org, title, url, date, status
    (
        "S1",
        "Baymard Institute",
        "Cart Abandonment Rate Statistics (50 studies)",
        "https://baymard.com/lists/cart-abandonment-rate",
        "Updated 22 Sep 2025",
        "Verified",
    ),
    (
        "S2",
        "Gartner Newsroom",
        "74% of B2B buyer teams demonstrate unhealthy conflict during the decision process",
        "https://www.gartner.com/en/newsroom/press-releases/2025-05-07-gartner-sales-survey-finds-74-percent-of-b2b-buyer-teams-demonstrate-unhealthy-conflict-during-the-decision-process",
        "7 May 2025",
        "Own site",
    ),
    (
        "S3",
        "Gartner Newsroom",
        "60% of technology buyers involved in renewal decisions regret nearly every purchase (n=1,503)",
        "https://www.gartner.com/en/newsroom/press-releases/2023-06-14-gartner-survey-reveals-60-percent-of-technology-buyers-involved-in-renewal-decisions-regret-nearly-every-purchase-they-make",
        "14 Jun 2023",
        "Own site",
    ),
    (
        "S4",
        "Gartner Newsroom",
        "67% of B2B buyers prefer a rep-free experience",
        "https://www.gartner.com/en/newsroom/press-releases/2026-03-09-gartner-sales-survey-finds-67-percent-of-b2b-buyers-prefer-a-rep-free-experience",
        "9 Mar 2026",
        "Own site",
    ),
    (
        "S5",
        "Gartner Newsroom",
        "69% of B2B buyers turn to sales reps to validate AI-generated insights",
        "https://www.gartner.com/en/newsroom/press-releases/2026-05-20-gartner-survey-finds-sixty-nine-percent-of-b-two-b-buyers-turn-to-sales-reps-to-validate-ai-generated-insights",
        "20 May 2026",
        "Own site",
    ),
    (
        "S6",
        "Gartner Newsroom",
        "Personalization can triple the likelihood of customer regret at key journey points",
        "https://www.gartner.com/en/newsroom/press-releases/2025-06-03-gartner-survey-reveals-personalization-can-triple-the-likelihood-of-customer-regret-at-key-journey-points",
        "3 Jun 2025",
        "Own site",
    ),
    (
        "S7",
        "Gartner Newsroom",
        "61% of B2B buyers prefer a rep-free buying experience; self-service buyers 1.65x more likely to regret",
        "https://www.gartner.com/en/newsroom/press-releases/2025-06-25-gartner-sales-survey-finds-61-percent-of-b2b-buyers-prefer-a-rep-free-buying-experience",
        "25 Jun 2025",
        "Own site",
    ),
    (
        "S8",
        "Salesforce",
        "40 Sales Statistics (State of Sales, 7th edition)",
        "https://www.salesforce.com/sales/state-of-sales/sales-statistics/",
        "3 Feb 2026",
        "Verified",
    ),
    (
        "S9",
        "Salesforce",
        "Customer Service Statistics (State of Service / State of the Connected Customer)",
        "https://www.salesforce.com/service/what-is-customer-service/stats/",
        "Edition not stated on page",
        "Verified",
    ),
    (
        "S10",
        "Atradius",
        "B2B payment practices trends in North America 2025",
        "https://group.atradius.com/knowledge-and-research/reports/b2b-payment-practices-trends-in-north-america-2025",
        "17 Sep 2025",
        "Verified",
    ),
    (
        "S11",
        "Atradius",
        "B2B payment practices trends in Western Europe 2025",
        "https://group.atradius.com/knowledge-and-research/reports/b2b-payment-practices-trends-western-europe-2025",
        "2025",
        "Own site",
    ),
    (
        "S12",
        "Atradius",
        "B2B payment practices trends in United Kingdom 2025",
        "https://group.atradius.com/knowledge-and-research/reports/b2b-payment-practices-trends-united-kingdom-2025",
        "2025",
        "Own site",
    ),
    (
        "S13",
        "Recurly Research",
        "Churn rate benchmarks by industry (Recurly network data)",
        "https://recurly.com/research/churn-rate-benchmarks/",
        "Jul 2026",
        "Verified",
    ),
    (
        "S14",
        "Siemens / Senseye",
        "The True Cost of Downtime 2024 (industry analysis on the Siemens blog)",
        "https://blog.siemens.com/2024/07/the-true-cost-of-an-hours-downtime-an-industry-analysis/",
        "Jul 2024",
        "Secondary",
    ),
    ("S15", "Zendesk", "CX Trends 2026", "https://cxtrends.zendesk.com/", "2026", "Verified"),
    (
        "S16",
        "Zendesk (blog)",
        "35 customer experience statistics (attributes to CX Trends 2023, Forrester, Emplifi, Accenture, Gartner)",
        "https://www.zendesk.com/blog/customer-experience/relationships/why-companies-should-invest-in-the-customer-experience/customer-experience-statistics/",
        "2025-26",
        "Verified",
    ),
    (
        "S17",
        "PwC",
        "The loyalty illusion: 2025 Customer Experience Survey",
        "https://www.pwc.com/us/en/services/consulting/commercial-excellence/library/2025-customer-experience-survey.html",
        "2025",
        "Own site",
    ),
    (
        "S18",
        "McKinsey & Company",
        "The value of getting personalization right, or wrong, is multiplying",
        "https://www.mckinsey.com/capabilities/growth-marketing-and-sales/our-insights/the-value-of-getting-personalization-right-or-wrong-is-multiplying",
        "Nov 2021 (re-cited 2023)",
        "Own site",
    ),
    (
        "S19",
        "NRF & Happy Returns (UPS)",
        "2025 Retail Returns Landscape",
        "https://nrf.com/research/2025-retail-returns-landscape",
        "15 Oct 2025",
        "Verified",
    ),
    (
        "S20",
        "Nilson Report",
        "Card Fraud Losses Worldwide, 2024",
        "https://nilsonreport.com/articles/card-fraud-losses-worldwide-2024/",
        "Jan 2026",
        "Own site",
    ),
    (
        "S21",
        "Dantas, Fleck, Cyrino Oliveira & Hamacher, Health Policy 122(4)",
        "No-shows in appointment scheduling: a systematic literature review (105 studies)",
        "https://www.sciencedirect.com/science/article/abs/pii/S0168851018300459",
        "2018",
        "Own site",
    ),
]

B2B_PAIN = [
    (
        "B2B-1",
        "Buying-group conflict stalls deals",
        "74% of B2B buyer teams show 'unhealthy conflict' during the decision process. Pipeline most often stalls in the middle because internal consensus fails before a vendor is even chosen.",
        "S2",
        "Predict which open deals are drifting toward a stall or no-decision, early enough to intervene.",
    ),
    (
        "B2B-2",
        "Purchase regret is the norm in technology buying",
        "60% of technology buyers involved in renewal or expansion decisions regret nearly every purchase (n=1,503; Feb-Mar 2023; organisations with revenue of at least USD 50M). 56% of organisations report high regret over their largest tech purchase (2022). Buyers who purchase via self-service digital commerce are 1.65x more likely to regret than rep-assisted buyers.",
        "S3, S7",
        "Early-warning from onboarding and usage signals; detect expectation mismatch before renewal.",
    ),
    (
        "B2B-3",
        "Buyers do not trust AI-generated research on its own",
        "69% of B2B buyers turn to a sales rep to validate the AI-generated insights they gathered themselves.",
        "S5",
        "Verification, consistency-checking and explainability tooling for buyer-facing information.",
    ),
    (
        "B2B-4",
        "Buyers want rep-free buying, but rep-free produces worse outcomes",
        "67% prefer a rep-free buying experience (Mar 2026; 61% in Jun 2025), yet self-service buyers regret 1.65x more often.",
        "S4, S7",
        "Guided digital buying: fit scoring, configuration assistance, regret-risk flags.",
    ),
    (
        "B2B-5",
        "Sellers spend most of their time not selling",
        "Sales reps spend 60% of their time on non-selling tasks. Sellers use an average of 8 tools to close a deal; 42% feel overwhelmed by too many tools; 72% feel overwhelmed by the skills required. Overwhelmed sellers are 45% less likely to attain quota.",
        "S8",
        "Lead scoring, next-best-action, automated CRM data capture, prioritised task lists.",
    ),
    (
        "B2B-6",
        "Revenue forecasting is unreliable",
        "40% of sales professionals with usage-based pricing say forecasting revenue is a top challenge.",
        "S8",
        "Calibrated win-probability, pipeline forecasting with uncertainty intervals.",
    ),
    (
        "B2B-7",
        "Late payment is structural, not exceptional",
        "USA: 43% of credit-based B2B sales are overdue; 5% of long-overdue invoices are written off. Canada 44% / ~6%; Mexico 41% / 4%. Western Europe 47% overdue / 6% bad debt; UK 51% / 7%.",
        "S10, S11, S12",
        "Invoice-level overdue prediction; collections prioritisation by expected recovery.",
    ),
    (
        "B2B-8",
        "Subscription churn: small percentages, large revenue",
        "Median annual churn (Recurly network, Jul 2026): SaaS 3.22% (2.16% voluntary, 1.06% involuntary); Business & professional services 3.44% (2.27% / 1.18%). Cross-industry average 3.60% (2.34% voluntary / 1.25% involuntary).",
        "S13",
        "Churn prediction with a separate involuntary (failed-payment) model and recovery policy.",
    ),
    (
        "B2B-9",
        "Unplanned downtime",
        "Unplanned downtime costs the Fortune Global 500 roughly USD 1.4 trillion a year, about 11% of revenue (up from 8% in 2019). An idle automotive line costs up to USD 2.3M per hour.",
        "S14",
        "Predictive maintenance: remaining-useful-life estimation and failure classification.",
    ),
    (
        "B2B-10",
        "Service agents lack context",
        "26% of service reps say they often lack context about a customer's situation; 80% believe better access to other departments' data would improve their work. Reps spend only 46% of their time with customers; mobile workers lose 18% of hours (7+ per week) to admin.",
        "S9",
        "Ticket triage and routing, knowledge retrieval, conversation summarisation for handoff.",
    ),
]

B2C_PAIN = [
    (
        "B2C-1",
        "Cart abandonment",
        "70.22% average abandonment rate (50 studies; updated 22 Sep 2025). Among shoppers who intended to buy, reasons were: extra costs too high 40%; delivery too slow 20%; did not trust the site with card details 19%; forced account creation 18%; checkout too long or complicated 17%; website errors 17%; unsatisfactory returns policy 13%; could not see total cost upfront 12%; card declined 10%; insufficient payment methods 9%. USD 260 billion of orders are recoverable across US and EU through better checkout design; an average large site can lift conversion by 35.26%.",
        "S1",
        "Purchase-intent scoring, abandonment prediction, intervention timing, friction attribution.",
    ),
    (
        "B2C-2",
        "Returns",
        "USD 849.9 billion of merchandise projected to be returned in 2025 (15.8% of sales; 2024: USD 890 billion, 16.9%). 19.3% of online sales are returned. 9% of all returns are fraudulent. 82% of consumers say free returns are important; 45% think it is acceptable to 'bend the rules' when returning.",
        "S19",
        "Return-risk scoring at order time; serial-returner and return-fraud detection.",
    ),
    (
        "B2C-3",
        "One bad experience ends the relationship",
        "52% of consumers stopped using or buying from a brand after a bad experience with its products or services; 29% because of poor customer experience; 17% (US) walk away after a single bad experience. 43% would pay more for greater convenience, 42% for a friendly, welcoming experience. Separately: 52% will switch to a competitor after a single negative impression (Zendesk CX Trends 2023) and customers are 2.4x more likely to stay when problems are solved quickly (Forrester).",
        "S17, S16",
        "Mining reviews and tickets for the product-experience failures that actually drive churn.",
    ),
    (
        "B2C-4",
        "Speed, availability and transparency expectations keep rising",
        "88% of customers expect faster responses than a year ago; 74% expect service to be available 24/7; 74% find it frustrating to repeat their story to different agents; 95% expect an explanation for decisions made by AI; 63% say their demand for transparency has risen. On the business side, 85% of CX leaders say customers will drop brands over unresolved issues even on first contact, and while 80% agree transparency is essential, only 37% currently explain AI decisions.",
        "S15",
        "Fast first-contact resolution; explanation layers for any automated decision.",
    ),
    (
        "B2C-5",
        "Repeating yourself: broken context across channels",
        "56% of customers often have to repeat or re-explain information to different representatives (66% in an earlier edition). 61% would prefer self-service for simple issues. 70% expect anyone they interact with to have full context (Zendesk CX Trends 2023).",
        "S9, S16",
        "Conversation summarisation for handoff; cross-channel identity resolution; self-service deflection.",
    ),
    (
        "B2C-6",
        "Personalisation is expected, and backfires when clumsy",
        "71% of consumers expect personalised interactions and 76% get frustrated when they do not happen; companies that excel at personalisation generate 40% more revenue from it. But 53% of customers have experienced negative effects from personalised marketing, and those customers were 3.2x more likely to regret a purchase and 44% less likely to buy again.",
        "S18, S6",
        "Recommenders with guardrails: relevance without the 'creepiness' that triggers regret.",
    ),
    (
        "B2C-7",
        "Consumer subscription churn",
        "Median annual churn (Jul 2026): Ecommerce 4.25% (2.87% voluntary / 1.38% involuntary); Digital media & entertainment 4.14% (2.55% / 1.59%); Education 4.99% (3.30% / 1.69%); Travel, hospitality & entertainment 3.91% (2.63% / 1.28%). Involuntary churn is customers lost to failed payments, i.e. people who did not choose to leave.",
        "S13",
        "Churn prediction; payment-retry (dunning) optimisation for involuntary churn.",
    ),
    (
        "B2C-8",
        "Payment card fraud",
        "Global card fraud losses were USD 33.41 billion in 2024 (down 1.2% from USD 33.83 billion in 2023). The US accounted for 26.31% of card volume but 41.87% of fraud losses. Losses are projected to reach USD 41.06 billion by 2030 and USD 403.88 billion cumulatively over the next decade.",
        "S20",
        "Highly imbalanced transaction classification; cost-sensitive thresholds; drift monitoring.",
    ),
    (
        "B2C-9",
        "Missed healthcare appointments",
        "Across 105 studies the average no-show rate is of the order of 23%, ranging from about 10% in primary care to over 60% in some mental-health clinics. The main determinants are long lead time and prior no-show history; younger adults, lower socioeconomic status, lack of private insurance and longer distance to clinic all raise the likelihood. A widely cited cost is USD 196 per missed appointment (US Veterans Health Administration audit, 2008).",
        "S21",
        "No-show prediction plus a decision layer (targeted reminders, overbooking policy).",
    ),
]

THEMES = [
    (
        "T1",
        "Friction at the moment of decision",
        "B2C-1, B2B-1, B2B-4",
        "Both markets lose most value in the last metres: 7 in 10 carts abandoned; 3 in 4 buying groups in conflict. The buyer wants to proceed and the process gets in the way.",
    ),
    (
        "T2",
        "Broken memory across channels and people",
        "B2C-5, B2B-10, B2C-4",
        "Customers repeat themselves (56%), agents lack context (26%), and everyone is frustrated by it (74%). The information exists; it is not where the conversation is.",
    ),
    (
        "T3",
        "Money leaking after the sale",
        "B2C-2, B2B-7, B2B-8, B2C-7, B2C-8",
        "Returns (USD 850B), overdue invoices (43-51% of credit sales), churn (3-5% a year), fraud (USD 33B). Each is a prediction problem with a clear cost function, which is what ML is good at.",
    ),
    (
        "T4",
        "Prediction gaps in operations",
        "B2B-6, B2B-9, B2C-9",
        "Forecasts, machine failures and no-shows are all cases where a probability, delivered early, changes a decision: staffing, maintenance, overbooking.",
    ),
    (
        "T5",
        "Trust and explanation in automation",
        "B2B-3, B2C-4, B2C-6",
        "95% expect an explanation for AI decisions; 69% of B2B buyers go to a human to validate AI output; clumsy personalisation triples regret. Whatever gets built needs an explanation layer, not as a feature but as a requirement.",
    ),
]

# id, name, theme, pains, market, what, task, data, cpu, effort, why, risk
IDEAS = [
    (
        "I-01",
        "Purchase-intent and abandonment predictor",
        "T1",
        "B2C-1",
        "B2C",
        "Score each live shopping session for probability of purchase; trigger the cheapest effective intervention (free-shipping nudge, guest checkout prompt) only when it changes the outcome.",
        "Binary classification on session features; uplift-style intervention targeting.",
        "UCI 'Online Shoppers Purchasing Intention' (12,330 sessions, 18 features); Retailrocket ecommerce events (Kaggle, ~2.7M events).",
        "Excellent: tabular, LightGBM/XGBoost, trains in seconds.",
        "Low",
        "Directly attacks the 70.22% number with a clear revenue link (USD 260B recoverable). Well-understood, fast to a working demo.",
        "Crowded as a tutorial topic. Differentiate through intervention timing and cost-aware thresholds, not model accuracy.",
    ),
    (
        "I-02",
        "Checkout-friction attribution",
        "T1",
        "B2C-1",
        "B2C",
        "Segment abandoned sessions and attribute abandonment to Baymard's reason classes (cost, trust, speed, forced account) so a merchant knows which fix to make first.",
        "Clustering plus weak supervision; funnel-stage survival analysis.",
        "Same as I-01; funnel-step logs would have to be synthesised because public data lacks reason labels.",
        "Excellent.",
        "Medium",
        "Turns a prediction into a prescription: 'you lose 40% to surprise costs, fix that first.'",
        "No public ground truth for reasons; results depend on synthetic assumptions. Better as a module on top of I-01 than standalone.",
    ),
    (
        "I-03",
        "Deal-stall early warning",
        "T1",
        "B2B-1, B2B-6",
        "B2B",
        "Flag open opportunities that are drifting toward stall or no-decision using time-in-stage, contact breadth across the buying group, and engagement decay.",
        "Survival analysis (time-to-stall) or classification with calibrated probabilities.",
        "Maven Analytics 'CRM Sales Opportunities' (Kaggle, ~8,800 opportunities with stages and dates); can be augmented with synthetic engagement logs.",
        "Excellent.",
        "Medium",
        "Almost no open-source work targets stall specifically (as opposed to win/loss), while Gartner says stall is where most pipeline dies. Strong B2B differentiation.",
        "Public CRM data is thin on the engagement signals that matter most; the value case rests on a plausible synthetic layer.",
    ),
    (
        "I-04",
        "Fit-scoring assistant for rep-free buying",
        "T1",
        "B2B-4, B2B-2",
        "B2B",
        "For self-serve B2B buyers, rank product configurations against stated needs and flag combinations with high historical regret, replicating what a good rep does.",
        "Learning-to-rank / recommender with a regret-risk classifier.",
        "Largely unavailable publicly; would need synthetic catalogues and regret labels.",
        "Fine.",
        "High",
        "Addresses the 67%-want-rep-free versus 1.65x-more-regret paradox head-on.",
        "Data does not exist publicly; a moonshot unless a partner supplies catalogue and outcome data.",
    ),
    (
        "I-05",
        "Support-ticket triage and routing",
        "T2",
        "B2B-10, B2C-4",
        "Both",
        "Classify incoming tickets by intent and urgency, route to the right queue, and surface the three most similar resolved tickets to the agent.",
        "Multi-class text classification; nearest-neighbour retrieval.",
        "Bitext customer-support intents (~27k utterances, 27 intents); Kaggle 'Customer Support Ticket Dataset' (8,469 tickets); Twitter Customer Support (TWCS, ~3M tweets).",
        "Good: TF-IDF + linear baseline in minutes; fine-tuning DistilBERT on ~27k short texts is a few hours on 16 cores.",
        "Low-Medium",
        "Immediate, measurable impact on agent time (the 46%-with-customers problem). Clean path from classic ML to a small transformer.",
        "Public datasets are cleaner than real ticket streams; generalisation must be tested on messy text.",
    ),
    (
        "I-06",
        "Conversation handoff summariser",
        "T2",
        "B2C-5, B2B-10",
        "Both",
        "Summarise a chat or ticket thread into a structured handoff note (issue, what was tried, what the customer wants) so the next agent never asks the customer to repeat.",
        "Abstractive summarisation (seq2seq) with a structured output template.",
        "SAMSum (16k dialogues with summaries); DialogSum (13k); TWCS threads for domain flavour.",
        "Inference fine with t5-small / bart-base; fine-tuning is slow on CPU and should use small subsets.",
        "Medium-High",
        "Targets the 56%-repeat-yourself and 74%-frustrated-repeating numbers directly.",
        "CPU-only makes model iteration slow; quality evaluation of summaries is subjective and needs a rubric.",
    ),
    (
        "I-07",
        "Agent knowledge retrieval (RAG) over product documentation",
        "T2",
        "B2B-10, B2B-3",
        "B2B",
        "Semantic search over product docs and past resolutions that returns grounded answers with citations, so agents stop guessing and buyers can verify.",
        "Dense retrieval (sentence-transformers) + reranking + grounded generation.",
        "Any public product documentation set; evaluate retrieval on an MS MARCO passage subset or a BEIR task.",
        "Good: embedding a few thousand documents on CPU is minutes; retrieval is instant.",
        "Medium",
        "Ties directly to the 69%-validate-with-a-rep finding: citations are the product. Reuses the installed NLP stack.",
        "Generation quality on CPU is limited to small models; scope the demo to retrieval-with-citations rather than long-form answers.",
    ),
    (
        "I-08",
        "Cross-channel customer identity resolution",
        "T2",
        "B2C-5",
        "Both",
        "Link records of the same customer across email, chat, phone and web logs despite typos and inconsistent fields, so context follows the person.",
        "Entity matching / record linkage: blocking + pairwise classifier.",
        "FEBRL synthetic person records; DeepMatcher benchmarks (Amazon-Google, Walmart-Amazon).",
        "Excellent.",
        "Medium",
        "Underexplored compared with chatbots, yet it is the root cause behind 'repeat yourself'. Good engineering depth.",
        "Less visually impressive as a demo; value is in the pipeline, not a UI.",
    ),
    (
        "I-09",
        "Return-risk scoring at order time",
        "T3",
        "B2C-2",
        "B2C",
        "Estimate the probability that each order line will be returned, before shipping, to drive sizing guidance, packaging and free-return eligibility.",
        "Binary classification per order line with item, customer and basket features.",
        "UCI 'Online Retail II' (1M+ transactions with cancellations/returns as negative quantities); Kaggle apparel-returns datasets.",
        "Excellent.",
        "Low-Medium",
        "USD 849.9B and a 19.3% online return rate make this one of the largest addressable numbers found; comparatively few open projects.",
        "Public retail data records cancellations more reliably than post-delivery returns; labels need careful definition.",
    ),
    (
        "I-10",
        "Serial-returner and return-fraud detection",
        "T3",
        "B2C-2",
        "B2C",
        "Detect wardrobing, bracketing and fraudulent return patterns at the customer level (9% of returns are fraudulent).",
        "Anomaly detection + behavioural feature engineering; semi-supervised.",
        "Derived from Online Retail II; fraud labels would be synthetic or rule-seeded.",
        "Excellent.",
        "Medium",
        "Natural extension of I-09; retailers pay for this today.",
        "No public ground truth for return fraud; evaluation is the hard part.",
    ),
    (
        "I-11",
        "Invoice overdue predictor and collections prioritiser",
        "T3",
        "B2B-7",
        "B2B",
        "Predict which invoices will go overdue and by how many days, then rank collection effort by expected recovery so finance teams chase the right accounts first.",
        "Classification (overdue yes/no) + regression (days late) + ranking by expected value.",
        "IBM Watson 'Late Payment Histories' (Kaggle, 2,466 invoices); Kaggle accounts-receivable datasets; synthetic ledgers are easy to generate realistically.",
        "Excellent.",
        "Low-Medium",
        "43-51% of B2B credit sales overdue is a huge, boring, under-served problem. Very few open projects; strong B2B credibility.",
        "Small public datasets; the project must show it generalises beyond one ledger.",
    ),
    (
        "I-12",
        "Churn prediction with a voluntary / involuntary split",
        "T3",
        "B2B-8, B2C-7",
        "Both",
        "Two models: who will cancel (voluntary) and whose payment will fail (involuntary), each with its own intervention (save offer vs card-update prompt).",
        "Two binary classifiers; survival analysis for time-to-churn.",
        "IBM Telco churn (7,043 customers); KKBox churn (Kaggle, ~970k users with transaction logs including payment status, ideal for the involuntary side); bank churn sets.",
        "Excellent.",
        "Low",
        "Classic and fast, but the involuntary split (1.25% average, rarely modelled separately) is a genuine angle.",
        "Telco churn is the most over-used dataset in ML; lead with KKBox to stay credible.",
    ),
    (
        "I-13",
        "Payment-retry (dunning) optimiser",
        "T3",
        "B2C-7, B2B-8",
        "Both",
        "Choose when and how to retry a failed subscription payment to maximise recovery without annoying the customer.",
        "Contextual bandit / uplift modelling.",
        "KKBox transactions partially; mostly synthetic. Real dunning outcomes are not public.",
        "Fine.",
        "High",
        "Recurly's involuntary churn numbers show the money is real.",
        "Data essentially unavailable; offline policy evaluation without logs is unconvincing. Park unless a partner appears.",
    ),
    (
        "I-14",
        "Card-fraud detection with cost-sensitive thresholds",
        "T3",
        "B2C-8",
        "B2C",
        "Flag fraudulent transactions in real time with a threshold tuned to the actual cost of false positives versus missed fraud, plus drift monitoring.",
        "Highly imbalanced classification; cost-sensitive learning; drift detection.",
        "Kaggle Credit Card Fraud (284,807 transactions, 492 frauds); IEEE-CIS Fraud Detection (~590k); PaySim (6.3M synthetic mobile-money transactions).",
        "Excellent.",
        "Low-Medium",
        "USD 33.41B problem with excellent public data.",
        "The most crowded topic on this list. Only worth it with a distinctive angle (cost curves, drift, explanation).",
    ),
    (
        "I-15",
        "Predictive maintenance: remaining useful life",
        "T4",
        "B2B-9",
        "B2B",
        "Estimate remaining useful life of equipment from sensor streams and classify imminent failure so maintenance is scheduled before the line stops.",
        "Regression (RUL) + classification (failure within N cycles); sequence models optional.",
        "NASA C-MAPSS turbofan degradation (4 subsets); UCI AI4I 2020 (10,000 rows, 5 failure modes); Microsoft Azure PdM.",
        "Good: tabular models instant; a small LSTM/1D-CNN on C-MAPSS trains on CPU in minutes to an hour.",
        "Medium",
        "USD 1.4T a year at 11% of revenue is the largest B2B number found. Well-supported by public data and the installed stack.",
        "Sensor data is domain-specific; the demo must be honest that C-MAPSS is a simulation.",
    ),
    (
        "I-16",
        "Demand and revenue forecasting",
        "T4",
        "B2B-6",
        "Both",
        "Hierarchical forecasts (SKU, store, region) with prediction intervals, so planning decisions carry their uncertainty.",
        "Time-series forecasting with gradient boosting; hierarchical reconciliation.",
        "M5 Forecasting (Walmart, ~30k series); Rossmann store sales (1,115 stores); Kaggle Store Item Demand.",
        "Excellent: LightGBM is the state of the art for M5 and CPU-native.",
        "Medium",
        "Universal need; big, clean public data.",
        "Heavily studied; hard to stand out without a specific decision framing.",
    ),
    (
        "I-17",
        "Pipeline win-probability and forecast calibration",
        "T4",
        "B2B-6, B2B-1",
        "B2B",
        "Calibrated close probability per opportunity, aggregated to a revenue forecast with intervals; shows reps and managers where the forecast is soft.",
        "Probabilistic classification with calibration; Monte Carlo aggregation.",
        "Maven Analytics CRM opportunities; synthetic pipelines.",
        "Excellent.",
        "Medium",
        "Pairs naturally with I-03; together they form a 'pipeline health' product.",
        "Same data limits as I-03. Consider merging.",
    ),
    (
        "I-18",
        "Patient no-show prediction and overbooking policy",
        "T4",
        "B2C-9",
        "B2C",
        "Predict appointment no-shows and turn the probabilities into a policy: who gets a reminder call, and how much to overbook a clinic session.",
        "Binary classification + a simple decision/optimisation layer.",
        "Kaggle 'Medical Appointment No Shows' (110,527 appointments, Brazil, 2016).",
        "Excellent.",
        "Low",
        "23% no-show average and a USD 196 per-appointment cost make the decision layer easy to value. Predictors in the literature (lead time, prior history) are present in the data.",
        "The dataset is well-known; the policy layer is what makes this more than a notebook.",
    ),
    (
        "I-19",
        "Lead scoring and next-best-action",
        "T4",
        "B2B-5",
        "B2B",
        "Rank inbound leads by conversion probability and suggest the next action, so the 40% of time reps do have for selling goes to the right leads.",
        "Classification + ranking; simple action recommendation rules on top.",
        "Kaggle 'Lead Scoring' (X Education, 9,240 leads, 37 features).",
        "Excellent.",
        "Low",
        "Fast, tangible, and speaks directly to the 60%-non-selling-time finding.",
        "Common tutorial topic; needs the action layer to be interesting.",
    ),
    (
        "I-20",
        "Review mining for product-experience failure drivers",
        "T5",
        "B2C-3",
        "B2C",
        "Extract the specific product and service failures behind negative reviews and rank them by churn impact, since 52% of consumers leave over product/service experience.",
        "Aspect-based sentiment analysis + topic modelling; trend detection.",
        "Amazon Reviews 2023 (McAuley Lab, category subsets); Yelp Open Dataset.",
        "Good with small transformer models; TF-IDF/BERTopic baselines are instant.",
        "Medium",
        "Turns text into a prioritised fix list, which is what product teams actually want.",
        "Aspect extraction quality varies by category; evaluation needs hand-labelled samples.",
    ),
    (
        "I-21",
        "Personalisation with guardrails",
        "T5",
        "B2C-6",
        "B2C",
        "Implicit-feedback recommender that optimises relevance while enforcing diversity and 'not creepy' constraints (no sensitive inferences, explainable reasons for each suggestion).",
        "Matrix factorisation / two-tower recommender + constraint layer + explanation.",
        "MovieLens 25M; Retailrocket; Amazon Reviews.",
        "Good: implicit-ALS and small two-tower models train on CPU.",
        "Medium",
        "Speaks to both sides of the evidence: 76% frustrated without personalisation, 53% harmed by clumsy personalisation.",
        "Recommenders are crowded; the guardrail and explanation layer is the differentiator and must be evaluated, not just asserted.",
    ),
    (
        "I-22",
        "Explanation layer for customer-facing decisions",
        "T5",
        "All",
        "Both",
        "A reusable component that turns any model above into plain-language, per-decision explanations and counterfactuals ('your invoice was flagged because it is 2.3x your usual amount and 12 days past terms').",
        "SHAP / counterfactual explanation + templated natural-language rendering.",
        "Uses whichever dataset the host project uses.",
        "Excellent.",
        "Low-Medium",
        "95% of customers expect an explanation and only 37% of companies provide one. This is the requirement that makes any of the other ideas deployable.",
        "Not a standalone product; it is the layer that should ship with whichever project is chosen.",
    ),
]

# id, pain, data, cpu, effort(5=low), differentiation
SCORES = {
    "I-01": (4, 5, 5, 5, 2),
    "I-02": (4, 2, 5, 3, 4),
    "I-03": (5, 3, 5, 3, 5),
    "I-04": (4, 1, 4, 1, 5),
    "I-05": (4, 5, 4, 4, 2),
    "I-06": (4, 4, 3, 2, 3),
    "I-07": (4, 4, 4, 3, 3),
    "I-08": (3, 4, 5, 3, 4),
    "I-09": (5, 4, 5, 4, 4),
    "I-10": (4, 2, 5, 3, 4),
    "I-11": (5, 3, 5, 4, 5),
    "I-12": (4, 5, 5, 5, 2),
    "I-13": (3, 1, 4, 1, 5),
    "I-14": (4, 5, 5, 4, 1),
    "I-15": (5, 5, 4, 3, 3),
    "I-16": (4, 5, 5, 3, 2),
    "I-17": (4, 3, 5, 3, 4),
    "I-18": (4, 5, 5, 5, 2),
    "I-19": (4, 4, 5, 5, 2),
    "I-20": (4, 5, 4, 3, 3),
    "I-21": (4, 5, 4, 3, 3),
    "I-22": (4, 5, 5, 4, 3),
}


# --------------------------------------------------------------------------- build


def build() -> None:
    doc = Doc()
    d = doc.d

    # ---------------- title block
    doc.p("PROJECT SHIRONEKO", bold=True, size=11, color=GREY, after=2)
    doc.p("Brainstorming Session 01", bold=True, size=24, color=NAVY, after=2)
    doc.p("Industry Pain Points and Machine-Learning Project Ideas", size=15, color=NAVY, after=14)
    doc.kv_table(
        [
            ("Date", "18 September 2026"),
            (
                "Status",
                "Draft for discussion. No topic has been chosen; this document exists so that choice is made on evidence.",
            ),
            (
                "Prepared by",
                "Claude (research, synthesis and drafting), for review by the project owner.",
            ),
            (
                "Scope",
                "Cross-industry B2B and B2C pain points, verified against primary sources, followed by a divergent brainstorm of ML project ideas and a first-pass evaluation.",
            ),
            (
                "Decision required",
                "The project owner selects one idea (or a bundle) to take into a specification. Section 10 lists the open questions that decision depends on.",
            ),
        ]
    )

    doc.h2("Contents")
    doc.numbered(
        [
            "Purpose",
            "How to read this document",
            "Method: how the evidence was gathered",
            "Constraints that shape what we can build",
            "B2B pain points",
            "B2C pain points",
            "Cross-cutting themes",
            "Brainstorm: ML project ideas",
            "First-pass evaluation",
            "Shortlist and open questions",
            "Sources",
            "Appendix A: Research log",
        ]
    )

    doc.page_break()

    # ---------------- 1 purpose
    doc.h1("1. Purpose")
    doc.p(
        "Project Shironeko has a working Python 3.13 machine-learning environment and a project skeleton, but no topic. Rather than pick a topic because it is fashionable, this session starts from the other end: what do businesses and consumers demonstrably struggle with, and where would a prediction, a ranking or a classification change a decision?"
    )
    doc.p(
        "The document does three things. It records the pain points found, with the numbers and where each number came from. It records every project idea generated, including the weak ones, because a brainstorm that only keeps the good ideas is an argument, not a brainstorm. And it applies a first-pass score so the conversation about which idea to pursue can start from something concrete."
    )
    doc.callout(
        "Nothing here is a decision. The owner chooses the topic. The purpose of this document is to make that choice an informed one.",
        label="Note",
    )

    # ---------------- 2 how to read
    doc.h1("2. How to read this document")
    doc.p(
        "Every statistic carries a source tag such as [S8]. Section 11 lists all sources with links. Each source also carries a verification status:"
    )
    doc.table(
        ["Status", "Meaning"],
        [
            [
                "Verified",
                "The page was fetched directly and the figures were read from the organisation's own publication.",
            ],
            [
                "Own site",
                "The page blocked direct fetching, but the figures were read from the organisation's own domain via its search listing (typically a Gartner or PwC press release). The number is theirs; the full page text was not inspected.",
            ],
            [
                "Secondary",
                "The organisation's own page could not be read (script-rendered or image-only PDF); the figures are as reported by third-party coverage of the organisation's report. Treat as indicative and re-verify before quoting externally.",
            ],
        ],
        [3.0, 14.0],
    )
    doc.p(
        "Pain points are tagged B2B-n or B2C-n. Ideas are tagged I-nn and mapped to the pain points and themes they address. Market tags: B2B, B2C, or Both."
    )

    # ---------------- 3 method
    doc.h1("3. Method: how the evidence was gathered")
    doc.p(
        "The brief was to use the internet to find websites that state pain points clearly and accurately. The approach:"
    )
    doc.numbered(
        [
            "Search broadly for B2B and B2C pain-point research, then discard aggregator and listicle sites in favour of the organisations that actually ran the surveys: Gartner, Salesforce, Zendesk, PwC, McKinsey, Baymard Institute, NRF, Atradius, Recurly, Nilson Report, Siemens, and a peer-reviewed systematic review.",
            "Fetch each primary page and extract figures with their survey date and sample size where stated.",
            "Where a primary page blocked automated fetching, read the figures from that organisation's own domain via search listing rather than from a third party, and mark the status accordingly.",
            "Cross-check figures that appeared in several places. Where they disagreed, prefer the primary source and record the discrepancy in Appendix A.",
            "Widen from customer-experience surveys (which dominate search results) to operational pain points: payments, churn, downtime, returns, fraud, no-shows. These are less written about and better suited to ML.",
        ]
    )
    doc.p(
        "Twenty-one sources survived. Two examples of why going to the source mattered: aggregator sites report Baymard's cart-abandonment rate as 70.19% with 'extra costs' at 48%; Baymard's current page says 70.22% and 40%. Salesforce's 'time spent selling' figure is quoted as 28%, 30% or 40% depending on which edition a blog copied; the 7th edition (February 2026) says 40%.",
        italic=False,
    )

    # ---------------- 4 constraints
    doc.h1("4. Constraints that shape what we can build")
    doc.p(
        "The environment was set up before the topic, deliberately. These constraints are fixed for the first version and they filter the brainstorm:"
    )
    doc.table(
        ["Constraint", "Implication for idea selection"],
        [
            [
                "CPU only (Intel integrated graphics; 16 logical cores; PyTorch uses 10 threads)",
                "Classic ML and gradient boosting are unconstrained. Small transformers (DistilBERT, t5-small) are usable for inference and light fine-tuning. Training large neural networks or LLMs from scratch is out of scope.",
            ],
            [
                "Python 3.13, full stack installed (scikit-learn, LightGBM, XGBoost, CatBoost, PyTorch CPU, transformers, sentence-transformers)",
                "Any idea on this list is buildable with what is installed. No new tooling decisions are needed to start.",
            ],
            [
                "No proprietary data",
                "Ideas are scored partly on the availability of public datasets. An idea with no public data is a moonshot until a data partner exists.",
            ],
            [
                "Solo builder, Windows",
                "Prefer ideas that reach a demonstrable result in weeks, not months. Linux-only tooling (some GPU kernels, distributed training) is unavailable.",
            ],
            [
                "Recent library versions (pandas 3, NumPy 2.5, transformers 5)",
                "Online tutorials will often not run as written. Budget time for API differences.",
            ],
        ],
        [6.5, 10.5],
    )

    # ---------------- 5 B2B
    doc.h1("5. B2B pain points")
    doc.p(
        "Ten pain points, ordered roughly along the customer lifecycle: buying, selling, getting paid, keeping the customer, running operations, serving the customer."
    )
    for pid, name, evidence, src, angle in B2B_PAIN:
        doc.h3(f"{pid}  {name}")
        doc.rich([("Evidence. ", {"bold": True}), (evidence + f"  [{src}]", {})])
        doc.rich([("ML angle. ", {"bold": True}), (angle, {})])

    # ---------------- 6 B2C
    doc.h1("6. B2C pain points")
    doc.p(
        "Nine pain points, from the shopping cart through service, retention and two vertical examples (payments, healthcare) chosen because they are classic, well-documented ML problems with public data."
    )
    for pid, name, evidence, src, angle in B2C_PAIN:
        doc.h3(f"{pid}  {name}")
        doc.rich([("Evidence. ", {"bold": True}), (evidence + f"  [{src}]", {})])
        doc.rich([("ML angle. ", {"bold": True}), (angle, {})])

    # ---------------- 7 themes
    doc.h1("7. Cross-cutting themes")
    doc.p(
        "Read together, the nineteen pain points collapse into five themes. The brainstorm in Section 8 is organised by these."
    )
    doc.table(
        ["Theme", "Name", "Pain points", "What ties them together"],
        [[t, n, pp, why] for t, n, pp, why in THEMES],
        [1.4, 4.0, 3.2, 8.4],
        bold_first_col=True,
    )
    doc.callout(
        "Theme T5 is different in kind. It is not a project; it is a requirement that applies to every project. The evidence (95% expect explanations, only 37% of companies give them) says an unexplained model is an undeployable one.",
        label="Observation",
    )

    # ---------------- 8 ideas
    doc.h1("8. Brainstorm: ML project ideas")
    doc.p(
        "Twenty-two ideas. All are recorded, including the ones that are unlikely to be chosen, so that the reasoning is visible. Each idea states what it does, the ML task, public data available, how well it fits the CPU-only setup, build effort, why it is interesting, and its main risk."
    )

    doc.h2("8.1 Overview")
    doc.table(
        ["ID", "Idea", "Theme", "Pain points", "Market", "Effort"],
        [[i[0], i[1], i[2], i[3], i[4], i[9]] for i in IDEAS],
        [1.3, 7.2, 1.5, 3.0, 1.6, 2.4],
        font_pt=8.5,
        bold_first_col=True,
    )

    theme_titles = {t: n for t, n, _, _ in THEMES}
    current_theme = None
    section_no = 2
    for idea in IDEAS:
        iid, name, theme, pains, market, what, task, data, cpu, effort, why, risk = idea
        if theme != current_theme:
            current_theme = theme
            doc.h2(f"8.{section_no} {theme}: {theme_titles[theme]}")
            section_no += 1
        doc.h3(f"{iid}  {name}")
        doc.kv_table(
            [
                ("Addresses", f"{pains}  ({market})"),
                ("What it does", what),
                ("ML task", task),
                ("Public data", data),
                ("CPU-only fit", cpu),
                ("Build effort", effort),
                ("Why it is interesting", why),
                ("Main risk", risk),
            ]
        )

    # ---------------- 9 evaluation
    doc.h1("9. First-pass evaluation")
    doc.p(
        "Each idea is scored 1 to 5 on five criteria. Scores are judgement, not measurement; their purpose is to make the trade-offs explicit and arguable."
    )
    doc.bullets(
        [
            (
                "Pain severity. ",
                "How large and well-evidenced the problem is (money at stake, strength of the source).",
            ),
            (
                "Data availability. ",
                "Whether credible public datasets exist to build and evaluate on without a partner.",
            ),
            ("CPU-only fit. ", "How comfortably the approach runs on the current machine."),
            ("Effort. ", "Inverted: 5 means low effort to a working result, 1 means months."),
            (
                "Differentiation. ",
                "How uncrowded the topic is; 1 means every tutorial covers it, 5 means little open work exists.",
            ),
        ]
    )
    rows = []
    for idea in IDEAS:
        iid, name = idea[0], idea[1]
        s = SCORES[iid]
        rows.append([iid, name, *s, sum(s)])
    rows.sort(key=lambda r: -r[-1])
    doc.table(
        ["ID", "Idea", "Pain", "Data", "CPU", "Effort", "Diff.", "Total /25"],
        rows,
        [1.3, 7.1, 1.3, 1.3, 1.3, 1.5, 1.3, 1.9],
        font_pt=8.5,
        bold_first_col=True,
    )

    # ---------------- 10 shortlist
    doc.h1("10. Shortlist and open questions")
    doc.h2("10.1 Shortlist")
    doc.p(
        "Six ideas score 21 or above and, between them, cover both markets and four of the five themes. They are listed in score order, not preference order."
    )
    doc.table(
        ["Idea", "Score", "Why it stands out", "What would make it the pick"],
        [
            [
                "I-09 Return-risk scoring",
                "22",
                "Largest B2C number found (USD 849.9B); public data; under-explored.",
                "Interest in retail/e-commerce; wanting a problem with an obvious dollar value.",
            ],
            [
                "I-11 Invoice overdue predictor",
                "22",
                "Under-served, unglamorous, universal B2B problem (43-51% overdue).",
                "Wanting B2B credibility and a problem few portfolios cover.",
            ],
            [
                "I-03 Deal-stall early warning",
                "21",
                "Targets where Gartner says pipeline actually dies; almost no open work.",
                "Interest in sales/CRM; tolerance for a synthetic engagement layer.",
            ],
            [
                "I-01 Abandonment predictor",
                "21",
                "Fastest path to a working demo; clear revenue link.",
                "Wanting a quick first win, then extending with I-02 or I-09.",
            ],
            [
                "I-12 Churn (voluntary / involuntary)",
                "21",
                "Classic, with a genuine twist in the involuntary split; KKBox data is rich.",
                "Wanting a subscription-business framing that applies to both markets.",
            ],
            [
                "I-18 No-show prediction + policy",
                "21",
                "Clean data, clear cost per error, decision layer adds real novelty.",
                "Interest in healthcare; wanting a project that ends in a policy, not just a score.",
            ],
        ],
        [4.2, 1.3, 5.8, 5.7],
        font_pt=8.5,
        bold_first_col=True,
    )
    doc.p(
        "I-22 (the explanation layer) scores 21 as well but is recommended as a component of whichever project is chosen rather than as the project."
    )
    doc.h2("10.2 Bundles worth considering")
    doc.p("Several ideas share data and would compound into something bigger than a single model:")
    doc.bullets(
        [
            (
                "Retail order lifecycle (B2C): ",
                "I-01 abandonment, then I-09 return risk, then I-10 return fraud, then I-14 payment fraud. One order dataset, four decisions along its life.",
            ),
            (
                "B2B revenue leak (B2B): ",
                "I-19 lead scoring, I-03 deal stall, I-17 forecast calibration, I-11 invoice overdue, I-12 churn. Follows the money from lead to renewal.",
            ),
            (
                "Service context (Both): ",
                "I-05 triage, I-07 retrieval, I-06 handoff summaries, I-08 identity resolution. Attacks the 'repeat yourself' problem from four sides.",
            ),
        ]
    )
    doc.h2("10.3 Open questions for the owner")
    doc.p("The score table cannot answer these; they change which idea is right.")
    doc.numbered(
        [
            "B2B, B2C, or a bundle that spans both? The shortlist has three of each.",
            "Is there a domain you know from the inside, or where you could obtain real data? Private data outranks every public dataset on this list.",
            "What is the project for: a portfolio piece, a product, or learning a specific technique? A portfolio favours differentiation; learning favours the classic problems.",
            "How much appetite for the NLP and deep-learning side, given CPU-only training? Themes T2 and T5 lean on it; T3 and T4 do not need it.",
            "Time horizon: weeks or months? Effort scores assume a solo builder.",
            "Have you personally felt any of the nineteen pain points? A problem you have lived is easier to build for and easier to explain.",
        ]
    )
    doc.callout(
        "Suggested next step: answer the six questions above, pick one idea or bundle, and take it into a one-page specification (problem, decision the model changes, dataset, success metric, first milestone).",
        label="Next",
    )

    # ---------------- 11 sources
    doc.h1("11. Sources")
    doc.p("All figures in Sections 5 and 6 trace to these. Links are live as of 18 September 2026.")
    t = d.add_table(rows=1, cols=4)
    t.style = "Table Grid"
    t.autofit = False
    hdr = t.rows[0].cells
    for i, h in enumerate(["ID", "Organisation and title", "Date", "Status"]):
        hdr[i].text = ""
        r = hdr[i].paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_fill(hdr[i], HEADER_FILL)
    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    tr_pr.append(th)
    for idx, (sid, org, title, url, date, status) in enumerate(SOURCES):
        cells = t.add_row().cells
        for c in cells:
            c.text = ""
            c.paragraphs[0].paragraph_format.space_after = Pt(0)
        r = cells[0].paragraphs[0].add_run(sid)
        r.bold = True
        r.font.size = Pt(8.5)
        p1 = cells[1].paragraphs[0]
        r1 = p1.add_run(org + ". ")
        r1.bold = True
        r1.font.size = Pt(8.5)
        r2 = p1.add_run(title + " ")
        r2.font.size = Pt(8.5)
        p2 = cells[1].add_paragraph()
        p2.paragraph_format.space_after = Pt(0)
        add_hyperlink(p2, url, url)
        r3 = cells[2].paragraphs[0].add_run(date)
        r3.font.size = Pt(8.5)
        r4 = cells[3].paragraphs[0].add_run(status)
        r4.font.size = Pt(8.5)
        if idx % 2 == 1:
            for c in cells:
                set_cell_fill(c, ZEBRA_FILL)
    for row in t.rows:
        for i, w in enumerate([1.1, 11.4, 2.6, 1.9]):
            row.cells[i].width = Cm(w)
    d.add_paragraph()

    # ---------------- appendix
    doc.h1("Appendix A: Research log")
    doc.h2("A.1 Pages that could not be read directly")
    doc.bullets(
        [
            "Gartner: the B2B buying-journey insights page and all newsroom press releases return HTTP 403 to automated fetching. Figures were taken from Gartner's own newsroom listings (titles and summaries), which state the headline numbers. Status: Own site.",
            "PwC: both the 2018 'Experience is everything' PDF and the 2025 Customer Experience Survey page return 403. Figures were taken from pwc.com search listings. Status: Own site.",
            "McKinsey: the personalisation article timed out on two attempts. Figures were taken from mckinsey.com listings, including a 2023 McKinsey explainer that re-cites the 2021 research. Status: Own site.",
            "Siemens/Senseye: the 2024 blog post is script-rendered and returned only a header; the 2022 PDF is image-based and not text-extractable. Figures are as reported in coverage of the 2024 report. Status: Secondary. Re-verify before quoting externally.",
            "Wiley (Health Science Reports): returned 403. The no-show figures were re-attributed to their actual origin, Dantas et al. 2018 in Health Policy, confirmed via the publisher's listing. Status: Own site.",
        ]
    )
    doc.h2("A.2 Discrepancies found and how they were resolved")
    doc.table(
        ["Figure", "Aggregators say", "Primary source says", "Used"],
        [
            [
                "Average cart abandonment (Baymard)",
                "70.19%",
                "70.22% (50 studies, updated 22 Sep 2025)",
                "70.22%",
            ],
            ["Abandonment due to extra costs (Baymard)", "48%", "40%", "40%"],
            [
                "Sales time spent selling (Salesforce)",
                "28% / 30% / 40%",
                "40% in the 7th edition (Feb 2026); earlier editions were lower",
                "40%, with the edition named",
            ],
            [
                "Customers who repeat information (Salesforce)",
                "66%",
                "56% in the newer State of the Connected Customer; 66% in an earlier State of Service",
                "56%, with 66% noted as earlier",
            ],
            [
                "No-show systematic review",
                "Attributed to a 2024 Wiley review",
                "Dantas et al., Health Policy 2018 (105 studies, ~23%)",
                "Dantas et al. 2018",
            ],
            [
                "Manufacturing downtime (Siemens)",
                "USD 1.5T (2022 edition)",
                "USD 1.4T, 11% of revenue (2024 edition, as reported)",
                "2024 figures, marked Secondary",
            ],
        ],
        [4.6, 3.2, 5.6, 3.6],
        font_pt=8.5,
    )
    doc.h2("A.3 What was deliberately left out")
    doc.bullets(
        [
            "Vendor-published 'statistics roundups' that do not name a survey, sample or date.",
            "Figures older than 2021 unless they are the canonical source for a widely cited number (PwC 2018 was dropped for this reason once the 2025 survey was found; the VA 2008 no-show cost is kept because the literature still uses it, and it is marked as such).",
            "Industry verticals without a public dataset to build on (e.g. insurance claims leakage, telecom network faults). They are real pain points but would not survive the data-availability filter.",
        ]
    )

    doc.save(OUT)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    build()
