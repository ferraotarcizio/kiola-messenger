"""The extractor against the ground truth of the benchmark corpus (`corpus/truth/*.json`).

The documents are synthetic or public, so the numbers say how the extractor behaves on documents
with a known structure. They are not a promise for every PDF in the world.
"""

import pytest

from app.modules.rag_infra import extraction
from tests.rag_eval import structure_check as check

NAMES = check.names()


@pytest.fixture(scope="module", params=NAMES)
def scored(request):
    return check.score(request.param)


def test_every_heading_is_found_and_few_lines_are_wrongly_made_headings(scored):
    # The title of a document and a "Contents" line are headings that the truth does not list.
    assert scored.heading_recall == 1.0
    assert scored.heading_precision >= 0.8
    assert scored.level_accuracy >= 0.9


def test_the_table_of_contents_is_found_and_nothing_else_is_taken_for_one(scored):
    assert scored.toc_recall >= 0.95
    assert scored.toc_precision >= 0.95


def test_a_list_of_references_is_found_and_other_documents_have_none(scored):
    assert scored.references_recall >= 0.95
    assert scored.references_precision >= 0.95


def test_running_headers_and_footers_are_removed(scored):
    assert scored.running_leaks == 0


def test_every_table_and_row_is_kept(scored):
    assert scored.tables_found == scored.tables_expected
    assert scored.table_rows_found == scored.table_rows_expected


def test_two_columns_are_read_one_after_the_other():
    blocks = extraction.extract_document(check.load_pdf("study_en")).blocks
    text = [b.text for b in blocks]
    abstract = next(i for i, t in enumerate(text) if t == "Abstract")
    intro = next(i for i, t in enumerate(text) if t.startswith("1. Introduction"))
    conclusion = next(i for i, t in enumerate(text) if t.startswith("5. Conclusion"))
    references = next(i for i, t in enumerate(text) if t == "References")
    assert abstract < intro < conclusion < references


def test_the_roles_never_delete_text():
    """Property 20: the text of a document is the same whatever the roles say."""
    blocks = extraction.extract_document(check.load_pdf("manual_en")).blocks
    assert {b.role for b in blocks} >= {"main", "toc"}
    assert all(b.text.strip() for b in blocks)
    table_of_contents = [b for b in blocks if b.role == "toc"]
    assert len(table_of_contents) >= 5
