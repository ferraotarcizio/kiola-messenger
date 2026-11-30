"""Build the benchmark documents.

Run from `backend/`:   python -m tests.rag_eval.corpus.build_corpus

Two steps:

1. `derive`: cut the downloaded public sources (`raw/`, see `fetch_sources.py`) into the markup
   files of `src/`. The markup files of the synthetic documents are written by hand.
2. `render`: turn every `src/*.txt` into `pdf/<id>.pdf` with ReportLab. The output is
   deterministic (`invariant=1`), so a rebuild gives the same bytes.

The markup (one line per element):

    #! Title of the document          the document title (once, first line)
    # Chapter / # Article 5. Title   level 1 heading (listed in the table of contents)
    ## Section                        level 2 heading (listed in the table of contents)
    ### Sub-section                   level 3 heading (not listed)
    @toc                              a table of contents here
    @table ruled | @table plain       the table that follows, with a grid or without one
    | cell | cell |                   a table row (the first row is the header)
    - item                            a list item
    plain line                        a paragraph
    % comment                         ignored

This is fixture-building code. The retrieval code never imports it.
"""

import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).parent
RAW = HERE / "raw"
SRC = HERE / "src"
PDF = HERE / "pdf"
TRUTH = HERE / "truth"


# --------------------------------------------------------------------------- the documents
@dataclass(frozen=True)
class DocSpec:
    id: str
    language: str
    domain: str
    header: str
    footer: str
    toc_title: str | None = None  # None: no table of contents
    columns: int = 1
    author: str = "Kiola benchmark"


DOCUMENTS: tuple[DocSpec, ...] = (
    DocSpec("gdpr_en", "en", "legal", "Regulation (EU) 2016/679, selected articles", "GDPR excerpt", "Contents"),
    DocSpec("gdpr_pt", "pt", "legal", "Regulamento (UE) 2016/679, artigos selecionados", "Excerto do RGPD", "Índice"),
    DocSpec("hypertension_en", "en", "medical", "Hypertension", "Source: Wikipedia, CC BY-SA 4.0"),
    DocSpec("hypertension_pt", "pt", "medical", "Hipertensão arterial", "Fonte: Wikipédia, CC BY-SA 4.0"),
    DocSpec("hypertension_es", "es", "medical", "Hipertensión arterial", "Fuente: Wikipedia, CC BY-SA 4.0"),
    DocSpec("manual_en", "en", "technical", "AquaSol SP-4000 manual", "Synthetic test document", "Table of Contents"),
    DocSpec("manual_pt", "pt", "technical", "Manual AquaSol SP-4000", "Documento sintético de teste", "Índice"),
    DocSpec("report_en", "en", "financial", "Northwind Rural Credit Cooperative, Annual Report 2023", "Synthetic test document", "Table of Contents"),
    DocSpec("study_en", "en", "scientific", "Intermittent irrigation and maize yield", "Synthetic test document", None, columns=2),
    DocSpec("regulation_pt", "pt", "administrative", "Regulamento de Atendimento ao Cidadão", "Documento sintético de teste", "Índice"),
)  # fmt: skip

# Public sources: how the markup is derived from `raw/`.
GDPR_ARTICLES = ("4", "5", "6", "7", "12", "15", "17", "33", "83")
WIKIPEDIA_SKIP = {
    "hypertension_en": {"See also", "References", "Further reading"},
    "hypertension_pt": {"Notas", "Referências", "Ligações externas"},
    "hypertension_es": {"Véase también", "Referencias", "Enlaces externos"},
}


