"""The frozen baseline of the benchmark must not change (see rag_eval/baseline/README.md)."""

import hashlib
from pathlib import Path

import pytest

BASELINE_DIR = Path(__file__).parent / "rag_eval" / "baseline"

# SHA-256 of each file with line endings normalised to LF.
FROZEN = {
    "chunking.py": "6d4bdadd13c0de80b33915966e195d7e4a3830cafb8bbadd429de724096370ff",
    "lexical.py": "688a462903fd51a9dd83ffeb508a959a522f788bcf9551b82417ef24c4397547",
    "search.py": "f887f126759540a0723d85c9b4c0dc39f1d2f42223ab343e3938e6422ae63c25",
    "retrieval.py": "ab7855d2a821ea288f8ecd01d7730e7296959a29c777f53b57c5f1191873451f",
}


@pytest.mark.parametrize("name", sorted(FROZEN))
def test_baseline_file_is_unchanged(name: str) -> None:
    text = (BASELINE_DIR / name).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(text).hexdigest() == FROZEN[name], (
        f"{name} is frozen. If the change is intended, the baseline is no longer the baseline."
    )
