"""Normalisation, words, compound identifiers and pairs (the same on the chunk and the question)."""

import pytest

from app.modules.rag_infra.lexical import (
    MAX_QUERY_WORDS,
    MAX_WORD_LENGTH,
    build_lexical_query,
    compounds,
    has_digit,
    normalise,
    terms_of,
    tokenize,
)

# --------------------------------------------------------------------------- normalisation


def test_normalise_removes_case_and_the_accents_of_latin_text():
    assert normalise("Malária É Causada pelo PLASMODIUM") == "malaria e causada pelo plasmodium"
    assert normalise("n.º 2") == "n.o 2"  # the compatibility form expands the ordinal sign
    assert normalise("ﬁnal") == "final"  # a ligature from a PDF


def test_normalise_removes_the_marks_of_greek_arabic_and_hebrew_where_they_are_optional():
    assert normalise("Ελλάδα") == "ελλαδα"
    assert normalise("كِتَابٌ") == "كتاب"  # a vowelled Arabic word equals the plain one
    assert normalise("שָׁלוֹם") == "שלום"  # with and without the points


def test_normalise_keeps_the_marks_that_are_part_of_the_letter():
    devanagari = "हिन्दी"  # the vowel sign of "हि" is a combining mark
    assert normalise(devanagari) == devanagari
    assert normalise("Мой") != normalise("Мои")  # "й" is a letter, not an accent on "и"
    assert normalise("ёлка") == "ёлка"


def test_normalise_gives_the_same_text_for_composed_and_decomposed_input():
    assert normalise("é") == normalise("e\u0301") == "e"
    assert normalise("हि") == normalise("ह\u093f")


# --------------------------------------------------------------------------- words


def test_tokenize_splits_on_word_characters_and_keeps_numbers():
    assert tokenize("ARTIGO 2 (Actividade empresarial)") == [
        "artigo",
        "2",
        "actividade",
        "empresarial",
    ]
    assert tokenize("  \n ... --- ") == []


def test_tokenize_drops_glued_noise():
    assert tokenize("ok " + "x" * (MAX_WORD_LENGTH + 1) + " fine") == ["ok", "fine"]


def test_tokenize_works_for_other_languages_and_scripts():
    assert tokenize("Ugonjwa wa malaria") == ["ugonjwa", "wa", "malaria"]
    assert tokenize("Малярия вызывается паразитами") == ["малярия", "вызывается", "паразитами"]
    assert tokenize("Die Malaria wird übertragen") == ["die", "malaria", "wird", "ubertragen"]


# --------------------------------------------------------------------------- compound identifiers


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Standard ISO-9001 applies", ["iso-9001"]),
        ("See section 3.2.1 and 3.2.2.", ["3.2.1", "3.2.2"]),
        ("Error E-17 on the display", ["e-17"]),
        ("doi:10.5555/rsl.2016.081", ["10.5555/rsl.2016.081"]),
        ("COVID-19 and the part SP-4000-A", ["covid-19", "sp-4000-a"]),
    ],
)
def test_compound_identifiers_are_kept_whole(text, expected):
    assert compounds(text) == expected


@pytest.mark.parametrize(
    "text",
    ["a non-performing loan", "e.g. this", "Page 3.", "end.Start", "plain words only"],
)
def test_words_joined_without_a_digit_are_not_compounds(text):
    assert compounds(text) == []


def test_a_compound_that_is_too_long_is_dropped_and_its_words_stay():
    long = "-".join(["x1"] * 30)
    assert compounds(long) == []
    assert "x1" in tokenize(long)


def test_terms_hold_the_compound_and_its_parts():
    terms = terms_of("Use ISO-9001 here")
    assert {"iso-9001", "iso", "9001", "iso 9001", "use iso", "9001 here"} <= set(terms)
    assert terms["iso-9001"] == 1


def test_has_digit():
    assert has_digit("e-17") and has_digit("2") and not has_digit("artigo")


# --------------------------------------------------------------------------- terms of a text


def test_terms_are_words_and_pairs_of_neighbours_with_their_counts():
    assert terms_of("a b a b") == {"a": 2, "b": 2, "a b": 2, "b a": 1}


def test_a_single_word_has_no_pair():
    assert dict(terms_of("solo")) == {"solo": 1}
    assert dict(terms_of("")) == {}


# --------------------------------------------------------------------------- the lexical query


def test_the_query_has_distinct_words_compounds_and_pairs_in_order():
    query = build_lexical_query("Artigo 2, artigo 2!")
    assert query.words == ("artigo", "2")
    assert [pair.term for pair in query.pairs] == ["artigo 2", "2 artigo"]
    assert query.terms == ["artigo", "2", "artigo 2", "2 artigo"]


def test_the_query_flags_the_pairs_that_hold_a_digit():
    query = build_lexical_query("what is article 2 about")
    flags = {pair.term: pair.has_digit for pair in query.pairs}
    assert flags["article 2"] and flags["2 about"]
    assert not flags["what is"] and not flags["is article"]


def test_the_query_carries_compound_identifiers():
    query = build_lexical_query("What does error E-17 mean?")
    assert query.compounds == ("e-17",)
    assert "e-17" in query.terms and "e 17" in query.terms


def test_a_question_without_words_is_an_empty_query():
    assert not build_lexical_query("???")
    assert build_lexical_query("???").terms == []


def test_the_query_is_bounded():
    question = " ".join(f"w{i}" for i in range(500))
    query = build_lexical_query(question)
    assert len(query.words) == MAX_QUERY_WORDS
    assert len(query.pairs) == MAX_QUERY_WORDS - 1


def test_same_text_gives_the_same_terms_on_both_sides():
    chunk_side = set(terms_of("A malária é uma doença."))
    question_side = set(build_lexical_query("malaria e uma doenca").terms)
    assert {"malaria", "doenca", "uma doenca"} <= chunk_side & question_side