# --------------------------------------------------------------------------- derive: GDPR
class _ArticleParser(HTMLParser):
    """Collect the articles of the Official Journal XHTML as markup lines."""

    def __init__(self, wanted: set[str]) -> None:
        super().__init__(convert_charrefs=True)
        self.wanted = wanted
        self.lines: dict[str, list[str]] = {}
        self._article: str | None = None
        self._depth = 0
        self._paragraph_class = ""
        self._buffer: list[str] = []
        self._table_depth = 0
        self._row: list[str] = []
        self._number = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "div":
            identifier = attributes.get("id") or ""
            if self._article is None:
                match = re.fullmatch(r"art_(\d+)", identifier)
                if match and match.group(1) in self.wanted:
                    self._article = match.group(1)
                    self._depth = 1
                    self.lines[self._article] = []
            else:
                self._depth += 1
        elif self._article is not None:
            if tag == "table":
                self._table_depth += 1
            elif tag == "tr":
                self._row = []
            elif tag == "p":
                self._paragraph_class = attributes.get("class") or ""
                self._buffer = []

    def handle_endtag(self, tag: str) -> None:
        if self._article is None:
            return
        if tag == "div":
            self._depth -= 1
            if self._depth == 0:
                self._article = None
        elif tag == "p":
            text = re.sub(r"\s+", " ", "".join(self._buffer)).strip()
            if text:
                if self._table_depth:
                    self._row.append(text)
                elif self._paragraph_class == "oj-ti-art":
                    self._number = text
                elif self._paragraph_class == "oj-sti-art":
                    self.lines[self._article].append(f"# {self._number}. {text}")
                else:
                    self.lines[self._article].append(text)
            self._buffer = []
        elif tag == "tr" and self._row:
            self.lines[self._article].append("- " + " ".join(self._row))
            self._row = []
        elif tag == "table":
            self._table_depth = max(0, self._table_depth - 1)

    def handle_data(self, data: str) -> None:
        if self._article is not None:
            self._buffer.append(data)


def derive_gdpr(language: str, title: str) -> None:
    parser = _ArticleParser(set(GDPR_ARTICLES))
    parser.feed((RAW / f"gdpr_{language}.html").read_text(encoding="utf-8"))
    out = [
        f"#! {title}",
        f"% Source: Regulation (EU) 2016/679 on EUR-Lex, language {language.upper()}.",
        "@toc",
        "",
    ]
    for number in GDPR_ARTICLES:
        for line in parser.lines[number]:
            out.append(line)
            out.append("")
    (SRC / f"gdpr_{language}.txt").write_text("\n".join(out), encoding="utf-8")


# --------------------------------------------------------------------------- derive: Wikipedia
def derive_wikipedia(doc_id: str, title: str) -> None:
    text = (RAW / f"{doc_id}.txt").read_text(encoding="utf-8")
    revision = (RAW / f"{doc_id}.rev").read_text(encoding="utf-8").split()[-1]
    out = [f"#! {title}", f"% Source: Wikipedia, revision {revision}.", ""]
    skipping = False
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        heading = re.fullmatch(r"(=+)\s*(.+?)\s*\1", stripped)
        if heading:
            level, name = len(heading.group(1)), heading.group(2)
            if level == 2:
                skipping = name in WIKIPEDIA_SKIP[doc_id]
            if not skipping:
                out.append("")
                out.append("#" * (level - 1) + " " + name)
                out.append("")
        elif not skipping:
            out.append(stripped)
            out.append("")
    (SRC / f"{doc_id}.txt").write_text("\n".join(out), encoding="utf-8")


def derive() -> None:
    SRC.mkdir(exist_ok=True)
    derive_gdpr(
        "en", "Regulation (EU) 2016/679 (General Data Protection Regulation): selected articles"
    )
    derive_gdpr(
        "pt",
        "Regulamento (UE) 2016/679 (Regulamento Geral sobre a Proteção de Dados): artigos selecionados",
    )
    derive_wikipedia("hypertension_en", "Hypertension")
    derive_wikipedia("hypertension_pt", "Hipertensão arterial")
    derive_wikipedia("hypertension_es", "Hipertensión arterial")


# --------------------------------------------------------------------------- parse the markup
@dataclass
class Element:
    kind: str  # title, h1, h2, h3, p, li, table
    text: str = ""
    rows: list[list[str]] = field(default_factory=list)
    style: str = "ruled"


