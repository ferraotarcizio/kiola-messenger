"""How well the extractor finds the structure of the corpus, against `corpus/truth/*.json`.

Run: `python -m tests.rag_eval.structure_check [--extractor layout|text]`.
The same numbers are asserted, with a margin, by `tests/test_rag_infra_structure_corpus.py`.
"""

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.modules.rag_infra.extraction import Block, extract_document

CORPUS = Path(__file__).parent / "corpus"


def _key(text: str) -> str:
    """Text compared without case, spaces or punctuation (the PDF may wrap a long line)."""
    return re.sub(r"[\W_]+", "", text.lower())


@dataclass
class DocumentScore:
    name: str
    heading_precision: float
    heading_recall: float
    level_accuracy: float
    toc_recall: float
    toc_precision: float
    references_recall: float
    references_precision: float
    running_leaks: int
    tables_found: int
    tables_expected: int
    table_rows_found: int
    table_rows_expected: int


def load_truth(name: str) -> dict:
    return json.loads((CORPUS / "truth" / f"{name}.json").read_text(encoding="utf-8"))


def load_pdf(name: str) -> bytes:
    return (CORPUS / "pdf" / f"{name}.pdf").read_bytes()


def _ratio(hit: int, total: int) -> float:
    return hit / total if total else 1.0


def _headings(blocks: list[Block], truth: dict) -> tuple[float, float, float]:
    found = {_key(b.text): b.level for b in blocks if b.kind == "heading"}
    expected = {_key(h["text"]): h["level"] for h in truth["headings"]}
    hits = [k for k in expected if k in found]
    # Levels are compared by order, not by value: a document may use any font sizes.
    order = sorted({found[k] for k in hits})
    rank = {level: i + 1 for i, level in enumerate(order)}
    levels = sum(1 for k in hits if rank[found[k]] == expected[k])
    return (
        _ratio(len(hits), len(found)),
        _ratio(len(hits), len(expected)),
        _ratio(levels, len(hits)),
    )


def _in_entries(text: str, entries: str) -> bool:
    """Whether a block is made of entries: with or without the page number at its end."""
    key = _key(text)
    return bool(key) and (key in entries or re.sub(r"\d+$", "", key) in entries)


def _toc(blocks: list[Block], truth: dict) -> tuple[float, float]:
    marked = "".join(_key(b.text) for b in blocks if b.role == "toc")
    entries = [_key(e) for e in truth["toc_entries"]]
    recall = _ratio(sum(1 for e in entries if e and e in marked), len(entries))
    inside = _key(" ".join(truth["toc_entries"]))
    toc_blocks = [b for b in blocks if b.role == "toc"]
    precision = _ratio(sum(1 for b in toc_blocks if _in_entries(b.text, inside)), len(toc_blocks))
    return recall, precision


def _references(blocks: list[Block], truth: dict) -> tuple[float, float]:
    marked = [b for b in blocks if b.role == "references"]
    if not truth["has_reference_list"]:
        return 1.0, _ratio(0, len(marked)) if not marked else 0.0
    # Each reference of the truth is one block, found by its first words.
    expected = truth["reference_entries"]
    recall = _ratio(min(len(marked), expected), expected)
    precision = _ratio(sum(1 for b in marked if re.search(r"\d{4}", b.text)), len(marked))
    return recall, precision


def _running(blocks: list[Block], truth: dict) -> int:
    """How many running headers or footers are left in the blocks.

    A document may print its title once as a heading, so the first block equal to the header is
    not a leak. A footer is always one.
    """
    header, footer = _key(truth["header"]), _key(truth["footer"])
    header_hits = sum(1 for b in blocks if _key(b.text) == header)
    footer_hits = sum(1 for b in blocks if _key(b.text) == footer)
    return max(0, header_hits - 1) + footer_hits


def _tables(blocks: list[Block], truth: dict) -> tuple[int, int, int, int]:
    tables = [_key(b.text) for b in blocks if b.kind == "table"]
    found = rows_found = rows_expected = 0
    for table in truth["tables"]:
        rows = [_key("".join(row)) for row in table["rows"]]
        rows_expected += len(rows)
        header = _key("".join(table["header"]))
        # A table that runs over a page break is two blocks with the same header row.
        hosts = [t for t in tables if header and header in t]
        if hosts:
            found += 1
            rows_found += sum(1 for row in rows if any(row in host for host in hosts))
    return found, len(truth["tables"]), rows_found, rows_expected


def score(name: str) -> DocumentScore:
    truth = load_truth(name)
    blocks = extract_document(load_pdf(name)).blocks
    precision, recall, levels = _headings(blocks, truth)
    toc_recall, toc_precision = _toc(blocks, truth)
    ref_recall, ref_precision = _references(blocks, truth)
    found, expected, rows_found, rows_expected = _tables(blocks, truth)
    return DocumentScore(
        name,
        precision,
        recall,
        levels,
        toc_recall,
        toc_precision,
        ref_recall,
        ref_precision,
        _running(blocks, truth),
        found,
        expected,
        rows_found,
        rows_expected,
    )


def names() -> list[str]:
    return sorted(p.stem for p in (CORPUS / "truth").glob("*.json"))


def cost() -> None:
    """Seconds per page and peak memory of the extractor, over every PDF of the corpus."""
    import resource
    import time

    pages = 0
    started = time.perf_counter()
    for name in names():
        extract_document(load_pdf(name))
        pages += load_truth(name)["pages"]
    seconds = time.perf_counter() - started
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(
        f"{pages} pages in {seconds:.1f} s: {seconds / pages * 1000:.0f} ms per page, "
        f"peak {peak:.0f} MB"
    )


def main() -> None:
    import os

    parser = argparse.ArgumentParser()
    parser.add_argument("--extractor", default="layout")
    parser.add_argument("--cost", action="store_true", help="measure time and memory only")
    args = parser.parse_args()
    os.environ["RAG_EXTRACTOR"] = args.extractor
    if args.cost:
        cost()
        return
    print(
        f"{'document':16} {'headP':>6} {'headR':>6} {'level':>6} {'tocR':>6} {'tocP':>6} "
        f"{'refR':>6} {'refP':>6} {'leaks':>5} {'tables':>7} {'rows':>7}"
    )
    for name in names():
        s = score(name)
        print(
            f"{s.name:16} {s.heading_precision:6.2f} {s.heading_recall:6.2f} "
            f"{s.level_accuracy:6.2f} {s.toc_recall:6.2f} {s.toc_precision:6.2f} "
            f"{s.references_recall:6.2f} {s.references_precision:6.2f} {s.running_leaks:5d} "
            f"{s.tables_found:3d}/{s.tables_expected:<3d} "
            f"{s.table_rows_found:3d}/{s.table_rows_expected:<3d}"
        )


if __name__ == "__main__":
    main()
