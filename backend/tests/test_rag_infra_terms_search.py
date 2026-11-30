"""Which terms the lexical search uses: eligible pairs, protected digits, identifiers (Req. 9).

The question vector is `axis(0)` and every chunk sits on another axis, so only the lexical ranking
can bring a chunk in. The thresholds of the admission rule are set by the tests that use them.
"""

import os
import random
import string
from unittest import mock

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.modules.rag_infra import search, service
from tests.rag_factory import axis, make_chunk, make_document, make_tenant


def _fill(db, tenant, texts, *, group=None, first_axis=1):
    document = make_document(db, tenant, group=group)
    return [
        make_chunk(db, document, index, text, axis(first_axis + index))
        for index, text in enumerate(texts)
    ]


def _lexical(db, tenant, question, *, group=None, limit=50):
    group = group or tenant.group
    return search.lexical_search(db, tenant.institution.id, group.id, question, limit)


def _order(db, tenant, chunks, question, **kwargs):
    index_of = {chunk.id: chunk.chunk_index for chunk in chunks}
    return [index_of[hit.chunk_id] for hit in _lexical(db, tenant, question, **kwargs)]


# A group of 14 chunks. "que", "e" and "malaria" are in every one of them, and never next to each
# other, except in the last chunk where "que e" are neighbours (a pair found in a single chunk).
GRAMMAR_GROUP = [
    *[f"que x{n} e y{n} malaria z{n}" for n in range(13)],
    "so que e outra coisa malaria",
]


def test_a_pair_of_common_words_ranks_a_chunk_when_every_pair_is_used(db_session, monkeypatch):
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "1.0")
    tenant = make_tenant(db_session)
    chunks = _fill(db_session, tenant, GRAMMAR_GROUP)
    # "que e" is in one chunk of fourteen, so BM25 calls it rare: that chunk comes first although
    # the question is about "malaria", which every chunk holds.
    assert _order(db_session, tenant, chunks, "que e malaria")[0] == 13


def test_a_pair_of_common_words_is_not_used_when_its_words_are_in_most_chunks(
    db_session, monkeypatch
):
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "0.5")
    tenant = make_tenant(db_session)
    chunks = _fill(db_session, tenant, GRAMMAR_GROUP)
    # "que" and "e" are in every chunk (a ratio of 1.0 > 0.5), so the pair "que e" is left out and
    # its rarity no longer decides the ranking.
    top = _order(db_session, tenant, chunks, "que e malaria")
    assert top[0] != 13


def test_the_coverage_of_a_chunk_ignores_the_pairs_that_are_left_out(db_session, monkeypatch):
    tenant = make_tenant(db_session)
    chunks = _fill(db_session, tenant, GRAMMAR_GROUP)
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "1.0")
    with_pairs = {h.chunk_id: h.coverage for h in _lexical(db_session, tenant, "que e malaria")}
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "0.5")
    without = {h.chunk_id: h.coverage for h in _lexical(db_session, tenant, "que e malaria")}
    # The pair "que e" weighs a lot in the first case and nothing in the second.
    assert with_pairs[chunks[13].id] > 0.5
    assert max(without.values()) < 0.2


def test_a_pair_of_rare_words_is_still_used(db_session, monkeypatch):
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "0.3")
    tenant = make_tenant(db_session)
    texts = [f"filler line {n} about nothing" for n in range(10)]
    texts += ["the blood pressure cuff", "pressure of the tyre", "a blood test result"]
    chunks = _fill(db_session, tenant, texts)
    # "blood" and "pressure" are each in two of thirteen chunks, and the pair is in one.
    assert _order(db_session, tenant, chunks, "blood pressure")[0] == 10


def test_a_pair_with_a_digit_is_used_whatever_the_ratio(db_session, monkeypatch):
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "0.2")
    tenant = make_tenant(db_session)
    texts = [
        "ARTICLE 2 (Business activity) The activity is organised",
        *[f"ARTICLE {n + 10} (Other matter) see item 2 and item 3 of the annex" for n in range(8)],
    ]
    chunks = _fill(db_session, tenant, texts)
    # "article" is in every chunk and "2" in most, so the pair would be left out by the ratio. It
    # holds a digit, so it is kept, and it is found in the first chunk only.
    assert _order(db_session, tenant, chunks, "article 2")[0] == 0


def test_the_protection_of_digits_can_be_switched_off(db_session, monkeypatch):
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "0.2")
    monkeypatch.setenv("RAG_PAIR_PROTECT_DIGITS", "false")
    tenant = make_tenant(db_session)
    texts = [
        "ARTICLE 2 (Business activity) The activity is organised",
        *[f"ARTICLE {n + 10} (Other matter) see item 2 and item 3 of the annex" for n in range(8)],
    ]
    chunks = _fill(db_session, tenant, texts)
    hits = _lexical(db_session, tenant, "article 2")
    # Without the protection the pair "article 2" is left out, so the first chunk has no longer a
    # coverage of 1: it only holds the common words.
    first = next(h for h in hits if h.chunk_id == chunks[0].id)
    assert first.coverage < 0.5


def test_a_compound_identifier_is_found_whole_and_by_its_parts(db_session):
    tenant = make_tenant(db_session)
    texts = [
        "Fit the inlet filter FLT-220 every year",
        "Fit the inlet filter FLT-100 every year",
        "Fit the outlet filter FLT-300 every two years",
        *[f"unrelated maintenance note {n}" for n in range(8)],
    ]
    chunks = _fill(db_session, tenant, texts)
    assert _order(db_session, tenant, chunks, "FLT-220")[0] == 0
    assert _order(db_session, tenant, chunks, "flt 220")[0] == 0  # the same chunk, any spelling
    assert _order(db_session, tenant, chunks, "part 220")[0] == 0  # the part "220" alone