def parse(markup: str) -> list[Element]:
    elements: list[Element] = []
    table_style = "ruled"
    for line in markup.splitlines():
        line = line.rstrip()
        if not line.strip() or line.startswith("%"):
            continue
        if line.startswith("#!"):
            elements.append(Element("title", line[2:].strip()))
        elif line.startswith("###"):
            elements.append(Element("h3", line[3:].strip()))
        elif line.startswith("##"):
            elements.append(Element("h2", line[2:].strip()))
        elif line.startswith("#"):
            elements.append(Element("h1", line[1:].strip()))
        elif line.startswith("@toc"):
            elements.append(Element("toc"))
        elif line.startswith("@table"):
            table_style = line.split()[1] if len(line.split()) > 1 else "ruled"
        elif line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if elements and elements[-1].kind == "table":
                elements[-1].rows.append(cells)
            else:
                elements.append(Element("table", rows=[cells], style=table_style))
        elif line.startswith("- "):
            elements.append(Element("li", line[2:].strip()))
        else:
            elements.append(Element("p", line.strip()))
    return elements


# --------------------------------------------------------------------------- render
_REPLACEMENTS = {
    "\u2212": "-", "\u2264": "<=", "\u2265": ">=", "\u2032": "'", "\u2033": '"', "\u00a0": " ",
    "\u2009": " ", "\u202f": " ", "\u200b": "", "\u2192": "->", "\u2248": "~", "\u03b2": "beta",
    "\u03b1": "alpha", "\u2011": "-", "\u2010": "-", "\u2022": "-", "\u25cf": "-", "\u2006": " ",
}  # fmt: skip


def _winansi(text: str) -> str:
    """The standard PDF fonts hold the Windows-1252 characters only."""
    for char, replacement in _REPLACEMENTS.items():
        text = text.replace(char, replacement)
    return text.encode("cp1252", errors="replace").decode("cp1252")


