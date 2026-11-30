"""Download the public sources of the benchmark corpus into `raw/` (not committed).

Run once from `backend/`:  python -m tests.rag_eval.corpus.fetch_sources

The text that ends up in the repository is cut from these files by `build_corpus.py` and
every origin and licence is listed in `SOURCES.md`.
"""

import json
import urllib.parse
import urllib.request
from pathlib import Path

RAW = Path(__file__).parent / "raw"
HEADERS = {"User-Agent": "KiolaBenchmark/1.0 (test corpus build)"}

# EUR-Lex answers scripted requests with an empty page. The Publications Office resolver serves
# the same text, in the language of the Accept-Language header.
CELLAR = "http://publications.europa.eu/resource/celex/32016R0679"
CELLAR_LANGUAGES = {"EN": "eng", "PT": "por"}
WIKIPEDIA = (
    "https://{lang}.wikipedia.org/w/api.php?action=query&prop=extracts%7Crevisions"
    "&explaintext=1&exsectionformat=wiki&rvprop=ids&format=json&redirects=1&titles={title}"
)
ARTICLES = {
    "hypertension_en": ("en", "Hypertension"),
    "hypertension_pt": ("pt", "Hipertensão arterial"),
    "hypertension_es": ("es", "Hipertensión arterial"),
}


def _get(url: str, language: str | None = None) -> bytes:
    headers = dict(HEADERS)
    if language:
        headers["Accept"] = "application/xhtml+xml, text/html;q=0.9"
        headers["Accept-Language"] = language
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=90) as response:  # noqa: S310
        return response.read()


def main() -> None:
    RAW.mkdir(exist_ok=True)
    for lang, code in CELLAR_LANGUAGES.items():
        data = _get(CELLAR, code)
        (RAW / f"gdpr_{lang.lower()}.html").write_bytes(data)
        print(f"GDPR {lang}: {len(data)} bytes")
    for name, (lang, title) in ARTICLES.items():
        data = _get(WIKIPEDIA.format(lang=lang, title=urllib.parse.quote(title)))
        page = next(iter(json.loads(data)["query"]["pages"].values()))
        revision = page["revisions"][0]["revid"]
        text = page["extract"]
        (RAW / f"{name}.txt").write_text(text, encoding="utf-8")
        (RAW / f"{name}.rev").write_text(f"{page['title']}\n{revision}\n", encoding="utf-8")
        print(f"{name}: {len(text)} characters, revision {revision}")


if __name__ == "__main__":
    main()
