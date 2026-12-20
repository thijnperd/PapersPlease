"""Small shared constants with no imports, so the CLI parser stays fast to load."""

FORMATS = ("text", "md", "json", "bibtex", "ris", "csljson")
PAPER_TYPES = ("journal", "conference", "preprint", "book", "other")

SOURCE_INFO = {
    "europepmc": {
        "label": "Europe PMC",
        "key_env": "",
        "note": "abstracts, full text, citation graph",
    },
    "crossref": {
        "label": "Crossref",
        "key_env": "",
        "note": "DOI metadata; polite pool",
    },
    "arxiv": {
        "label": "arXiv",
        "key_env": "",
        "note": "preprints, abstracts, PDFs",
    },
    "semanticscholar": {
        "label": "Semantic Scholar",
        "key_env": "PAPERSPLEASE_S2_KEY",
        "note": "citation counts and venues",
    },
    "openalex": {
        "label": "OpenAlex",
        "key_env": "PAPERSPLEASE_OPENALEX_KEY",
        "note": "broad coverage and OA locations",
    },
}
