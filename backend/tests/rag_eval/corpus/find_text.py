"""Authoring helper: search the normalised text of the corpus PDFs.   (not part of the benchmark)

python -m tests.rag_eval.corpus.find_text <doc-id> <regex> [<regex> ...]
"""

import re
import sys
from pathlib import Path

from pypdf import PdfReader

from tests.rag_eval.metrics import normalise

PDF = Path(__file__).parent / "pdf"
doc = sys.argv[1]
text = normalise(
    " ".join(page.extract_text() or "" for page in PdfReader(PDF / f"{doc}.pdf").pages)
)
for pattern in sys.argv[2:]:
    matches = list(re.finditer(pattern, text))
    print(f"=== {doc}: {pattern!r}: {len(matches)} match(es)")
    for match in matches[:3]:
        print("   ..." + text[max(0, match.start() - 90) : match.end() + 160] + "...")