def render(spec: DocSpec) -> Path:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        BaseDocTemplate,
        Frame,
        PageBreak,
        PageTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.platypus.tableofcontents import TableOfContents

    elements = parse((SRC / f"{spec.id}.txt").read_text(encoding="utf-8"))
    width, height = A4
    margin = 2.2 * cm
    two = spec.columns == 2
    body_size = 9 if two else 10

    def style(name: str, **kw) -> ParagraphStyle:
        return ParagraphStyle(name, fontName=kw.pop("font", "Helvetica"), alignment=TA_LEFT, **kw)

    styles = {
        "title": style("Title", font="Helvetica-Bold", fontSize=18, leading=22, spaceAfter=14),
        "H1": style("H1", font="Helvetica-Bold", fontSize=14, leading=18, spaceBefore=14, spaceAfter=6),
        "H2": style("H2", font="Helvetica-Bold", fontSize=11.5, leading=15, spaceBefore=10, spaceAfter=4),
        "H3": style("H3", font="Helvetica-Bold", fontSize=10.5, leading=13, spaceBefore=6, spaceAfter=3),
        "p": style("Body", fontSize=body_size, leading=body_size + 3.5, spaceAfter=5),
        "li": style("Item", fontSize=body_size, leading=body_size + 3.5, leftIndent=14, bulletIndent=3, spaceAfter=2),
        "cell": style("Cell", fontSize=body_size - 1, leading=body_size + 1),
        "cellb": style("CellBold", font="Helvetica-Bold", fontSize=body_size - 1, leading=body_size + 1),
    }  # fmt: skip

    class Template(BaseDocTemplate):
        def afterFlowable(self, flowable) -> None:  # noqa: N802 (ReportLab hook)
            if isinstance(flowable, Paragraph):
                level = {"H1": 0, "H2": 1}.get(flowable.style.name)
                if level is not None:
                    self.notify("TOCEntry", (level, flowable.getPlainText(), self.page))

    def decorate(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(margin, height - 1.3 * cm, _winansi(spec.header))
        canvas.line(margin, height - 1.5 * cm, width - margin, height - 1.5 * cm)
        canvas.line(margin, 1.5 * cm, width - margin, 1.5 * cm)
        canvas.drawString(margin, 1.0 * cm, _winansi(spec.footer))
        canvas.drawRightString(
            width - margin,
            1.0 * cm,
            f"Page {doc.page}" if spec.language == "en" else f"Página {doc.page}",
        )
        canvas.restoreState()

    PDF.mkdir(exist_ok=True)
    out = PDF / f"{spec.id}.pdf"
    doc = Template(
        str(out),
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=2.2 * cm,
        bottomMargin=2.2 * cm,
        title=_winansi(spec.header),
        author=spec.author,
        invariant=1,
    )
    frame_width = (width - 2 * margin - (0.8 * cm if two else 0)) / (2 if two else 1)
    frame_height = height - 4.4 * cm
    frames = [
        Frame(
            margin + i * (frame_width + 0.8 * cm), 2.2 * cm, frame_width, frame_height, id=f"f{i}"
        )
        for i in range(2 if two else 1)
    ]
    doc.addPageTemplates([PageTemplate(id="main", frames=frames, onPage=decorate)])

    story: list = []
    for element in elements:
        text = escape(_winansi(element.text))
        if element.kind == "title":
            story.append(Paragraph(text, styles["title"]))
        elif element.kind == "toc":
            story.append(Paragraph(escape(_winansi(spec.toc_title or "Contents")), styles["H3"]))
            toc = TableOfContents()
            toc.dotsMinLevel = 0
            toc.levelStyles = [
                ParagraphStyle(
                    "TOC1", fontName="Helvetica-Bold", fontSize=10, leading=14, leftIndent=0
                ),
                ParagraphStyle(
                    "TOC2", fontName="Helvetica", fontSize=9.5, leading=13, leftIndent=14
                ),
            ]
            story.append(toc)
            story.append(PageBreak())
        elif element.kind in ("h1", "h2", "h3"):
            story.append(Paragraph(text, styles[element.kind.upper()]))
        elif element.kind == "li":
            story.append(Paragraph(text, styles["li"], bulletText="\u2022"))
        elif element.kind == "table":
            data = [
                [
                    Paragraph(escape(_winansi(cell)), styles["cellb" if r == 0 else "cell"])
                    for cell in row
                ]
                for r, row in enumerate(element.rows)
            ]
            table = Table(data, repeatRows=1, hAlign="LEFT")
            commands = [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
            if element.style == "ruled":
                commands += [
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ]
            table.setStyle(TableStyle(commands))
            story.append(table)
            story.append(Spacer(1, 8))
        else:
            story.append(Paragraph(text, styles["p"]))
    doc.multiBuild(story)
    return out


def structure_truth(spec: DocSpec, pages: int) -> dict:
    """What the document contains, known from the markup. Used to measure structure detectors."""
    elements = parse((SRC / f"{spec.id}.txt").read_text(encoding="utf-8"))
    headings = [
        {"level": int(e.kind[1]), "text": e.text} for e in elements if e.kind in ("h1", "h2", "h3")
    ]
    last_heading = headings[-1]["text"] if headings else ""
    return {
        "id": spec.id,
        "language": spec.language,
        "domain": spec.domain,
        "pages": pages,
        "columns": spec.columns,
        "header": spec.header,
        "footer": spec.footer,
        "has_toc": any(e.kind == "toc" for e in elements),
        "toc_entries": [h["text"] for h in headings if h["level"] in (1, 2)]
        if any(e.kind == "toc" for e in elements)
        else [],
        "headings": headings,
        "list_items": sum(1 for e in elements if e.kind == "li"),
        "tables": [
            {"style": e.style, "header": e.rows[0], "rows": e.rows[1:]}
            for e in elements
            if e.kind == "table"
        ],
        "has_reference_list": last_heading.lower() in ("references", "referências", "referencias"),
        "reference_entries": sum(
            1 for e in elements if e.kind == "p" and re.match(r"\[\d+\]", e.text)
        ),
    }


def main(argv: list[str]) -> None:
    from pypdf import PdfReader

    TRUTH.mkdir(exist_ok=True)
    if "--no-derive" not in argv and RAW.exists():
        derive()
    for spec in DOCUMENTS:
        if not (SRC / f"{spec.id}.txt").exists():
            print(f"missing {spec.id}.txt", file=sys.stderr)
            continue
        path = render(spec)
        pages = len(PdfReader(path).pages)
        (TRUTH / f"{spec.id}.json").write_text(
            json.dumps(structure_truth(spec, pages), ensure_ascii=False, indent=1), encoding="utf-8"
        )
        print(f"{spec.id}: {pages} pages, {path.stat().st_size} bytes")


if __name__ == "__main__":
    main(sys.argv[1:])
