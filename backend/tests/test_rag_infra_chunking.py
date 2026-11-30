"""Structure-aware chunking (design properties 12 and 13). No database and no model."""

import re

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.modules.rag_infra import extraction
from app.modules.rag_infra.chunking import CHUNK_SIZE, sentences, split_chunks
from app.modules.rag_infra.extraction import paragraphs
from tests.rag_factory import make_pdf

# --------------------------------------------------------------------------- properties
_ALPHABET = st.characters(
    whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters=" \n.,;:!?()-"
)


@settings(max_examples=80, deadline=None)
@given(st.text(alphabet=_ALPHABET, max_size=5000))
def test_chunks_are_bounded_clean_and_never_empty(text):
    for chunk in split_chunks(text):
        assert 0 < len(chunk) <= CHUNK_SIZE
        assert "\x00" not in chunk
        assert chunk == chunk.strip()


@settings(max_examples=60, deadline=None)
@given(st.lists(st.text(alphabet="abcdefghij", min_size=1, max_size=45), min_size=1, max_size=300))
def test_every_word_lands_in_some_chunk(words):
    text = " ".join(words)
    joined = " ".join(split_chunks(text))
    assert all(word in joined for word in set(words))


# --------------------------------------------------------------------------- paragraphs
def test_a_blank_line_always_ends_a_paragraph():
    assert paragraphs("First paragraph.\n\nSecond paragraph.") == [
        "First paragraph.",
        "Second paragraph.",
    ]


def test_wrapped_lines_are_joined_and_a_short_sentence_end_closes_a_paragraph():
    full = "x" * 60
    text = f"{full}\n{full}\nshort end.\n{full}\n{full}\nanother end."
    result = paragraphs(text)
    assert len(result) == 2
    assert result[0].endswith("short end.") and result[1].endswith("another end.")


def test_a_heading_stays_with_the_text_after_it():
    full = "word " * 14
    text = f"{full.strip()}\nlast line.\nARTICLE 441\n(Nature)\n{full.strip()}\nmore."
    result = paragraphs(text)
    assert any(p.startswith("ARTICLE 441 (Nature) word") for p in result)


def test_a_hyphen_at_the_end_of_a_line_is_handled():
    assert paragraphs("the trans-\nmission of shares") == ["the transmission of shares"]
    assert paragraphs("the Decreto-\nLei of 2022") == ["the Decreto-Lei of 2022"]


def test_empty_text_has_no_paragraph_and_no_chunk():
    assert paragraphs("") == [] and paragraphs(" \n \n ") == []
    assert split_chunks("") == [] and split_chunks("  \x00 \n") == []


# --------------------------------------------------------------------------- sentences
def test_sentences_split_at_a_capital_and_keep_abbreviations_together():
    text = "The company is limited. It was created in 2020. See n.º 2 and art. 5 of the code."
    assert sentences(text) == [
        "The company is limited.",
        "It was created in 2020.",
        "See n.º 2 and art. 5 of the code.",
    ]


def test_list_markers_do_not_become_sentences():
    text = "1. The company is limited. 2. The company has one owner."
    assert sentences(text) == ["1. The company is limited.", "2. The company has one owner."]
    assert sentences("ARTICLE 5. The firm is chosen by the owner.") == [
        "ARTICLE 5. The firm is chosen by the owner."
    ]


def test_closing_marks_stay_with_their_sentence():
    assert sentences('He said "stop." Then he left.') == ['He said "stop."', "Then he left."]


# --------------------------------------------------------------------------- chunks
def _sentence(index: int, length: int = 150) -> str:
    body = f"Sentence number {index} says something specific about topic {index}"
    return (body + " " + "x" * length)[:length].rstrip() + "."


def test_short_paragraphs_become_whole_chunks_without_cutting_a_sentence():
    p1 = " ".join(_sentence(i, 140) for i in range(3))  # about 430 characters
    p2 = " ".join(_sentence(i, 140) for i in range(3, 6))
    p3 = " ".join(_sentence(i, 140) for i in range(6, 9))
    chunks = split_chunks(f"{p1}\n\n{p2}\n\n{p3}")
    assert chunks == [p1, p2, p3]


def test_chunks_end_on_a_sentence_end_when_sentences_fit():
    text = "\n\n".join(" ".join(_sentence(i + 5 * j) for i in range(5)) for j in range(6))
    chunks = split_chunks(text)
    assert len(chunks) > 1
    assert all(chunk.endswith(".") for chunk in chunks)


def test_a_paragraph_that_must_be_cut_repeats_its_last_sentence_in_the_next_chunk():
    paragraph = " ".join(_sentence(i) for i in range(9))  # about 1350 characters
    chunks = split_chunks(paragraph)
    assert len(chunks) == 2
    last_of_first = sentences(chunks[0])[-1]
    assert chunks[1].startswith(last_of_first)
    assert all(len(c) <= CHUNK_SIZE for c in chunks)


def test_independent_paragraphs_never_overlap():
    first = " ".join(_sentence(i) for i in range(9))  # must be cut
    second = " ".join(_sentence(i) for i in range(20, 29))  # must be cut too
    chunks = split_chunks(f"{first}\n\n{second}")
    # The sentence that opens the second paragraph appears in exactly one chunk.
    opening = sentences(second)[0]
    assert sum(opening in chunk for chunk in chunks) == 1
    # A chunk never starts with the end of the previous paragraph unless that paragraph goes on.
    for previous, current in zip(chunks, chunks[1:], strict=False):
        if current.startswith(sentences(previous)[-1]):
            assert "\n\n" not in current.split(sentences(previous)[-1], 1)[0]


def test_a_long_list_is_cut_at_semicolons_not_in_the_middle_of_an_item():
    items = [f"{chr(97 + i)}) item {i} " + "word " * 30 for i in range(12)]
    text = "The contract must contain: " + "; ".join(items) + "."
    chunks = split_chunks(text)
    assert len(chunks) > 1
    for chunk in chunks[:-1]:
        assert chunk.endswith(";") or chunk.endswith(".")


def test_a_very_long_word_is_cut_by_characters():
    chunks = split_chunks("y" * 2500)
    assert [len(c) for c in chunks] == [800, 800, 800, 100]


def test_long_text_without_any_punctuation_is_cut_at_spaces():
    chunks = split_chunks(" ".join(f"word{i}" for i in range(400)))
    assert all(len(c) <= CHUNK_SIZE for c in chunks)
    assert all(not c.startswith("ord") and not c.endswith("wor") for c in chunks)
    assert re.fullmatch(r"word\d+", chunks[0].split()[-1])


def test_text_with_nul_bytes_is_cleaned():
    assert split_chunks("a\x00b c") == ["ab c"]


# --------------------------------------------------------------------------- extraction
def test_extract_text_reads_every_page_in_order():
    text = extraction.extract_text(make_pdf([["First page text"], ["Second page text"]]))
    assert text.index("First page text") < text.index("Second page text")


def test_extract_text_rejects_a_corrupt_pdf():
    with pytest.raises(extraction.PermanentTextError) as info:
        extraction.extract_text(b"%PDF-1.4 this is not a real pdf")
    assert info.value.message == "The PDF could not be read."
