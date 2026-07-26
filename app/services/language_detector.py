from typing import List, Dict, Set

# Language Candidate Detection Choice & Rationale:
# Lightweight stop-word frequency heuristic evaluating text samples against curated sets
# of high-frequency words for English, Spanish, French, and German.
# This approach introduces zero external runtime dependencies, executes in O(N) time,
# and avoids potential native library issues or cold-start overheads in microservices.

STOPWORDS: Dict[str, Set[str]] = {
    "en": {
        "the", "be", "to", "of", "and", "a", "in", "that", "have", "i", "it",
        "for", "not", "on", "with", "he", "as", "you", "do", "at", "this",
        "but", "his", "by", "from", "is", "was", "are", "this", "file"
    },
    "es": {
        "el", "la", "de", "que", "y", "en", "un", "ser", "se", "no", "haber",
        "por", "con", "su", "para", "como", "estar", "tener", "le", "lo", "las",
        "los", "del", "este"
    },
    "fr": {
        "le", "la", "de", "et", "un", "une", "est", "en", "que", "les", "des",
        "du", "qui", "dans", "pour", "pas", "sur", "au", "par", "avec"
    },
    "de": {
        "der", "die", "das", "und", "in", "den", "von", "zu", "mit", "sich",
        "des", "auf", "für", "ist", "im", "dem", "nicht", "ein", "eine"
    },
}


def detect_language_candidates(text: str) -> List[str]:
    """
    Detects probable language candidates for an extractable text snippet using a stop-word heuristic.
    Returns a list of language codes ordered by match confidence.
    """
    if not text or not text.strip():
        return []

    words = [w.lower().strip(".,!?;:\"'()[]{}") for w in text.split()]
    word_counts: Dict[str, int] = {}
    for w in words:
        if w:
            word_counts[w] = word_counts.get(w, 0) + 1

    scores: Dict[str, int] = {}
    for lang, stopwords in STOPWORDS.items():
        score = sum(word_counts.get(sw, 0) for sw in stopwords)
        if score > 0:
            scores[lang] = score

    if not scores:
        return []

    sorted_langs = sorted(scores.keys(), key=lambda l: scores[l], reverse=True)
    return sorted_langs[:2]
