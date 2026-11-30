"""Structure detectors, roles and chunk structure (design properties 20, 22 and 23).

No database and no model. The detectors read the shape of the text, never a word.
"""

from app.modules.rag_infra import service, structure
from app.modules.rag_infra.chunking import CHUNK_SIZE, chunk_blocks
from app.modules.rag_infra.enums import ChunkRole
from app.modules.rag_infra.extraction import Block
from tests.rag_factory import axis, make_chunk, make_document, make_tenant


# --------------------------------------------------------------------------- table of contents
def test_a_toc_entry_has_a_title_and_ends_with_a_page_number():
    assert structure.toc_entry("Installation . . . . . . . . . . 7") == ("Installation", 7)
    assert structure.toc_entry("2.1 Components 4") == ("2.1 Components", 4)


def test_a_line_that_is_not_an_entry_is_left_alone():
    assert structure.toc_entry("Rated power 1,200 W") is None
    assert structure.toc_entry("42") is None
    assert structure.toc_entry("Section 2") is None
    assert structure.toc_entry("A sentence with no number at the end.") is None


def test_a_run_of_entries_with_rising_pages_is_a_table_of_contents():
    lines = (
        ["Contents"] + [f"Chapter number {i} . . . . . {i * 3}" for i in range(1, 8)] + ["Text."]
    )
    flags = structure.toc_flags(lines, min_lines=5)
    assert flags == [False] + [True] * 7 + [False]


def test_a_short_run_or_a_run_of_unordered_numbers_is_text():
    short = [f"Chapter number {i} . . . . . {i}" for i in range(1, 4)]
    assert not any(structure.toc_flags(short, min_lines=5))
    unordered = [f"Some long title {i} . . . . . {n}" for i, n in enumerate([9, 2, 8, 1, 7, 3, 6])]
    assert not any(structure.toc_flags(unordered, min_lines=5))


def test_an_entry_split_over_two_lines_stays_in_the_run():
    lines = [
        "First chapter . . . . . 1",
        "Second chapter . . . . . 2",
        "A very long title that does not fit",
        "on one line . . . . . 3",
        "Fourth chapter . . . . . 4",
        "Fifth chapter . . . . . 5",
    ]
    assert all(structure.toc_flags(lines, min_lines=5))


# --------------------------------------------------------------------------- references
def _para(text: str, role: str = "main", kind: str = "paragraph") -> Block:
    return Block(kind, text, 1, 0, role)


def test_a_run_of_citations_is_a_list_of_references():
    blocks = [_para("Plain text without any citation.")]
    blocks += [
        _para(f"[{i}] Author, A. (20{10 + i}). A title. Journal 3, 1-9.") for i in range(1, 6)
    ]
    structure.mark_references(blocks, density=0.4)
    assert [b.role for b in blocks] == ["main"] + ["references"] * 5


def test_one_citation_inside_the_text_is_not_a_list_of_references():
    blocks = [_para(f"Paragraph {i} of plain text.") for i in range(5)]
    blocks[2] = _para("As shown by Lopez (2019), the effect is small.")
    structure.mark_references(blocks, density=0.4)
    assert all(b.role == "main" for b in blocks)


def test_a_heading_inside_a_list_of_references_is_not_marked():
    blocks = [_para(f"[{i}] Author (2020). Title.") for i in range(1, 5)]
    blocks.insert(2, Block("heading", "More (2020)", 1, 2))
    structure.mark_references(blocks, density=0.4)
    assert blocks[2].role == "main"


# --------------------------------------------------------------------------- section paths
def test_the_section_path_lists_the_headings_above_a_block():
    blocks = [
        Block("paragraph", "Before.", 1),
        Block("heading", "A", 1, 1),
        Block("heading", "A1", 1, 2),
        Block("paragraph", "Text.", 1),
        Block("heading", "B", 1, 1),
        Block("paragraph", "More.", 1),
    ]
    assert structure.section_paths(blocks) == ["", "A", "A > A1", "A > A1", "B", "B"]


# --------------------------------------------------------------------------- roles in the search
def test_property_21_a_role_is_a_label_and_never_a_filter(db_session, monkeypatch):
    """A chunk of a table of contents or of a reference list is found and says what it is."""
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "0.50")
    monkeypatch.setenv("RAG_MIN_LEXICAL_COVERAGE", "0.60")
    tenant = make_tenant(db_session)
    document = make_document(db_session, tenant)
    texts = [
        ("Warranty terms . . . . . 12 Spare parts . . . . . 14", ChunkRole.TOC),
        ("Okafor, N. (2018). Water stress at flowering. Field Crops 4, 1-9.", ChunkRole.REFERENCES),
        ("The pump needs a new filter every twelve months.", ChunkRole.MAIN),
    ]
    for index, (text, role) in enumerate(texts):
        chunk = make_chunk(db_session, document, index, text, axis(index + 1))
        chunk.role = role
        chunk.section_path = "Part"
        chunk.page_start = chunk.page_end = index + 1
    db_session.commit()

    def ask(question):
        return service.search_response(
            db_session, tenant.institution.id, tenant.group.id, question, axis(0), 5
        )

    toc = ask("warranty terms spare parts")
    assert [(r["role"], r["section"], r["page_start"]) for r in toc] == [("toc", "Part", 1)]
    refs = ask("Okafor water stress")
    assert [r["role"] for r in refs] == ["references"]
    assert [r["role"] for r in ask("new filter twelve months")] == ["main"]


# --------------------------------------------------------------------------- chunks and structure
def _words(n: int, tag: str = "w") -> str:
    return " ".join(f"{tag}{i}" for i in range(n)) + "."


def test_a_heading_stays_with_the_text_after_it_in_the_same_chunk():
    blocks = [
        Block("paragraph", _words(110, "a"), 1),
        Block("heading", "Heading of the next part", 1, 2),
        Block("paragraph", _words(40, "b"), 1),
    ]
    chunks = chunk_blocks(blocks)
    holder = next(c for c in chunks if "Heading of the next part" in c.content)
    assert "b0" in holder.content
    assert not any(c.content.rstrip().endswith("Heading of the next part") for c in chunks)


def test_a_table_is_cut_between_rows_and_every_part_repeats_the_header():
    rows = [f"Row {i} | value {i} | " + "detail " * 6 for i in range(40)]
    table = "Name | Value | Detail\n" + "\n".join(rows)
    chunks = chunk_blocks([Block("table", table, 1)])
    assert len(chunks) > 1
    for chunk in chunks:
        assert chunk.content.startswith("Name | Value | Detail")
        assert len(chunk.content) <= CHUNK_SIZE
    body = "\n".join(c.content for c in chunks)
    assert all(row.strip() in body for row in rows)


def test_a_chunk_never_mixes_roles_and_keeps_its_place():
    blocks = [
        Block("heading", "Part one", 1, 1),
        Block("paragraph", "Short text of the first part.", 1),
        Block("paragraph", "Chapter one . . . . 1", 2, 0, "toc"),
        Block("paragraph", "[1] Author (2020). Title.", 3, 0, "references"),
    ]
    chunks = chunk_blocks(blocks)
    assert [c.role for c in chunks] == ["main", "toc", "references"]
    assert chunks[0].section_path == "Part one"
    assert chunks[1].page_start == chunks[1].page_end == 2


def test_a_chunk_spans_the_pages_of_its_blocks():
    blocks = [Block("paragraph", "First part.", 4), Block("paragraph", "Second part.", 5)]
    chunk = chunk_blocks(blocks)[0]
    assert (chunk.page_start, chunk.page_end) == (4, 5)