def test_an_identifier_with_a_dot_keeps_its_levels(db_session):
    tenant = make_tenant(db_session)
    texts = ["see section 3.2.1 for details", "see section 3.2.2 for details", "see section 4"]
    texts += [f"another filler paragraph {n} about the topic" for n in range(8)]
    chunks = _fill(db_session, tenant, texts)
    assert _order(db_session, tenant, chunks, "section 3.2.1")[0] == 0


def test_a_question_of_only_ineligible_pairs_does_not_fail(db_session, monkeypatch):
    monkeypatch.setenv("RAG_PAIR_MAX_DF_RATIO", "0.0")
    tenant = make_tenant(db_session)
    _fill(db_session, tenant, GRAMMAR_GROUP)
    assert isinstance(_lexical(db_session, tenant, "que e"), list)


# --------------------------------------------------------------------------- the admission rule


def _item(similarity, coverage):
    return {"similarity": similarity, "lexical_coverage": coverage}


def test_a_switched_off_condition_cannot_admit_a_candidate(monkeypatch):
    items = [_item(0.9, None), _item(0.1, 0.9), _item(0.1, None)]
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "0.5")
    monkeypatch.setenv("RAG_MIN_LEXICAL_COVERAGE", "off")
    assert service.admit_candidates(items, 10) == [items[0]]
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "off")
    monkeypatch.setenv("RAG_MIN_LEXICAL_COVERAGE", "0.6")
    assert service.admit_candidates(items, 10) == [items[1]]


def test_with_both_conditions_switched_off_every_candidate_is_admitted(monkeypatch):
    items = [_item(0.9, None), _item(0.1, 0.9), _item(0.1, None)]
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "off")
    monkeypatch.setenv("RAG_MIN_LEXICAL_COVERAGE", "")
    assert service.admit_candidates(items, 10) == items
    assert service.admit_candidates(items, 2) == items[:2]


def test_find_candidates_returns_what_the_admission_then_filters(db_session, monkeypatch):
    tenant = make_tenant(db_session)
    _fill(db_session, tenant, ["a rare keyword here", "nothing to see", "more filler text"])
    args = (db_session, tenant.institution.id, tenant.group.id, "rare keyword", axis(0))
    monkeypatch.setenv("RAG_MIN_SIMILARITY", "0.5")
    monkeypatch.setenv("RAG_MIN_LEXICAL_COVERAGE", "0.6")
    found = service.find_candidates(*args)
    assert len(found) == 3  # the semantic ranking brings every chunk
    assert service.search_response(*args, max_responses=5) == service.admit_candidates(found, 5)


# --------------------------------------------------------------------------- property 18


def _renamer(seed: int):
    """A one-to-one map of the ASCII letters that keeps the case, the digits and the punctuation."""
    rng = random.Random(seed)
    letters = list(string.ascii_lowercase)
    shuffled = letters[:]
    rng.shuffle(shuffled)
    mapping = dict(zip(letters, shuffled, strict=True))

    def rename(text: str) -> str:
        out = []
        for char in text:
            if char.isascii() and char.isalpha():
                new = mapping[char.lower()]
                out.append(new.upper() if char.isupper() else new)
            else:
                out.append(char)
        return "".join(out)

    return rename


def _random_corpus(rng: random.Random):
    letters = string.ascii_lowercase
    vocabulary = ["".join(rng.choices(letters, k=rng.randint(2, 8))) for _ in range(25)]
    vocabulary += ["2", "17", "2024", "x-17", "iso-9001", "3.2.1"]
    weights = [1 / (rank + 1) for rank in range(len(vocabulary))]  # a few words are very common
    chunks = []
    for _ in range(14):
        words = rng.choices(vocabulary, weights=weights, k=rng.randint(5, 22))
        chunks.append(" ".join(w.capitalize() if rng.random() < 0.15 else w for w in words))
    question = " ".join(rng.choices(vocabulary, weights=weights, k=rng.randint(2, 6)))
    return chunks, question


@settings(
    max_examples=30,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(seed=st.integers(0, 10**6))
def test_property_renaming_every_word_gives_the_same_lexical_ranking(session_scope, seed):
    """No word is hard-coded: a one-to-one renaming of the words changes nothing (Property 18)."""
    rng = random.Random(seed)
    chunks, question = _random_corpus(rng)
    rename = _renamer(seed)
    ratio = [0.2, 0.5, 1.0][seed % 3]
    with (
        mock.patch.dict(os.environ, {"RAG_PAIR_MAX_DF_RATIO": str(ratio)}),
        session_scope() as db,
    ):
        tenant = make_tenant(db, ("Original", "Renamed"))
        original, renamed = tenant.groups
        a = _fill(db, tenant, chunks, group=original)
        b = _fill(db, tenant, [rename(c) for c in chunks], group=renamed, first_axis=40)

        def ranking(group, stored, text):
            hits = search.lexical_search(db, tenant.institution.id, group.id, text, 50)
            index_of = {chunk.id: chunk.chunk_index for chunk in stored}
            rows = [(index_of[h.chunk_id], round(h.bm25, 9), round(h.coverage, 9)) for h in hits]
            return sorted(rows, key=lambda row: (-row[1], row[0]))

        assert ranking(original, a, question) == ranking(renamed, b, rename(question))
